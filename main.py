"""Traffic anomaly detector - no-install version.

Everything here is Python standard library only (tkinter + csv + math).
Nothing to pip install: double-click run.bat and the window opens.

It learns the normal pattern of two traffic measurements (their average,
their spread and how they move together), draws that pattern as an ellipse,
and flags every connection that falls outside it.
"""

import csv
import math
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, "data", "traffic_sample.csv")

PAGE = "#F3F5FA"
CARD = "#FFFFFF"
BORDER = "#E2E7F0"
DIVIDER = "#EDF0F6"
TEXT = "#111827"
DIM = "#5A6B84"
FAINT = "#96A1B5"
ACCENT = "#2B55E8"
FLAG = "#EE6C4D"
NORMAL = "#8FA6CE"
TRACK = "#E6EAF3"
TRACK_SEG = "#EDF1F8"
GRID = "#EDF0F7"

UI = "Segoe UI"
MONO = "Consolas"


def mix(color, base="#FFFFFF", weight=0.1):
    """Blend color into base; weight is how much of color ends up in the result."""
    c = color.lstrip("#")
    b = base.lstrip("#")
    out = []
    for i in (0, 2, 4):
        cv = int(c[i:i + 2], 16)
        bv = int(b[i:i + 2], 16)
        out.append(int(round(bv + (cv - bv) * weight)))
    return "#%02X%02X%02X" % tuple(out)


# --------------------------------------------------------------------------
# data
# --------------------------------------------------------------------------

def to_float(text):
    try:
        return float(str(text).strip())
    except (TypeError, ValueError):
        return None


def read_table(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.reader(handle) if any(cell.strip() for cell in row)]
    if not rows:
        raise ValueError("the file is empty")
    header = [cell.strip() for cell in rows[0]]
    body = [row for row in rows[1:] if len(row) >= len(header)]
    return header, body


def column_kinds(header, body):
    numeric, other = [], []
    for j in range(len(header)):
        values = [row[j].strip() for row in body if row[j].strip()]
        if not values:
            continue
        good = sum(1 for v in values if to_float(v) is not None)
        if good >= 0.95 * len(values) and len(set(values)) > 12:
            numeric.append(j)
        elif len(set(values)) > 1:
            other.append(j)
    return numeric, other


def load_data(path):
    header, body = read_table(path)
    numeric, other = column_kinds(header, body)
    if len(numeric) < 2:
        raise ValueError("need at least two numeric columns")

    label_idx = other[0] if other else None
    features = [j for j in numeric if j != label_idx]

    raw, labels = [], []
    for row in body:
        values = []
        ok = True
        for j in features:
            value = to_float(row[j])
            if value is None:
                ok = False
                break
            values.append(value)
        if not ok:
            continue
        raw.append(values)
        labels.append(row[label_idx].strip() if label_idx is not None else "")

    if len(raw) < 10:
        raise ValueError("not enough complete rows")

    is_attack = [False] * len(raw)
    has_labels = label_idx is not None
    if has_labels:
        seen = []
        for name in labels:
            if name and name not in seen:
                seen.append(name)
        normal_name = None
        for name in seen:
            if name.lower() in ("normal", "benign", "good", "clean", "0"):
                normal_name = name
                break
        if normal_name is None:
            counts = {name: labels.count(name) for name in seen}
            normal_name = max(counts, key=counts.get) if counts else ""
        is_attack = [name != normal_name for name in labels]

    # pick the two columns that separate the groups best
    pairs = []
    for a in range(len(features)):
        for b in range(a + 1, len(features)):
            normal = [r[a] for r, atk in zip(raw, is_attack) if not atk]
            attack = [r[a] for r, atk in zip(raw, is_attack) if atk]
            if not normal or not attack:
                pairs.append((0.0, a, b))
                continue
            score = 0.0
            for col in (a, b):
                n = [r[col] for r, atk in zip(raw, is_attack) if not atk]
                q = [r[col] for r, atk in zip(raw, is_attack) if atk]
                mn = sum(n) / len(n)
                mq = sum(q) / len(q)
                vn = sum((v - mn) ** 2 for v in n) / max(len(n) - 1, 1)
                vq = sum((v - mq) ** 2 for v in q) / max(len(q) - 1, 1)
                score += (mn - mq) ** 2 / (vn + vq + 1e-9)
            pairs.append((score, a, b))
    pairs.sort(reverse=True)
    _score, a, b = pairs[0]
    a, b = min(a, b), max(a, b)

    X = [(r[a], r[b]) for r in raw]
    names = [header[features[a]], header[features[b]]]
    return {
        "X": X,
        "attack": is_attack,
        "names": names,
        "label_name": header[label_idx] if has_labels else "",
        "has_labels": has_labels,
        "source": os.path.basename(path),
        "numeric_names": [header[j] for j in features],
        "label_names": [header[j] for j in (other if other else [len(header) - 1])],
    }


def fit(X, independent):
    n = len(X)
    mx = sum(p[0] for p in X) / n
    my = sum(p[1] for p in X) / n
    cxx = sum((p[0] - mx) ** 2 for p in X) / max(n - 1, 1)
    cyy = sum((p[1] - my) ** 2 for p in X) / max(n - 1, 1)
    cxy = sum((p[0] - mx) * (p[1] - my) for p in X) / max(n - 1, 1)
    if independent:
        cxy = 0.0
    return (mx, my), (max(cxx, 1e-12), cxy, max(cyy, 1e-12))


