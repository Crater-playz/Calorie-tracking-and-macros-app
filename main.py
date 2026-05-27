#!/usr/bin/env python3
"""
NutriLens - AI-Powered Calorie & Nutrition Tracker
Run with: python nutrilens.py
Requires: pip install pillow requests matplotlib
Set ANTHROPIC_API_KEY environment variable for AI food analysis.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json
import os
import math
import datetime
import base64
import threading
import io
import colorsys
from pathlib import Path

try:
    from PIL import Image, ImageTk, ImageDraw, ImageFilter
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
    print("Install Pillow for image support: pip install pillow")

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False
    print("Install requests for AI: pip install requests")

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    HAS_MPL = True
except ImportError:
    HAS_MPL = False

# ── Constants ─────────────────────────────────────────────────────────────────
DATA_FILE = Path.home() / ".nutrilens_data.json"
API_KEY   = os.environ.get("ANTHROPIC_API_KEY", "")

COLORS = {
    "bg":        "#F7F4EF",
    "surface":   "#FFFFFF",
    "surface2":  "#F0EDE8",
    "cal":       "#E05C2A",
    "pro":       "#2A7AE0",
    "carb":      "#2ACA7A",
    "fat":       "#E0A82A",
    "text1":     "#1A1814",
    "text2":     "#6B6560",
    "text3":     "#A09890",
    "border":    "#E2DDD8",
    "danger":    "#E44",
    "success":   "#2ACA7A",
}

QUICK_FOODS = [
    {"name": "Banana",        "emoji": "🍌", "kcal": 89,  "pro": 1.1, "carb": 23,  "fat": 0.3, "fiber": 2.6, "sugar": 12},
    {"name": "Boiled egg",    "emoji": "🥚", "kcal": 78,  "pro": 6.3, "carb": 0.6, "fat": 5.3, "fiber": 0,   "sugar": 0.6},
    {"name": "Brown rice",    "emoji": "🍚", "kcal": 216, "pro": 4.5, "carb": 45,  "fat": 1.8, "fiber": 3.5, "sugar": 0},
    {"name": "Chicken breast","emoji": "🍗", "kcal": 165, "pro": 31,  "carb": 0,   "fat": 3.6, "fiber": 0,   "sugar": 0},
    {"name": "Greek yogurt",  "emoji": "🥛", "kcal": 100, "pro": 17,  "carb": 6,   "fat": 0.7, "fiber": 0,   "sugar": 6},
    {"name": "Mixed salad",   "emoji": "🥗", "kcal": 75,  "pro": 3,   "carb": 9,   "fat": 3.5, "fiber": 4,   "sugar": 3},
    {"name": "Oatmeal",       "emoji": "🥣", "kcal": 154, "pro": 5.4, "carb": 28,  "fat": 2.6, "fiber": 4,   "sugar": 0},
    {"name": "Almonds (30g)", "emoji": "🌰", "kcal": 174, "pro": 6,   "carb": 6,   "fat": 15,  "fiber": 3.5, "sugar": 1.2},
    {"name": "Apple",         "emoji": "🍎", "kcal": 95,  "pro": 0.5, "carb": 25,  "fat": 0.3, "fiber": 4.4, "sugar": 19},
    {"name": "Avocado (half)","emoji": "🥑", "kcal": 120, "pro": 1.5, "carb": 6,   "fat": 11,  "fiber": 5,   "sugar": 0.4},
    {"name": "Salmon (150g)", "emoji": "🐟", "kcal": 280, "pro": 39,  "carb": 0,   "fat": 13,  "fiber": 0,   "sugar": 0},
    {"name": "Whole milk",    "emoji": "🥛", "kcal": 149, "pro": 8,   "carb": 12,  "fat": 8,   "fiber": 0,   "sugar": 12},
]

# ── Data Manager ──────────────────────────────────────────────────────────────
class DataManager:
    def __init__(self):
        self.data = {
            "goals": {"cal": 2000, "pro": 150, "carb": 250, "fat": 65, "water": 8},
            "profile": {"age": 25, "weight": 70, "height": 170, "activity": 1.55, "name": "User"},
            "days": {},
            "streak": 0,
            "water": 0,
        }
        self.load()

    def load(self):
        if DATA_FILE.exists():
            try:
                with open(DATA_FILE) as f:
                    saved = json.load(f)
                    self.data.update(saved)
            except Exception:
                pass

    def save(self):
        with open(DATA_FILE, "w") as f:
            json.dump(self.data, f, indent=2)

    @property
    def today_key(self):
        return datetime.date.today().isoformat()

    def today_meals(self):
        d = self.data["days"]
        if self.today_key not in d:
            d[self.today_key] = {"meals": []}
        return d[self.today_key]["meals"]

    def totals(self, day_key=None):
        key = day_key or self.today_key
        meals = self.data["days"].get(key, {}).get("meals", [])
        t = {"kcal": 0, "pro": 0, "carb": 0, "fat": 0, "fiber": 0, "sugar": 0}
        for m in meals:
            for k in t:
                t[k] += m.get(k, 0)
        return t

    def add_meal(self, meal):
        self.today_meals().append(meal)
        self._update_streak()
        self.save()

    def delete_meal(self, idx):
        meals = self.today_meals()
        if 0 <= idx < len(meals):
            meals.pop(idx)
            self.save()

    def _update_streak(self):
        yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        had_yesterday = bool(self.data["days"].get(yesterday, {}).get("meals"))
        if len(self.today_meals()) == 1:
            self.data["streak"] = (self.data["streak"] + 1) if had_yesterday else 1

    def week_kcal(self):
        result = []
        for i in range(6, -1, -1):
            d = (datetime.date.today() - datetime.timedelta(days=i)).isoformat()
            result.append(self.totals(d)["kcal"])
        return result

    def calc_tdee(self):
        p = self.data["profile"]
        bmr = 10 * p.get("weight", 70) + 6.25 * p.get("height", 170) - 5 * p.get("age", 25) + 5
        return round(bmr * p.get("activity", 1.55))


# ── AI Analyzer ───────────────────────────────────────────────────────────────
def analyze_food_image(image_path: str) -> dict:
    if not HAS_REQUESTS:
        raise RuntimeError("requests not installed")
    if not API_KEY:
        raise RuntimeError("ANTHROPIC_API_KEY not set")

    with open(image_path, "rb") as f:
        img_data = base64.standard_b64encode(f.read()).decode()

    ext = Path(image_path).suffix.lower()
    mime = {"jpg": "image/jpeg", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}.get(ext, "image/jpeg")

    payload = {
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 1000,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": mime, "data": img_data}},
                {"type": "text", "text": (
                    "Analyze this food image. Respond ONLY with a JSON object, no markdown, no backticks:\n"
                    '{"name":"food name","description":"brief 1-sentence description","kcal":number,'
                    '"protein":number,"carbs":number,"fat":number,"fiber":number,"sugar":number,'
                    '"tags":["tag1","tag2"]}\n'
                    "Estimate realistic values for what is visible. Tags: High Protein, Low Carb, "
                    "Vegan, Vegetarian, High Fiber, Low Fat, Keto-Friendly, etc."
                )}
            ]
        }]
    }
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={"Content-Type": "application/json", "x-api-key": API_KEY,
                 "anthropic-version": "2023-06-01"},
        json=payload, timeout=30
    )
    resp.raise_for_status()
    text = "".join(b.get("text", "") for b in resp.json()["content"])
    return json.loads(text.strip())


# ── Helpers ───────────────────────────────────────────────────────────────────
def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def draw_arc_ring(canvas, cx, cy, r, thickness, start_angle, sweep_angle, color, bg_color="#E8E4DF"):
    """Draw a progress ring arc on a tk.Canvas."""
    x0, y0 = cx - r, cy - r
    x1, y1 = cx + r, cy + r
    # Background ring
    canvas.create_arc(x0, y0, x1, y1, start=0, extent=359.9,
                      outline=bg_color, width=thickness, style="arc")
    if sweep_angle > 0.5:
        canvas.create_arc(x0, y0, x1, y1, start=start_angle, extent=-sweep_angle,
                          outline=color, width=thickness, style="arc")

def pct_color(pct, base_color):
    r, g, b = hex_to_rgb(base_color)
    alpha = min(1.0, 0.4 + 0.6 * pct)
    r2 = int(255 + (r - 255) * alpha)
    g2 = int(255 + (g - 255) * alpha)
    b2 = int(255 + (b - 255) * alpha)
    return f"#{r2:02x}{g2:02x}{b2:02x}"


# ── Scrollable Frame ──────────────────────────────────────────────────────────
class ScrollFrame(tk.Frame):
    def __init__(self, parent, **kw):
        super().__init__(parent, bg=kw.get("bg", COLORS["bg"]))
        self.canvas = tk.Canvas(self, bg=kw.get("bg", COLORS["bg"]), highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=kw.get("bg", COLORS["bg"]))
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.inner.bind("<MouseWheel>", self._on_mousewheel)

    def _on_mousewheel(self, e):
        self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")


# ── Card Widget ───────────────────────────────────────────────────────────────
class Card(tk.Frame):
    def __init__(self, parent, title=None, **kw):
        bg = kw.pop("bg", COLORS["surface"])
        super().__init__(parent, bg=bg, relief="flat",
                         highlightthickness=1, highlightbackground=COLORS["border"],
                         **kw)
        self.bg = bg
        if title:
            tk.Label(self, text=title, font=("Helvetica", 13, "bold"),
                     bg=bg, fg=COLORS["text1"]).pack(anchor="w", padx=16, pady=(14, 0))
            ttk.Separator(self, orient="horizontal").pack(fill="x", padx=0, pady=(10, 0))


# ── Progress Ring Canvas ───────────────────────────────────────────────────────
class RingCanvas(tk.Canvas):
    def __init__(self, parent, size=140, thickness=14, color=COLORS["cal"], **kw):
        super().__init__(parent, width=size, height=size, bg=COLORS["surface"],
                         highlightthickness=0, **kw)
        self.size = size
        self.thickness = thickness
        self.color = color
        self.cx = size // 2
        self.cy = size // 2
        self.r = (size - thickness) // 2 - 2
        self._pct = 0
        self._val_text = None
        self._unit_text = None
        self._sub_text = None
        self._draw()

    def _draw(self):
        self.delete("all")
        sweep = min(359.9, self._pct * 360)
        draw_arc_ring(self, self.cx, self.cy, self.r, self.thickness, 90, sweep, self.color)
        if self._val_text is not None:
            self.create_text(self.cx, self.cy - 10, text=self._val_text,
                             font=("Courier", 18, "bold"), fill=COLORS["text1"])
        if self._unit_text:
            self.create_text(self.cx, self.cy + 8, text=self._unit_text,
                             font=("Helvetica", 9), fill=COLORS["text3"])
        if self._sub_text:
            self.create_text(self.cx, self.cy + 22, text=self._sub_text,
                             font=("Helvetica", 9), fill=COLORS["text2"])

    def set_value(self, val, goal, unit="kcal", sub=""):
        self._pct = min(val / goal, 1.0) if goal else 0
        self._val_text = str(round(val))
        self._unit_text = unit
        self._sub_text = sub
        self._draw()


class SmallRing(tk.Canvas):
    def __init__(self, parent, size=88, thickness=9, color=COLORS["pro"], **kw):
        super().__init__(parent, width=size, height=size, bg=COLORS["surface"],
                         highlightthickness=0, **kw)
        self.size = size
        self.thickness = thickness
        self.color = color
        self.cx = size // 2
        self.cy = size // 2
        self.r = (size - thickness) // 2 - 2
        self._pct = 0
        self._val = "0"
        self._unit = "g"
        self._draw()

    def _draw(self):
        self.delete("all")
        sweep = min(359.9, self._pct * 360)
        draw_arc_ring(self, self.cx, self.cy, self.r, self.thickness, 90, sweep, self.color)
        self.create_text(self.cx, self.cy - 6, text=self._val,
                         font=("Courier", 14, "bold"), fill=COLORS["text1"])
        self.create_text(self.cx, self.cy + 10, text=self._unit,
                         font=("Helvetica", 9), fill=COLORS["text3"])

    def set_value(self, val, goal):
        self._pct = min(val / goal, 1.0) if goal else 0
        self._val = str(round(val))
        self._draw()


# ── Tab Pages ─────────────────────────────────────────────────────────────────
class TodayPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["bg"])
        self.app = app
        self._build()

    def _build(self):
        sf = ScrollFrame(self, bg=COLORS["bg"])
        sf.pack(fill="both", expand=True)
        inner = sf.inner
        inner.configure(padx=16, pady=12)

        # ── Ring card ──────────────────────────────────────────────
        ring_card = Card(inner, bg=COLORS["surface"])
        ring_card.pack(fill="x", pady=(0, 12))

        top = tk.Frame(ring_card, bg=COLORS["surface"])
        top.pack(fill="x", padx=16, pady=(14, 0))
        tk.Label(top, text="Daily Progress", font=("Helvetica", 13, "bold"),
                 bg=COLORS["surface"], fg=COLORS["text1"]).pack(side="left")
        self.streak_lbl = tk.Label(top, text="🔥 0 day streak",
                                   font=("Helvetica", 11), bg=COLORS["surface"], fg=COLORS["cal"])
        self.streak_lbl.pack(side="right")

        rings_frame = tk.Frame(ring_card, bg=COLORS["surface"])
        rings_frame.pack(pady=12)

        self.cal_ring = RingCanvas(rings_frame, size=150, thickness=16, color=COLORS["cal"])
        self.cal_ring.grid(row=0, column=0, rowspan=2, padx=(16, 20))
        self.cal_ring.set_value(0, 2000, "kcal", "0 left")
        self.cal_lbl = tk.Label(rings_frame, text="Calories", font=("Helvetica", 10),
                                bg=COLORS["surface"], fg=COLORS["cal"])
        self.cal_lbl.grid(row=2, column=0)

        self.pro_ring = SmallRing(rings_frame, size=90, thickness=10, color=COLORS["pro"])
        self.pro_ring.grid(row=0, column=1, pady=(0, 6))
        tk.Label(rings_frame, text="Protein", font=("Helvetica", 10),
                 bg=COLORS["surface"], fg=COLORS["pro"]).grid(row=1, column=1)

        self.carb_ring = SmallRing(rings_frame, size=90, thickness=10, color=COLORS["carb"])
        self.carb_ring.grid(row=2, column=1, pady=(6, 0))
        tk.Label(rings_frame, text="Carbs", font=("Helvetica", 10),
                 bg=COLORS["surface"], fg=COLORS["carb"]).grid(row=3, column=1)

        # Macro pills
        pills = tk.Frame(ring_card, bg=COLORS["surface"])
        pills.pack(fill="x", padx=16, pady=(4, 14))
        self.fat_lbl = self._pill(pills, "Fat", COLORS["fat"])
        self.fiber_lbl = self._pill(pills, "Fiber", COLORS["text2"])
        self.sugar_lbl = self._pill(pills, "Sugar", COLORS["pro"])

        # ── Meal list card ─────────────────────────────────────────
        self.meal_card = Card(inner, title="Today's Meals", bg=COLORS["surface"])
        self.meal_card.pack(fill="x", pady=(0, 12))
        self.meal_inner = tk.Frame(self.meal_card, bg=COLORS["surface"])
        self.meal_inner.pack(fill="x", padx=2, pady=(4, 8))

        # ── Week chart ─────────────────────────────────────────────
        if HAS_MPL:
            week_card = Card(inner, title="This Week", bg=COLORS["surface"])
            week_card.pack(fill="x", pady=(0, 12))
            self.week_fig = Figure(figsize=(4.2, 1.6), dpi=90, facecolor=COLORS["surface"])
            self.week_ax = self.week_fig.add_subplot(111)
            self.week_canvas = FigureCanvasTkAgg(self.week_fig, week_card)
            self.week_canvas.get_tk_widget().pack(fill="x", padx=12, pady=(4, 12))
            self.week_fig.tight_layout(pad=0.5)

    def _pill(self, parent, label, color):
        f = tk.Frame(parent, bg=COLORS["surface2"], padx=10, pady=6)
        f.pack(side="left", fill="x", expand=True, padx=(0, 6))
        val = tk.Label(f, text="0g", font=("Courier", 13, "bold"),
                       bg=COLORS["surface2"], fg=color)
        val.pack()
        tk.Label(f, text=label, font=("Helvetica", 9),
                 bg=COLORS["surface2"], fg=COLORS["text3"]).pack()
        return val

    def refresh(self):
        db = self.app.db
        t = db.totals()
        g = db.data["goals"]

        self.streak_lbl.config(text=f"🔥 {db.data.get('streak', 0)} day streak")
        rem = round(g["cal"] - t["kcal"])
        sub = f"{abs(rem)} left" if rem >= 0 else f"{abs(rem)} over!"
        self.cal_ring.set_value(t["kcal"], g["cal"], "kcal", sub)
        self.pro_ring.set_value(t["pro"], g["pro"])
        self.carb_ring.set_value(t["carb"], g["carb"])
        self.fat_lbl.config(text=f"{round(t['fat'])}g")
        self.fiber_lbl.config(text=f"{round(t['fiber'])}g")
        self.sugar_lbl.config(text=f"{round(t['sugar'])}g")

        # Meal list
        for w in self.meal_inner.winfo_children():
            w.destroy()
        meals = db.today_meals()
        if not meals:
            tk.Label(self.meal_inner, text="No meals logged yet.\nTap 📷 Log to add food.",
                     font=("Helvetica", 12), bg=COLORS["surface"], fg=COLORS["text3"],
                     justify="center").pack(pady=20)
        else:
            for i, m in enumerate(meals):
                self._meal_row(self.meal_inner, m, i)

        # Week chart
        if HAS_MPL:
            self._draw_week()

    def _meal_row(self, parent, m, idx):
        row = tk.Frame(parent, bg=COLORS["surface"])
        row.pack(fill="x", padx=8, pady=1)
        sep = ttk.Separator(parent, orient="horizontal")
        sep.pack(fill="x", padx=8)

        emoji = m.get("emoji", "🍴")
        tk.Label(row, text=emoji, font=("Helvetica", 22),
                 bg=COLORS["surface"], width=3).pack(side="left", padx=(4, 8), pady=8)

        info = tk.Frame(row, bg=COLORS["surface"])
        info.pack(side="left", fill="x", expand=True)
        tk.Label(info, text=m["name"], font=("Helvetica", 13, "bold"),
                 bg=COLORS["surface"], fg=COLORS["text1"], anchor="w").pack(fill="x")
        meta = f"{round(m.get('pro', 0))}g pro · {round(m.get('carb', 0))}g carb · {round(m.get('fat', 0))}g fat"
        tk.Label(info, text=meta, font=("Helvetica", 10),
                 bg=COLORS["surface"], fg=COLORS["text2"], anchor="w").pack(fill="x")

        tk.Label(row, text=f"{round(m['kcal'])}", font=("Courier", 14, "bold"),
                 bg=COLORS["surface"], fg=COLORS["cal"]).pack(side="left", padx=8)

        def del_fn(i=idx):
            if messagebox.askyesno("Delete", f"Remove {m['name']}?"):
                self.app.db.delete_meal(i)
                self.app.refresh_all()

        tk.Button(row, text="✕", font=("Helvetica", 11), bg=COLORS["surface"],
                  fg=COLORS["text3"], bd=0, cursor="hand2", command=del_fn).pack(side="right", padx=8)

    def _draw_week(self):
        ax = self.week_ax
        ax.clear()
        ax.set_facecolor(COLORS["surface"])
        data = self.app.db.week_kcal()
        goal = self.app.db.data["goals"]["cal"]
        days = ["M", "T", "W", "T", "F", "S", "S"]
        today_idx = 6

        colors_bar = []
        for i, v in enumerate(data):
            if i == today_idx:
                colors_bar.append(COLORS["cal"])
            elif v >= goal * 0.9:
                colors_bar.append(COLORS["carb"])
            elif v > 0:
                colors_bar.append(COLORS["fat"])
            else:
                colors_bar.append(COLORS["border"])

        ax.bar(range(7), data, color=colors_bar, width=0.55, zorder=2)
        ax.axhline(goal, color=COLORS["cal"], linestyle="--", linewidth=1, alpha=0.5)
        ax.set_xticks(range(7))
        ax.set_xticklabels(days, fontsize=9, color=COLORS["text3"])
        ax.yaxis.set_visible(False)
        ax.set_xlim(-0.5, 6.5)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.tick_params(length=0)
        self.week_fig.tight_layout(pad=0.5)
        self.week_canvas.draw()


class LogPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["bg"])
        self.app = app
        self._pending = None
        self._build()

    def _build(self):
        sf = ScrollFrame(self, bg=COLORS["bg"])
        sf.pack(fill="both", expand=True)
        self.inner = sf.inner
        self.inner.configure(padx=16, pady=12)

        # Upload zone
        upload_card = Card(self.inner, bg=COLORS["surface"])
        upload_card.pack(fill="x", pady=(0, 12))

        btn_frame = tk.Frame(upload_card, bg=COLORS["surface"])
        btn_frame.pack(pady=24)

        tk.Label(btn_frame, text="📷", font=("Helvetica", 40),
                 bg=COLORS["surface"]).pack()
        tk.Label(btn_frame, text="Photo your food", font=("Helvetica", 14, "bold"),
                 bg=COLORS["surface"], fg=COLORS["text1"]).pack(pady=(6, 2))
        tk.Label(btn_frame, text="AI will analyze calories, protein & all macros",
                 font=("Helvetica", 11), bg=COLORS["surface"], fg=COLORS["text3"]).pack()

        tk.Button(btn_frame, text="Choose Image →", font=("Helvetica", 12, "bold"),
                  bg=COLORS["cal"], fg="white", bd=0, padx=20, pady=10,
                  cursor="hand2", command=self._pick_image,
                  relief="flat").pack(pady=(16, 0))

        # Status label
        self.status_lbl = tk.Label(self.inner, text="", font=("Helvetica", 11),
                                   bg=COLORS["bg"], fg=COLORS["text2"])
        self.status_lbl.pack()

        # Result area
        self.result_frame = tk.Frame(self.inner, bg=COLORS["bg"])
        self.result_frame.pack(fill="x")

        # Quick add
        quick_card = Card(self.inner, title="Quick Add", bg=COLORS["surface"])
        quick_card.pack(fill="x", pady=(12, 0))
        self._quick_grid(quick_card)

    def _quick_grid(self, parent):
        grid = tk.Frame(parent, bg=COLORS["surface"])
        grid.pack(fill="x", padx=12, pady=(8, 12))
        for i, f in enumerate(QUICK_FOODS):
            r, c = divmod(i, 2)
            cell = tk.Frame(grid, bg=COLORS["surface2"], padx=8, pady=8,
                            relief="flat", highlightthickness=1,
                            highlightbackground=COLORS["border"])
            cell.grid(row=r, column=c, padx=4, pady=4, sticky="ew")
            grid.columnconfigure(c, weight=1)
            row = tk.Frame(cell, bg=COLORS["surface2"])
            row.pack(fill="x")
            tk.Label(row, text=f["emoji"], font=("Helvetica", 20),
                     bg=COLORS["surface2"]).pack(side="left")
            info = tk.Frame(row, bg=COLORS["surface2"])
            info.pack(side="left", padx=8, fill="x", expand=True)
            tk.Label(info, text=f["name"], font=("Helvetica", 11, "bold"),
                     bg=COLORS["surface2"], fg=COLORS["text1"], anchor="w").pack(fill="x")
            tk.Label(info, text=f"{f['kcal']} kcal · {f['pro']}g protein",
                     font=("Helvetica", 9), bg=COLORS["surface2"],
                     fg=COLORS["text2"], anchor="w").pack(fill="x")

            def add(food=f):
                self.app.db.add_meal(food.copy())
                self.app.refresh_all()
                self.app.show_tab("today")
                messagebox.showinfo("Added!", f"{food['name']} added to today's log 🎉")

            tk.Button(row, text="+", font=("Helvetica", 14, "bold"),
                      bg=COLORS["cal"], fg="white", bd=0, width=2,
                      cursor="hand2", command=add, relief="flat").pack(side="right")

    def _pick_image(self):
        path = filedialog.askopenfilename(
            filetypes=[("Images", "*.jpg *.jpeg *.png *.webp *.gif"), ("All", "*.*")])
        if not path:
            return
        self._analyze(path)

    def _analyze(self, path):
        for w in self.result_frame.winfo_children():
            w.destroy()
        self.status_lbl.config(text="🔍 Analyzing with AI...", fg=COLORS["cal"])
        self.update()

        # Show preview
        if HAS_PIL:
            try:
                img = Image.open(path)
                img.thumbnail((380, 200), Image.LANCZOS)
                self._photo = ImageTk.PhotoImage(img)
                lbl = tk.Label(self.result_frame, image=self._photo, bg=COLORS["bg"])
                lbl.pack(pady=(0, 8))
            except Exception:
                pass

        def worker():
            try:
                result = analyze_food_image(path)
                self.after(0, lambda: self._show_result(result, path))
            except Exception as e:
                self.after(0, lambda: self._show_error(str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _show_result(self, data, path):
        self.status_lbl.config(text="")
        for w in self.result_frame.winfo_children():
            w.destroy()

        self._pending = {
            "name": data.get("name", "Food"),
            "kcal": data.get("kcal", 0),
            "pro":  data.get("protein", 0),
            "carb": data.get("carbs", 0),
            "fat":  data.get("fat", 0),
            "fiber": data.get("fiber", 0),
            "sugar": data.get("sugar", 0),
            "emoji": "📸",
        }

        card = Card(self.result_frame, bg=COLORS["surface"])
        card.pack(fill="x", pady=(0, 8))

        if HAS_PIL:
            try:
                img = Image.open(path)
                img.thumbnail((380, 180), Image.LANCZOS)
                self._res_photo = ImageTk.PhotoImage(img)
                tk.Label(card, image=self._res_photo, bg=COLORS["surface"]).pack()
            except Exception:
                pass

        body = tk.Frame(card, bg=COLORS["surface"])
        body.pack(fill="x", padx=16, pady=12)

        tk.Label(body, text=data.get("name", "Food"), font=("Helvetica", 16, "bold"),
                 bg=COLORS["surface"], fg=COLORS["text1"], anchor="w").pack(fill="x")
        tk.Label(body, text=data.get("description", ""),
                 font=("Helvetica", 11), bg=COLORS["surface"], fg=COLORS["text2"],
                 anchor="w", wraplength=340, justify="left").pack(fill="x", pady=(2, 12))

        # Macro grid
        macros = tk.Frame(body, bg=COLORS["surface"])
        macros.pack(fill="x", pady=(0, 12))
        items = [
            ("kcal", round(data.get("kcal", 0)), COLORS["cal"]),
            ("protein", f"{round(data.get('protein', 0))}g", COLORS["pro"]),
            ("carbs",   f"{round(data.get('carbs', 0))}g",   COLORS["carb"]),
            ("fat",     f"{round(data.get('fat', 0))}g",     COLORS["fat"]),
        ]
        for col, (label, val, color) in enumerate(items):
            cell = tk.Frame(macros, bg=COLORS["surface2"], padx=6, pady=8)
            cell.grid(row=0, column=col, padx=3, sticky="ew")
            macros.columnconfigure(col, weight=1)
            tk.Label(cell, text=str(val), font=("Courier", 14, "bold"),
                     bg=COLORS["surface2"], fg=color).pack()
            tk.Label(cell, text=label, font=("Helvetica", 9),
                     bg=COLORS["surface2"], fg=COLORS["text3"]).pack()

        # Tags
        tags = data.get("tags", [])
        if tags:
            tag_row = tk.Frame(body, bg=COLORS["surface"])
            tag_row.pack(fill="x", pady=(0, 12))
            for tag in tags[:4]:
                lbl = tk.Label(tag_row, text=tag, font=("Helvetica", 10),
                               bg="#FEF0E8", fg=COLORS["cal"], padx=8, pady=3)
                lbl.pack(side="left", padx=(0, 6))

        # Buttons
        tk.Button(body, text="Add to Today's Log ✓",
                  font=("Helvetica", 13, "bold"), bg=COLORS["cal"], fg="white",
                  bd=0, pady=12, cursor="hand2", relief="flat",
                  command=self._add_pending).pack(fill="x")
        tk.Button(body, text="Discard",
                  font=("Helvetica", 11), bg=COLORS["surface"], fg=COLORS["text2"],
                  bd=0, pady=6, cursor="hand2", relief="flat",
                  command=self._discard).pack(fill="x", pady=(4, 0))

    def _show_error(self, msg):
        self.status_lbl.config(text="", fg=COLORS["text2"])
        for w in self.result_frame.winfo_children():
            w.destroy()
        err = "Set ANTHROPIC_API_KEY env var to enable AI analysis." if "API_KEY" in msg else msg
        messagebox.showerror("Analysis failed", err)

    def _add_pending(self):
        if self._pending:
            self.app.db.add_meal(self._pending)
            self.app.refresh_all()
            self._discard()
            self.app.show_tab("today")
            messagebox.showinfo("Added!", f"{self._pending['name']} added 🎉")
            self._pending = None

    def _discard(self):
        for w in self.result_frame.winfo_children():
            w.destroy()
        self.status_lbl.config(text="")
        self._pending = None

    def refresh(self):
        pass


class StatsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["bg"])
        self.app = app
        self._charts = []
        self._build()

    def _build(self):
        sf = ScrollFrame(self, bg=COLORS["bg"])
        sf.pack(fill="both", expand=True)
        self.inner = sf.inner
        self.inner.configure(padx=16, pady=12)

        # Stat cards
        grid = tk.Frame(self.inner, bg=COLORS["bg"])
        grid.pack(fill="x", pady=(0, 12))
        self.stat_widgets = {}
        labels = [("Calories Today", "cal", COLORS["cal"]),
                  ("Protein Today",  "pro", COLORS["pro"]),
                  ("Meals Logged",   "meals", COLORS["text1"]),
                  ("Deficit/Surplus","balance", COLORS["carb"])]
        for i, (lbl, key, color) in enumerate(labels):
            r, c = divmod(i, 2)
            card = tk.Frame(grid, bg=COLORS["surface"], padx=12, pady=12,
                            relief="flat", highlightthickness=1,
                            highlightbackground=COLORS["border"])
            card.grid(row=r, column=c, padx=(0 if c else 0, 6 if c == 0 else 0),
                      pady=(0 if r else 0, 6 if r == 0 else 0), sticky="nsew")
            grid.columnconfigure(c, weight=1)
            tk.Label(card, text=lbl.upper(), font=("Helvetica", 9),
                     bg=COLORS["surface"], fg=COLORS["text3"]).pack(anchor="w")
            v = tk.Label(card, text="0", font=("Courier", 22, "bold"),
                         bg=COLORS["surface"], fg=color)
            v.pack(anchor="w")
            self.stat_widgets[key] = v

        if not HAS_MPL:
            tk.Label(self.inner, text="Install matplotlib for charts:\npip install matplotlib",
                     font=("Helvetica", 12), bg=COLORS["bg"], fg=COLORS["text2"]).pack(pady=20)
            return

        # Macro doughnut
        macro_card = Card(self.inner, title="Macro Breakdown", bg=COLORS["surface"])
        macro_card.pack(fill="x", pady=(0, 12))
        self.macro_fig = Figure(figsize=(4.2, 2.5), dpi=90, facecolor=COLORS["surface"])
        self.macro_ax = self.macro_fig.add_subplot(111)
        self.macro_canvas = FigureCanvasTkAgg(self.macro_fig, macro_card)
        self.macro_canvas.get_tk_widget().pack(fill="x", padx=12, pady=(4, 12))

        # 7-day trend
        trend_card = Card(self.inner, title="Calorie Trend (7 Days)", bg=COLORS["surface"])
        trend_card.pack(fill="x", pady=(0, 12))
        self.trend_fig = Figure(figsize=(4.2, 2.2), dpi=90, facecolor=COLORS["surface"])
        self.trend_ax = self.trend_fig.add_subplot(111)
        self.trend_canvas = FigureCanvasTkAgg(self.trend_fig, trend_card)
        self.trend_canvas.get_tk_widget().pack(fill="x", padx=12, pady=(4, 12))

        # Daily progress bars
        prog_card = Card(self.inner, title="Today's Goal Progress", bg=COLORS["surface"])
        prog_card.pack(fill="x", pady=(0, 12))
        self.prog_inner = tk.Frame(prog_card, bg=COLORS["surface"])
        self.prog_inner.pack(fill="x", padx=16, pady=(8, 16))

    def refresh(self):
        db = self.app.db
        t = db.totals()
        g = db.data["goals"]
        meals = db.today_meals()

        self.stat_widgets["cal"].config(text=str(round(t["kcal"])))
        self.stat_widgets["pro"].config(text=f"{round(t['pro'])}g")
        self.stat_widgets["meals"].config(text=str(len(meals)))
        bal = round(g["cal"] - t["kcal"])
        self.stat_widgets["balance"].config(
            text=f"{abs(bal)} deficit" if bal >= 0 else f"{abs(bal)} surplus",
            fg=COLORS["carb"] if bal >= 0 else COLORS["cal"])

        if not HAS_MPL:
            return

        # Doughnut
        ax = self.macro_ax; ax.clear(); ax.set_facecolor(COLORS["surface"])
        total_e = t["pro"] * 4 + t["carb"] * 4 + t["fat"] * 9
        if total_e > 0:
            sizes = [t["pro"] * 4, t["carb"] * 4, t["fat"] * 9]
            colors = [COLORS["pro"], COLORS["carb"], COLORS["fat"]]
            labels = [f"Protein {round(t['pro'])}g", f"Carbs {round(t['carb'])}g", f"Fat {round(t['fat'])}g"]
            wedges, _ = ax.pie(sizes, colors=colors, startangle=90,
                               wedgeprops={"width": 0.55, "edgecolor": COLORS["surface"], "linewidth": 2})
            ax.legend(wedges, labels, loc="center left", bbox_to_anchor=(0.82, 0.5),
                      fontsize=9, frameon=False)
        else:
            ax.text(0, 0, "No data yet", ha="center", va="center",
                    color=COLORS["text3"], fontsize=12)
        ax.set_aspect("equal")
        self.macro_fig.tight_layout(pad=0.5)
        self.macro_canvas.draw()

        # Trend
        ax2 = self.trend_ax; ax2.clear(); ax2.set_facecolor(COLORS["surface"])
        data = db.week_kcal()
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        ax2.plot(range(7), data, color=COLORS["cal"], linewidth=2.5,
                 marker="o", markersize=5, markerfacecolor=COLORS["cal"])
        ax2.fill_between(range(7), data, alpha=0.08, color=COLORS["cal"])
        ax2.axhline(g["cal"], color=COLORS["cal"], linestyle="--", linewidth=1, alpha=0.4)
        ax2.set_xticks(range(7)); ax2.set_xticklabels(days, fontsize=8, color=COLORS["text3"])
        ax2.tick_params(axis="y", labelsize=8, colors=COLORS["text3"])
        for spine in ax2.spines.values():
            spine.set_color(COLORS["border"])
        ax2.set_facecolor(COLORS["surface"])
        self.trend_fig.tight_layout(pad=0.5)
        self.trend_canvas.draw()

        # Progress bars
        for w in self.prog_inner.winfo_children():
            w.destroy()
        bars = [("Calories", t["kcal"], g["cal"], COLORS["cal"]),
                ("Protein",  t["pro"],  g["pro"], COLORS["pro"]),
                ("Carbs",    t["carb"], g["carb"], COLORS["carb"]),
                ("Fat",      t["fat"],  g["fat"],  COLORS["fat"])]
        for lbl, val, goal, color in bars:
            row = tk.Frame(self.prog_inner, bg=COLORS["surface"])
            row.pack(fill="x", pady=5)
            top = tk.Frame(row, bg=COLORS["surface"])
            top.pack(fill="x")
            tk.Label(top, text=lbl, font=("Helvetica", 11),
                     bg=COLORS["surface"], fg=COLORS["text2"]).pack(side="left")
            pct = min(val / goal, 1.0) if goal else 0
            tk.Label(top, text=f"{round(val)}/{round(goal)} ({round(pct*100)}%)",
                     font=("Courier", 10), bg=COLORS["surface"],
                     fg=COLORS["text3"]).pack(side="right")
            bar_bg = tk.Frame(row, bg=COLORS["surface2"], height=7)
            bar_bg.pack(fill="x", pady=(3, 0))
            bar_bg.update_idletasks()
            w = max(2, int(bar_bg.winfo_width() * pct)) if bar_bg.winfo_width() > 1 else 100
            tk.Frame(bar_bg, bg=color, height=7, width=w).place(x=0, y=0, relwidth=pct)


class GoalsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["bg"])
        self.app = app
        self._build()

    def _build(self):
        sf = ScrollFrame(self, bg=COLORS["bg"])
        sf.pack(fill="both", expand=True)
        inner = sf.inner
        inner.configure(padx=16, pady=12)

        # Goals card
        goals_card = Card(inner, title="Daily Targets", bg=COLORS["surface"])
        goals_card.pack(fill="x", pady=(0, 12))
        gf = tk.Frame(goals_card, bg=COLORS["surface"])
        gf.pack(fill="x", padx=16, pady=12)
        self.goal_vars = {}
        rows = [("Calorie goal (kcal)", "cal", 500, 6000),
                ("Protein goal (g)",    "pro", 20, 500),
                ("Carb limit (g)",      "carb", 20, 700),
                ("Fat limit (g)",       "fat", 10, 300),
                ("Water (glasses)",     "water", 1, 20)]
        for label, key, lo, hi in rows:
            row = tk.Frame(gf, bg=COLORS["surface"])
            row.pack(fill="x", pady=5)
            tk.Label(row, text=label, font=("Helvetica", 12),
                     bg=COLORS["surface"], fg=COLORS["text2"]).pack(side="left")
            var = tk.IntVar(value=self.app.db.data["goals"].get(key, 0))
            self.goal_vars[key] = var
            var.trace_add("write", lambda *a: self._save_goals())
            tk.Spinbox(row, from_=lo, to=hi, textvariable=var, width=7,
                       font=("Courier", 12), bd=1, relief="solid").pack(side="right")

        # Profile card
        prof_card = Card(inner, title="Profile", bg=COLORS["surface"])
        prof_card.pack(fill="x", pady=(0, 12))
        pf = tk.Frame(prof_card, bg=COLORS["surface"])
        pf.pack(fill="x", padx=16, pady=12)
        self.prof_vars = {}
        prows = [("Age", "age", 10, 120, int),
                 ("Weight (kg)", "weight", 30, 300, float),
                 ("Height (cm)", "height", 100, 250, int)]
        for r, (lbl, key, lo, hi, typ) in enumerate(prows):
            c_frame = tk.Frame(pf, bg=COLORS["surface"])
            c_frame.grid(row=r // 2, column=(r % 2) * 2, padx=(0, 12), pady=4, sticky="w")
            tk.Label(c_frame, text=lbl, font=("Helvetica", 11),
                     bg=COLORS["surface"], fg=COLORS["text2"]).pack(anchor="w")
            var = tk.DoubleVar(value=self.app.db.data["profile"].get(key, 0))
            self.prof_vars[key] = (var, typ)
            var.trace_add("write", lambda *a: self._save_profile())
            tk.Spinbox(c_frame, from_=lo, to=hi, textvariable=var, width=8,
                       font=("Courier", 12), bd=1, relief="solid").pack()

        # Activity
        act_frame = tk.Frame(pf, bg=COLORS["surface"])
        act_frame.grid(row=1, column=2, padx=0, pady=4, sticky="w")
        tk.Label(act_frame, text="Activity Level", font=("Helvetica", 11),
                 bg=COLORS["surface"], fg=COLORS["text2"]).pack(anchor="w")
        self.act_var = tk.StringVar()
        act_map = {"Sedentary": 1.2, "Light": 1.375, "Moderate": 1.55,
                   "Active": 1.725, "Very Active": 1.9}
        self.act_map = act_map
        cur = self.app.db.data["profile"].get("activity", 1.55)
        cur_name = next((k for k, v in act_map.items() if v == cur), "Moderate")
        self.act_var.set(cur_name)
        om = ttk.OptionMenu(act_frame, self.act_var, cur_name, *act_map.keys(),
                            command=lambda _: self._save_profile())
        om.pack()

        # TDEE display
        self.tdee_lbl = tk.Label(pf, text="", font=("Courier", 14, "bold"),
                                 bg=COLORS["surface"], fg=COLORS["cal"])
        self.tdee_lbl.grid(row=2, column=0, columnspan=4, pady=(8, 0))

        # Water tracker
        water_card = Card(inner, title="Water Tracker", bg=COLORS["surface"])
        water_card.pack(fill="x", pady=(0, 12))
        self.water_frame = tk.Frame(water_card, bg=COLORS["surface"])
        self.water_frame.pack(padx=16, pady=12)
        self.water_lbl = tk.Label(water_card, text="", font=("Helvetica", 11),
                                  bg=COLORS["surface"], fg=COLORS["text2"])
        self.water_lbl.pack(pady=(0, 10))

    def _save_goals(self):
        g = self.app.db.data["goals"]
        for k, v in self.goal_vars.items():
            try: g[k] = v.get()
            except: pass
        self.app.db.save()
        self.app.refresh_all()

    def _save_profile(self):
        p = self.app.db.data["profile"]
        for k, (v, typ) in self.prof_vars.items():
            try: p[k] = typ(v.get())
            except: pass
        p["activity"] = self.act_map.get(self.act_var.get(), 1.55)
        self.app.db.save()
        self.refresh()

    def _toggle_water(self, i):
        w = self.app.db.data.get("water", 0)
        self.app.db.data["water"] = i + 1 if w != i + 1 else i
        self.app.db.save()
        self._draw_water()

    def _draw_water(self):
        for w in self.water_frame.winfo_children():
            w.destroy()
        goal = self.app.db.data["goals"].get("water", 8)
        current = self.app.db.data.get("water", 0)
        for i in range(goal):
            filled = i < current
            btn = tk.Button(self.water_frame, text="💧",
                            font=("Helvetica", 18),
                            bg=COLORS["surface"], bd=0, cursor="hand2",
                            fg=COLORS["pro"] if filled else COLORS["border"],
                            command=lambda i=i: self._toggle_water(i))
            btn.grid(row=i // 8, column=i % 8, padx=2, pady=2)
        self.water_lbl.config(text=f"{current} / {goal} glasses")

    def refresh(self):
        tdee = self.app.db.calc_tdee()
        self.tdee_lbl.config(text=f"Estimated daily needs (TDEE): {tdee} kcal")
        self._draw_water()


# ── Main App ───────────────────────────────────────────────────────────────────
class NutriLensApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("NutriLens — Calorie Tracker")
        self.geometry("460x760")
        self.minsize(400, 600)
        self.configure(bg=COLORS["bg"])
        self.resizable(True, True)

        self.db = DataManager()
        self._current_tab = "today"
        self._build_ui()
        self.refresh_all()

    def _build_ui(self):
        # Header
        hdr = tk.Frame(self, bg=COLORS["surface"], pady=12,
                       relief="flat", highlightthickness=1,
                       highlightbackground=COLORS["border"])
        hdr.pack(fill="x")
        tk.Label(hdr, text="NutriLens", font=("Helvetica", 20, "bold"),
                 bg=COLORS["surface"], fg=COLORS["text1"]).pack(side="left", padx=20)
        self.date_lbl = tk.Label(hdr, font=("Courier", 10),
                                 bg=COLORS["surface"], fg=COLORS["text3"])
        self.date_lbl.pack(side="left")
        self._update_date()

        # Nav tabs
        nav = tk.Frame(self, bg=COLORS["bg"], pady=8)
        nav.pack(fill="x", padx=16)
        tabs = [("🏠  Today", "today"), ("📷  Log", "log"),
                ("📊  Stats", "stats"), ("🎯  Goals", "goals")]
        self._nav_btns = {}
        for label, key in tabs:
            btn = tk.Button(nav, text=label, font=("Helvetica", 11, "bold"),
                            bg=COLORS["surface2"], fg=COLORS["text2"],
                            bd=0, padx=12, pady=7, cursor="hand2",
                            relief="flat",
                            command=lambda k=key: self.show_tab(k))
            btn.pack(side="left", padx=(0, 6))
            self._nav_btns[key] = btn

        # Pages
        self._pages = {}
        container = tk.Frame(self, bg=COLORS["bg"])
        container.pack(fill="both", expand=True)
        for key, cls in [("today", TodayPage), ("log", LogPage),
                          ("stats", StatsPage), ("goals", GoalsPage)]:
            page = cls(container, self)
            page.place(relwidth=1, relheight=1)
            self._pages[key] = page

        self.show_tab("today")

    def _update_date(self):
        today = datetime.date.today()
        self.date_lbl.config(text=today.strftime("  %A, %B %d"))
        self.after(60000, self._update_date)

    def show_tab(self, key):
        self._current_tab = key
        for k, btn in self._nav_btns.items():
            active = k == key
            btn.config(bg=COLORS["cal"] if active else COLORS["surface2"],
                       fg="white" if active else COLORS["text2"])
        for k, page in self._pages.items():
            if k == key:
                page.lift()
                page.refresh()
            else:
                page.lower()

    def refresh_all(self):
        self._pages[self._current_tab].refresh()


# ── Entry ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if not API_KEY:
        print("⚠️  ANTHROPIC_API_KEY not set — AI food analysis will be disabled.")
        print("   Set it with: export ANTHROPIC_API_KEY=your_key_here\n")
    app = NutriLensApp()
    app.mainloop()
git