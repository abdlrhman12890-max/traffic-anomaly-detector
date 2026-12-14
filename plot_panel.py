"""The picture: normal region, flagged samples, marginals, the picked sample."""
from __future__ import annotations

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.colors import to_rgba
from matplotlib.figure import Figure
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from core import TrafficData, distances
from theme import ACCENT, BORDER, CARD, PAGE, TEXT_FAINT, TEXT_DIM

NORMAL_COLOR = "#8FA6CE"
FLAG_COLOR = "#EE6C4D"
INK = "#0F172A"


def _style_axes(ax, spine_color=BORDER):
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_color(spine_color)
        ax.spines[side].set_linewidth(1.0)
    ax.tick_params(colors=TEXT_FAINT, labelsize=9, length=3, width=1.0, pad=3)


class PlotPanel(QWidget):
    pointSelected = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self.selected = 0
        self._sel_artists = []

        self.fig = Figure(figsize=(7.2, 6.4), dpi=100, facecolor=PAGE)
        self.canvas = FigureCanvas(self.fig)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.canvas.setMinimumSize(360, 320)
        self.canvas.setCursor(Qt.CrossCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.canvas)

        gs = self.fig.add_gridspec(
            2, 2,
            width_ratios=[1.0, 0.205],
            height_ratios=[0.185, 1.0],
            left=0.082, right=0.975, top=0.972, bottom=0.085,
            wspace=0.045, hspace=0.045,
        )
        self.ax = self.fig.add_subplot(gs[1, 0])
        self.ax_top = self.fig.add_subplot(gs[0, 0], sharex=self.ax)
        self.ax_right = self.fig.add_subplot(gs[1, 1], sharey=self.ax)

        self.canvas.mpl_connect("button_press_event", self._on_press)

    # ------------------------------------------------------------------ data
    def set_data(self, data: TrafficData, mu, cov, threshold, selected=None):
        self.data = data
        self.mu = np.asarray(mu, dtype=float)
        self.cov = np.asarray(cov, dtype=float)
        self.threshold = float(threshold)
        if selected is not None:
            self.selected = int(selected)
        self._compute_limits()
        self.render()

    def _compute_limits(self):
        X = self.data.X
        lo = np.percentile(X, 0.5, axis=0)
        hi = np.percentile(X, 99.5, axis=0)
        picked = X[self.selected]
        lo = np.minimum(lo, picked)
        hi = np.maximum(hi, picked)
        sd = np.sqrt(np.clip(np.diag(self.cov), 1e-9, None))
        reach = self.threshold * sd * 1.18
        lo = np.minimum(lo, self.mu - reach)
        hi = np.maximum(hi, self.mu + reach)
        span = np.where(hi - lo > 1e-6, hi - lo, 1.0)
        pad = 0.05 * span
        self.xlim = (float(lo[0] - pad[0]), float(hi[0] + pad[0]))
        self.ylim = (float(lo[1] - pad[1]), float(hi[1] + pad[1]))

    # ------------------------------------------------------------------ draw
    def render(self):
        data = self.data
        ax, ax_top, ax_right = self.ax, self.ax_top, self.ax_right
        for a in (ax, ax_top, ax_right):
            a.clear()
        ax.set_facecolor(CARD)
        ax_top.set_facecolor(PAGE)
        ax_right.set_facecolor(PAGE)
        ax.set_xlim(*self.xlim)
        ax.set_ylim(*self.ylim)
        _style_axes(ax)
        ax.grid(True, color="#EDF0F7", linewidth=0.9)
        ax.set_axisbelow(True)

        gx = np.linspace(self.xlim[0], self.xlim[1], 250)
        gy = np.linspace(self.ylim[0], self.ylim[1], 225)
        GX, GY = np.meshgrid(gx, gy)
        grid = np.column_stack([GX.ravel(), GY.ravel()])
        D = distances(grid, self.mu, self.cov).reshape(GX.shape)
        thr = self.threshold

        # the normal region: soft fill inside the boundary, growing with sensitivity
        levels = [0.0, 0.45 * thr, 0.72 * thr, 0.9 * thr, thr]
        ax.contourf(
            GX, GY, D, levels=levels,
            colors=[to_rgba(ACCENT, a) for a in (0.115, 0.085, 0.065, 0.045)],
            zorder=1, antialiased=True,
        )
        ax.contour(GX, GY, D, levels=[thr], colors=["#FFFFFF"], linewidths=3.6, zorder=3.2)
        ax.contour(GX, GY, D, levels=[thr], colors=[ACCENT], linewidths=1.5, zorder=3.4)

        # the samples
        normal = ~data.is_attack
        d_all = distances(data.X, self.mu, self.cov)
        is_flagged = d_all > thr

        ax.scatter(data.X[:, 0], data.X[:, 1], s=14, color=NORMAL_COLOR,
                   alpha=0.55, linewidths=0, zorder=4)
        ax.scatter(data.X[is_flagged, 0], data.X[is_flagged, 1], s=17, color=FLAG_COLOR,
                   alpha=0.85, linewidths=0.4, edgecolors="white", zorder=5)

        # the average
        ax.plot(self.mu[0], self.mu[1], marker="o", markersize=7.5, markerfacecolor="white",
                markeredgecolor=ACCENT, markeredgewidth=2.0, zorder=6)
        ax.annotate("average", xy=(self.mu[0], self.mu[1]), xytext=(0, -16),
                    textcoords="offset points", ha="center", va="center", fontsize=8.5,
                    fontweight="bold", color=ACCENT, zorder=7,
                    bbox=dict(boxstyle="round,pad=0.22", facecolor="white",
                              edgecolor="none", alpha=0.78))

        from matplotlib.lines import Line2D
        handles = [
            Line2D([], [], marker="o", linestyle="", color=NORMAL_COLOR, markersize=6,
                   label="normal traffic"),
            Line2D([], [], marker="o", linestyle="", color=FLAG_COLOR, markersize=6,
                   label="flagged"),
        ]
        legend = ax.legend(handles=handles, loc="upper right", frameon=True, fontsize=8.5,
                           handletextpad=0.5, borderpad=0.5, labelspacing=0.35,
                           labelcolor=TEXT_DIM)
        legend.get_frame().set_facecolor("white")
        legend.get_frame().set_edgecolor(BORDER)
        legend.get_frame().set_linewidth(0.8)
        legend.set_zorder(11)

        ax.set_xlabel(self._pretty(data.feature_names[0]), color=TEXT_DIM, fontsize=10.5, labelpad=6)
        ax.set_ylabel(self._pretty(data.feature_names[1]), color=TEXT_DIM, fontsize=10.5, labelpad=6)

        self._draw_marginals(gx, gy, thr)
        self._draw_selection()
        self.canvas.draw_idle()

    def _pretty(self, name: str) -> str:
        text = name.replace("_", " ").strip()
        if text.lower().endswith("log"):
            text = text[:-3].strip() + " (log scale)"
        return text

    def _draw_marginals(self, gx, gy, thr):
        ax_top, ax_right = self.ax_top, self.ax_right
        for a in (ax_top, ax_right):
            _style_axes(a)
            a.grid(False)

        var_x = float(np.clip(self.cov[0, 0], 1e-9, None))
        var_y = float(np.clip(self.cov[1, 1], 1e-9, None))
        sd_x, sd_y = np.sqrt(var_x), np.sqrt(var_y)
        dens_x = np.exp(-0.5 * (gx - self.mu[0]) ** 2 / var_x) / np.sqrt(2 * np.pi * var_x)
        dens_y = np.exp(-0.5 * (gy - self.mu[1]) ** 2 / var_y) / np.sqrt(2 * np.pi * var_y)

        far_x = np.abs(gx - self.mu[0]) > thr * sd_x
        far_y = np.abs(gy - self.mu[1]) > thr * sd_y
        ax_top.fill_between(gx, dens_x, where=far_x, color=FLAG_COLOR, alpha=0.16, linewidth=0)
        ax_top.fill_between(gx, dens_x, color=ACCENT, alpha=0.12, linewidth=0)
        ax_top.plot(gx, dens_x, color=ACCENT, linewidth=1.6, solid_capstyle="round")
        ax_right.fill_betweenx(gy, 0, dens_y, where=far_y, color=FLAG_COLOR, alpha=0.16, linewidth=0)
        ax_right.fill_betweenx(gy, 0, dens_y, color=ACCENT, alpha=0.12, linewidth=0)
        ax_right.plot(dens_y, gy, color=ACCENT, linewidth=1.6, solid_capstyle="round")

        ax_top.set_ylim(0, float(dens_x.max()) * 1.2)
        ax_top.set_yticks([])
        ax_top.tick_params(axis="x", labelbottom=False, length=0)
        for side in ("left", "top", "right"):
            ax_top.spines[side].set_visible(False)
        ax_top.spines["bottom"].set_color(BORDER)
        ax_top.text(0.004, 0.94, "normal curve of " + self._pretty(self.data.feature_names[0]),
                    transform=ax_top.transAxes, ha="left", va="top", fontsize=8.5,
                    color=TEXT_FAINT,
                    bbox=dict(boxstyle="round,pad=0.18", facecolor=PAGE, edgecolor="none", alpha=0.85))

        ax_right.set_xlim(0, float(dens_y.max()) * 1.2)
        ax_right.set_xticks([])
        ax_right.tick_params(axis="y", labelleft=False, length=0)
        for side in ("top", "left", "bottom"):
            ax_right.spines[side].set_visible(False)
        ax_right.spines["right"].set_color(BORDER)

        # where the selected sample sits on each curve
        x, y = self.data.X[self.selected]
        ax_top.axvline(x, color=INK, alpha=0.35, linewidth=1.0, linestyle=(0, (3, 3)))
        ax_right.axhline(y, color=INK, alpha=0.35, linewidth=1.0, linestyle=(0, (3, 3)))

    def _draw_selection(self):
        x, y = self.data.X[self.selected]
        ax = self.ax
        vline = ax.axvline(x, color=INK, alpha=0.16, linewidth=0.9, linestyle=(0, (4, 4)), zorder=6.5)
        hline = ax.axhline(y, color=INK, alpha=0.16, linewidth=0.9, linestyle=(0, (4, 4)), zorder=6.5)
        halo = ax.plot([x], [y], marker="o", markersize=17, markerfacecolor="none",
                       markeredgecolor="white", markeredgewidth=3.2, zorder=8)[0]
        ring = ax.plot([x], [y], marker="o", markersize=13, markerfacecolor="none",
                       markeredgecolor=INK, markeredgewidth=1.5, zorder=8.2)[0]
        label = ax.annotate("this connection", xy=(x, y), xytext=(13, 13),
                            textcoords="offset points", fontsize=9, fontweight="bold",
                            color=INK, zorder=9,
                            bbox=dict(boxstyle="round,pad=0.24", facecolor="white",
                                      edgecolor=BORDER, linewidth=0.8, alpha=0.95))
        self._sel_artists = [vline, hline, halo, ring, label]

    # -------------------------------------------------------------- picking
    def _on_press(self, event):
        if event.inaxes is not self.ax or event.xdata is None or self.data is None:
            return
        px, py = self.ax.transData.transform((event.xdata, event.ydata))
        pts = self.ax.transData.transform(self.data.X)
        dist = np.hypot(pts[:, 0] - px, pts[:, 1] - py)
        index = int(dist.argmin())
        if dist[index] <= 26:
            self.selected = index
            self.render()
            self.pointSelected.emit(index)