def distance(point, mu, cov):
    cxx, cxy, cyy = cov
    det = cxx * cyy - cxy * cxy
    if det <= 1e-15:
        det = 1e-15
    dx = point[0] - mu[0]
    dy = point[1] - mu[1]
    ixx, ixy, iyy = cyy / det, -cxy / det, cxx / det
    quad = ixx * dx * dx + 2 * ixy * dx * dy + iyy * dy * dy
    return math.sqrt(max(quad, 0.0))


def ellipse(mu, cov, level, steps=90):
    cxx, cxy, cyy = cov
    l00 = math.sqrt(max(cxx, 1e-12))
    l10 = cxy / l00
    l11 = math.sqrt(max(cyy - l10 * l10, 1e-12))
    points = []
    for i in range(steps + 1):
        angle = 2.0 * math.pi * i / steps
        x = l00 * math.cos(angle)
        y = l10 * math.cos(angle) + l11 * math.sin(angle)
        points.append((mu[0] + level * x, mu[1] + level * y))
    return points


def normal_curve(mean, variance, lo, hi, steps=140):
    sd = math.sqrt(max(variance, 1e-12))
    out = []
    for i in range(steps + 1):
        value = lo + (hi - lo) * i / steps
        density = math.exp(-0.5 * ((value - mean) / sd) ** 2) / (sd * math.sqrt(2 * math.pi))
        out.append((value, density))
    return out


# --------------------------------------------------------------------------
# small widgets
# --------------------------------------------------------------------------

