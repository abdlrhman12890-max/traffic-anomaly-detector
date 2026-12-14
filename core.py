"""The maths behind the detector: mean, spread, and how far out a sample is.

Plain numpy only, so the project runs on a stock Python with numpy,
matplotlib and PySide6 installed.
"""
from __future__ import annotations

import csv
import os

import numpy as np

TAU = 2.0 * np.pi
NORMAL_WORDS = {"normal", "benign", "good", "clean", "0"}


def _safe_cov(cov: np.ndarray) -> np.ndarray:
    cov = np.asarray(cov, dtype=float)
    if float(np.linalg.det(cov)) <= 1e-12:
        cov = cov + np.eye(cov.shape[0]) * 1e-9
    return cov


def gaussian_logpdf(points: np.ndarray, mu: np.ndarray, cov: np.ndarray) -> np.ndarray:
    pts = np.atleast_2d(np.asarray(points, dtype=float))
    mu = np.asarray(mu, dtype=float)
    cov = _safe_cov(cov)
    _sign, logdet = np.linalg.slogdet(cov)
    inv = np.linalg.inv(cov)
    diff = pts - mu
    quad = np.einsum("...i,ij,...j->...", diff, inv, diff)
    return -0.5 * (quad + logdet + mu.size * np.log(TAU))


def gaussian_pdf(points, mu, cov):
    return np.exp(gaussian_logpdf(points, mu, cov))


def fit_profile(X: np.ndarray, diagonal: bool = False):
    """Average and spread of the normal traffic.

    Returns (mean, spread, spread_used). `spread` keeps the link between the
    two measurements; `spread_used` drops it when features are treated as
    independent.
    """
    X = np.asarray(X, dtype=float)
    mu = X.mean(axis=0)
    Xc = X - mu
    cov = (Xc.T @ Xc) / max(len(X) - 1, 1)
    used = np.diag(np.diag(cov)) if diagonal else cov
    return mu, cov, used