class TradeoffChart(QWidget):
    """What the sensitivity slider trades: attacks caught against false alarms."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.fig = Figure(figsize=(2.6, 1.3), dpi=100, facecolor=CARD)
        self.canvas = FigureCanvas(self.fig)
        self.canvas.setFixedHeight(126)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.canvas)
        self.ax = self.fig.add_axes([0.17, 0.24, 0.79, 0.68])

    def set_data(self, thresholds, caught, false_alarms, current):
        ax = self.ax
        ax.clear()
        ax.set_facecolor(CARD)
        _style_axes(ax)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.grid(True, color="#EDF0F7", linewidth=0.8)
        ax.set_axisbelow(True)
        ax.plot(thresholds, caught, color=ACCENT, linewidth=1.8, solid_capstyle="round")
        ax.plot(thresholds, false_alarms, color=FLAG_COLOR, linewidth=1.8, solid_capstyle="round")
        ax.axvline(current, color="#0F172A", alpha=0.35, linewidth=1.0, linestyle=(0, (3, 3)))
        ax.set_xlim(float(thresholds[0]), float(thresholds[-1]))
        ax.set_ylim(0, 104)
        ax.set_xlabel("how far out counts as normal", fontsize=7.5, color=TEXT_FAINT, labelpad=1)
        ax.set_ylabel("%", fontsize=7.5, color=TEXT_FAINT, labelpad=1)
        ax.tick_params(labelsize=7.5, colors=TEXT_FAINT, length=2, pad=2)
        ax.text(float(thresholds[0]) + 0.03, 84, "attacks caught", fontsize=7.2, color=ACCENT,
                va="top", ha="left")
        ax.text(float(thresholds[0]) + 0.03, 30, "false alarms", fontsize=7.2, color=FLAG_COLOR,
                va="bottom", ha="left")
        self.canvas.draw_idle()