class Card(tk.Frame):
    def __init__(self, parent, title=None):
        super().__init__(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        self.inner = tk.Frame(self, bg=CARD)
        self.inner.pack(fill="both", expand=True, padx=14, pady=12)
        if title:
            tk.Label(self.inner, text=title.upper(), bg=CARD, fg=FAINT,
                     font=(UI, 7, "bold"), anchor="w").pack(fill="x", pady=(0, 8))


class Slider(tk.Canvas):
    """Flat slider drawn by hand: filled track and a ringed handle."""

    def __init__(self, parent, command):
        super().__init__(parent, height=22, bg=CARD, highlightthickness=0, bd=0)
        self.command = command
        self.value = 0.5
        self.bind("<Button-1>", self._set)
        self.bind("<B1-Motion>", self._set)
        self.bind("<Configure>", lambda _e: self.draw())

    def _set(self, event):
        width = max(self.winfo_width() - 18, 1)
        self.value = min(max((event.x - 9) / width, 0.0), 1.0)
        self.draw()
        self.command(self.value)

    def set(self, value):
        self.value = min(max(value, 0.0), 1.0)
        self.draw()
        self.command(self.value)

    def draw(self):
        self.delete("all")
        width = self.winfo_width()
        if width < 20:
            return
        left, right = 9, width - 9
        mid = 11
        self.create_line(left, mid, right, mid, fill=TRACK, width=4, capstyle="round")
        handle = left + (right - left) * self.value
        self.create_line(left, mid, handle, mid, fill=ACCENT, width=4, capstyle="round")
        self.create_oval(handle - 7, mid - 7, handle + 7, mid + 7, fill=CARD, outline=ACCENT, width=2)
        self.create_oval(handle - 2, mid - 2, handle + 2, mid + 2, fill=ACCENT, outline=ACCENT)


class Switch(tk.Frame):
    """Two exclusive options in one rounded track."""

    def __init__(self, parent, options, command):
        super().__init__(parent, bg=TRACK_SEG, padx=3, pady=3)
        self.command = command
        self.index = 1
        self.labels = []
        for i, text in enumerate(options):
            label = tk.Label(self, text=text, font=(UI, 9), padx=10, pady=4, cursor="hand2")
            label.bind("<Button-1>", lambda _e, i=i: self.select(i))
            label.pack(side="left")
            self.labels.append(label)
        self.paint()

    def select(self, index):
        if index == self.index:
            return
        self.index = index
        self.paint()
        self.command(index)

    def paint(self):
        for i, label in enumerate(self.labels):
            if i == self.index:
                label.configure(bg=CARD, fg=ACCENT)
            else:
                label.configure(bg=TRACK_SEG, fg=DIM)


class FlatButton(tk.Label):
    def __init__(self, parent, text, command, primary=True):
        bg = ACCENT if primary else CARD
        fg = "#FFFFFF" if primary else TEXT
        super().__init__(parent, text=text, bg=bg, fg=fg, font=(UI, 9, "bold" if primary else "normal"),
                         padx=12, pady=7, cursor="hand2",
                         highlightthickness=0 if primary else 1,
                         highlightbackground=BORDER)
        self.primary = primary
        self.command = command
        self.bind("<Button-1>", lambda _e: self.command())
        self.bind("<Enter>", lambda _e: self.configure(bg=mix(ACCENT, "#000000", 0.12) if self.primary else "#F6F8FD"))
        self.bind("<Leave>", lambda _e: self.configure(bg=ACCENT if self.primary else CARD))


# --------------------------------------------------------------------------
# the app
# --------------------------------------------------------------------------

class App:
    def __init__(self, root):
        self.root = root
        self.data = None
        self.mu = (0.0, 0.0)
        self.cov = (1.0, 0.0, 1.0)
        self.threshold = 2.2
        self.independent = False
        self.selected = 0
        self.distances = []
        self.point_items = []
        self.flagged_state = []
        self.region_items = []
        self.outline_item = None
        self.plot_box = (0, 0, 1, 1)
        self.path = None
        self._job = None

        root.title("Traffic anomaly detector")
        root.configure(bg=PAGE)
        root.geometry("1400x900")
        root.minsize(1120, 720)
        self.build()
        self.load(SAMPLE)

    # ---------------------------------------------------------------- layout
    def build(self):
        header = tk.Frame(self.root, bg=CARD, height=62)
        header.pack(fill="x")
        header.pack_propagate(False)
        left = tk.Frame(header, bg=CARD)
        left.pack(side="left", padx=20)
        tk.Label(left, text="Traffic anomaly detector", bg=CARD, fg=TEXT,
                 font=(UI, 15, "bold"), anchor="w").pack(anchor="w", pady=(10, 0))
        tk.Label(left, text="learns what normal traffic looks like, then flags any connection that sits too far from it",
                 bg=CARD, fg=DIM, font=(UI, 9), anchor="w").pack(anchor="w")
        self.chip = tk.Label(header, text="", bg=PAGE, fg=DIM, font=(UI, 8, "bold"), padx=10, pady=4)
        self.chip.pack(side="right", padx=20)
        tk.Frame(self.root, bg=BORDER, height=1).pack(fill="x")

        body = tk.Frame(self.root, bg=PAGE)
        body.pack(fill="both", expand=True, padx=16, pady=14)

        left_col = tk.Frame(body, bg=PAGE, width=268)
        left_col.pack(side="left", fill="y")
        left_col.pack_propagate(False)

        right_col = tk.Frame(body, bg=PAGE, width=336)
        right_col.pack(side="right", fill="y")
        right_col.pack_propagate(False)

        centre = tk.Frame(body, bg=PAGE)
        centre.pack(side="left", fill="both", expand=True, padx=14)

        self.build_left(left_col)
        self.build_centre(centre)
        self.build_right(right_col)

    def build_left(self, parent):
        card = Card(parent, "data")
        card.pack(fill="x")
        self.file_label = tk.Label(card.inner, text="", bg=CARD, fg=DIM, font=(UI, 8), anchor="w")
        self.file_label.pack(fill="x", pady=(0, 6))

        self.combo_x = self.combo(card.inner, "measurement 1")
        self.combo_y = self.combo(card.inner, "measurement 2")
        self.combo_label = self.combo(card.inner, "what it really was")

        row = tk.Frame(card.inner, bg=CARD)
        row.pack(fill="x", pady=(8, 0))
        FlatButton(row, "Fit profile", self.refit).pack(side="left", fill="x", expand=True)
        FlatButton(row, "Load CSV", self.choose_file, primary=False).pack(side="left", fill="x",
                                                                          expand=True, padx=(6, 0))

        profile = Card(parent, "normal profile")
        profile.pack(fill="x", pady=(12, 0))
        self.profile_labels = []
        for _ in range(2):
            name = tk.Label(profile.inner, text="", bg=CARD, fg=TEXT, font=(UI, 9, "bold"), anchor="w")
            name.pack(fill="x")
            detail = tk.Label(profile.inner, text="", bg=CARD, fg=DIM, font=(MONO, 8), anchor="w")
            detail.pack(fill="x", pady=(0, 6))
            self.profile_labels.append((name, detail))
        tk.Frame(profile.inner, bg=DIVIDER, height=1).pack(fill="x", pady=(2, 6))
        self.link_label = tk.Label(profile.inner, text="", bg=CARD, fg=DIM, font=(UI, 8),
                                   anchor="w", justify="left", wraplength=222)
        self.link_label.pack(fill="x")
        self.fit_note = tk.Label(profile.inner, text="", bg=CARD, fg=FAINT, font=(UI, 8),
                                 anchor="w", justify="left", wraplength=222)
        self.fit_note.pack(fill="x", pady=(4, 0))

        help_card = Card(parent, "how to read it")
        help_card.pack(fill="x", pady=(12, 0))
        tk.Label(help_card.inner,
                 text="Blue points are the normal traffic the profile was learned from. "
                      "The blue ring is the normal region: anything outside it is flagged "
                      "in orange. The curves on the edges are the normal curve of each "
                      "measurement, and the orange tails are where a connection counts as "
                      "too far out.",
                 bg=CARD, fg=DIM, font=(UI, 8), justify="left", wraplength=222,
                 anchor="w").pack(fill="x")

    def combo(self, parent, caption):
        tk.Label(parent, text=caption, bg=CARD, fg=FAINT, font=(UI, 8), anchor="w").pack(fill="x")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Pick.TCombobox", fieldbackground=CARD, background=CARD, foreground=TEXT,
                        bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                        arrowcolor=FAINT, padding=4, relief="flat")
        style.map("Pick.TCombobox",
                  fieldbackground=[("readonly", CARD), ("!readonly", CARD)],
                  background=[("readonly", CARD), ("active", CARD), ("!readonly", CARD)],
                  foreground=[("readonly", TEXT), ("!readonly", TEXT)],
                  selectbackground=[("readonly", CARD)],
                  selectforeground=[("readonly", TEXT)],
                  bordercolor=[("focus", BORDER), ("!focus", BORDER)],
                  lightcolor=[("!focus", BORDER)], darkcolor=[("!focus", BORDER)],
                  arrowcolor=[("!disabled", FAINT)])
        style.layout("Pick.TCombobox", [
            ("Combobox.border", {"children": [
                ("Combobox.padding", {"children": [
                    ("Combobox.textarea", {"sticky": "nswe"})], "sticky": "nswe"})],
                "sticky": "nswe"})])
        box = ttk.Combobox(parent, style="Pick.TCombobox", state="readonly", font=(UI, 8))
        box.pack(fill="x", pady=(1, 6))
        box.bind("<<ComboboxSelected>>", lambda _e: self.on_columns())
        return box

    def build_centre(self, parent):
        bar = tk.Frame(parent, bg=PAGE)
        bar.pack(fill="x", pady=(0, 8))

        left = tk.Frame(bar, bg=PAGE)
        left.pack(side="left", fill="x", expand=True)
        head = tk.Frame(left, bg=PAGE)
        head.pack(fill="x")
        tk.Label(head, text="SENSITIVITY  ·  how far out still counts as normal", bg=PAGE,
                 fg=FAINT, font=(UI, 7, "bold")).pack(side="left")
        self.count_chip = tk.Label(head, text="", bg=mix(FLAG, "#FFFFFF", 0.12), fg=FLAG,
                                   font=(UI, 8, "bold"), padx=8, pady=2)
        self.count_chip.pack(side="left", padx=(12, 0))
        self.thr_label = tk.Label(head, text="2.20σ", bg=PAGE, fg=ACCENT, font=(MONO, 9, "bold"))
        self.thr_label.pack(side="right")
        self.slider = Slider(left, self.on_slider)
        self.slider.pack(fill="x", pady=(4, 0))

        right = tk.Frame(bar, bg=PAGE)
        right.pack(side="right", padx=(22, 0))
        tk.Label(right, text="SPREAD", bg=PAGE, fg=FAINT, font=(UI, 7, "bold")).pack(anchor="w")
        self.switch = Switch(right, ["Independent", "Linked"], self.on_switch)
        self.switch.pack(pady=(4, 0))

        self.canvas = tk.Canvas(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1,
                                bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<Configure>", self.on_resize)

        self.hint = tk.Label(parent, text="", bg=PAGE, fg=FAINT, font=(UI, 8), anchor="w")
        self.hint.pack(fill="x", pady=(6, 0))

    def build_right(self, parent):
        card = Card(parent, "selected connection")
        card.pack(fill="x")
        head = tk.Frame(card.inner, bg=CARD)
        head.pack(fill="x")
        self.sel_id = tk.Label(head, text="", bg=CARD, fg=DIM, font=(MONO, 8))
        self.sel_id.pack(side="left")
        self.sel_chip = tk.Label(head, text="", bg=CARD, fg=DIM, font=(UI, 8, "bold"), padx=8, pady=2)
        self.sel_chip.pack(side="right")
        self.sel_values = tk.Label(card.inner, text="", bg=CARD, fg=TEXT, font=(MONO, 8),
                                   justify="left", anchor="w")
        self.sel_values.pack(fill="x", pady=(8, 4))
        self.sel_distance = tk.Label(card.inner, text="", bg=CARD, fg=TEXT, font=(UI, 17, "bold"),
                                     anchor="w")
        self.sel_distance.pack(fill="x")
        self.sel_reason = tk.Label(card.inner, text="", bg=CARD, fg=DIM, font=(UI, 8),
                                   justify="left", wraplength=286, anchor="w")
        self.sel_reason.pack(fill="x", pady=(4, 0))

        result = Card(parent, "result")
        result.pack(fill="x", pady=(12, 0))
        top = tk.Frame(result.inner, bg=CARD)
        top.pack(fill="x")
        self.flag_big = tk.Label(top, text="", bg=CARD, fg=TEXT, font=(UI, 22, "bold"))
        self.flag_big.pack(side="left")
        sub = tk.Frame(top, bg=CARD)
        sub.pack(side="left", padx=(10, 0))
        tk.Label(sub, text="connections flagged", bg=CARD, fg=DIM, font=(UI, 8)).pack(anchor="w")
        self.flag_total = tk.Label(sub, text="", bg=CARD, fg=FAINT, font=(UI, 8))
        self.flag_total.pack(anchor="w")

        self.rates = tk.Label(result.inner, text="", bg=CARD, fg=DIM, font=(UI, 8),
                              justify="left", wraplength=286, anchor="w")
        self.rates.pack(fill="x", pady=(8, 8))

        self.table = tk.Frame(result.inner, bg=CARD)
        self.table.pack(fill="x")
        self.table_cells = {}
        headers = ["", "marked normal", "marked flagged"]
        for col, text in enumerate(headers):
            tk.Label(self.table, text=text, bg=CARD, fg=FAINT, font=(UI, 7, "bold")).grid(
                row=0, column=col, padx=2, pady=2, sticky="nsew")
        rows = ["actually normal", "actually attack"]
        for row, text in enumerate(rows, start=1):
            tk.Label(self.table, text=text, bg=CARD, fg=FAINT, font=(UI, 7, "bold")).grid(
                row=row, column=0, padx=2, pady=2, sticky="e")
        for row in (1, 2):
            for col in (1, 2):
                cell = tk.Label(self.table, text="0", bg=PAGE, fg=FAINT, font=(MONO, 9, "bold"),
                                padx=6, pady=5)
                cell.grid(row=row, column=col, padx=2, pady=2, sticky="nsew")
                self.table_cells[(row, col)] = cell
        for col in range(3):
            self.table.grid_columnconfigure(col, weight=1)

        tk.Label(result.inner, text="rows: what it really was  ·  columns: what the app marked",
                 bg=CARD, fg=FAINT, font=(UI, 7), anchor="w").pack(fill="x", pady=(6, 4))
        self.compare = tk.Label(result.inner, text="", bg=CARD, fg=DIM, font=(UI, 8),
                                justify="left", wraplength=286, anchor="w")
        self.compare.pack(fill="x")

    # ---------------------------------------------------------------- data
    def load(self, path):
        try:
            data = load_data(path)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Traffic anomaly detector", "Could not read that file:\n%s" % exc)
            return
        self.data = data
        self.path = path
        self.file_label.configure(text=os.path.basename(path))
        names = data["numeric_names"]
        for box, values, current in (
            (self.combo_x, names, data["names"][0]),
            (self.combo_y, names, data["names"][1]),
            (self.combo_label, data["label_names"], data["label_name"]),
        ):
            box.configure(values=values)
            if current in values:
                box.set(current)
            elif values:
                box.set(values[0])
        self.selected = self.first_outlier()
        self.refit(full=True)

    def first_outlier(self):
        normal = [p for p, atk in zip(self.data["X"], self.data["attack"]) if not atk] or self.data["X"]
        mu, cov = fit(normal, self.independent)
        dist = [distance(p, mu, cov) for p in self.data["X"]]
        flagged = [i for i, (d, atk) in enumerate(zip(dist, self.data["attack"]))
                   if d > self.threshold and atk]
        if not flagged:
            return max(range(len(dist)), key=lambda i: dist[i])
        flagged.sort(key=lambda i: dist[i])
        return flagged[len(flagged) // 2]

    def on_columns(self):
        if not self.data:
            return
        fx, fy = self.combo_x.get(), self.combo_y.get()
        if fx == fy:
            return
        # rebuild the dataset with the chosen columns by reloading the file
        header, body = read_table(self.path)
        numeric, other = column_kinds(header, body)
        ix, iy = header.index(fx), header.index(fy)
        label_name = self.combo_label.get()
        label_idx = header.index(label_name) if label_name in header else (other[0] if other else None)
        X, labels = [], []
        for row in body:
            a, b = to_float(row[ix]), to_float(row[iy])
            if a is None or b is None:
                continue
            X.append((a, b))
            labels.append(row[label_idx].strip() if label_idx is not None else "")
        is_attack = [False] * len(X)
        if label_idx is not None and labels:
            seen = []
            for name in labels:
                if name and name not in seen:
                    seen.append(name)
            normal_name = next((n for n in seen if n.lower() in
                                ("normal", "benign", "good", "clean", "0")), None)
            if normal_name is None:
                counts = {name: labels.count(name) for name in seen}
                normal_name = max(counts, key=counts.get) if counts else ""
            is_attack = [name != normal_name for name in labels]
        self.data.update({"X": X, "attack": is_attack, "names": [fx, fy], "label_name": label_name or "",
                          "has_labels": label_idx is not None})
        self.selected = self.first_outlier()
        self.refit(full=True)

    def choose_file(self):
        path = filedialog.askopenfilename(title="Open a traffic CSV",
                                          filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if path:
            self.load(path)

    def refit(self, full=False):
        if not self.data:
            return
        normal = [p for p, atk in zip(self.data["X"], self.data["attack"]) if not atk] or self.data["X"]
        self.mu, self.cov = fit(normal, self.independent)
        self.distances = [distance(p, self.mu, self.cov) for p in self.data["X"]]
        self.update_profile()
        if full or not self.point_items:
            self.draw_plot()
        else:
            self.update_region()
            self.recolour()
        self.update_counts()
        self.update_selection()
        self.chip.configure(text="%s · %s connections · %s attacks" % (
            self.data["source"], format(len(self.data["X"]), ","), format(sum(self.data["attack"]), ",")))
        self.hint.configure(text="%s against %s · click any point to see why it was flagged" % (
            self.data["names"][0].replace("_", " "), self.data["names"][1].replace("_", " ")))
        for (name, detail), index in zip(self.profile_labels, (0, 1)):
            name.configure(text=self.data["names"][index].replace("_", " "))

    def update_profile(self):
        sd_x = math.sqrt(max(self.cov[0], 1e-12))
        sd_y = math.sqrt(max(self.cov[2], 1e-12))
        for (name, detail), value, sd in zip(self.profile_labels, self.mu, (sd_x, sd_y)):
            detail.configure(text="average %.2f   spread ±%.2f" % (value, sd))
        cxy = self.cov[1]
        rho = cxy / (sd_x * sd_y) if sd_x and sd_y else 0.0
        if abs(rho) < 0.08:
            text = "Together: the two measurements move independently."
        elif rho > 0:
            text = "Together: when one goes up the other usually goes up too (%+.2f)." % rho
        else:
            text = "Together: when one goes up the other usually goes down (%+.2f)." % rho
        self.link_label.configure(text=text)
        n_normal = sum(1 for atk in self.data["attack"] if not atk)
        self.fit_note.configure(text="learned from %s normal connections" % format(n_normal, ","))

    # ---------------------------------------------------------------- plot
    def on_resize(self, _event=None):
        if self._job:
            self.root.after_cancel(self._job)
        self._job = self.root.after(120, self.draw_plot)

    def limits(self):
        X = self.data["X"]
        xs = [p[0] for p in X]
        ys = [p[1] for p in X]
        lo_x, hi_x = min(xs), max(xs)
        lo_y, hi_y = min(ys), max(ys)
        reach_x = self.threshold * math.sqrt(max(self.cov[0], 1e-12)) * 1.18
        reach_y = self.threshold * math.sqrt(max(self.cov[2], 1e-12)) * 1.18
        lo_x, hi_x = min(lo_x, self.mu[0] - reach_x), max(hi_x, self.mu[0] + reach_x)
        lo_y, hi_y = min(lo_y, self.mu[1] - reach_y), max(hi_y, self.mu[1] + reach_y)
        pad_x = (hi_x - lo_x) * 0.05 or 1.0
        pad_y = (hi_y - lo_y) * 0.05 or 1.0
        return lo_x - pad_x, hi_x + pad_x, lo_y - pad_y, hi_y + pad_y

    def draw_plot(self):
        canvas = self.canvas
        canvas.delete("all")
        self.point_items = []
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 100 or height < 100 or not self.data:
            return
        self.pad = {"l": 62, "r": 74, "t": 78, "b": 44}
        self.xlo, self.xhi, self.ylo, self.yhi = self.limits()
        self.width, self.height = width, height

        plot = (self.pad["l"], self.pad["t"], width - self.pad["r"], height - self.pad["b"])
        self.plot_box = plot
        canvas.create_rectangle(*plot, fill=CARD, outline="")

        self.draw_axes()
        self.draw_marginals()

        self.draw_region()
        self.draw_points()
        self.draw_average()
        self.draw_selection()

    def draw_axes(self):
        canvas = self.canvas
        left, top, right, bottom = self.plot_box
        for i in range(5):
            fx = i / 4.0
            gx = left + (right - left) * fx
            value = self.xlo + (self.xhi - self.xlo) * fx
            canvas.create_line(gx, top, gx, bottom, fill=GRID)
            canvas.create_text(gx, bottom + 14, text="%.1f" % value, fill=FAINT, font=(UI, 7))
            gy = bottom - (bottom - top) * fx
            value = self.ylo + (self.yhi - self.ylo) * fx
            canvas.create_line(left, gy, right, gy, fill=GRID)
            canvas.create_text(left - 8, gy, text="%.1f" % value, fill=FAINT, font=(UI, 7),
                               anchor="e")
        canvas.create_rectangle(left, top, right, bottom, outline=BORDER)
        canvas.create_text((left + right) / 2, bottom + 30,
                           text=self.data["names"][0].replace("_", " "), fill=DIM, font=(UI, 8))
        canvas.create_text(14, (top + bottom) / 2, text=self.data["names"][1].replace("_", " "),
                           fill=DIM, font=(UI, 8), angle=90)

    def draw_marginals(self):
        canvas = self.canvas
        left, top, right, bottom = self.plot_box
        var_x = max(self.cov[0], 1e-12)
        var_y = max(self.cov[2], 1e-12)
        curve_x = normal_curve(self.mu[0], var_x, self.xlo, self.xhi)
        curve_y = normal_curve(self.mu[1], var_y, self.ylo, self.yhi)
        peak_x = max(d for _v, d in curve_x) or 1.0
        peak_y = max(d for _v, d in curve_y) or 1.0
        strip = top - 16

        def px(x):
            return left + (x - self.xlo) / (self.xhi - self.xlo) * (right - left)

        def py(y):
            return bottom - (y - self.ylo) / (self.yhi - self.ylo) * (bottom - top)

        points = [(px(v), strip - (d / peak_x) * (strip - 10)) for v, d in curve_x]
        canvas.create_polygon(points + [(right, strip), (left, strip)],
                              fill=mix(ACCENT, CARD, 0.10), outline="")
        sd_x = math.sqrt(var_x)
        for sign in (-1, 1):
            edge = self.mu[0] + sign * self.threshold * sd_x
            tail = [(x, y) for x, y in points if (x > px(edge) if sign > 0 else x < px(edge))]
            if len(tail) > 1:
                base = strip
                canvas.create_polygon(tail + [(tail[-1][0], base), (tail[0][0], base)],
                                      fill=mix(FLAG, CARD, 0.16), outline="")
        canvas.create_line(points, fill=ACCENT, width=2, smooth=True)
        canvas.create_text(left + 4, strip - (strip - 10) - 2,
                           text="normal curve of " + self.data["names"][0].replace("_", " "),
                           fill=FAINT, font=(UI, 7), anchor="w")

        strip_r = right + 12
        points = [(strip_r + (d / peak_y) * (self.pad["r"] - 20), py(v)) for v, d in curve_y]
        canvas.create_polygon(points + [(strip_r, bottom), (strip_r, top)],
                              fill=mix(ACCENT, CARD, 0.10), outline="")
        sd_y = math.sqrt(var_y)
        for sign in (-1, 1):
            edge = self.mu[1] + sign * self.threshold * sd_y
            tail = [(x, y) for x, y in points if (y < py(edge) if sign > 0 else y > py(edge))]
            if len(tail) > 1:
                canvas.create_polygon(tail + [(strip_r, tail[-1][1]), (strip_r, tail[0][1])],
                                      fill=mix(FLAG, CARD, 0.16), outline="")
        canvas.create_line(points, fill=ACCENT, width=2, smooth=True)

    def ellipse_coords(self, level):
        coords = []
        for x, y in ellipse(self.mu, self.cov, level):
            coords.extend(self.to_px(x, y))
        return coords

    def to_px(self, x, y):
        left, top, right, bottom = self.plot_box
        px = left + (x - self.xlo) / (self.xhi - self.xlo) * (right - left)
        py = bottom - (y - self.ylo) / (self.yhi - self.ylo) * (bottom - top)
        return px, py

    def draw_points(self):
        canvas = self.canvas
        self.point_items = []
        self.flagged_state = []
        for point, dist in zip(self.data["X"], self.distances):
            px, py = self.to_px(*point)
            flagged = dist > self.threshold
            radius = 2.4 if flagged else 1.9
            item = canvas.create_oval(px - radius, py - radius, px + radius, py + radius,
                                      fill=FLAG if flagged else NORMAL, outline="", tags="points")
            self.point_items.append(item)
            self.flagged_state.append(flagged)

    def draw_average(self):
        if self.plot_box[2] - self.plot_box[0] < 10:
            return
        self.canvas.delete("avg")
        px, py = self.to_px(*self.mu)
        self.canvas.create_oval(px - 4, py - 4, px + 4, py + 4, fill=CARD, outline=ACCENT, width=2,
                                tags="avg")
        self.canvas.create_text(px, py + 13, text="average", fill=ACCENT, font=(UI, 7, "bold"),
                                tags="avg")

    def draw_selection(self):
        canvas = self.canvas
        canvas.delete("sel")
        if self.plot_box[2] - self.plot_box[0] < 10:
            return
        point = self.data["X"][self.selected]
        px, py = self.to_px(*point)
        left, top, right, bottom = self.plot_box
        canvas.create_line(px, top, px, bottom, fill="#C9D2E2", dash=(4, 4), tags="sel")
        canvas.create_line(left, py, right, py, fill="#C9D2E2", dash=(4, 4), tags="sel")
        canvas.create_oval(px - 8, py - 8, px + 8, py + 8, outline="#FFFFFF", width=3, tags="sel")
        canvas.create_oval(px - 7, py - 7, px + 7, py + 7, outline=TEXT, width=1, tags="sel")
        label_x, label_y = px + 12, py - 12
        if label_x > right - 96:
            label_x = px - 12
        text = canvas.create_text(label_x, label_y, text="this connection", fill=TEXT,
                                  font=(UI, 7, "bold"), anchor="w" if label_x > px else "e", tags="sel")
        box = canvas.bbox(text)
        rect = canvas.create_rectangle(box[0] - 3, box[1] - 2, box[2] + 3, box[3] + 2,
                                       fill=CARD, outline=BORDER, tags="sel")
        canvas.tag_lower(rect, text)

    def draw_region(self):
        canvas = self.canvas
        canvas.delete("region")
        self.region_items = []
        for level, weight in ((self.threshold, 0.055), (self.threshold * 0.9, 0.085),
                              (self.threshold * 0.72, 0.115), (self.threshold * 0.45, 0.145)):
            self.region_items.append(canvas.create_polygon(
                self.ellipse_coords(level), fill=mix(ACCENT, CARD, weight), outline="",
                tags="region"))
        self.outline_item = canvas.create_polygon(
            self.ellipse_coords(self.threshold), fill="", outline=ACCENT, width=2, tags="region")
        if self.point_items:
            canvas.tag_lower("region", "points")

    def update_region(self):
        self.draw_region()
        self.canvas.tag_raise("points")
        self.canvas.tag_raise("avg")
        self.canvas.tag_raise("sel")

    def recolour(self):
        for index, item in enumerate(self.point_items):
            flagged = self.distances[index] > self.threshold
            if flagged != self.flagged_state[index]:
                self.flagged_state[index] = flagged
                radius = 2.4 if flagged else 1.9
                coords = self.canvas.coords(item)
                cx = (coords[0] + coords[2]) / 2
                cy = (coords[1] + coords[3]) / 2
                self.canvas.coords(item, cx - radius, cy - radius, cx + radius, cy + radius)
                self.canvas.itemconfigure(item, fill=FLAG if flagged else NORMAL)

    # ---------------------------------------------------------------- state
    def on_slider(self, value):
        self.threshold = round(1.0 + 1.8 * value, 2)
        self.thr_label.configure(text="%.2fσ" % self.threshold)
        if not self.data:
            return
        if not self.point_items or self.outline_item is None:
            self.draw_plot()
        else:
            self.update_region()
            self.recolour()
            self.draw_plot_lite()
        self.update_counts()
        self.update_selection()

    def draw_plot_lite(self):
        canvas = self.canvas
        canvas.delete("marg")
        left, top, right, bottom = self.plot_box
        var_x = max(self.cov[0], 1e-12)
        var_y = max(self.cov[2], 1e-12)
        curve_x = normal_curve(self.mu[0], var_x, self.xlo, self.xhi)
        peak_x = max(d for _v, d in curve_x) or 1.0
        strip = top - 16
        sd_x = math.sqrt(var_x)
        for sign in (-1, 1):
            edge = self.mu[0] + sign * self.threshold * sd_x
            ex = left + (edge - self.xlo) / (self.xhi - self.xlo) * (right - left)
            tail = []
            for v, d in curve_x:
                x = left + (v - self.xlo) / (self.xhi - self.xlo) * (right - left)
                y = strip - (d / peak_x) * (strip - 10)
                if (x > ex if sign > 0 else x < ex):
                    tail.append((x, y))
            if len(tail) > 1:
                canvas.create_polygon(tail + [(tail[-1][0], strip), (tail[0][0], strip)],
                                      fill=mix(FLAG, CARD, 0.16), outline="", tags="marg")
        curve_y = normal_curve(self.mu[1], var_y, self.ylo, self.yhi)
        peak_y = max(d for _v, d in curve_y) or 1.0
        strip_r = right + 12
        sd_y = math.sqrt(var_y)
        for sign in (-1, 1):
            edge = self.mu[1] + sign * self.threshold * sd_y
            ey = bottom - (edge - self.ylo) / (self.yhi - self.ylo) * (bottom - top)
            tail = []
            for v, d in curve_y:
                y = bottom - (v - self.ylo) / (self.yhi - self.ylo) * (bottom - top)
                x = strip_r + (d / peak_y) * (self.pad["r"] - 20)
                if (y < ey if sign > 0 else y > ey):
                    tail.append((x, y))
            if len(tail) > 1:
                canvas.create_polygon(tail + [(strip_r, tail[-1][1]), (strip_r, tail[0][1])],
                                      fill=mix(FLAG, CARD, 0.16), outline="", tags="marg")
        canvas.tag_raise("marg")
        canvas.tag_raise("points")
        canvas.tag_raise("avg")
        canvas.tag_raise("sel")

    def on_switch(self, index):
        self.independent = index == 0
        if self.data:
            self.refit(full=True)

    def on_click(self, event):
        if not self.data or not self.point_items:
            return
        best, best_d = None, 18.0
        for index, item in enumerate(self.point_items):
            coords = self.canvas.coords(item)
            cx = (coords[0] + coords[2]) / 2
            cy = (coords[1] + coords[3]) / 2
            d = math.hypot(cx - event.x, cy - event.y)
            if d < best_d:
                best, best_d = index, d
        if best is not None:
            self.selected = best
            self.draw_selection()
            self.update_selection()

    def update_counts(self):
        flagged = [i for i, d in enumerate(self.distances) if d > self.threshold]
        attack = self.data["attack"]
        caught = sum(1 for i in flagged if attack[i])
        false_alarm = len(flagged) - caught
        total = len(flagged)
        n_attack = sum(attack)
        n_normal = len(attack) - n_attack

        self.count_chip.configure(text="%s flagged" % format(total, ","))
        self.flag_big.configure(text=format(total, ","))
        self.flag_total.configure(text="of %s connections" % format(len(attack), ","))
        if n_attack:
            self.rates.configure(text="Caught %.0f%% of the attacks  ·  %.1f%% of normal traffic flagged by mistake"
                                 % (100.0 * caught / n_attack, 100.0 * false_alarm / max(n_normal, 1)))
        else:
            self.rates.configure(text="No label column, so only the flagged count is shown.")

        cells = {
            (1, 1): (n_normal - false_alarm, True),
            (1, 2): (false_alarm, False),
            (2, 1): (n_attack - caught, False),
            (2, 2): (caught, True),
        }
        for key, (value, good) in cells.items():
            cell = self.table_cells[key]
            if good:
                cell.configure(bg=mix("#0B7A57", "#FFFFFF", 0.10), fg="#0B7A57", text=format(value, ","))
            elif value:
                cell.configure(bg=mix(FLAG, "#FFFFFF", 0.12), fg="#B23B2E", text=format(value, ","))
            else:
                cell.configure(bg=PAGE, fg=FAINT, text="0")

        # the same measurement in the other spread model, for comparison
        normal = [p for p, atk in zip(self.data["X"], attack) if not atk] or self.data["X"]
        mu_i, cov_i = fit(normal, True)
        caught_i = 0
        for point, atk in zip(self.data["X"], attack):
            if atk and distance(point, mu_i, cov_i) > self.threshold:
                caught_i += 1
        other = 100.0 * caught_i / n_attack if n_attack else 0.0
        here = 100.0 * caught / n_attack if n_attack else 0.0
        if self.independent:
            self.compare.configure(text="independent · %.0f%% caught     vs     linked · %.0f%% caught"
                                   % (here, other))
        else:
            self.compare.configure(text="independent · %.0f%% caught     vs     linked · %.0f%% caught"
                                   % (other, here))

    def update_selection(self):
        if not self.data:
            return
        point = self.data["X"][self.selected]
        dist = self.distances[self.selected]
        flagged = dist > self.threshold
        self.sel_id.configure(text="connection #%s" % format(self.selected + 1, ","))
        self.sel_chip.configure(text="flagged" if flagged else "normal",
                                bg=mix(FLAG, CARD, 0.12) if flagged else mix("#0B7A57", CARD, 0.12),
                                fg=FLAG if flagged else "#0B7A57")
        self.sel_values.configure(text="%s   %.2f\n%s   %.2f" % (
            self.data["names"][0], point[0], self.data["names"][1], point[1]))
        self.sel_distance.configure(text="%.2fσ from normal" % dist)

        sd = (math.sqrt(max(self.cov[0], 1e-12)), math.sqrt(max(self.cov[2], 1e-12)))
        zs = ((point[0] - self.mu[0]) / sd[0], (point[1] - self.mu[1]) / sd[1])
        names = [n.replace("_", " ") for n in self.data["names"]]
        biggest = 0 if abs(zs[0]) >= abs(zs[1]) else 1
        if flagged:
            if abs(zs[biggest]) > self.threshold:
                side = "above" if zs[biggest] > 0 else "below"
                text = "%s is %.1fσ %s the usual value for normal traffic." % (
                    names[biggest], abs(zs[biggest]), side)
                other = 1 - biggest
                if abs(zs[other]) > self.threshold:
                    side2 = "above" if zs[other] > 0 else "below"
                    text += " %s is %.1fσ %s as well." % (names[other], abs(zs[other]), side2)
            else:
                text = ("each measurement on its own looks close to normal, but this pair "
                        "does not fit the usual pattern — the two normally move together.")
        else:
            text = "both measurements sit inside the normal pattern."
        self.sel_reason.configure(text=text)


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