def distances(X: np.ndarray, mu: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """How far each sample sits from the average, measured in spreads.

    This is the number shown as "3.4σ from normal": 1 means a typical
    distance, 3 means far out in the tail.
    """
    X = np.atleast_2d(np.asarray(X, dtype=float))
    inv = np.linalg.inv(_safe_cov(cov))
    diff = X - np.asarray(mu, dtype=float)
    quad = np.einsum("...i,ij,...j->...", diff, inv, diff)
    return np.sqrt(np.clip(quad, 0.0, None))


def feature_zs(X: np.ndarray, mu: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """Per-feature distance from the average, in that feature's own spread."""
    sd = np.sqrt(np.clip(np.diag(_safe_cov(cov)), 1e-12, None))
    return (np.atleast_2d(np.asarray(X, dtype=float)) - mu) / sd


def correlation(cov: np.ndarray) -> float:
    sd = np.sqrt(np.clip(np.diag(cov), 1e-12, None))
    return float(cov[0, 1] / (sd[0] * sd[1]))


# --------------------------------------------------------------------------
# CSV handling
# --------------------------------------------------------------------------

def _as_float(text):
    try:
        return float(str(text).strip())
    except (TypeError, ValueError):
        return None


def read_table(path: str):
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        sample = handle.read(4096)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = [row for row in csv.reader(handle, dialect) if any(cell.strip() for cell in row)]
    if not rows:
        raise ValueError("الملف فاضي.")
    header = [cell.strip() for cell in rows[0]]
    body = [row for row in rows[1:] if len(row) >= len(header)]
    if header and all(_as_float(cell) is not None for cell in header if cell.strip()):
        header = [f"col{i + 1}" for i in range(len(rows[0]))]
        body = rows
    return header, body


def _column_kinds(header, body):
    numeric, categorical = [], []
    for j, _name in enumerate(header):
        values = [row[j].strip() for row in body if j < len(row) and row[j].strip()]
        if not values:
            continue
        good = sum(1 for v in values if _as_float(v) is not None)
        unique = len(set(values))
        if good >= 0.95 * len(values) and unique > 12:
            numeric.append(j)
        elif unique > 1:
            categorical.append(j)
        elif good >= 0.95 * len(values):
            numeric.append(j)
    return numeric, categorical


def inspect_csv(path):
    header, body = read_table(path)
    numeric, categorical = _column_kinds(header, body)
    if len(numeric) < 2:
        raise ValueError("محتاج عمودين أرقام على الأقل في الملف.")
    labels = [header[j] for j in categorical]
    for j in numeric:
        unique = len({row[j] for row in body if j < len(row)})
        if 1 < unique <= 12:
            labels.append(header[j])
    return {
        "header": header,
        "body": body,
        "numeric_idx": numeric,
        "numeric": [header[j] for j in numeric],
        "categorical_idx": categorical,
        "labels": labels,
    }


def _best_pair(raw, is_attack):
    scores = []
    for j in range(raw.shape[1]):
        col = raw[:, j]
        if len(np.unique(is_attack)) < 2:
            scores.append(1.0 / (col.std() + 1e-9))
            continue
        a, b = col[~is_attack], col[is_attack]
        between = (a.mean() - b.mean()) ** 2
        within = a.var() + b.var() + 1e-9
        scores.append(between / within)
    order = np.argsort(scores)[::-1]
    pair = sorted((int(order[0]), int(order[1])))
    return pair[0], pair[1]


class TrafficData:
    """Two numeric measurements per connection, plus whether it was an attack."""

    def __init__(self, X, is_attack, feature_names, label_name="", source="", has_labels=True):
        self.X = np.asarray(X, dtype=float)
        self.is_attack = np.asarray(is_attack, dtype=bool)
        self.feature_names = list(feature_names)
        self.label_name = label_name
        self.source = source
        self.has_labels = has_labels

    @property
    def n(self) -> int:
        return len(self.X)

    @property
    def n_normal(self) -> int:
        return int((~self.is_attack).sum())

    @property
    def n_attack(self) -> int:
        return int(self.is_attack.sum())

    @property
    def normal_X(self) -> np.ndarray:
        return self.X[~self.is_attack]


def load_traffic(path, feature_x=None, feature_y=None, label_name=None) -> TrafficData:
    info = inspect_csv(path)
    header, body = info["header"], info["body"]
    numeric = list(info["numeric_idx"])

    label_idx = None
    if label_name in header:
        label_idx = header.index(label_name)
    elif info["categorical_idx"]:
        label_idx = info["categorical_idx"][0]
    else:
        best, best_unique = None, 10 ** 9
        for j in numeric:
            unique = len({row[j] for row in body if j < len(row)})
            if 1 < unique < best_unique and unique <= 12:
                best, best_unique = j, unique
        label_idx = best

    has_labels = label_idx is not None
    feature_idx = [j for j in numeric if j != label_idx]
    if len(feature_idx) < 2:
        raise ValueError("محتاج عمودين أرقام غير عمود التصنيف.")

    raw = np.full((len(body), len(feature_idx)), np.nan)
    for i, row in enumerate(body):
        for col, j in enumerate(feature_idx):
            value = _as_float(row[j]) if j < len(row) else None
            if value is not None:
                raw[i, col] = value

    texts = np.array([row[label_idx].strip() if (has_labels and label_idx < len(row)) else "" for row in body])
    keep = ~np.isnan(raw).any(axis=1)
    raw, texts = raw[keep], texts[keep]
    if len(raw) < 10:
        raise ValueError("مفيش صفوف كفاية بعد تنضيف الملف.")

    is_attack = np.zeros(len(raw), dtype=bool)
    if has_labels:
        values = [v for v in dict.fromkeys(texts) if v]
        normal_name = None
        for value in values:
            if value.lower() in NORMAL_WORDS:
                normal_name = value
                break
        if normal_name is None:
            counts = {v: int((texts == v).sum()) for v in values}
            normal_name = max(counts, key=counts.get)
        is_attack = texts != normal_name

    names = [header[j] for j in feature_idx]
    if feature_x in names and feature_y in names and feature_x != feature_y:
        ix, iy = names.index(feature_x), names.index(feature_y)
    else:
        ix, iy = _best_pair(raw, is_attack)

    return TrafficData(
        raw[:, [ix, iy]],
        is_attack,
        [names[ix], names[iy]],
        label_name=header[label_idx] if has_labels else "",
        source=os.path.basename(path),
        has_labels=has_labels,
    )
