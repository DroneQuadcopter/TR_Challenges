#!/usr/bin/env python3
"""
Game Hub - BINGOS + DRONEX (stream challenge games)
Run:  python game_hub.py      (global numpad hotkeys need:  pip install keyboard)
"""
import copy, csv, datetime, json, math, os, queue, random, re, sys, time
import tkinter as tk
from tkinter import messagebox
import tkinter.font as tkfont

try:
    from PIL import Image, ImageDraw, ImageFont, ImageTk     # needed for Dronex cards
    PIL_OK = True
except Exception:
    PIL_OK = False

try:
    import keyboard          # global hotkeys - work while your game is focused
except Exception:
    keyboard = None

# ---------------------------------------------------------------- paths / look
BASE = os.path.dirname(os.path.abspath(__file__))
BANK_DIR = os.path.join(BASE, "banks")
SAVE_DIR = os.path.join(BASE, "saves")
IMG_DIR = os.path.join(BASE, "images")
CONFIG_FILE = os.path.join(BASE, "config.json")
STATS_FILE = os.path.join(BASE, "stats.json")

# colours - same look as the MTG app (dark gradient, panels, electric-blue outlines)
DIFFS = {"easy": "#4ade80", "normal": "#facc15", "hard": "#fb923c", "extreme": "#f87171"}
BG_CENTER, BG_EDGE = (46, 48, 54), (21, 21, 24)       # gradient background
BG = "#1c1c1f"
PANEL, PANEL_HI, PANEL_DARK = "#26272c", "#30323a", "#1e1f23"
BLUE, BLUE_TILE = "#3aa8ff", "#2b8bd6"                 # electric blue outlines
GLOW_1, GLOW_2 = "#1d4f78", "#16334d"                  # fake glow around blue outlines
TEXT, MUTED, SUB = "#eceef1", "#8b93a0", "#7f93ad"
DONE, DONE_EDGE = "#7e2b27", "#e05a5a"
LOCK, FLAG_BG, FLAG_FG, FLAG_WON = "#3a3d45", "#1d3328", "#3f7a5a", "#2b6b47"
WIN_GOLD, CURSOR = "#ffd24a", "#ffffff"
MODE_COLORS = {"bingo": "#2ecc71", "ascend": "#3aa8ff", "summit": "#b07cff", "rush": "#e05a5a", "dronex": "#facc15"}

DEFAULT_CONFIG = {
    "version": 3,
    # numpad key -> action.  Keys: 0-9 and .   (+ - * / are left free for OBS)   menu = press twice
    "keys_grid": {"8": "up", "2": "down", "4": "left", "6": "right", "5": "done",
                  "0": "undo", "7": "pause", "9": "menu", "1": "notes"},
    "keys_rush": {"4": "left", "6": "right", "5": "done", "1": "pick1", "2": "pick2",
                  "3": "pick3", ".": "skip", "0": "undo", "7": "pause", "9": "menu", "8": "notes"},
    "keys_dronex": {"3": "draw", "4": "left", "6": "right", "5": "play", "1": "done", ".": "fail",
                    "7": "store", "8": "onext", "9": "oclear", "0": "undo", "2": "menu"},
    "time_format": "{m}m {s:02d}s",      # how {X-Y} times appear on tiles
    "bingo_both_diagonals": True,
    "show_help": True,
    "show_notes": True,
    "text_scale": 1.0,          # Settings > Text size
}

VALID_KEYS = set("0123456789.+-*/") | {"enter"}
KEY_ACTIONS = {
    "keys_grid": ["up", "down", "left", "right", "done", "undo", "pause", "notes", "menu"],
    "keys_rush": ["left", "right", "done", "pick1", "pick2", "pick3", "skip", "undo", "pause", "notes", "menu"],
    "keys_dronex": ["draw", "left", "right", "play", "done", "fail", "store", "onext", "oclear", "undo", "menu"],
}
ACTION_NAMES = {"up": "Move up", "down": "Move down", "left": "Left / select left", "right": "Right / select right",
                "done": "Done", "undo": "Undo", "pause": "Pause / start timer", "notes": "Notes on/off",
                "menu": "Menu (press twice)", "pick1": "Done card 1", "pick2": "Done card 2", "pick3": "Done card 3",
                "skip": "Skip trio", "draw": "Draw card (-2 cells)", "play": "Play card to table / Yes",
                "fail": "Fail (table)", "store": "Store open / close", "onext": "Next outlaw",
                "oclear": "Clear outlaw"}

# numpad names the 'keyboard' lib may give (NumLock off / locale) -> digit
KP_ALIASES = {"up": "8", "down": "2", "left": "4", "right": "6", "clear": "5",
              "insert": "0", "delete": ".", "del": ".", "decimal": ".", ",": ".",
              "separator": ".", "end": "1", "page down": "3", "home": "7", "page up": "9",
              "plus": "+", "minus": "-", "multiply": "*", "subtract": "-", "add": "+"}
# Tk keysyms (only used when the app window itself is focused)
TK_KEYS = {"Up": "8", "Down": "2", "Left": "4", "Right": "6", "Return": "5", "space": "5",
           "BackSpace": "0", "Escape": "esc"}
TK_NUMPAD = {"KP_Up": "8", "KP_Down": "2", "KP_Left": "4", "KP_Right": "6", "KP_Begin": "5",
             "KP_Insert": "0", "KP_Delete": ".", "KP_Decimal": ".", "KP_Separator": ".",
             "KP_End": "1", "KP_Next": "3", "KP_Home": "7", "KP_Prior": "9",
             "KP_Add": "+", "KP_Subtract": "-", "KP_Multiply": "*",
             **{f"KP_{i}": str(i) for i in range(10)}}

MODE_INFO = {
    "bingo":  {"title": "BINGO",  "sizes": list(range(3, 11)), "default": 5},
    "ascend": {"title": "ASCEND", "sizes": list(range(5, 11)), "default": 8},
    "summit": {"title": "SUMMIT", "sizes": list(range(6, 11)), "default": 9},
    "rush":   {"title": "RUSH"},
    "dronex": {"title": "DRONEX"},
}


# ---------------------------------------------------------------- files
def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def load_config():
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    saved = load_json(CONFIG_FILE, None) if os.path.exists(CONFIG_FILE) else None
    if saved and saved.get("version", 1) >= DEFAULT_CONFIG["version"]:
        cfg.update(saved)
        for km in ("keys_grid", "keys_rush", "keys_dronex"):     # add new default keys if free
            for k, a in DEFAULT_CONFIG[km].items():
                if k not in cfg[km] and a not in cfg[km].values():
                    cfg[km][k] = a
    else:                                   # new or old config -> keep options, reset keys
        for k in ("time_format", "bingo_both_diagonals", "show_help", "show_notes", "text_scale"):
            if saved and k in saved:
                cfg[k] = saved[k]
        save_json(CONFIG_FILE, cfg)
    return cfg


# ---------------------------------------------------------------- task banks
BANK_CSV = os.path.join(BANK_DIR, "tasks.csv")
TASK_COLS = ["Difficulty", "Task", "Values", "Tags", "Tooltip"]
TOOLTIPS = {}                      # template -> tooltip text
TASK_TAGS = {}                     # template -> tags


def load_tasks():
    """banks/tasks.csv -> list of {diff, task, values, tags, tip}."""
    rows, _ = read_csv(BANK_CSV)
    out = []
    for r in rows:
        d = r.get("Difficulty", "").lower().strip()
        if r.get("Task") and d in DIFFS:
            out.append({"diff": d, "task": r["Task"], "values": r.get("Values", ""),
                        "tags": [t.strip().lower() for t in r.get("Tags", "").replace(";", ",").split(",") if t.strip()],
                        "tip": r.get("Tooltip", "")})
    return out


def save_tasks(tasks):
    _, delim = read_csv(BANK_CSV)
    if not os.path.exists(BANK_CSV):
        delim = ";"
    write_csv(BANK_CSV, TASK_COLS, [{"Difficulty": t["diff"], "Task": t["task"], "Values": t["values"],
                                     "Tags": ", ".join(t["tags"]), "Tooltip": t["tip"]} for t in tasks], delim)


def all_tags(tasks):
    order = {"tr1": 0, "tr2": 1, "tr3": 2, "tr4": 3, "tr5": 4}
    return sorted({g for t in tasks for g in t["tags"]}, key=lambda g: (order.get(g, 9), g))


def task_template(t):
    """'TR2 Xian RACE {X}min' + values '10,12,14' -> 'TR2 Xian RACE {10|12|14}min'."""
    task, v = t["task"], t["values"].strip()
    if v and "{X}" in task:
        if "," in v or not re.fullmatch(r"\s*\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?\s*", v):
            v = "|".join(x.strip() for x in v.split(",") if x.strip())
        task = task.replace("{X}", "{" + v.replace(" ", "") + "}")
    return task


def make_pool(diffs, tags_off=()):
    """Tasks of the chosen difficulties, minus switched-off tags -> list of (diff, template)."""
    off = set(tags_off)
    pool = []
    for t in load_tasks():
        if t["diff"] in diffs and not (set(t["tags"]) & off):
            tpl = task_template(t)
            TOOLTIPS[tpl] = t["tip"]
            TASK_TAGS[tpl] = t["tags"]
            pool.append((t["diff"], tpl))
    return pool


VAR_RE = re.compile(r"\{([^{}]+)\}")


def to_seconds(t):
    """'31.59' -> 31 min 59 s,  '31.60' -> 32 min  (.60 system)."""
    m, _, s = t.partition(".")
    return int(m or 0) * 60 + int((s + "00")[:2])


def fill_task(template, fmt):
    """{10|12|14} -> one of them,  {25.30-31.59} -> random time,  {3-6} -> random whole number."""
    def val(x):
        x = x.strip()
        if re.fullmatch(r"\d+\.\d+", x):
            t = to_seconds(x)
            return fmt.format(m=t // 60, s=t % 60)
        return x

    def rep(mo):
        inner = mo.group(1).strip()
        if "|" in inner:
            return val(random.choice([p for p in inner.split("|") if p.strip()]))
        m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)", inner)
        if m:
            a, b = m.group(1), m.group(2)
            if "." in a or "." in b:
                lo, hi = sorted((to_seconds(a), to_seconds(b)))
                t = random.randint(lo, hi)
                return fmt.format(m=t // 60, s=t % 60)
            lo, hi = sorted((int(a), int(b)))
            return str(random.randint(lo, hi))
        return val(inner)
    return VAR_RE.sub(rep, template)


def draw_tasks(pool, n):
    """n tasks without repeats (repeats only if the bank is too small)."""
    out = []
    while len(out) < n:
        chunk = pool[:]
        random.shuffle(chunk)
        out += chunk[: n - len(out)]
    return out


# ---------------------------------------------------------------- grid modes logic
def new_grid_game(mode, n, diffs, cfg, tags_off=()):
    shape = list(range(1, n + 1)) if mode == "summit" else [n] * n
    has_flags = mode in ("ascend", "summit")
    need = sum(shape) - (shape[0] if has_flags else 0)
    tasks = draw_tasks(make_pool(diffs, tags_off), need)
    rows = []
    for r, w in enumerate(shape):
        row = []
        for _ in range(w):
            if has_flags and r == 0:
                row.append({"flag": True})
            else:
                d, t = tasks.pop()
                row.append({"text": fill_task(t, cfg["time_format"]), "diff": d, "done": False, "tip": TOOLTIPS.get(t, ""),
                            "tags": TASK_TAGS.get(t, [])})
        rows.append(row)
    return {"mode": mode, "size": n, "diffs": diffs, "tags_off": list(tags_off), "rows": rows,
            "cursor": [n - 1, shape[-1] // 2], "elapsed": 0.0, "result": None, "win_cells": []}


def is_done(rows, r, c):
    return 0 <= r < len(rows) and 0 <= c < len(rows[r]) and rows[r][c].get("done", False)


def available(s, r, c):
    rows = s["rows"]
    if s["mode"] == "bingo" or r == len(rows) - 1:
        return True
    if s["mode"] == "ascend":
        return any(is_done(rows, rr, cc) for rr, cc in ((r + 1, c), (r - 1, c), (r, c - 1), (r, c + 1)))
    return is_done(rows, r + 1, c) or is_done(rows, r + 1, c + 1)       # summit


def floor_reached(s):
    rows = s["rows"]
    return max([len(rows) - r for r, row in enumerate(rows) for c in row if c.get("done")] or [0])


def check_grid_win(s, both_diag=True):
    rows, n = s["rows"], len(s["rows"])
    if s["mode"] == "bingo":
        lines = [[(r, c) for c in range(n)] for r in range(n)]
        lines += [[(r, c) for r in range(n)] for c in range(n)]
        lines.append([(i, i) for i in range(n)])
        if both_diag:
            lines.append([(i, n - 1 - i) for i in range(n)])
        complete = [ln for ln in lines if all(rows[r][c]["done"] for r, c in ln)]
        if not complete:
            return None
        s["lines"] = len(complete)                 # 2 = dual, 3 = triple, 4 = quad bingo
        return sorted({cell for ln in complete for cell in ln})
    hit = [(1, c) for c in range(len(rows[1])) if rows[1][c]["done"]]
    return hit or None


# ---------------------------------------------------------------- rush logic
def task_key(p):
    return p[0] + "|" + p[1]


def new_rush_game(limit_min, goals, skips, diffs, cfg, pool, tags_off=()):
    s = {"mode": "rush", "limit": limit_min * 60, "goals": goals, "skips": skips, "diffs": diffs, "tags_off": list(tags_off),
         "trio": [], "sel": 1, "completed": [], "seen": [], "finished": [],
         "elapsed": 0.0, "result": None}
    draw_trio(s, pool, cfg)
    return s


def draw_trio(s, pool, cfg):
    """Fresh tasks while the bank has unseen ones; never ones finished this run."""
    fin = set(s["finished"])
    now = {t["key"] for t in s["trio"]}
    seen = set(s["seen"])
    cand = [p for p in pool if task_key(p) not in fin | seen | now]
    if len(cand) < 3:                    # bank used up -> allow repeats (not finished ones)
        s["seen"] = []
        extra = [p for p in pool if task_key(p) not in fin | now and p not in cand]
        random.shuffle(extra)
        cand += extra
    if not cand:
        cand = [p for p in pool if task_key(p) not in fin] or pool[:]
    random.shuffle(cand)
    picks = cand[:3]
    while len(picks) < 3:
        picks.append(random.choice(cand))
    s["trio"] = [{"key": task_key(p), "diff": p[0], "text": fill_task(p[1], cfg["time_format"]),
                  "tip": TOOLTIPS.get(p[1], ""), "tags": TASK_TAGS.get(p[1], [])} for p in picks]
    s["seen"] += [t["key"] for t in s["trio"]]


# ---------------------------------------------------------------- canvas helpers
SERIF, SANS, MONO, STENCIL = "Georgia", "Arial", "Courier", "Arial"   # replaced by best installed fonts at start


def pick_fonts():
    global SERIF, SANS, MONO, STENCIL
    font_file = os.path.join(BASE, "fonts", "BlackOpsOne-Regular.ttf")
    if sys.platform == "win32" and os.path.exists(font_file):
        try:                                   # load the stencil font for this app only (no install)
            import ctypes
            ctypes.windll.gdi32.AddFontResourceExW(font_file, 0x10, 0)
        except Exception:
            pass
    have = set(tkfont.families())
    first = lambda names: next((n for n in names if n in have), names[-1])
    SERIF = first(["Palatino Linotype", "Book Antiqua", "Georgia", "DejaVu Serif", "Times"])
    SANS = first(["Segoe UI", "Calibri", "DejaVu Sans", "Arial"])
    MONO = first(["Consolas", "DejaVu Sans Mono", "Courier"])
    STENCIL = first(["Black Ops One", "Stencil", SANS])


def round_rect(cv, x0, y0, x1, y1, r, **kw):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
           x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return cv.create_polygon(pts, smooth=True, **kw)


def glow_rect(cv, x0, y0, x1, y1, r, fill=PANEL, outline=BLUE, width=1.5, glow=True):
    """Panel with a blue outline and a soft fake glow (like the MTG buttons)."""
    if glow:
        for pad, col, w in ((4, GLOW_2, 3), (2, GLOW_1, 2)):
            round_rect(cv, x0 - pad, y0 - pad, x1 + pad, y1 + pad, r + pad, fill="", outline=col, width=w)
    return round_rect(cv, x0, y0, x1, y1, r, fill=fill, outline=outline, width=width)


_FONTS = {}


def _font(size, bold=True):
    if (size, bold) not in _FONTS:
        _FONTS[(size, bold)] = tkfont.Font(family=SANS, size=size, weight="bold" if bold else "normal")
    return _FONTS[(size, bold)]


def fit_text(cv, x, y, text, color, w, h, maxsize, minsize=6, bold=True, anchor="center"):
    size = max(int(maxsize), minsize)
    if any("-" in wd and len(wd) > 8 for wd in text.split()):
        text = re.sub(r"(?<=\w)-(?=\w)", "- ", text)          # long hyphen words may wrap
    words = text.split() or [""]
    while True:
        f = _font(size, bold)
        if size > minsize and max(f.measure(wd) for wd in words) > w:   # never split a word
            size -= 1
            continue
        it = cv.create_text(x, y, text=text, fill=color, width=w, anchor=anchor,
                            justify="center" if anchor == "center" else "left",
                            font=(SANS, size, "bold") if bold else (SANS, size))
        bb = cv.bbox(it)
        if size <= minsize or bb[3] - bb[1] <= h:
            return it
        cv.delete(it)
        size -= 1


def draw_lock(cv, x, y, s, color=LOCK):
    bw, bh = s * 0.5, s * 0.36
    cv.create_arc(x - bw * 0.33, y - bh * 1.15, x + bw * 0.33, y + bh * 0.35,
                  start=0, extent=180, style="arc", outline=color, width=max(2, s * 0.07))
    round_rect(cv, x - bw / 2, y - bh * 0.25, x + bw / 2, y + bh * 0.85, s * 0.05, fill=color, outline=color)


def draw_flag(cv, x, y, s, color):
    w = max(2, s * 0.05)
    cv.create_line(x - s * 0.22, y - s * 0.26, x - s * 0.22, y + s * 0.3, fill=color, width=w)
    cv.create_polygon(x - s * 0.22, y - s * 0.26, x - s * 0.05, y - s * 0.31, x + s * 0.1, y - s * 0.22,
                      x + s * 0.26, y - s * 0.27, x + s * 0.26, y + s * 0.05, x + s * 0.1, y + s * 0.1,
                      x - s * 0.05, y + s * 0.01, x - s * 0.22, y + s * 0.06, fill=color, outline=color, smooth=True)


def fmt_time(t):
    t = max(0.0, t)
    s = int(t)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}", f".{int(t * 100) % 100:02d}"


def spaced(text):
    return "   ".join(" ".join(w) for w in text.split())


def make_background(w, h, step=4):
    """Smooth radial gradient (lighter top-centre, darker edges), drawn small and zoomed."""
    sw, sh = w // step + 1, h // step + 1
    cx, cy = sw / 2, sh * 0.12
    maxd = math.hypot(sw / 2, sh * 0.95)
    rows = []
    for y in range(sh):
        dy = (y - cy) * 1.15
        row = []
        for x in range(sw):
            t = min(1.0, math.hypot(x - cx, dy) / maxd) ** 0.85
            row.append("#%02x%02x%02x" % tuple(int(a + (b - a) * t) for a, b in zip(BG_CENTER, BG_EDGE)))
        rows.append("{" + " ".join(row) + "}")
    img = tk.PhotoImage(width=sw, height=sh)
    img.put(" ".join(rows))
    return img.zoom(step, step)



# ================================================================ DRONEX (card game)
DX_DIR = os.path.join(BASE, "dronex")
DX_CARDS = os.path.join(DX_DIR, "cards.csv")
DX_STORES = os.path.join(DX_DIR, "stores")
DX_IMG = os.path.join(DX_DIR, "images")
DX_STORE_IMG = os.path.join(DX_IMG, "store")
DX_BANK = os.path.join(DX_DIR, "bank.json")
DX_FONT = os.path.join(BASE, "fonts", "BlackOpsOne-Regular.ttf")
DX_YELLOW = "#facc15"
DX_RED = "#ef2b2b"
CARD_RATIO = 674 / 480
# white text areas inside frame.png (480 x 674): (x0, y0, x1, y1, biggest font size)
CARD_BOXES = {"task": (32, 104, 456, 187, 38), "reward": (32, 309, 456, 393, 60), "outlaw": (32, 510, 456, 591, 32)}
CARD_COLS = ["Game", "Task", "Reward", "Powercells", "Outlaw"]
STORE_COLS = ["Item", "Price", "Effect", "Image"]
STORE_EFFECTS = ["none", "change", "skip_outlaw"]
DECK_SIZES = [40, 60, 80, 100]
HAND_MAX, OPENING_DRAW, DRAW_COST = 7, 5, 2
TABLE_MAX = 3
TABLE_MULT = {1: 1, 2: 1.5, 3: 2}          # reward = sum x this, rounded down


def read_csv(path):
    """Reads ',' or ';' separated CSV (Czech Excel saves with ';'). Returns (rows, delimiter)."""
    if not os.path.exists(path):
        return [], ","
    with open(path, encoding="utf-8-sig", newline="") as f:
        text = f.read()
    first = text.splitlines()[0] if text.strip() else ""
    delim = ";" if first.count(";") > first.count(",") else ","
    rows = list(csv.DictReader(text.splitlines(), delimiter=delim))
    return [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in rows], delim


def write_csv(path, cols, rows, delim=","):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter=delim)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def to_int(v, default=0):
    try:
        return int(float(str(v).replace(",", ".")))
    except ValueError:
        return default


def dx_load_cards():
    rows, _ = read_csv(DX_CARDS)
    return [{"game": r.get("Game", ""), "task": r.get("Task", ""), "reward": r.get("Reward", ""),
             "cells": to_int(r.get("Powercells", 0)), "outlaw": r.get("Outlaw", "")}
            for r in rows if r.get("Task")]


def dx_save_cards(cards):
    _, delim = read_csv(DX_CARDS)
    write_csv(DX_CARDS, CARD_COLS, [{"Game": c["game"], "Task": c["task"], "Reward": c["reward"],
                                     "Powercells": c["cells"], "Outlaw": c["outlaw"]} for c in cards], delim)


def dx_reward_text(card):
    return card["reward"] or f"{card['cells']} powercells"


def dx_load_store_items():
    items = []
    if os.path.isdir(DX_STORES):
        for name in sorted(os.listdir(DX_STORES)):
            if name.lower().endswith(".csv"):
                rows, _ = read_csv(os.path.join(DX_STORES, name))
                for r in rows:
                    if r.get("Item"):
                        items.append({"game": name[:-4], "item": r["Item"], "price": to_int(r.get("Price")),
                                      "effect": r.get("Effect", "none") or "none", "image": r.get("Image", "")})
    return items


def dx_save_store(game, items):
    path = os.path.join(DX_STORES, game + ".csv")
    _, delim = read_csv(path)
    rows = [{"Item": i["item"], "Price": i["price"], "Effect": i["effect"], "Image": i["image"]}
            for i in items if i["game"] == game]
    if rows:
        write_csv(path, STORE_COLS, rows, delim)
    elif os.path.exists(path):
        os.remove(path)


def new_dronex_game(games, deck_size, start_cells):
    cards = [c for c in dx_load_cards() if c["game"] in games]
    random.shuffle(cards)                              # every card max once per deck
    deck = cards[:deck_size]
    s = {"mode": "dronex", "games": games, "deck": deck, "hand": [], "discard": [], "done": 0, "failed": 0,
         "sel": 0, "table": [], "prompt": None, "outlaws": [], "osel": 0, "cells": start_cells, "deck_size": len(deck), "store": False,
         "result": None, "elapsed": 0.0, "banked": False}
    for _ in range(OPENING_DRAW):                      # opening draw is free
        if s["deck"] and len(s["hand"]) < HAND_MAX:
            s["hand"].append(s["deck"].pop())
    return s


class CardArt:
    """Draws cards with Pillow: your frame/back pictures + stencil text, scaled to any size."""

    def __init__(self):
        self.ok = PIL_OK and os.path.exists(os.path.join(DX_IMG, "frame.png"))
        self.cache, self.fonts, self.big = {}, {}, {}
        if self.ok:
            self.frame = Image.open(os.path.join(DX_IMG, "frame.png")).convert("RGBA")
            self.back_img = Image.open(os.path.join(DX_IMG, "back.png")).convert("RGBA")

    def font(self, size):
        if size not in self.fonts:
            try:
                self.fonts[size] = ImageFont.truetype(DX_FONT, size)
            except Exception:
                self.fonts[size] = ImageFont.load_default()
        return self.fonts[size]

    def wrap(self, draw, text, font, width):
        lines, cur = [], ""
        for word in text.split():
            test = (cur + " " + word).strip()
            if draw.textlength(test, font=font) <= width or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = word
        return lines + ([cur] if cur else [])

    def put_text(self, draw, box, text):
        x0, y0, x1, y1, size = box
        while True:
            f = self.font(size)
            lines = self.wrap(draw, text, f, x1 - x0)
            lh = size * 1.12
            widest = max([draw.textlength(l, font=f) for l in lines] or [0])
            if (len(lines) * lh <= y1 - y0 and widest <= x1 - x0) or size <= 10:
                break
            size -= 1
        y = (y0 + y1) / 2 - len(lines) * lh / 2
        for l in lines:
            draw.text(((x0 + x1) / 2, y + lh / 2), l, font=f, fill="#262626", anchor="mm")
            y += lh

    def full(self, card):
        key = (card["task"], dx_reward_text(card), card["outlaw"])
        if key not in self.big:
            im = self.frame.copy()
            d = ImageDraw.Draw(im)
            self.put_text(d, CARD_BOXES["task"], card["task"])
            self.put_text(d, CARD_BOXES["reward"], dx_reward_text(card))
            self.put_text(d, CARD_BOXES["outlaw"], card["outlaw"])
            self.big[key] = im
        return self.big[key]

    def photo(self, card, w, dim=False):
        """card=None -> card back."""
        w = max(20, int(w))
        key = ("back" if card is None else (card["task"], dx_reward_text(card), card["outlaw"]), w, dim)
        if key not in self.cache:
            src = self.back_img if card is None else self.full(card)
            im = src.resize((w, int(w * CARD_RATIO)), Image.LANCZOS)
            if dim:
                im = Image.blend(im, Image.new("RGBA", im.size, (20, 20, 24, 255)), 0.55)
            self.cache[key] = ImageTk.PhotoImage(im)
            if len(self.cache) > 400:
                self.cache.pop(next(iter(self.cache)))
        return self.cache[key]


def load_icon(path, size, cache):
    size = max(8, int(size))
    key = (path, size)
    if key not in cache:
        if PIL_OK and os.path.isfile(path):
            im = Image.open(path).convert("RGBA")
            im.thumbnail((int(size), int(size)), Image.LANCZOS)
            cache[key] = ImageTk.PhotoImage(im)
        else:
            cache[key] = None
    return cache[key]


class DronexMixin:
    """All Dronex screens and actions (mixed into App)."""

    # ------------------------------------------------ menus
    def dronex_menu(self):
        cv, W, H = self.begin(self.dronex_menu)
        y = self.title(cv, W, 95, "Dronex", "CARD GAME")
        self.menu_buttons(cv, W, y, [("Play", self.dx_open_setup), ("Card editor", self.dx_open_card_editor),
                                     ("Store editor", self.dx_open_store_editor), ("Back", self.new_game_menu)])
        msg = "" if PIL_OK else "Pillow missing - run install.bat (needed for Dronex)"
        self.footer(cv, W, H, msg, color=DX_RED if msg else MUTED)

    def dx_open_setup(self):
        games = sorted({c["game"] for c in dx_load_cards()})
        bank = load_json(DX_BANK, {}).get("powercells", 0)
        self.opts = {"games": {g: True for g in games}, "deck": 40, "cells": 20, "use_bank": False, "bank": bank}
        self.dx_setup()

    def dx_setup(self):
        o = self.opts
        cv, W, H = self.begin(self.dx_setup)
        y = self.title(cv, W, 95, "Dronex", "GAME SETUP")
        cv.create_text(W / 2, y + 4, text=spaced("GAMES"), fill=SUB, font=(SANS, 10))
        y += 22
        names = list(o["games"])
        if not names:
            cv.create_text(W / 2, y + 16, text="No cards yet - add some in the Card editor", fill=MUTED, font=(SANS, 12))
            y += 40
        bw, gap = 150, 10
        per = max(1, int((W - 60 + gap) // (bw + gap)))
        allon = all(o["games"].values()) and names
        for i, g in enumerate(["All"] + names):
            on = allon if g == "All" else o["games"][g]
            col, row = i % per, i // per
            n = min(per, len(names) + 1 - row * per)
            x = W / 2 - (n * bw + (n - 1) * gap) / 2 + col * (bw + gap)
            yy = y + row * 46

            def tog(g=g):
                if g == "All":
                    v = not all(o["games"].values())
                    for k in o["games"]:
                        o["games"][k] = v
                else:
                    o["games"][g] = not o["games"][g]
                self.dx_setup()
            fill = PANEL if on else PANEL_DARK
            body = glow_rect(cv, x, yy, x + bw, yy + 36, 7, fill=fill, outline=DX_YELLOW if on else "#3b3f47",
                             glow=False, width=2 if on else 1)
            cv.create_text(x + bw / 2, yy + 18, text=g, fill=DX_YELLOW if on else "#555a63", font=(SANS, 11, "bold"),
                           width=bw - 10)
            self.hit.append(((x, yy, x + bw, yy + 36), tog, (body, fill)))
        y += ((len(names)) // per + 1) * 46 + 12
        chosen = [g for g, on in o["games"].items() if on]
        avail = len([c for c in dx_load_cards() if c["game"] in chosen])

        def deck_step(d):
            def fn():
                i = DECK_SIZES.index(o["deck"]) + d
                o["deck"] = DECK_SIZES[max(0, min(len(DECK_SIZES) - 1, i))]
                self.dx_setup()
            return fn

        def cell_step(d):
            def fn():
                o["cells"] = max(5, min(200, o["cells"] + d))
                self.dx_setup()
            return fn

        y = self.stepper(cv, W, y, "Deck size", str(o["deck"]), deck_step(-1), deck_step(1))
        cv.create_text(W / 2 + 75, y - 6, text=f"{avail} cards available" + (" - deck will be smaller" if avail < o["deck"] else ""),
                       fill=MUTED if avail >= o["deck"] else WIN_GOLD, font=(SANS, 9))
        y += 8
        if o["use_bank"]:
            y = self.stepper(cv, W, y, "Powercells", f"{o['bank']} (saved)", lambda: None, lambda: None)
        else:
            y = self.stepper(cv, W, y, "Powercells", str(o["cells"]), cell_step(-5), cell_step(5))
        if o["bank"] > 0:
            def tog_bank():
                o["use_bank"] = not o["use_bank"]
                self.dx_setup()
            on = o["use_bank"]
            body = glow_rect(cv, W / 2 - 150, y, W / 2 + 170, y + 36, 7, fill=PANEL, glow=False,
                             outline=DX_YELLOW if on else "#3b3f47")
            cv.create_text(W / 2 + 10, y + 18, fill=DX_YELLOW if on else MUTED, font=(SANS, 11, "bold"),
                           text=("\u2611" if on else "\u2610") + f"  Use saved powercells ({o['bank']})")
            self.hit.append(((W / 2 - 150, y, W / 2 + 170, y + 36), tog_bank, (body, PANEL)))
            y += 50

        def start():
            if not PIL_OK:
                return self.flash("Run install.bat first (Pillow is needed for Dronex)")
            if not chosen or avail == 0:
                return self.flash("Pick at least one game that has cards")
            cells = o["bank"] if o["use_bank"] else o["cells"]
            if o["use_bank"]:
                save_json(DX_BANK, {"powercells": 0})      # saved cells are now in this run
            self.start_game(new_dronex_game(chosen, o["deck"], cells), None)

        self.menu_buttons(cv, W, y + 6, [("Start", start), ("Back", self.dronex_menu)])
        self.footer(cv, W, H, "")

    # ------------------------------------------------ actions
    def dx_key(self, name, rep):
        s = self.game
        s.setdefault("table", [])
        if name == "esc":
            return self.exit_to_menu()
        p = s.get("prompt")
        if p and not s["result"]:                       # a question is on screen
            yes, no = self.key_for("play", "keys_dronex"), self.key_for("undo", "keys_dronex")
            if p["type"] == "play":
                if name == yes:
                    return self.dx_play_confirm(True)
                if name == no:
                    return self.dx_play_confirm(False)
            elif p["type"] == "change":
                if name in "123" and len(name) == 1:
                    return self.dx_change(int(name) - 1)
                if name == no:
                    s["prompt"] = None
                    return self.redraw_game()
            return
        if s["store"] and not s["result"] and name in "123456" and len(name) == 1:
            return self.dx_buy(int(name) - 1)
        act = self.cfg["keys_dronex"].get(name)
        if not act or (rep and act not in ("left", "right", "onext")):
            return
        if act == "menu":
            if time.time() - self.last_star < 1.2:
                return self.exit_to_menu()
            self.last_star = time.time()
            return self.flash(f"Press Num {name} again for menu")
        if s["result"]:
            if act in ("done", "play") and s["result"] == "won":
                self.dx_bank()
            return
        fn = {"draw": self.dx_draw, "play": self.dx_play_ask, "done": lambda: self.dx_resolve(True),
              "fail": lambda: self.dx_resolve(False), "store": self.dx_store, "undo": self.undo,
              "oclear": self.dx_clear_outlaw, "left": lambda: self.dx_move("sel", -1),
              "right": lambda: self.dx_move("sel", 1), "onext": self.dx_next_outlaw}.get(act)
        if fn:
            fn()

    def dx_move(self, key, d):
        s = self.game
        n = len(s["hand"])
        s[key] = max(0, min(n - 1, s[key] + d)) if n else 0
        self.redraw_game()

    def dx_next_outlaw(self):
        s = self.game
        if s["outlaws"]:
            s["osel"] = (s["osel"] + 1) % len(s["outlaws"])
        self.redraw_game()

    def dx_draw(self):
        s = self.game
        if len(s["hand"]) >= HAND_MAX:
            return self.flash(f"Hand is full ({HAND_MAX})")
        if not s["deck"]:
            return self.flash("Deck is empty")
        if s["cells"] < DRAW_COST:
            return self.flash("Not enough powercells")
        self.push()
        s["cells"] -= DRAW_COST
        s["hand"].append(s["deck"].pop())
        s["sel"] = len(s["hand"]) - 1
        self.dx_after()

    def dx_play_ask(self, i=None):
        """Ask before a card goes on the table (once played: only Done or Fail)."""
        s = self.game
        if i is not None:
            s["sel"] = i
        if not s["hand"]:
            return self.flash("No card in hand")
        if len(s["table"]) >= TABLE_MAX:
            return self.flash(f"Table is full ({TABLE_MAX})")
        s["store"] = False
        s["prompt"] = {"type": "play"}
        self.redraw_game()

    def dx_play_confirm(self, yes):
        s = self.game
        s["prompt"] = None
        if yes:
            self.push()
            s["table"].append(s["hand"].pop(s["sel"]))
            s["sel"] = max(0, min(s["sel"], len(s["hand"]) - 1))
            return self.after_action()
        self.redraw_game()

    def table_reward(self):
        t = self.game["table"]
        return math.floor(sum(c["cells"] for c in t) * TABLE_MULT.get(len(t), 1))

    def dx_resolve(self, success):
        """Done / Fail always counts for every card on the table together."""
        s = self.game
        if not s["table"]:
            return self.flash("Table is empty - play a card first")
        self.push()
        cards = s["table"]
        s["table"] = []
        s["discard"] += cards
        if success:
            gain = math.floor(sum(c["cells"] for c in cards) * TABLE_MULT.get(len(cards), 1))
            s["done"] += len(cards)
            s["cells"] += gain
            self.flash(f"+{gain} powercells")
        else:
            s["failed"] += len(cards)
            for c in cards:
                s["outlaws"].append({"text": c["outlaw"], "task": c["task"]})
            s["osel"] = len(s["outlaws"]) - 1
            self.flash(f"{len(cards)} OUTLAW{'S' if len(cards) > 1 else ''} active!")
        self.dx_after()

    def dx_clear_outlaw(self):
        s = self.game
        if not s["outlaws"]:
            return self.flash("No outlaw active")
        self.push()
        s["outlaws"].pop(s["osel"])
        s["osel"] = max(0, min(s["osel"], len(s["outlaws"]) - 1))
        self.dx_after()

    def dx_store(self):
        self.game["store"] = not self.game["store"]
        self.redraw_game()

    def dx_store_items(self):
        return [i for i in dx_load_store_items() if i["game"] in self.game["games"]][:6]

    def dx_buy(self, i):
        s = self.game
        items = self.dx_store_items()
        if i >= len(items):
            return
        it = items[i]
        if it["price"] > s["cells"]:
            return self.flash("Not enough powercells")
        if it["effect"] == "change":
            if not s["table"]:
                return self.flash("No card on the table to change")
            s["change_price"] = it["price"]
            if len(s["table"]) == 1:
                return self.dx_change(0)
            s["store"] = False
            s["prompt"] = {"type": "change"}
            return self.redraw_game()
        if it["effect"] == "skip_outlaw" and not s["outlaws"]:
            return self.flash("No outlaw to skip")
        self.push()
        s["cells"] -= it["price"]
        if it["effect"] == "skip_outlaw":
            s["outlaws"].pop(s["osel"])
            s["osel"] = max(0, min(s["osel"], len(s["outlaws"]) - 1))
        self.flash(f"Bought: {it['item']}  (-{it['price']})")
        self.dx_after()

    def dx_change(self, slot):
        """Change card: a table card goes back to the hand, not failed."""
        s = self.game
        s["prompt"] = None
        if slot >= len(s["table"]):
            return self.redraw_game()
        self.push()
        s["cells"] -= s.get("change_price", 0)
        card = s["table"].pop(slot)
        s["hand"].append(card)
        s["sel"] = len(s["hand"]) - 1
        s["store"] = False
        self.flash(f"Card back to hand  (-{s.get('change_price', 0)})")
        self.dx_after()

    def dx_after(self):
        s = self.game
        if not s["deck"] and not s["hand"] and not s.get("table"):
            return self.finish("won")
        if s["cells"] <= 0:
            s["cells"] = 0
            return self.finish("lost")
        self.after_action()

    def dx_bank(self):
        s = self.game
        if s["banked"]:
            return
        s["banked"] = True
        save_json(DX_BANK, {"powercells": s["cells"]})
        self.flash(f"Saved {s['cells']} powercells for the next run")
        self.redraw_game()

    # ------------------------------------------------ game screen
    def redraw_dronex(self):
        s = self.game
        s.setdefault("table", [])
        s.setdefault("prompt", None)
        cv, W, H = self.begin(self.redraw_game)
        self.imgs, self.table_rects, self.hand_rects = [], [], []
        art = self.art
        self.header(cv, W, "Dronex  \u00b7  " + ", ".join(s["games"]), self.exit_to_menu)
        show = self.cfg.get("show_help", True)
        K = lambda a: self.key_for(a, "keys_dronex")
        m = 14
        btn_h = 46
        foot_h = 22 if show else 6
        top_y = 66
        th = int(max(70, min(190, H * 0.17)))
        hand_h = int(max(70, min(220, H * 0.17)))
        btn_y = H - foot_h - btn_h - 6
        hand_y = btn_y - hand_h - 14
        mid_y = top_y + th + 14
        mid_h = hand_y - mid_y - 18

        # --- top row: deck, used pile, powercells, store
        cwp = th / CARD_RATIO
        x = m
        n = len(s["deck"])
        if n:
            for k in range(min(3, n) - 1, -1, -1):
                self.imgs.append(art.photo(None, cwp))
                cv.create_image(x + k * 4, top_y + k * 3, image=self.imgs[-1], anchor="nw")
        else:
            round_rect(cv, x, top_y, x + cwp, top_y + th, 10, fill="", outline="#3b3f47", dash=(4, 3))
        self.badge(cv, x + cwp / 2, top_y + th - 14, f"DECK {n}")
        self.hit.append(((x, top_y, x + cwp + 8, top_y + th), lambda: self.do_dx("draw"), None))
        x += cwp + 22
        if s["discard"]:
            self.imgs.append(art.photo(s["discard"][-1], cwp, dim=True))
            cv.create_image(x, top_y, image=self.imgs[-1], anchor="nw")
        else:
            round_rect(cv, x, top_y, x + cwp, top_y + th, 10, fill="", outline="#3b3f47", dash=(4, 3))
        self.badge(cv, x + cwp / 2, top_y + th - 14, f"USED {len(s['discard'])}")
        x += cwp + 22
        ic = load_icon(os.path.join(DX_IMG, "powercell.png"), th * 0.62, self.icon_cache)
        if ic:
            self.imgs.append(ic)
            cv.create_image(x, top_y + th / 2 - 10, image=ic, anchor="w")
        tx = x + th * 0.55
        cv.create_text(tx, top_y + th / 2 - 14, text=str(s["cells"]), anchor="w", fill=DX_YELLOW,
                       font=(STENCIL, int(th * 0.32)))
        cv.create_text(tx + 2, top_y + th / 2 + th * 0.22, text=spaced("POWERCELLS"), anchor="w", fill=SUB,
                       font=(SANS, 9))
        sw = th * 0.95
        sx = W - m - sw
        body = glow_rect(cv, sx, top_y, sx + sw, top_y + th, 10, fill=PANEL,
                         outline=DX_YELLOW if s["store"] else BLUE, glow=True)
        hic = load_icon(os.path.join(DX_IMG, "store.png"), th * 0.66, self.icon_cache)
        if hic:
            self.imgs.append(hic)
            cv.create_image(sx + sw / 2, top_y + th * 0.42, image=hic)
        cv.create_text(sx + sw / 2, top_y + th - 16, fill=TEXT, font=(SANS, 10, "bold"),
                       text="STORE" + (f"  ({K('store')})" if show else ""))
        self.hit.append(((sx, top_y, sx + sw, top_y + th), lambda: self.do_dx("store"), (body, PANEL)))

        # --- middle left: selected hand card, big
        bw = min(mid_h / CARD_RATIO, W * 0.36)
        bh = bw * CARD_RATIO
        if s["hand"]:
            self.imgs.append(art.photo(s["hand"][s["sel"]], bw))
            cv.create_image(m, mid_y, image=self.imgs[-1], anchor="nw")
        else:
            round_rect(cv, m, mid_y, m + bw, mid_y + bh, 14, fill="", outline="#3b3f47", dash=(4, 3))
            cv.create_text(m + bw / 2, mid_y + bh / 2, text=f"No cards in hand\n\nDraw: Num {K('draw')}",
                           fill=MUTED, font=(SANS, self.fs(12)), justify="center")

        # --- middle right top: TABLE (3 slots)
        rx0, rx1 = m + bw + 16, W - m
        tw = rx1 - rx0
        slot_gap = 10
        scw = min((tw - 24 - 2 * slot_gap) / TABLE_MAX, (mid_h * 0.56 - 40) / CARD_RATIO)
        sch = scw * CARD_RATIO
        tab_h = sch + 52
        glow_rect(cv, rx0, mid_y, rx1, mid_y + tab_h, 10, fill="#1d1e22", outline=DX_YELLOW, glow=False, width=2)
        nt = len(s["table"])
        mult = TABLE_MULT.get(nt, 1)
        info = f"TABLE  {nt}/{TABLE_MAX}"
        if nt:
            info += f"     reward: {sum(c['cells'] for c in s['table'])} x{mult:g} = {self.table_reward()}"
        cv.create_text(rx0 + 14, mid_y + 18, text=info, anchor="w", fill=DX_YELLOW, font=(STENCIL, 13))
        sx0 = rx0 + (tw - (TABLE_MAX * scw + (TABLE_MAX - 1) * slot_gap)) / 2
        sy = mid_y + 38
        for i in range(TABLE_MAX):
            x = sx0 + i * (scw + slot_gap)
            self.table_rects.append((x, sy, x + scw, sy + sch))
            if i < nt:
                self.imgs.append(art.photo(s["table"][i], scw))
                cv.create_image(x, sy, image=self.imgs[-1], anchor="nw")
            else:
                round_rect(cv, x, sy, x + scw, sy + sch, 8, fill="", outline="#5b5420", dash=(4, 3))
                cv.create_text(x + scw / 2, sy + sch / 2, text=str(i + 1), fill="#5b5420", font=(STENCIL, self.fs(28)))

        # --- middle right bottom: OUTLAWS
        oy0 = mid_y + tab_h + 10
        oy1 = mid_y + mid_h
        glow_rect(cv, rx0, oy0, rx1, oy1, 10, fill="#1d1e22", outline=DX_RED, glow=False, width=2)
        cv.create_text(rx0 + 14, oy0 + 16, text=f"OUTLAWS ACTIVE  ({len(s['outlaws'])})", anchor="w",
                       fill=DX_RED, font=(STENCIL, 13))
        oy = oy0 + 32
        if not s["outlaws"]:
            cv.create_text((rx0 + rx1) / 2, oy + 14, text="none", fill=MUTED, font=(SANS, self.fs(11)))
        for i, ol in enumerate(s["outlaws"]):
            tid = cv.create_text(rx0 + 18, oy + 6, text=ol["text"], anchor="nw", fill=TEXT,
                                 font=(SANS, self.fs(10), "bold"), width=tw - 66)
            bb = cv.bbox(tid)
            rh = max(30, bb[3] - bb[1] + 12)
            if oy + rh > oy1 - 6:
                cv.delete(tid)
                cv.create_text((rx0 + rx1) / 2, oy + 8, text=f"+{len(s['outlaws']) - i} more", fill=MUTED,
                               font=(SANS, self.fs(10)))
                break
            sel = i == s["osel"]
            r = round_rect(cv, rx0 + 8, oy, rx1 - 8, oy + rh, 7, fill="#2a1d1f" if sel else PANEL,
                           outline=CURSOR if sel else "#5a2a2a", width=2 if sel else 1)
            cv.tag_lower(r, tid)
            cx = rx1 - 28
            xb = round_rect(cv, cx - 11, oy + rh / 2 - 11, cx + 11, oy + rh / 2 + 11, 5, fill="#3a2426", outline=DX_RED)
            cv.create_text(cx, oy + rh / 2, text="\u2715", fill=DX_RED, font=(SANS, self.fs(9), "bold"))

            def sel_o(i=i):
                self.game["osel"] = i
                self.redraw_game()

            def clr_o(i=i):
                self.game["osel"] = i
                self.do_dx("oclear")
            self.hit.append(((rx0 + 8, oy, rx1 - 8, oy + rh), sel_o, None))
            self.hit.append(((cx - 11, oy + rh / 2 - 11, cx + 11, oy + rh / 2 + 11), clr_o, (xb, "#3a2426")))
            oy += rh + 5

        # --- hand row (drag a card onto the table)
        gap = 8
        slots = max(HAND_MAX, len(s["hand"]))
        cw = min((W - 2 * m - (slots - 1) * gap) / slots, hand_h / CARD_RATIO)
        ch = cw * CARD_RATIO
        hx = W / 2 - (slots * cw + (slots - 1) * gap) / 2
        hy = hand_y + (hand_h - ch) / 2
        for i in range(slots):
            x = hx + i * (cw + gap)
            if i < len(s["hand"]):
                self.imgs.append(art.photo(s["hand"][i], cw))
                cv.create_image(x, hy, image=self.imgs[-1], anchor="nw")
                if i == s["sel"]:
                    glow_rect(cv, x - 3, hy - 3, x + cw + 3, hy + ch + 3, 10, fill="", outline=CURSOR, width=3)
                self.hand_rects.append((x, hy, x + cw, hy + ch))
                self.hit.append(((x, hy, x + cw, hy + ch), lambda i=i: self.dx_drag_start(i), None))
            else:
                round_rect(cv, x, hy, x + cw, hy + ch, 8, fill="", outline="#2e3138", dash=(3, 3))
        cv.create_text(hx - 2, hy - 8, anchor="sw", fill=SUB, font=(SANS, 9, "bold"),
                       text=f"HAND {len(s['hand'])}/{HAND_MAX}   (drag a card to the table)")

        # --- buttons (mouse controls)
        acts = [("Draw", "draw"), ("Play", "play"), ("Done", "done"), ("Fail", "fail"), ("Store", "store"),
                ("Clear", "oclear"), ("Undo", "undo")]
        nb = len(acts)
        bwid = (W - 2 * m - (nb - 1) * 6) / nb
        for i, (label, act) in enumerate(acts):
            x = m + i * (bwid + 6)
            key = K(act)
            txt = f"{label} [{key}]" if show and key else label
            col = {"done": "#4ade80", "fail": DX_RED, "play": DX_YELLOW}.get(act, TEXT)
            self.cbutton(cv, x, btn_y, bwid, btn_h, txt, lambda a=act: self.do_dx(a), font=(SANS, 10, "bold"),
                         glow=False, color=col)
        if show:
            cv.create_text(W / 2, H - 11, fill="#6b717c", font=(SANS, self.fs(9)),
                           text=f"Num {K('left')}/{K('right')} select card   Num {K('onext')} next outlaw   "
                                f"Num {K('menu')} x2 menu   store open: Num 1-6 buy")
        self.ids["flash"] = cv.create_text(tx + 2, top_y + th - 10, anchor="w", width=max(80, sx - tx - 14),
                                           text=self.flash_msg if time.time() < self.flash_until else "",
                                           fill=WIN_GOLD, font=(SANS, self.fs(11), "bold"))

        # --- overlays
        if s["store"] and not s["result"]:
            self.draw_store(m, mid_y, W - m, hand_y + hand_h)
        p = s["prompt"]
        if p and not s["result"]:
            cy = mid_y + mid_h / 2
            if p["type"] == "change":                   # highlight the table cards behind the question
                for (x0, y0, x1, y1) in self.table_rects[:len(s["table"])]:
                    glow_rect(cv, x0 - 3, y0 - 3, x1 + 3, y1 + 3, 8, fill="", outline=DX_YELLOW, width=3)
            glow_rect(cv, W / 2 - 250, cy - 80, W / 2 + 250, cy + 80, 12, fill=PANEL, outline=DX_YELLOW)
            if p["type"] == "play":
                cv.create_text(W / 2, cy - 44, text="PLAY THIS CARD?", fill=DX_YELLOW, font=(STENCIL, self.fs(20)))
                cv.create_text(W / 2, cy - 12, text="Once on the table: only Done or Fail.", fill=TEXT, font=(SANS, self.fs(11)))
                self.cbutton(cv, W / 2 - 210, cy + 18, 200, 46, f"Play  [{self.key_for('play', 'keys_dronex')}]", lambda: (self.dx_play_confirm(True)),
                             font=(SANS, self.fs(12), "bold"), color="#4ade80")
                self.cbutton(cv, W / 2 + 10, cy + 18, 200, 46, f"Cancel  [{self.key_for('undo', 'keys_dronex')}]", lambda: (self.dx_play_confirm(False)),
                             font=(SANS, self.fs(12), "bold"), glow=False)
            else:
                cv.create_text(W / 2, cy - 44, text="CHANGE WHICH CARD?", fill=DX_YELLOW, font=(STENCIL, self.fs(20)))
                cv.create_text(W / 2, cy - 12, text="It goes back to your hand (not failed).", fill=TEXT, font=(SANS, self.fs(11)))
                n = len(s["table"])
                for i in range(n):
                    bx = W / 2 - (n * 120 + (n - 1) * 10) / 2 + i * 130
                    self.cbutton(cv, bx, cy + 18, 120, 46, f"Slot {i + 1}  [{i + 1}]", lambda i=i: self.dx_change(i),
                                 font=(SANS, self.fs(11), "bold"))
        if s["result"]:
            cy = mid_y + mid_h / 2
            won = s["result"] == "won"
            glow_rect(cv, W / 2 - 240, cy - 70, W / 2 + 240, cy + 70, 12, fill=PANEL, outline=WIN_GOLD if won else DX_RED)
            cv.create_text(W / 2, cy - 26, text="DECK CLEARED!" if won else "OUT OF POWERCELLS",
                           fill=WIN_GOLD if won else DX_RED, font=(STENCIL, self.fs(26)))
            if won and not s["banked"]:
                self.cbutton(cv, W / 2 - 170, cy + 8, 340, 44, f"Save {s['cells']} powercells  [{K('done')}]",
                             self.dx_bank, font=(SANS, self.fs(12), "bold"))
            else:
                cv.create_text(W / 2, cy + 28, text=("Saved for next run" if won else "Better luck next run"),
                               fill=MUTED, font=(SANS, self.fs(12)))

    # ------------------------------------------------ drag & drop (hand -> table)
    def dx_drag_start(self, i):
        ev = self.last_ev
        self.drag = {"i": i, "x": ev.x, "y": ev.y, "moving": False, "item": None}

    def on_drag(self, ev):
        d = getattr(self, "drag", None)
        if not d:
            return
        if not d["moving"] and abs(ev.x - d["x"]) + abs(ev.y - d["y"]) > 8:
            d["moving"] = True
            card = self.game["hand"][d["i"]]
            w = (self.table_rects[0][2] - self.table_rects[0][0]) if self.table_rects else 120
            d["img"] = self.art.photo(card, w)
            d["item"] = self.canvas.create_image(ev.x, ev.y, image=d["img"])
            for (x0, y0, x1, y1) in self.table_rects[len(self.game["table"]):]:
                self.canvas.create_rectangle(x0, y0, x1, y1, outline=DX_YELLOW, width=2, tags="droptarget")
        if d["moving"]:
            self.canvas.coords(d["item"], ev.x, ev.y)

    def on_release(self, ev):
        d = getattr(self, "drag", None)
        self.drag = None
        if not d or not self.game or self.game["mode"] != "dronex":
            return
        s = self.game
        if not d["moving"]:                         # plain click = select card
            s["sel"] = d["i"]
            return self.redraw_game()
        on_table = any(x0 - 20 <= ev.x <= x1 + 20 and y0 - 20 <= ev.y <= y1 + 20 for x0, y0, x1, y1 in self.table_rects)
        if on_table and not s["result"]:
            return self.dx_play_ask(d["i"])
        self.redraw_game()

    def badge(self, cv, x, y, text):
        t = cv.create_text(x, y, text=text, fill="#111", font=(SANS, 9, "bold"))
        bb = cv.bbox(t)
        r = round_rect(cv, bb[0] - 7, bb[1] - 3, bb[2] + 7, bb[3] + 3, 6, fill=DX_YELLOW, outline="#111")
        cv.tag_lower(r, t)

    def draw_store(self, x0, y0, x1, y1):
        cv, s = self.canvas, self.game
        glow_rect(cv, x0, y0, x1, y1, 12, fill="#1b1c20", outline=DX_YELLOW, glow=True, width=2)
        hic = load_icon(os.path.join(DX_IMG, "store.png"), 44, self.icon_cache)
        if hic:
            self.imgs.append(hic)
            cv.create_image(x0 + 34, y0 + 30, image=hic)
        cv.create_text(x0 + 64, y0 + 30, text="STORE", anchor="w", fill=DX_YELLOW, font=(STENCIL, self.fs(22)))
        cv.create_text(x1 - 20, y0 + 30, text=f"{s['cells']} powercells", anchor="e", fill=TEXT, font=(SANS, self.fs(13), "bold"))
        items = self.dx_store_items()
        if not items:
            cv.create_text((x0 + x1) / 2, (y0 + y1) / 2, text="No store items for these games\n(Store editor)",
                           fill=MUTED, font=(SANS, self.fs(12)), justify="center")
        cols = 3 if len(items) > 4 or (x1 - x0) < 640 else max(1, len(items))
        rows = math.ceil(len(items) / cols) if items else 1
        gw = (x1 - x0 - 40 - (cols - 1) * 12) / cols
        gh = max(50, min(170, (y1 - y0 - 120 - (rows - 1) * 12) / rows))
        for i, it in enumerate(items):
            c, r = i % cols, i // cols
            ix, iy = x0 + 20 + c * (gw + 12), y0 + 64 + r * (gh + 12)
            ok = it["price"] <= s["cells"]
            body = glow_rect(cv, ix, iy, ix + gw, iy + gh, 9, fill=PANEL, outline=BLUE if ok else "#3b3f47", glow=False)
            ic = load_icon(os.path.join(DX_STORE_IMG, it["image"]), gh * 0.5, self.icon_cache) if it["image"] else None
            if ic:
                self.imgs.append(ic)
                cv.create_image(ix + gw / 2, iy + gh * 0.33, image=ic)
            cv.create_text(ix + gw / 2, iy + gh * 0.7, text=it["item"], fill=TEXT if ok else "#666b75",
                           font=(SANS, self.fs(11), "bold"), width=gw - 16, justify="center")
            cv.create_text(ix + gw / 2, iy + gh * 0.88, text=f"{it['price']} \u26A1", fill=DX_YELLOW if ok else "#666b75",
                           font=(SANS, self.fs(11), "bold"))
            cv.create_text(ix + 14, iy + 14, text=str(i + 1), fill=SUB, font=(SANS, self.fs(12), "bold"))
            self.hit.append(((ix, iy, ix + gw, iy + gh), lambda i=i: (self.dx_buy(i), self.redraw_game()), (body, PANEL)))
        self.cbutton(cv, (x0 + x1) / 2 - 90, y1 - 54, 180, 40, f"Close  [{self.key_for('store', 'keys_dronex')}]",
                     lambda: self.do_dx("store"), font=(SANS, self.fs(11), "bold"), glow=False)

    def do_dx(self, act):
        key = self.key_for(act, "keys_dronex")
        if key:
            self.dx_key(key, False)
        if self.game:
            self.redraw_game()

    # ------------------------------------------------ editors
    def make_entry(self, cv, x, y, w, var, h=30):
        e = tk.Entry(cv, textvariable=var, font=(SANS, 11), bg="#15161a", fg=TEXT, insertbackground=TEXT,
                     relief="flat", highlightthickness=1, highlightbackground="#3b3f47", highlightcolor=BLUE)
        self.widgets.append(e)
        cv.create_window(x, y, window=e, anchor="nw", width=w, height=h)
        return e

    def editor_list(self, cv, W, y0, y1, rows, label_fn, sel, on_pick, color_fn=None):
        lw = min(700, W - 40)
        x0 = W / 2 - lw / 2
        per = max(1, int((y1 - y0) // 34))
        self.ed_scroll = max(0, min(self.ed_scroll, max(0, len(rows) - per)))
        glow_rect(cv, x0 - 6, y0 - 6, x0 + lw + 6, y1 + 4, 8, fill="#1b1c20", outline="#3b3f47", glow=False)
        for k, i in enumerate(range(self.ed_scroll, min(len(rows), self.ed_scroll + per))):
            y = y0 + k * 34
            on = i == sel
            body = round_rect(cv, x0, y, x0 + lw, y + 30, 5, fill="#2b3340" if on else PANEL,
                              outline=BLUE if on else "", width=1)
            txt = label_fn(rows[i])
            maxc = int((lw - 20) / 7.4)
            cv.create_text(x0 + 10, y + 15, text=txt if len(txt) <= maxc else txt[:maxc - 1] + "…",
                           anchor="w", fill=color_fn(rows[i]) if color_fn else TEXT, font=(SANS, 10))
            self.hit.append(((x0, y, x0 + lw, y + 30), lambda i=i: on_pick(i), (body, "#2b3340" if on else PANEL)))
        if len(rows) > per:
            cv.create_text(x0 + lw, y1 + 14, text=f"scroll: {self.ed_scroll + 1}-{min(len(rows), self.ed_scroll + per)} of {len(rows)}",
                           anchor="e", fill=MUTED, font=(SANS, 9))

    def dx_open_card_editor(self):
        self.ed_rows = dx_load_cards()
        self.ed_sel, self.ed_scroll, self.del_armed = None, 0, False
        self.form = {k: tk.StringVar() for k in ("game", "task", "reward", "cells", "outlaw")}
        self.form["game"].set("Tomb Raider")
        self.dx_card_editor()

    def dx_card_editor(self):
        cv, W, H = self.begin(self.dx_card_editor)
        self.imgs = []
        self.header(cv, W, f"Card editor  \u00b7  {len(self.ed_rows)} cards", self.dronex_menu)
        form_h = 250
        list_y1 = H - form_h - 40
        self.editor_list(cv, W, 74, list_y1, self.ed_rows,
                         lambda c: f"{c['game']}  |  {c['task']}  |  {c['cells']}  |  {c['outlaw']}",
                         self.ed_sel, self.dx_card_pick)
        fy = list_y1 + 30
        pw = 150
        fx0 = 20
        fw = W - 40 - pw - 20
        labels = [("Game", "game"), ("Task", "task"), ("Reward text", "reward"), ("Powercells", "cells"), ("Outlaw", "outlaw")]
        for k, (lab, key) in enumerate(labels):
            y = fy + k * 36
            cv.create_text(fx0, y + 15, text=lab, anchor="w", fill=MUTED, font=(SANS, 10))
            self.make_entry(cv, fx0 + 95, y, fw - 95, self.form[key])
        cv.create_text(fx0 + 95, fy + 5 * 36 + 4, anchor="nw", fill="#5d636d", font=(SANS, 9),
                       text="Reward text empty = '<Powercells> powercells'")
        card = self.form_card()
        if PIL_OK and self.art.ok:
            self.imgs.append(self.art.photo(card, pw))
            cv.create_image(W - 20 - pw, fy - 6, image=self.imgs[-1], anchor="nw")
        by = H - 52
        bw = (W - 40 - 3 * 10) / 4
        for i, (t, fn) in enumerate((("New", self.dx_card_new), ("Save card", self.dx_card_save),
                                     ("Delete", self.dx_card_delete), ("Preview", self.dx_card_editor))):
            self.cbutton(cv, 20 + i * (bw + 10), by, bw, 40, t, fn, font=(SANS, 11, "bold"), glow=False,
                         color=DX_RED if t == "Delete" and self.del_armed else TEXT)
        self.ids["flash"] = cv.create_text(W / 2, list_y1 + 14, text="", fill=WIN_GOLD, font=(SANS, 11, "bold"))

    def form_card(self):
        f = self.form
        return {"game": f["game"].get().strip(), "task": f["task"].get().strip(), "reward": f["reward"].get().strip(),
                "cells": to_int(f["cells"].get()), "outlaw": f["outlaw"].get().strip()}

    def dx_card_pick(self, i):
        c = self.ed_rows[i]
        self.ed_sel, self.del_armed = i, False
        for k in ("game", "task", "reward", "outlaw"):
            self.form[k].set(c[k])
        self.form["cells"].set(str(c["cells"]))
        self.dx_card_editor()

    def dx_card_new(self):
        self.ed_sel = None
        for k in ("task", "reward", "cells", "outlaw"):
            self.form[k].set("")
        self.dx_card_editor()

    def dx_card_save(self):
        c = self.form_card()
        if not c["game"] or not c["task"]:
            return self.flash("Game and Task are needed")
        if self.ed_sel is None:
            self.ed_rows.append(c)
            self.ed_sel = len(self.ed_rows) - 1
            self.ed_scroll = self.ed_sel
        else:
            self.ed_rows[self.ed_sel] = c
        dx_save_cards(self.ed_rows)
        self.dx_card_editor()
        self.flash("Saved to cards.csv")

    def dx_card_delete(self):
        if self.ed_sel is None:
            return self.flash("Pick a card first")
        if not self.del_armed:
            self.del_armed = True
            self.dx_card_editor()
            return self.flash("Click Delete again to confirm")
        self.ed_rows.pop(self.ed_sel)
        dx_save_cards(self.ed_rows)
        self.ed_sel, self.del_armed = None, False
        self.dx_card_editor()

    def dx_open_store_editor(self):
        self.ed_rows = dx_load_store_items()
        self.ed_sel, self.ed_scroll, self.del_armed = None, 0, False
        self.form = {k: tk.StringVar() for k in ("game", "item", "price", "image")}
        self.form["game"].set("Tomb Raider")
        self.form_effect = "none"
        self.dx_store_editor()

    def dx_store_editor(self):
        cv, W, H = self.begin(self.dx_store_editor)
        self.imgs = []
        self.header(cv, W, "Store editor", self.dronex_menu)
        form_h = 250
        list_y1 = H - form_h - 40
        self.editor_list(cv, W, 74, list_y1, self.ed_rows,
                         lambda i: f"{i['game']}  |  {i['item']}  |  {i['price']}  |  {i['effect']}  |  {i['image']}",
                         self.ed_sel, self.dx_store_pick)
        fy = list_y1 + 30
        fw = W - 40 - 130
        for k, (lab, key) in enumerate((("Game", "game"), ("Item", "item"), ("Price", "price"))):
            y = fy + k * 36
            cv.create_text(20, y + 15, text=lab, anchor="w", fill=MUTED, font=(SANS, 10))
            self.make_entry(cv, 115, y, fw - 95, self.form[key])
        y = fy + 3 * 36
        cv.create_text(20, y + 15, text="Effect", anchor="w", fill=MUTED, font=(SANS, 10))

        def cycle():
            self.form_effect = STORE_EFFECTS[(STORE_EFFECTS.index(self.form_effect) + 1) % len(STORE_EFFECTS)]
            self.dx_store_editor()
        self.cbutton(cv, 115, y, 180, 30, self.form_effect + "  \u25B6", cycle, font=(SANS, 10, "bold"), glow=False)
        cv.create_text(305, y + 15, anchor="w", fill="#5d636d", font=(SANS, 9),
                       text="none / change = swap selected card / skip_outlaw")
        y += 36
        cv.create_text(20, y + 15, text="Image", anchor="w", fill=MUTED, font=(SANS, 10))
        self.make_entry(cv, 115, y, fw - 95, self.form["image"])
        imgs = sorted(f for f in os.listdir(DX_STORE_IMG) if f.lower().endswith(".png")) if os.path.isdir(DX_STORE_IMG) else []
        cv.create_text(115, y + 36, anchor="nw", fill="#5d636d", font=(SANS, 9), width=fw - 95,
                       text="file in dronex/images/store:  " + ", ".join(imgs))
        ic = load_icon(os.path.join(DX_STORE_IMG, self.form["image"].get().strip()), 100, self.icon_cache)
        if ic:
            self.imgs.append(ic)
            cv.create_image(W - 80, fy + 70, image=ic)
        by = H - 52
        bw = (W - 40 - 3 * 10) / 4
        for i, (t, fn) in enumerate((("New", self.dx_store_new), ("Save item", self.dx_store_save),
                                     ("Delete", self.dx_store_delete), ("Preview", self.dx_store_editor))):
            self.cbutton(cv, 20 + i * (bw + 10), by, bw, 40, t, fn, font=(SANS, 11, "bold"), glow=False,
                         color=DX_RED if t == "Delete" and self.del_armed else TEXT)
        self.ids["flash"] = cv.create_text(W / 2, list_y1 + 14, text="", fill=WIN_GOLD, font=(SANS, 11, "bold"))

    def dx_store_pick(self, i):
        it = self.ed_rows[i]
        self.ed_sel, self.del_armed = i, False
        self.form["game"].set(it["game"])
        self.form["item"].set(it["item"])
        self.form["price"].set(str(it["price"]))
        self.form["image"].set(it["image"])
        self.form_effect = it["effect"] if it["effect"] in STORE_EFFECTS else "none"
        self.dx_store_editor()

    def dx_store_new(self):
        self.ed_sel = None
        for k in ("item", "price", "image"):
            self.form[k].set("")
        self.form_effect = "none"
        self.dx_store_editor()

    def dx_store_save(self):
        f = self.form
        it = {"game": f["game"].get().strip(), "item": f["item"].get().strip(), "price": to_int(f["price"].get()),
              "effect": self.form_effect, "image": f["image"].get().strip()}
        if not it["game"] or not it["item"]:
            return self.flash("Game and Item are needed")
        old_game = None
        if self.ed_sel is None:
            self.ed_rows.append(it)
            self.ed_sel = len(self.ed_rows) - 1
        else:
            old_game = self.ed_rows[self.ed_sel]["game"]
            self.ed_rows[self.ed_sel] = it
        dx_save_store(it["game"], self.ed_rows)
        if old_game and old_game != it["game"]:
            dx_save_store(old_game, self.ed_rows)
        self.dx_store_editor()
        self.flash(f"Saved to stores/{it['game']}.csv")

    def dx_store_delete(self):
        if self.ed_sel is None:
            return self.flash("Pick an item first")
        if not self.del_armed:
            self.del_armed = True
            self.dx_store_editor()
            return self.flash("Click Delete again to confirm")
        game = self.ed_rows.pop(self.ed_sel)["game"]
        dx_save_store(game, self.ed_rows)
        self.ed_sel, self.del_armed = None, False
        self.dx_store_editor()

    # ------------------------------------------------ settings
    def open_rulebook(self):
        self.rb_tab, self.rb_scroll = "bingo", 0
        self.rulebook_menu()

    def rulebook_menu(self):
        """Rulebook: Bingo / Dronex tabs, text from rulebook/<tab>.txt (scroll with the mouse wheel)."""
        cv, W, H = self.begin(self.rulebook_menu)
        accent = DX_YELLOW if self.rb_tab == "dronex" else BLUE
        path = os.path.join(BASE, "rulebook", self.rb_tab + ".txt")
        try:
            with open(path, encoding="utf-8-sig") as f:
                lines = f.read().splitlines()
        except OSError:
            lines = ["To be added."]
        tw = min(760, W - 60)
        x0 = W / 2 - tw / 2
        top = 124
        y = top + 10 - self.rb_scroll
        for ln in lines:
            ln = ln.rstrip()
            if ln.startswith("##"):
                continue
            if not ln.strip():
                y += 8
            elif ln.startswith("# "):
                y += 14
                t = cv.create_text(x0, y, text=ln[2:], anchor="nw", fill=accent, font=(SERIF, self.fs(20), "bold"))
                y = cv.bbox(t)[3] + 4
                cv.create_line(x0, y, x0 + tw, y, fill="#2c2e34")
                y += 8
            elif ln.startswith("- "):
                cv.create_text(x0 + 8, y, text="\u2022", anchor="nw", fill=accent, font=(SANS, self.fs(13), "bold"))
                t = cv.create_text(x0 + 28, y, text=ln[2:], anchor="nw", width=tw - 28, fill=TEXT, font=(SANS, self.fs(12)))
                y = cv.bbox(t)[3] + 6
            else:
                t = cv.create_text(x0, y, text=ln, anchor="nw", width=tw, fill=TEXT, font=(SANS, self.fs(12)))
                y = cv.bbox(t)[3] + 6
        total = y + self.rb_scroll - top
        max_scroll = max(0, total - (H - top - 20))
        if self.rb_scroll > max_scroll:
            self.rb_scroll = max_scroll
            return self.rulebook_menu()
        # cover + header + tabs drawn on top of the scrolled text
        cv.create_rectangle(0, 0, W, top, fill=BG, outline="")
        self.header(cv, W, "Rulebook", self.main_menu)
        bw = 150
        x = W / 2 - (2 * bw + 10) / 2
        for key, label in (("bingo", "Bingo"), ("dronex", "Dronex")):
            on = self.rb_tab == key

            def pick(key=key):
                self.rb_tab, self.rb_scroll = key, 0
                self.rulebook_menu()
            col = DX_YELLOW if key == "dronex" else BLUE
            self.cbutton(cv, x, 68, bw, 38, label, pick, font=(SANS, 12, "bold"), glow=on,
                         outline=col if on else "#3b3f47", color=TEXT if on else MUTED, fill=PANEL if on else PANEL_DARK)
            x += bw + 10
        if max_scroll:
            cv.create_text(W - 16, H - 12, text="scroll for more", anchor="e", fill=MUTED, font=(SANS, 9))

    def settings_menu(self):
        """Settings with tabs: General | Bingo | Dronex (keybinds with Change + Reset)."""
        cv, W, H = self.begin(self.settings_menu)
        self.header(cv, W, "Settings", self.leave_settings)
        tabs = [("general", "General"), ("bingo", "Bingo")]
        tw = 150
        x = W / 2 - (len(tabs) * tw + (len(tabs) - 1) * 10) / 2
        for key, label in tabs:
            on = self.set_tab == key

            def pick(key=key):
                self.capture, self.set_tab = None, key
                self.settings_menu()
            col = DX_YELLOW if key == "dronex" else BLUE
            self.cbutton(cv, x, 66, tw, 38, label, pick, font=(SANS, 12, "bold"), glow=on,
                         outline=col if on else "#3b3f47", color=TEXT if on else MUTED, fill=PANEL if on else PANEL_DARK)
            x += tw + 10
        y = 122
        if self.set_tab == "general":
            self.settings_general(cv, W, H, y)
        elif self.set_tab == "bingo":
            if W >= 900:
                half = (W - 60) / 2
                y1 = self.keybind_list(cv, 20, y, half, "keys_grid", "BINGO / ASCEND / SUMMIT")
                y2 = self.keybind_list(cv, 40 + half, y, half, "keys_rush", "RUSH")
                y = max(y1, y2)
            else:
                y = self.keybind_list(cv, 20, y, W - 40, "keys_grid", "BINGO / ASCEND / SUMMIT", row_h=30)
                y = self.keybind_list(cv, 20, y + 6, W - 40, "keys_rush", "RUSH", row_h=30)
            self.cbutton(cv, W / 2 - 140, y + 8, 280, 42, "Reset to default", lambda: self.reset_keys("keys_grid", "keys_rush"),
                         font=(SANS, 12, "bold"))
        else:
            y = self.keybind_list(cv, 20, y, W - 40, "keys_dronex", "DRONEX")
            cv.create_text(W / 2, y + 4, text="Fixed: in the store Num 1-6 buy items, Change card asks Num 1/2/3.",
                           fill=MUTED, font=(SANS, 9))
            self.cbutton(cv, W / 2 - 140, y + 22, 280, 42, "Reset to default", lambda: self.reset_keys("keys_dronex"),
                         font=(SANS, 12, "bold"))
        self.ids["flash"] = cv.create_text(W / 2, H - 16, text="", fill=WIN_GOLD, font=(SANS, 11, "bold"))

    def leave_settings(self):
        self.capture = None
        self.main_menu()

    def settings_general(self, cv, W, H, y):
        opts = [("show_help", "Show controls on screen"), ("show_notes", "Show notes panel (Bingo)"),
                ("bingo_both_diagonals", "Bingo: both diagonals count")]
        for key, label in opts:
            on = self.cfg.get(key, True)

            def tog(key=key):
                self.cfg[key] = not self.cfg.get(key, True)
                save_json(CONFIG_FILE, self.cfg)
                self.settings_menu()
            body = glow_rect(cv, W / 2 - 190, y, W / 2 + 190, y + 44, 8, fill=PANEL, glow=on,
                             outline=BLUE if on else "#3b3f47")
            cv.create_text(W / 2 - 170, y + 22, text=label, anchor="w", fill=TEXT, font=(SANS, 12))
            cv.create_text(W / 2 + 170, y + 22, text="ON" if on else "OFF", anchor="e",
                           fill="#4ade80" if on else MUTED, font=(SANS, 12, "bold"))
            self.hit.append(((W / 2 - 190, y, W / 2 + 190, y + 44), tog, (body, PANEL)))
            y += 56
        sizes = [1.0, 1.25, 1.5, 1.75, 2.0]

        def tstep(d):
            def fn():
                cur = self.cfg.get("text_scale", 1.0)
                i = min(range(len(sizes)), key=lambda k: abs(sizes[k] - cur)) + d
                self.cfg["text_scale"] = sizes[max(0, min(len(sizes) - 1, i))]
                save_json(CONFIG_FILE, self.cfg)
                self.settings_menu()
            return fn
        y = self.stepper(cv, W, y + 4, "Text size", f"{round(self.cfg.get('text_scale', 1.0) * 100)} %", tstep(-1), tstep(1))
        cv.create_text(W / 2, y + 2, text="Notes, labels, bars and Dronex text. Tiles and cards fit their own size.",
                       fill=MUTED, font=(SANS, 9))
        hk = "Global numpad hotkeys: ON" if self.hook_ok else "Global hotkeys OFF - run install.bat"
        cv.create_text(W / 2, y + 30, text=hk, fill=MUTED, font=(SANS, 10))

    def keybind_list(self, cv, x0, y0, w, keymap, title, row_h=34):
        """Rows: action | key | [Change]. Returns the y below the list."""
        cv.create_text(x0 + 4, y0 + 10, text=spaced(title), anchor="w", fill=DX_YELLOW if keymap == "keys_dronex" else SUB,
                       font=(SANS, 10, "bold"))
        y = y0 + 26
        km = self.cfg[keymap]
        for act in KEY_ACTIONS[keymap]:
            key = next((k for k, a in km.items() if a == act), "")
            waiting = self.capture == (keymap, act)
            round_rect(cv, x0, y, x0 + w, y + row_h - 4, 6, fill="#2b3340" if waiting else PANEL,
                       outline=WIN_GOLD if waiting else "#33363d")
            cv.create_text(x0 + 12, y + (row_h - 4) / 2, text=ACTION_NAMES.get(act, act), anchor="w", fill=TEXT,
                           font=(SANS, 11))
            kx = x0 + w - 110
            cv.create_text(kx - 14, y + (row_h - 4) / 2, anchor="e", font=(SANS, 11, "bold"),
                           text="press a numpad key... (Esc = cancel)" if waiting else (f"Num {key}" if key else "-"),
                           fill=WIN_GOLD if waiting else (BLUE if key else MUTED))

            def change(keymap=keymap, act=act):
                self.capture = None if self.capture == (keymap, act) else (keymap, act)
                self.settings_menu()
            self.cbutton(cv, kx, y + 2, 100, row_h - 8, "Cancel" if waiting else "Change", change,
                         font=(SANS, 10, "bold"), glow=False)
            y += row_h
        return y

    def finish_capture(self, name):
        keymap, act = self.capture
        self.capture = None
        if name == "esc":
            self.settings_menu()
            return self.flash("Cancelled")
        if name not in VALID_KEYS:
            self.settings_menu()
            return self.flash("Use a numpad key")
        km = self.cfg[keymap]
        old = next((k for k, a in km.items() if a == act), None)
        other = km.get(name)
        if old:
            del km[old]
        km[name] = act
        msg = f"{ACTION_NAMES.get(act, act)} = Num {name}"
        if other and other != act:
            if old:
                km[old] = other
                msg += f"   (swapped: {ACTION_NAMES.get(other, other)} = Num {old})"
            else:
                msg += f"   ({ACTION_NAMES.get(other, other)} has no key now)"
        save_json(CONFIG_FILE, self.cfg)
        self.settings_menu()
        self.flash(msg)

    def reset_keys(self, *maps):
        for m in maps:
            self.cfg[m] = dict(DEFAULT_CONFIG[m])
        self.capture = None
        save_json(CONFIG_FILE, self.cfg)
        self.settings_menu()
        self.flash("Keys reset to default")


def lockout_to_tasks(path):
    """Lockout export (.json) -> our task rows."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    out = []
    for o in data.get("objectives", []):
        cats = [c.lower() for c in o.get("board_categories", [])]
        diff = next((c for c in cats if c in DIFFS), "normal")
        out.append({"diff": diff, "task": o.get("goal", "").replace("{{X}}", "{X}").strip(),
                    "values": ",".join(str(v) for v in o.get("range", [])),
                    "tags": [c for c in cats if c not in DIFFS], "tip": o.get("tooltip", "").strip()})
    return [t for t in out if t["task"]]


class BingoEditorMixin:
    """Bingos > Task editor: search, add, edit, delete, import Lockout JSON."""

    def bt_open_editor(self):
        self.bt_rows = load_tasks()
        self.ed_sel, self.ed_scroll, self.del_armed = None, 0, False
        self.form = {k: tk.StringVar() for k in ("task", "values", "tags", "tip")}
        self.bt_search = tk.StringVar()
        self.form_diff = "easy"
        self.bt_editor()

    def bt_visible(self):
        q = self.bt_search.get().strip().lower()
        return [i for i, t in enumerate(self.bt_rows)
                if not q or q in (t["task"] + " " + " ".join(t["tags"]) + " " + t["diff"]).lower()]

    def bt_editor(self, focus_search=False):
        cv, W, H = self.begin(self.bt_editor)
        self.header(cv, W, f"Task editor  \u00b7  {len(self.bt_rows)} tasks", self.bingos_menu)
        # search
        cv.create_text(20, 80, text="Search", anchor="w", fill=MUTED, font=(SANS, 10))
        se = self.make_entry(cv, 80, 66, min(360, W - 300), self.bt_search, h=28)
        se.bind("<Return>", lambda e: self.bt_find())
        self.cbutton(cv, 90 + min(360, W - 300), 66, 80, 28, "Find", self.bt_find, font=(SANS, 10, "bold"), glow=False)
        vis = self.bt_visible()
        cv.create_text(W - 20, 80, text=f"{len(vis)} shown", anchor="e", fill=MUTED, font=(SANS, 10))
        form_h = 250
        list_y1 = H - form_h - 40
        sel_pos = vis.index(self.ed_sel) if self.ed_sel in vis else None
        self.editor_list(cv, W, 108, list_y1, [self.bt_rows[i] for i in vis],
                         lambda t: f"{t['task']}   |   {t['values'] or '-'}   |   {', '.join(t['tags'])}",
                         sel_pos, lambda k: self.bt_pick(vis[k]), color_fn=lambda t: DIFFS[t["diff"]])
        # form
        fy = list_y1 + 30
        fw = W - 40
        cv.create_text(20, fy + 15, text="Difficulty", anchor="w", fill=MUTED, font=(SANS, 10))

        def cycle():
            ks = list(DIFFS)
            self.form_diff = ks[(ks.index(self.form_diff) + 1) % len(ks)]
            self.bt_editor()
        self.cbutton(cv, 115, fy, 150, 30, self.form_diff.upper() + "  \u25B6", cycle, font=(SANS, 10, "bold"),
                     glow=False, color=DIFFS[self.form_diff], outline=DIFFS[self.form_diff])
        labels = [("Task", "task", "use {X} where the value goes"),
                  ("Values", "values", "10,11,12 = pick one   25.30-31.59 = time range   3-6 = number range"),
                  ("Tags", "tags", "comma separated, e.g. tr2, race"), ("Tooltip", "tip", "")]
        for k, (lab, key, hint) in enumerate(labels):
            y = fy + 36 + k * 36
            cv.create_text(20, y + 15, text=lab, anchor="w", fill=MUTED, font=(SANS, 10))
            self.make_entry(cv, 115, y, fw - 95 - (0 if not hint else 0), self.form[key])
        cv.create_text(115, fy + 36 * 5 + 2, anchor="nw", fill="#5d636d", font=(SANS, 9),
                       text="{X} values:  10,11,12 = pick one   |   25.30-31.59 = time (.60)   |   3-6 = number range")
        by = H - 52
        bw = (W - 40 - 4 * 10) / 5
        for i, (t, fn) in enumerate((("New", self.bt_new), ("Save task", self.bt_save), ("Delete", self.bt_delete),
                                     ("Test roll", self.bt_test), ("Import JSON", self.bt_import))):
            self.cbutton(cv, 20 + i * (bw + 10), by, bw, 40, t, fn, font=(SANS, 11, "bold"), glow=False,
                         color=DX_RED if t == "Delete" and self.del_armed else TEXT)
        self.ids["flash"] = cv.create_text(W / 2, list_y1 + 14, text="", fill=WIN_GOLD, font=(SANS, 11, "bold"))
        if focus_search:
            se.focus_set()
            se.icursor("end")

    def bt_find(self):
        self.ed_scroll = 0
        self.bt_editor(focus_search=True)

    def form_task(self):
        f = self.form
        return {"diff": self.form_diff, "task": f["task"].get().strip(), "values": f["values"].get().strip(),
                "tags": [t.strip().lower() for t in f["tags"].get().split(",") if t.strip()], "tip": f["tip"].get().strip()}

    def bt_pick(self, i):
        t = self.bt_rows[i]
        self.ed_sel, self.del_armed = i, False
        self.form_diff = t["diff"]
        self.form["task"].set(t["task"])
        self.form["values"].set(t["values"])
        self.form["tags"].set(", ".join(t["tags"]))
        self.form["tip"].set(t["tip"])
        self.bt_editor()

    def bt_new(self):
        self.ed_sel = None
        for k in ("task", "values", "tip"):
            self.form[k].set("")
        self.bt_editor()

    def bt_save(self):
        t = self.form_task()
        if not t["task"]:
            return self.flash("Task text is needed")
        if self.ed_sel is None:
            self.bt_rows.append(t)
            self.ed_sel = len(self.bt_rows) - 1
            self.bt_search.set("")
            self.ed_scroll = self.ed_sel
        else:
            self.bt_rows[self.ed_sel] = t
        save_tasks(self.bt_rows)
        self.bt_editor()
        self.flash("Saved to banks/tasks.csv")

    def bt_delete(self):
        if self.ed_sel is None:
            return self.flash("Pick a task first")
        if not self.del_armed:
            self.del_armed = True
            self.bt_editor()
            return self.flash("Click Delete again to confirm")
        self.bt_rows.pop(self.ed_sel)
        save_tasks(self.bt_rows)
        self.ed_sel, self.del_armed = None, False
        self.bt_editor()

    def bt_test(self):
        t = self.form_task()
        if not t["task"]:
            return self.flash("Nothing to test")
        self.flash("Roll: " + fill_task(task_template(t), self.cfg["time_format"]))

    def bt_import(self):
        from tkinter import filedialog
        path = filedialog.askopenfilename(title="Lockout export (.json)", filetypes=[("JSON", "*.json"), ("All", "*.*")])
        if not path:
            return
        try:
            new = lockout_to_tasks(path)
        except Exception as e:
            return self.flash(f"Could not read file: {e}")
        have = {(t["diff"], t["task"].lower()) for t in self.bt_rows}
        added = 0
        for t in new:
            if (t["diff"], t["task"].lower()) not in have:
                self.bt_rows.append(t)
                have.add((t["diff"], t["task"].lower()))
                added += 1
        save_tasks(self.bt_rows)
        self.bt_editor()
        self.flash(f"Imported {added} new tasks ({len(new) - added} already there)")


# ================================================================ app
class App(DronexMixin, BingoEditorMixin):
    def __init__(self):
        self.cfg = load_config()
        self.root = tk.Tk()
        pick_fonts()
        self.root.title("Game Hub")
        self.root.configure(bg=BG)
        self.root.geometry("760x920")
        self.root.minsize(460, 560)
        self.q = queue.Queue()
        self.held = set()
        self.last_src = {}
        self.game = None
        self.save_path = None
        self.pool = []
        self.history = []
        self.running = False
        self.run_start = 0.0
        self.last_star = 0.0
        self.flash_msg, self.flash_until = "", 0.0
        self.ids, self.hit, self.buttons = {}, [], []
        self.hover = None
        self.images = {}
        self.opts = {}
        self.load_sel, self.load_scroll, self.del_armed = None, 0, False
        self.current = None
        self.widgets, self.imgs, self.icon_cache = [], [], {}
        self.capture, self.set_tab = None, "general"
        self.rb_tab, self.rb_scroll = "bingo", 0
        self.ed_scroll = 0
        self.hook_ok = False
        if keyboard:
            try:
                keyboard.hook(self.on_global_key)
                self.hook_ok = True
            except Exception as e:
                print("Global hotkeys off:", e)
        self.art = CardArt()
        self.bg_img = make_background(self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.root.after_idle(self.refresh))
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<MouseWheel>", self.on_wheel)
        self.root.bind("<KeyPress>", self.on_tk_key)
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        self.main_menu()
        self.root.after(15, self.poll)
        self.root.after(33, self.tick)
        self.root.after(10000, self.autosave_loop)

    # ------------------------------------------------ input
    def on_global_key(self, e):                       # runs in the hook thread
        if not getattr(e, "is_keypad", False):
            return
        name = (e.name or "").lower()
        name = KP_ALIASES.get(name, name)
        if e.event_type == "up":
            self.held.discard(name)
            return
        rep = name in self.held
        self.held.add(name)
        self.q.put(("g", name, rep))

    def on_tk_key(self, ev):
        if self.capture:                                   # waiting for a new keybind: numpad (or Esc) only
            name = "esc" if ev.keysym == "Escape" else (None if self.hook_ok else TK_NUMPAD.get(ev.keysym))
            if name:
                self.q.put(("t", name, False))
            return
        name = TK_KEYS.get(ev.keysym)
        if name is None and not self.hook_ok:
            name = TK_NUMPAD.get(ev.keysym)
        if name:
            self.q.put(("t", name, False))

    def poll(self):
        while True:
            try:
                src, name, rep = self.q.get_nowait()
            except queue.Empty:
                break
            now = time.perf_counter()
            last = self.last_src.get(name)
            if last and last[0] != src and now - last[1] < 0.12:
                continue                                  # same press seen twice (hook + window)
            self.last_src[name] = (src, now)
            if self.capture:
                self.finish_capture(name)
            elif self.game is not None:
                self.handle_key(name, rep)
        self.root.after(15, self.poll)

    def handle_key(self, name, rep):
        if name == "esc":
            return self.exit_to_menu()
        s = self.game
        if s["mode"] == "dronex":
            return self.dx_key(name, rep)
        act = self.cfg["keys_rush" if s["mode"] == "rush" else "keys_grid"].get(name)
        if not act or (rep and act not in ("up", "down", "left", "right")):
            return
        if act == "menu":
            if time.time() - self.last_star < 1.2:
                return self.exit_to_menu()
            self.last_star = time.time()
            return self.flash(f"Press Num {name} again for menu")
        if act == "pause":
            return self.toggle_pause()
        if act == "notes":
            return self.toggle_notes()
        if s["result"]:
            return
        if act == "undo":
            return self.undo()
        if act in ("up", "down", "left", "right"):
            self.rush_move(act) if s["mode"] == "rush" else self.grid_move(act)
            return self.redraw_game()
        if not self.running:
            return self.flash(f"Paused - press Num {self.key_for('pause')} to start")
        if s["mode"] == "rush":
            if act == "skip":
                self.rush_skip()
            elif act.startswith("pick"):
                self.rush_done(int(act[-1]) - 1)
            elif act == "done":
                self.rush_done(s["sel"])
        elif act == "done":
            self.grid_done()

    def fs(self, n):
        """Font size scaled by Settings > Text size."""
        return max(6, int(round(n * self.cfg.get("text_scale", 1.0))))

    def toggle_notes(self):
        self.cfg["show_notes"] = not self.cfg.get("show_notes", True)
        save_json(CONFIG_FILE, self.cfg)
        self.redraw_game()

    def key_for(self, act, keymap=None):
        if keymap is None:
            keymap = "keys_rush" if self.game and self.game["mode"] == "rush" else "keys_grid"
        return next((k for k, a in self.cfg[keymap].items() if a == act), "")

    def do_action(self, act):
        """Mouse -> same path as the numpad key for that action."""
        keys = self.cfg["keys_rush" if self.game["mode"] == "rush" else "keys_grid"]
        key = next((k for k, a in keys.items() if a == act), None)
        if key:
            self.handle_key(key, False)
        self.redraw_game()

    def on_click(self, ev):
        self.last_ev = ev
        for (x0, y0, x1, y1), fn, _ in reversed(self.hit):
            if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                return fn()

    def on_motion(self, ev):
        found = None
        for (x0, y0, x1, y1), fn, body in reversed(self.hit):
            if body and x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                found = body
                break
        if found != self.hover:
            cv = self.canvas
            if self.hover and cv.type(self.hover[0]):
                cv.itemconfig(self.hover[0], fill=self.hover[1])
            if found:
                cv.itemconfig(found[0], fill=PANEL_HI)
            cv.config(cursor="hand2" if found else "")
            self.hover = found

    def on_wheel(self, ev):
        d = -1 if ev.delta > 0 else 1
        if self.current == self.load_menu:
            self.load_scroll = max(0, self.load_scroll + d)
            self.load_menu()
        elif self.current == self.rulebook_menu:
            self.rb_scroll = max(0, self.rb_scroll + d * 60)
            self.rulebook_menu()
        elif self.current in (self.dx_card_editor, self.dx_store_editor, self.bt_editor):
            self.ed_scroll = max(0, self.ed_scroll + d * 3)
            self.current()

    # ------------------------------------------------ timer
    def elapsed(self):
        s = self.game
        return s["elapsed"] + (time.perf_counter() - self.run_start if self.running else 0)

    def toggle_pause(self):
        s = self.game
        if s["result"]:
            return
        if self.running:
            s["elapsed"] = self.elapsed()
            self.running = False
            self.save_game()
        else:
            self.run_start = time.perf_counter()
            self.running = True
        self.redraw_game()

    def tick(self):
        s = self.game
        if s and "timer" in self.ids:
            if s["mode"] == "rush" and self.running and not s["result"] and self.elapsed() >= s["limit"]:
                self.finish("lost")
            self.update_timer()
        elif self.ids.get("flash") and time.time() > self.flash_until:
            self.canvas.itemconfig(self.ids["flash"], text="")
        self.root.after(33, self.tick)

    def update_timer(self):
        s, cv = self.game, self.canvas
        t = self.elapsed()
        if s["mode"] == "rush":
            t = s["limit"] - t
        main, cs = fmt_time(t)
        for k in ("timer", "timer_sh"):
            cv.itemconfig(self.ids[k], text=main)
        for k in ("cs", "cs_sh"):
            cv.itemconfig(self.ids[k], text=cs)
        bb = cv.bbox(self.ids["timer"])
        if bb:
            y = bb[3] - (bb[3] - bb[1]) * 0.2
            cv.coords(self.ids["cs"], bb[2], y)
            cv.coords(self.ids["cs_sh"], bb[2] + 2, y + 2)
        st = self.status_text()
        tip = bool(st) and st == self.current_tip() and self.running
        cv.itemconfig(self.ids["status"], text=st, fill=MUTED if tip else WIN_GOLD)

    def flash(self, msg):
        self.flash_msg, self.flash_until = msg, time.time() + 2
        if self.ids.get("flash"):
            self.canvas.itemconfig(self.ids["flash"], text=msg)

    def status_text(self):
        s = self.game
        if s["result"]:
            return f"Num {self.key_for('menu')} twice = menu"
        if time.time() < self.flash_until:
            return self.flash_msg
        if not self.running:
            return f"PAUSED - press Num {self.key_for('pause')} to " + ("start" if s["elapsed"] == 0 else "resume")
        return "" if self.cfg.get("show_notes", True) else self.current_tip()

    def current_tip(self):
        s = self.game
        if s["mode"] == "rush":
            t = s["trio"][s["sel"]] if s["trio"] else {}
        else:
            r, c = s["cursor"]
            t = s["rows"][r][c]
            if t.get("flag") or not (t.get("done") or available(s, r, c)):
                return ""
        return t.get("tip", "")

    # ------------------------------------------------ actions
    def push(self):
        self.history.append(copy.deepcopy({k: v for k, v in self.game.items() if k != "elapsed"}))
        del self.history[:-300]

    def undo(self):
        if not self.history:
            return self.flash("Nothing to undo")
        snap = self.history.pop()
        snap["elapsed"] = self.game["elapsed"]
        if "store" in snap:
            snap["store"] = self.game["store"]          # undo never opens/closes the store
            snap["prompt"] = None
        self.game = snap
        self.after_action()

    def grid_move(self, act):
        s = self.game
        rows = s["rows"]
        r, c = s["cursor"]
        top = 0 if s["mode"] == "bingo" else 1
        if act == "left":
            c = max(0, c - 1)
        elif act == "right":
            c = min(len(rows[r]) - 1, c + 1)
        elif act == "up" and r > top:
            r -= 1
        elif act == "down" and r < len(rows) - 1:
            r += 1
        s["cursor"] = [r, min(c, len(rows[r]) - 1)]

    def grid_done(self):
        s = self.game
        r, c = s["cursor"]
        cell = s["rows"][r][c]
        if cell.get("flag"):
            return
        if s["mode"] == "bingo":
            self.push()
            cell["done"] = not cell["done"]
        else:
            if cell["done"]:
                return self.flash("Already done (Num 0 = undo)")
            if not available(s, r, c):
                return self.flash("Locked")
            self.push()
            cell["done"] = True
        win = check_grid_win(s, self.cfg["bingo_both_diagonals"])
        if win:
            s["win_cells"] = win
            return self.finish("won")
        self.after_action()

    def rush_move(self, act):
        s = self.game
        s["sel"] = max(0, min(2, s["sel"] + (-1 if act == "left" else 1 if act == "right" else 0)))

    def rush_done(self, i):
        s = self.game
        self.push()
        t = s["trio"][i]
        s["sel"] = i
        s["completed"].append(t)
        s["finished"].append(t["key"])
        if len(s["completed"]) >= s["goals"]:
            return self.finish("won")
        draw_trio(s, self.pool, self.cfg)
        self.after_action()

    def rush_skip(self):
        s = self.game
        if s["skips"] == 0:
            return self.flash("No skips left")
        self.push()
        if s["skips"] > 0:
            s["skips"] -= 1
        draw_trio(s, self.pool, self.cfg)
        self.after_action()

    def after_action(self):
        self.save_game()
        self.redraw_game()

    def finish(self, result):
        s = self.game
        s["elapsed"] = self.elapsed()
        self.running = False
        s["result"] = result
        self.record_stats()
        if self.save_path and os.path.exists(self.save_path):
            os.remove(self.save_path)
        self.save_path = None
        self.redraw_game()

    # ------------------------------------------------ save / stats
    def save_game(self):
        s = self.game
        if not s or s["result"] or not self.save_path:
            return
        data = dict(s)
        data["elapsed"] = self.elapsed()
        save_json(self.save_path, data)

    def autosave_loop(self):
        if self.game and self.running:
            self.save_game()
        self.root.after(10000, self.autosave_loop)

    def record_stats(self):
        s = self.game
        stats = load_json(STATS_FILE, [])
        entry = {"date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "mode": s["mode"],
                 "result": s["result"], "time": round(s["elapsed"], 2)}
        if s["mode"] == "rush":
            entry.update(limit=s["limit"] // 60, goals=s["goals"], tasks=len(s["completed"]))
        elif s["mode"] == "dronex":
            entry.update(deck=s["deck_size"], tasks=s["done"], failed=s["failed"], cells=s["cells"])
        else:
            entry.update(size=s["size"], tasks=sum(c.get("done", False) for row in s["rows"] for c in row))
            if s["mode"] != "bingo":
                entry["floor"] = floor_reached(s)
            elif s["result"] == "won":
                entry["lines"] = s.get("lines", 1)
        stats.append(entry)
        save_json(STATS_FILE, stats)

    # ------------------------------------------------ screen building blocks
    def refresh(self):
        if self.current:
            self.current()

    def begin(self, fn):
        """Start drawing a screen: clear, background, reset click areas."""
        self.current = fn
        cv = self.canvas
        for w in self.widgets:
            w.destroy()
        self.widgets = []
        cv.delete("all")
        self.hit, self.ids, self.hover = [], {}, None
        cv.config(cursor="")
        W, H = max(cv.winfo_width(), 300), max(cv.winfo_height(), 300)
        cv.create_image(W / 2, 0, image=self.bg_img, anchor="n")
        return cv, W, H

    def title(self, cv, W, y, text, sub=None):
        cv.create_text(W / 2 + 2, y + 3, text=text, fill="#0d0d0f", font=(SERIF, 38))
        cv.create_text(W / 2, y, text=text, fill=TEXT, font=(SERIF, 38))
        ly = y + 42
        cv.create_line(W / 2 - 165, ly, W / 2 - 12, ly, fill="#3b3f47")
        cv.create_line(W / 2 + 12, ly, W / 2 + 165, ly, fill="#3b3f47")
        cv.create_polygon(W / 2, ly - 5, W / 2 + 5, ly, W / 2, ly + 5, W / 2 - 5, ly, fill=BLUE, outline=BLUE)
        if sub:
            cv.create_text(W / 2, ly + 26, text=spaced(sub), fill=SUB, font=(SANS, 10))
        return ly + 60

    def header(self, cv, W, text, back):
        """Top bar like the MTG stats screen: '◀ Menu' + title."""
        cv.create_rectangle(0, 0, W, 54, fill="#1f2024", outline="")
        cv.create_line(0, 54, W, 54, fill="#2c2e34")
        self.cbutton(cv, 16, 10, 92, 34, "\u25C0 Menu", back, font=(SANS, 11), glow=False, outline="#3b3f47")
        cv.create_text(124, 27, text=text, fill=TEXT, font=(SERIF, 18), anchor="w")

    def cbutton(self, cv, x, y, w, h, text, cmd, font=None, glow=True, outline=BLUE, color=TEXT, img=None, fill=PANEL):
        body = glow_rect(cv, x, y, x + w, y + h, 7, fill=fill, outline=outline, glow=glow)
        if img:
            cv.create_image(x + w / 2, y + 10, image=img, anchor="n")
            cv.create_text(x + w / 2, y + h - 22, text=text, fill=color, font=font or (SERIF, 17))
        else:
            cv.create_text(x + w / 2, y + h / 2, text=text, fill=color, font=font or (SERIF, 17))
        self.hit.append(((x, y, x + w, y + h), cmd, (body, fill)))
        return body

    def menu_buttons(self, cv, W, y, items, w=280, h=56, gap=14):
        for text, cmd, *rest in items:
            img = self.image(rest[0]) if rest and rest[0] else None
            hh = h + img.height() + 6 if img else h
            self.cbutton(cv, W / 2 - w / 2, y, w, hh, text, cmd, img=img)
            y += hh + gap
        return y

    def footer(self, cv, W, H, text, color=MUTED):
        self.ids["flash"] = cv.create_text(W / 2, H - 44, text="", fill=WIN_GOLD, font=(SANS, 12, "bold"))
        cv.create_text(W / 2, H - 18, text=text, fill=color, font=(SANS, 10))

    def image(self, key):
        path = os.path.join(IMG_DIR, key + ".png")
        if not os.path.exists(path):
            return None
        if key not in self.images:
            img = tk.PhotoImage(file=path)
            k = math.ceil(max(img.width() / 240, img.height() / 140, 1))
            self.images[key] = img.subsample(k) if k > 1 else img
        return self.images[key]

    # ------------------------------------------------ menus
    def main_menu(self):
        self.save_game()
        self.game = None
        cv, W, H = self.begin(self.main_menu)
        y = self.title(cv, W, 95, "Game Hub", "STREAM CHALLENGES")
        self.menu_buttons(cv, W, y, [("New game", self.new_game_menu), ("Load game", self.open_load),
                                     ("Stats", self.stats_menu), ("Rulebook", self.open_rulebook),
                                     ("Settings", self.settings_menu),
                                     ("Exit", self.quit)])
        n = len([x for x in os.listdir(SAVE_DIR) if x.endswith(".json")]) if os.path.isdir(SAVE_DIR) else 0
        hk = "global numpad hotkeys ON" if self.hook_ok else "global hotkeys OFF - run install.bat"
        self.footer(cv, W, H, f"{n} saved game{'s' if n != 1 else ''}  \u00b7  {hk}")

    def new_game_menu(self):
        cv, W, H = self.begin(self.new_game_menu)
        y = self.title(cv, W, 95, "New Game", "CHOOSE A GAME")
        self.menu_buttons(cv, W, y, [("Bingos", self.bingos_menu, "bingos"),
                                     ("Dronex", lambda: self.flash("Dronex - coming soon (TBA)"), "dronex"),
                                     ("Back", self.main_menu)])
        self.footer(cv, W, H, "")

    def bingos_menu(self):
        cv, W, H = self.begin(self.bingos_menu)
        y = self.title(cv, W, 95, "Bingos", "CHOOSE A MODE")
        items = [(MODE_INFO[m]["title"].title(), (lambda m=m: self.open_setup(m)), m)
                 for m in ("bingo", "ascend", "summit", "rush")]
        self.menu_buttons(cv, W, y, items + [("Task editor", self.bt_open_editor), ("Back", self.new_game_menu)])
        self.footer(cv, W, H, f"{len(load_tasks())} tasks in banks/tasks.csv")

    def open_setup(self, mode):
        info = MODE_INFO[mode]
        self.opts = {"mode": mode, "banks": {d: True for d in DIFFS}, "tags_off": set()}
        if mode == "rush":
            self.opts.update(time=60, goals=10, skips=3)
        else:
            self.opts["size"] = info["default"]
        self.setup_menu()

    def stepper(self, cv, W, y, label, value_text, dec, inc):
        cv.create_text(W / 2 - 150, y + 22, text=label, fill=MUTED, font=(SANS, 13), anchor="w")
        x0 = W / 2 - 20
        glow_rect(cv, x0, y, x0 + 190, y + 44, 7, glow=False, outline="#3b3f47")
        cv.create_text(x0 + 95, y + 22, text=value_text, fill=TEXT, font=(SANS, 14, "bold"))
        for bx, txt, fn in ((x0, "\u25C0", dec), (x0 + 150, "\u25B6", inc)):
            body = round_rect(cv, bx + 4, y + 4, bx + 36, y + 40, 6, fill=PANEL, outline="")
            cv.create_text(bx + 20, y + 22, text=txt, fill=BLUE, font=(SANS, 12))
            self.hit.append(((bx, y, bx + 40, y + 44), fn, (body, PANEL)))
        return y + 56

    def setup_menu(self):
        o = self.opts
        mode = o["mode"]
        info = MODE_INFO[mode]
        cv, W, H = self.begin(self.setup_menu)
        y = self.title(cv, W, 95, info["title"].title(), "GAME SETUP")

        def change(key, delta, lo, hi):
            def fn():
                o[key] = max(lo, min(hi, o[key] + delta))
                self.setup_menu()
            return fn

        if mode == "rush":
            y = self.stepper(cv, W, y, "Time limit", f"{o['time'] // 60}:{o['time'] % 60:02d} h",
                             change("time", -30, 30, 360), change("time", 30, 30, 360))
            y = self.stepper(cv, W, y, "Goals", str(o["goals"]), change("goals", -1, 1, 99), change("goals", 1, 1, 99))
            y = self.stepper(cv, W, y, "Skips", "unlimited" if o["skips"] > 20 else str(o["skips"]),
                             change("skips", -1, 0, 21), change("skips", 1, 0, 21))
        else:
            lo, hi = info["sizes"][0], info["sizes"][-1]
            y = self.stepper(cv, W, y, "Size", f"{o['size']} x {o['size']}",
                             change("size", -1, lo, hi), change("size", 1, lo, hi))
        cv.create_text(W / 2, y + 16, text=spaced("TASK BANKS"), fill=SUB, font=(SANS, 10))
        y += 34
        bw, gap = 100, 10
        x = W / 2 - (4 * bw + 3 * gap) / 2
        for d, col in DIFFS.items():
            on = o["banks"][d]

            def tog(d=d):
                o["banks"][d] = not o["banks"][d]
                self.setup_menu()
            fill = PANEL if on else PANEL_DARK
            body = glow_rect(cv, x, y, x + bw, y + 38, 7, fill=fill, outline=col if on else "#3b3f47", glow=False,
                             width=2 if on else 1)
            cv.create_text(x + bw / 2, y + 19, text=d.upper(), fill=col if on else "#555a63", font=(SANS, 11, "bold"))
            self.hit.append(((x, y, x + bw, y + 38), tog, (body, fill)))
            x += bw + gap
        y += 54
        tags = all_tags(load_tasks())
        if tags:
            cv.create_text(W / 2, y + 6, text=spaced("TAGS"), fill=SUB, font=(SANS, 10))
            y += 22
            tw, tg = 96, 8
            per = max(1, int((W - 40 + tg) // (tw + tg)))
            for i, tag in enumerate(tags):
                on = tag not in o["tags_off"]
                col, row = i % per, i // per
                n = min(per, len(tags) - row * per)
                x = W / 2 - (n * tw + (n - 1) * tg) / 2 + col * (tw + tg)
                yy = y + row * 40

                def togt(tag=tag):
                    o["tags_off"] ^= {tag}
                    self.setup_menu()
                fill = PANEL if on else PANEL_DARK
                body = glow_rect(cv, x, yy, x + tw, yy + 32, 7, fill=fill, outline=BLUE if on else "#3b3f47", glow=False)
                cv.create_text(x + tw / 2, yy + 16, text=tag.upper(), fill=TEXT if on else "#555a63", font=(SANS, 10, "bold"))
                self.hit.append(((x, yy, x + tw, yy + 32), togt, (body, fill)))
            y += ((len(tags) - 1) // per + 1) * 40
        diffs = [d for d, on in o["banks"].items() if on]
        cv.create_text(W / 2, y + 8, text=f"{len(make_pool(diffs, o['tags_off']))} tasks match", fill=MUTED, font=(SANS, 10))
        y += 26
        self.menu_buttons(cv, W, y, [("Start", self.start_from_setup), ("Back", self.bingos_menu)])
        self.footer(cv, W, H, "")

    def start_from_setup(self):
        o = self.opts
        diffs = [d for d, on in o["banks"].items() if on]
        pool = make_pool(diffs, o["tags_off"])
        if not pool:
            return self.flash("No tasks match - check difficulties / tags or the Task editor")
        if o["mode"] == "rush":
            s = new_rush_game(o["time"], o["goals"], -1 if o["skips"] > 20 else o["skips"], diffs, self.cfg, pool,
                              o["tags_off"])
        else:
            s = new_grid_game(o["mode"], o["size"], diffs, self.cfg, o["tags_off"])
        self.start_game(s, None)

    def open_load(self):
        self.load_sel, self.load_scroll, self.del_armed = None, 0, False
        self.load_menu()

    def load_menu(self):
        cv, W, H = self.begin(self.load_menu)
        y = self.title(cv, W, 95, "Load Game", "SAVED RUNS")
        os.makedirs(SAVE_DIR, exist_ok=True)
        files = sorted([x for x in os.listdir(SAVE_DIR) if x.endswith(".json")], reverse=True)
        rows = max(3, int((H - y - 260) // 48))
        self.load_scroll = min(self.load_scroll, max(0, len(files) - rows))
        lw = min(560, W - 60)
        if not files:
            cv.create_text(W / 2, y + 30, text="No saved games", fill=MUTED, font=(SANS, 13))
        for i, name in enumerate(files[self.load_scroll:self.load_scroll + rows]):
            s = load_json(os.path.join(SAVE_DIR, name), {})
            if s.get("mode") == "dronex":
                desc = f"Dronex  {s['cells']} cells   {s['done'] + s['failed']}/{s['deck_size']} cards"
            elif s.get("mode") == "rush":
                desc = f"Rush  {s['limit'] // 60} min   {len(s['completed'])}/{s['goals']} goals"
            elif s.get("mode"):
                desc = f"{s['mode'].title()}  {s['size']} x {s['size']}"
            else:
                desc = "?"
            stamp = name[-20:-5]
            when = f"{stamp[6:8]}.{stamp[4:6]}.{stamp[:4]} {stamp[9:11]}:{stamp[11:13]}" if len(stamp) == 15 else stamp
            sel = name == self.load_sel
            ry = y + i * 48
            fill = PANEL
            body = glow_rect(cv, W / 2 - lw / 2, ry, W / 2 + lw / 2, ry + 40, 7, fill=fill,
                             outline=BLUE if sel else "#3b3f47", glow=sel)
            cv.create_text(W / 2 - lw / 2 + 16, ry + 20, text=desc, fill=TEXT, font=(SANS, 12, "bold"), anchor="w")
            cv.create_text(W / 2 + lw / 2 - 16, ry + 20, anchor="e", fill=MUTED, font=(SANS, 11),
                           text=f"{when}   {fmt_time(s.get('elapsed', 0))[0]}")

            def pick(name=name):
                self.load_sel, self.del_armed = name, False
                self.load_menu()
            self.hit.append(((W / 2 - lw / 2, ry, W / 2 + lw / 2, ry + 40), pick, (body, fill)))
        y += rows * 48 + 26
        if len(files) > rows:
            cv.create_text(W / 2, y - 14, text="scroll for more", fill=MUTED, font=(SANS, 9))

        def load():
            if self.load_sel:
                self.start_game(load_json(os.path.join(SAVE_DIR, self.load_sel), None),
                                os.path.join(SAVE_DIR, self.load_sel))
            else:
                self.flash("Pick a save first")

        def delete():
            if not self.load_sel:
                return self.flash("Pick a save first")
            if not self.del_armed:
                self.del_armed = True
                self.load_menu()
                return self.flash("Click Delete again to confirm")
            os.remove(os.path.join(SAVE_DIR, self.load_sel))
            self.load_sel, self.del_armed = None, False
            self.load_menu()

        bw = 150
        x = W / 2 - (3 * bw + 24) / 2
        for txt, fn in (("Load", load), ("Delete", delete), ("Back", self.main_menu)):
            self.cbutton(cv, x, y, bw, 50, txt, fn, color=DONE_EDGE if txt == "Delete" and self.del_armed else TEXT)
            x += bw + 12
        self.footer(cv, W, H, "")

    def stats_menu(self):
        cv, W, H = self.begin(self.stats_menu)
        stats = load_json(STATS_FILE, [])
        self.header(cv, W, "Stats", self.main_menu)
        wins_all = sum(1 for x in stats if x["result"] == "won")
        cv.create_text(W - 20, 27, anchor="e", fill=TEXT, font=(SANS, 11),
                       text=f"Runs: {len(stats)}   Wins: {wins_all}")
        modes = ("bingo", "ascend", "summit", "rush", "dronex")
        gap = 14
        per = 5 if W >= 1000 else 3                     # 5 cards in one row, or 3 + 2
        cw = min(190, (W - 40 - (per - 1) * gap) / per)
        y0 = 82
        ch = 186
        for idx, m in enumerate(modes):
            row, col = idx // per, idx % per
            n_in_row = min(per, len(modes) - row * per)
            x = W / 2 - (n_in_row * cw + (n_in_row - 1) * gap) / 2 + col * (cw + gap)
            y = y0 + row * (ch + gap)
            runs = [r for r in stats if r["mode"] == m]
            wins = [r for r in runs if r["result"] == "won"]
            rowsd = [("Played", len(runs)), ("Won", len(wins)),
                     ("Win %", f"{round(100 * len(wins) / len(runs))}%" if runs else "-")]
            if m == "dronex":
                rowsd += [("Cards done", sum(r.get("tasks", 0) for r in runs)),
                          ("Failed", sum(r.get("failed", 0) for r in runs)),
                          ("Best cells", max([r.get("cells", 0) for r in wins] or ["-"]))]
            else:
                rowsd += [("Best", fmt_time(min(r["time"] for r in wins))[0] if wins else "-"),
                          ("Tasks", sum(r.get("tasks", 0) for r in runs))]
                if m in ("ascend", "summit"):
                    rowsd.append(("Best floor", max([r.get("floor", 0) for r in runs] or [0])))
                else:
                    rowsd.append(("Last", runs[-1]["result"] if runs else "-"))
            glow_rect(cv, x, y, x + cw, y + ch, 10, fill=PANEL, glow=False,
                      outline=MODE_COLORS[m] if m == "dronex" else BLUE)
            cv.create_text(x + 14, y + 22, text=MODE_INFO[m]["title"].title(), anchor="w",
                           fill=DX_YELLOW if m == "dronex" else TEXT, font=(SERIF, 14, "bold"))
            cv.create_rectangle(x + cw - 22, y + 17, x + cw - 12, y + 27, fill=MODE_COLORS[m], outline="")
            for i, (k, v) in enumerate(rowsd):
                yy = y + 50 + i * 22
                cv.create_text(x + 14, yy, text=k, anchor="w", fill="#d4d7dc", font=(SANS, 10))
                cv.create_text(x + cw - 14, yy, text=str(v), anchor="e", fill=TEXT, font=(SANS, 10, "bold"))
        y0 = y0 + (math.ceil(len(modes) / per) - 1) * (ch + gap)

        # win % graph (like the MTG one): win % so far after each game, per mode
        gy = y0 + ch + 40
        gw = min(720, W - 120)
        gx = W / 2 - gw / 2 + 20
        gh = max(120, min(200, H - gy - 230))
        lx = W / 2 - 270
        for m in modes:
            cv.create_rectangle(lx, gy - 5, lx + 10, gy + 5, fill=MODE_COLORS[m], outline="")
            cv.create_text(lx + 16, gy, text=MODE_INFO[m]["title"].title(), anchor="w", fill=MODE_COLORS[m],
                           font=(SANS, 10))
            lx += 108
        top = gy + 24
        for pct in (100, 50, 0):
            yy = top + gh * (1 - pct / 100)
            cv.create_line(gx, yy, gx + gw - 40, yy, fill="#2c2e34")
            cv.create_text(gx - 8, yy, text=f"{pct}%", anchor="e", fill=MUTED, font=(SANS, 9))
        most = max([len([r for r in stats if r["mode"] == m]) for m in modes] + [1])
        for m in modes:
            runs = [r for r in stats if r["mode"] == m]
            pts, w = [], 0
            for i, r in enumerate(runs):
                w += r["result"] == "won"
                px = gx + (gw - 40) * (i / max(1, most - 1))
                pts += [px, top + gh * (1 - w / (i + 1))]
            if len(pts) >= 4:
                cv.create_line(*pts, fill=MODE_COLORS[m], width=2)
            elif pts:
                cv.create_oval(pts[0] - 3, pts[1] - 3, pts[0] + 3, pts[1] + 3, fill=MODE_COLORS[m], outline="")
        cv.create_text(gx + (gw - 40) / 2, top + gh + 18, text="games played \u2192 (win % so far)",
                       fill=MUTED, font=(SANS, 9))

        # last runs
        ly = top + gh + 48
        n = max(0, int((H - ly - 10) // 20))
        for i, r in enumerate(stats[::-1][:n]):
            if r["mode"] == "dronex":
                extra = f"{r.get('tasks')}/{r.get('deck')} cards"
            else:
                extra = f"{r['size']}x{r['size']}" if "size" in r else f"{r.get('tasks')}/{r.get('goals')} in {r.get('limit')}m"
            col = MODE_COLORS[r["mode"]] if r["result"] == "won" else MUTED
            cv.create_text(W / 2, ly + i * 20, fill=col, font=(MONO, 10),
                           text=f"{r['date']}  {r['mode'].title():7} {extra:13} {r['result']:5} {fmt_time(r['time'])[0]}")

    # ------------------------------------------------ game screen
    def start_game(self, s, path):
        if not s:
            return
        self.game, self.history, self.running = s, [], False
        self.pool = make_pool(s.get("diffs", []), s.get("tags_off", []))
        if not path:
            stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            path = os.path.join(SAVE_DIR, f"{s['mode']}_{stamp}.json")
        self.save_path = path
        self.save_game()
        self.redraw_game()

    def exit_to_menu(self):
        if self.game and self.running:
            self.game["elapsed"] = self.elapsed()
        self.running = False
        self.main_menu()

    def redraw_game(self):
        s = self.game
        if not s:
            return
        if s["mode"] == "dronex":
            return self.redraw_dronex()
        cv, W, H = self.begin(self.redraw_game)
        hidden = not self.running and not s["result"]

        title = MODE_INFO[s["mode"]]["title"].title()
        title += f"  \u00b7  {s['size']} x {s['size']}" if "size" in s else f"  \u00b7  {s['limit'] // 60} min"
        self.header(cv, W, title, self.exit_to_menu)
        nk = self.key_for("notes")
        notes_on = self.cfg.get("show_notes", True)
        self.cbutton(cv, W - 112, 10, 96, 34, "Notes" + (f" [{nk}]" if nk else ""),
                     self.toggle_notes, font=(SANS, 10, "bold"), glow=False, outline=BLUE if notes_on else "#3b3f47")

        help_h = 20 if self.cfg.get("show_help") else 0
        timer_h = int(min(78, max(40, H * 0.08)))
        bar_h = 44 if s["mode"] != "bingo" else 0
        bx0, by0, bx1 = 14, 68, W - 14
        by1 = H - help_h - 24 - timer_h - bar_h - (10 if bar_h else 0) - 8
        glow_rect(cv, bx0, by0, bx1, by1, 10, fill="#1d1e22", glow=True)

        if s["mode"] == "rush":
            self.draw_rush(bx0 + 12, by0 + 12, bx1 - 12, by1 - 12, hidden)
        elif not notes_on:
            self.draw_grid(bx0 + 8, by0 + 8, bx1 - 8, by1 - 8, hidden)
        else:
            gh = by1 - by0 - 16
            if (bx1 - bx0) - gh >= 300:                     # wide: notes to the right of the grid
                nw = min(460, (bx1 - bx0) - gh - 30)
                gx1 = bx1 - nw - 24
                self.draw_grid(bx0 + 8, by0 + 8, gx1, by1 - 8, hidden)
                self.draw_notes(gx1 + 14, by0 + 14, bx1 - 14, min(by1 - 14, by0 + 14 + max(300, gh * 0.6)), hidden)
            else:                                           # narrow: notes under the grid
                nh = int(max(95, min(210, (by1 - by0) * 0.27)))
                self.draw_grid(bx0 + 8, by0 + 8, bx1 - 8, by1 - nh - 18, hidden)
                self.draw_notes(bx0 + 14, by1 - nh - 10, bx1 - 14, by1 - 12, hidden)

        y = by1 + 12
        if bar_h:
            glow_rect(cv, 14, y, W - 14, y + bar_h, 8, fill=PANEL, glow=False)
            if s["mode"] == "rush":
                sk = "" if s["skips"] < 0 else f"      skips: {s['skips']}"
                txt = f"done: {len(s['completed'])} / {s['goals']}{sk}"
            else:
                txt = f"dr: {floor_reached(s)} \u2191"
            cv.create_text(W / 2, y + bar_h / 2, text=txt, fill=TEXT, font=(SANS, self.fs(15), "bold"))
            y += bar_h

        ty = y + timer_h / 2 + 4
        tf, cf = (MONO, int(timer_h * 0.6), "bold"), (MONO, int(timer_h * 0.34), "bold")
        self.ids["timer_sh"] = cv.create_text(W / 2 - timer_h * 0.35 + 2, ty + 2, text="", fill=GLOW_1, font=tf)
        self.ids["timer"] = cv.create_text(W / 2 - timer_h * 0.35, ty, text="", fill=TEXT, font=tf)
        self.ids["cs_sh"] = cv.create_text(W / 2, ty, text="", fill=GLOW_1, anchor="sw", font=cf)
        self.ids["cs"] = cv.create_text(W / 2, ty, text="", fill=BLUE, anchor="sw", font=cf)
        self.ids["status"] = cv.create_text(W / 2, ty + timer_h / 2 + 11, text="", fill=WIN_GOLD,
                                            font=(SANS, self.fs(11), "bold"))
        if help_h:
            k = ("Num4/6 select  Num5 or 1/2/3 done  Num. skip" if s["mode"] == "rush"
                 else "Num8/2/4/6 move  Num5 done")
            cv.create_text(W / 2, H - 10, fill="#5d636d", font=(SANS, self.fs(9)),
                           text=k + f"  Num0 undo  Num{self.key_for('pause')} pause  Num{self.key_for('menu')} x2 menu")

        cy = (by0 + by1) / 2
        if s["result"]:
            bingo = {1: "Bingo!", 2: "Dual Bingo!", 3: "Triple Bingo!", 4: "Quad Bingo!"}.get(s.get("lines", 1), "Bingo!")
            msg = {"bingo": bingo, "ascend": "Top reached!", "summit": "Summit!"}.get(s["mode"], "All goals done!")
            if s["result"] == "lost":
                msg = "Time's up"
            glow_rect(cv, W / 2 - 220, cy - 48, W / 2 + 220, cy + 48, 12, fill=PANEL, outline=WIN_GOLD)
            cv.create_text(W / 2, cy, text=msg, fill=WIN_GOLD, font=(SERIF, self.fs(34), "bold"))
        elif hidden:
            cv.create_text(W / 2, cy, text="Paused", fill=MUTED, font=(SERIF, self.fs(36)))
        self.update_timer()

    def draw_notes(self, x0, y0, x1, y1, hidden):
        """Panel with the selected task's full name, tags and note (tooltip). Text grows to fill it."""
        cv, s = self.canvas, self.game
        glow_rect(cv, x0, y0, x1, y1, 10, fill="#1d1e22", outline=BLUE, glow=False)
        h = y1 - y0
        compact = h < 170
        if not compact:
            cv.create_text(x0 + 16, y0 + 18, text=spaced("NOTES"), anchor="w", fill=SUB, font=(SANS, 9, "bold"))
        w = x1 - x0 - 32
        if s["mode"] == "rush":
            t = s["trio"][s["sel"]] if s["trio"] and not s["result"] else None
        else:
            r, c = s["cursor"]
            t = s["rows"][r][c]
            if t.get("flag"):
                t = None
            elif not (t.get("done") or available(s, r, c)):
                t = {"text": "Locked tile", "diff": None, "tip": "Unlock it to see the task."}
        if hidden or t is None:
            cv.create_text((x0 + x1) / 2, (y0 + y1) / 2, text="Paused" if hidden else "-", fill=MUTED, font=(SANS, 12))
            return
        col = DIFFS.get(t.get("diff"), TEXT)
        top = y0 + (8 if compact else 30)
        title_h = h * (0.30 if compact else 0.30)
        fit_text(cv, (x0 + x1) / 2, top + title_h / 2, t["text"], col, w, title_h, self.fs(22), 9)
        y = top + title_h + 2
        if t.get("diff"):
            tags = t.get("tags", [])
            info = t["diff"].upper() + ("   " + "  ".join(g.upper() for g in tags) if tags else "")
            tf = max(7, min(self.fs(9), int(h * 0.07)))
            cv.create_text((x0 + x1) / 2, y + tf, text=info, fill=col, font=(SANS, tf, "bold"))
            y += tf * 2 + 4
        cv.create_line(x0 + 16, y, x1 - 16, y, fill="#2c2e34")
        tip = t.get("tip") or "No notes for this task (add a Tooltip in the Task editor)."
        room = y1 - y - 12
        if room > 12:
            fit_text(cv, x0 + 16, y + 6, tip, TEXT if t.get("tip") else MUTED, w, room,
                     self.fs(18), 7, bold=False, anchor="nw")

    def draw_grid(self, x0, y0, x1, y1, hidden):
        cv, s = self.canvas, self.game
        rows = s["rows"]
        R, Wn = len(rows), max(len(r) for r in rows)
        t = min((x1 - x0) / Wn, (y1 - y0) / R)
        ox = x0 + ((x1 - x0) - t * Wn) / 2
        oy = y0 + ((y1 - y0) - t * R) / 2
        g = max(2, t * 0.045)
        win = {tuple(c) for c in s.get("win_cells", [])}
        for r, row in enumerate(rows):
            rx = ox + (Wn - len(row)) * t / 2
            for c, cell in enumerate(row):
                ax, ay = rx + c * t + g, oy + r * t + g
                bx, by = rx + (c + 1) * t - g, oy + (r + 1) * t - g
                cx, cy = (ax + bx) / 2, (ay + by) / 2
                if cell.get("flag"):
                    won = s["result"] == "won"
                    round_rect(cv, ax, ay, bx, by, t * 0.07, fill=FLAG_WON if won else FLAG_BG, outline="#2f5a44")
                    draw_flag(cv, cx, cy, t, WIN_GOLD if won else FLAG_FG)
                    continue
                done, avail = cell["done"], available(s, r, c)
                open_ = done or avail
                fill = DONE if done else (PANEL if open_ else PANEL_DARK)
                outline = WIN_GOLD if (r, c) in win else (BLUE_TILE if open_ else "#2e3a48")
                round_rect(cv, ax, ay, bx, by, t * 0.07, fill=fill, outline=outline,
                           width=3 if (r, c) in win else 1.5)
                if hidden:
                    pass
                elif open_:
                    fit_text(cv, cx, cy, cell["text"], DIFFS.get(cell["diff"], TEXT),
                             (bx - ax) * 0.88, (by - ay) * 0.88, t / 6.5)
                else:
                    draw_lock(cv, cx, cy, t)

                def click(r=r, c=c):
                    self.game["cursor"] = [r, c]
                    self.do_action("done")
                self.hit.append(((ax, ay, bx, by), click, None))
        r, c = s["cursor"]
        if not s["result"]:
            rx = ox + (Wn - len(rows[r])) * t / 2
            ax, ay = rx + c * t + g, oy + r * t + g
            glow_rect(cv, ax - 1, ay - 1, ax + t - 2 * g + 1, ay + t - 2 * g + 1, t * 0.08,
                      fill="", outline=CURSOR, width=max(2.5, t * 0.04))

    def draw_rush(self, x0, y0, x1, y1, hidden):
        cv, s = self.canvas, self.game
        gap = 10
        cw = (x1 - x0 - 2 * gap) / 3
        ch = min(cw, (y1 - y0) * 0.45)
        for i, task in enumerate(s["trio"]):
            ax = x0 + i * (cw + gap)
            sel = i == s["sel"] and not s["result"]
            glow_rect(cv, ax, y0, ax + cw, y0 + ch, 12, fill=PANEL, outline=CURSOR if sel else BLUE_TILE,
                      width=3 if sel else 1.5, glow=sel)
            if not hidden:
                fit_text(cv, ax + cw / 2, y0 + ch / 2, task["text"], DIFFS.get(task["diff"], TEXT),
                         cw * 0.86, ch * 0.86, cw / 7.5)
            cv.create_text(ax + 16, y0 + 16, text=str(i + 1), fill="#4a505a", font=(SANS, self.fs(11), "bold"))

            def click(i=i):
                self.game["sel"] = i
                self.do_action("done")
            self.hit.append(((ax, y0, ax + cw, y0 + ch), click, None))
        sy = y0 + ch + gap
        sk = s["skips"]
        body = glow_rect(cv, x0, sy, x1, sy + 30, 7, fill=PANEL, glow=False,
                         outline="#3b3f47" if sk == 0 else BLUE_TILE)
        cv.create_text((x0 + x1) / 2, sy + 15, text="SKIP" + ("" if sk < 0 else f"  ({sk})"),
                       fill="#555a63" if sk == 0 else TEXT, font=(SANS, self.fs(11), "bold"))
        self.hit.append(((x0, sy, x1, sy + 30), lambda: self.do_action("skip"), (body, PANEL)))
        if self.cfg.get("show_notes", True):
            strip = min(90, (x1 - x0) / 9) + 16 if s["completed"] else 0
            ny1 = min(sy + 44 + 190, y1 - strip - 10)
            if ny1 - (sy + 44) > 80:
                self.draw_notes(x0, sy + 44, x1, ny1, hidden)

        comp = s["completed"]                         # finished tasks strip
        if comp:
            m = min(90, (x1 - x0) / 9)
            yb = y1 - 4
            ay = yb - m / 2
            cv.create_polygon(x0, ay - m * 0.12, x0 + m * 0.35, ay - m * 0.12, x0 + m * 0.35, ay - m * 0.25,
                              x0 + m * 0.6, ay, x0 + m * 0.35, ay + m * 0.25, x0 + m * 0.35, ay + m * 0.12,
                              x0, ay + m * 0.12, fill=BLUE, outline=BLUE)
            cv.create_text(x0 + m * 0.25, ay, text=str(len(comp)), fill="#0d1a26", font=(SANS, int(m / 6), "bold"))
            fit_n = max(1, int((x1 - x0 - m * 0.75) // (m + 6)))
            start = max(0, len(comp) - fit_n)
            for k, task in enumerate(comp[start:]):
                ax = x0 + m * 0.75 + k * (m + 6)
                round_rect(cv, ax, yb - m, ax + m, yb, 6, fill=DONE, outline=BLUE_TILE, width=1.5)
                fit_text(cv, ax + m / 2, yb - m / 2, task["text"], DIFFS.get(task["diff"], TEXT),
                         m * 0.84, m * 0.7, m / 7.5, 5)
                cv.create_text(ax + m - 7, yb - m + 9, text=str(start + k + 1), fill="#ddd",
                               font=(SANS, max(6, int(m / 11)), "bold"))

    def quit(self):
        if self.game and self.running:
            self.game["elapsed"] = self.elapsed()
            self.running = False
        self.save_game()
        try:
            if keyboard and self.hook_ok:
                keyboard.unhook_all()
        except Exception:
            pass
        self.root.destroy()


if __name__ == "__main__":
    os.makedirs(SAVE_DIR, exist_ok=True)
    App().root.mainloop()
