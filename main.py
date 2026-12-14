"""Traffic anomaly detector — normal behaviour from mean and spread.

Course project: two traffic measurements, the normal region they define,
and everything that falls outside it.

Run:  python main.py
"""
from __future__ import annotations

import os
import sys

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core import (
    TrafficData,
    correlation,
    distances,
    feature_zs,
    fit_profile,
    inspect_csv,
    load_traffic,
)
from plot_panel import PlotPanel, TradeoffChart
from theme import ACCENT, BORDER, TEXT, TEXT_DIM, TEXT_FAINT, QSS
from widgets import (
    Card,
    Chip,
    Dot,
    FlagTable,
    NiceSlider,
    ProfileRow,
    Segmented,
    SliderRow,
)

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_PATH = os.path.join(HERE, "data", "traffic_sample.csv")
NORMAL_INK = "#3B6EF6"
FLAG_INK = "#D9503A"


class MainWindow(QMainWindow):
    def __init__(self, shot=None, independent=False):
        super().__init__()
        self.setWindowTitle("Traffic anomaly detector")
        self.resize(1400, 900)
        self.setMinimumSize(1180, 760)

        self.independent = independent
        self.data: TrafficData | None = None
        self.csv_path = None
        self.threshold = 2.2
        self.selected = 0
        self.mu = np.zeros(2)
        self.cov = np.eye(2)
        self.used = np.eye(2)
        self.d = np.zeros(0)
        self.caught_linked = self.caught_independent = 0.0

        self._build_ui()
        self._bootstrap()
        if shot:
            QTimer.singleShot(1400, lambda: self._save_shot(shot))

    # ------------------------------------------------------------------ ui
    def _build_ui(self):
        page = QWidget()
        page.setObjectName("page")
        root = QVBoxLayout(page)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())

        body = QWidget()
        row = QHBoxLayout(body)
        row.setContentsMargins(16, 14, 16, 14)
        row.setSpacing(14)
        row.addWidget(self._build_left(), 0)
        row.addWidget(self._build_center(), 1)
        row.addWidget(self._build_right(), 0)
        root.addWidget(body, 1)
        self.setCentralWidget(page)

    def _build_header(self):
        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(64)
        row = QHBoxLayout(header)
        row.setContentsMargins(20, 0, 20, 0)
        row.setSpacing(12)

        box = QVBoxLayout()
        box.setSpacing(1)
        title = QLabel("Traffic anomaly detector")
        title.setObjectName("appTitle")
        subtitle = QLabel(
            "learns what normal traffic looks like, then flags any connection that sits too far from it"
        )
        subtitle.setObjectName("appSub")
        box.addWidget(title)
        box.addWidget(subtitle)
        row.addLayout(box)
        row.addStretch(1)
        self.data_chip = Chip("—")
        row.addWidget(self.data_chip)
        return header

    def _scroll_column(self, width):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFixedWidth(width)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        inner.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        box = QVBoxLayout(inner)
        box.setContentsMargins(0, 0, 4, 0)
        box.setSpacing(14)
        area.setWidget(inner)
        return area, box

    # ---- left column ---------------------------------------------------
    def _build_left(self):
        area, box = self._scroll_column(276)

        card = Card("data")
        self.file_label = QLabel("traffic_sample.csv")
        self.file_label.setObjectName("faint")
        self.file_label.setWordWrap(True)
        card.add(self.file_label)

        self.combo_x = self._labelled_combo(card, "measurement 1")
        self.combo_y = self._labelled_combo(card, "measurement 2")
        self.combo_label = self._labelled_combo(card, "what it really was")
        for combo in (self.combo_x, self.combo_y, self.combo_label):
            combo.currentIndexChanged.connect(self._on_columns_changed)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.fit_btn = QPushButton("Fit profile")
        self.fit_btn.setObjectName("primary")
        self.fit_btn.setCursor(Qt.PointingHandCursor)
        self.fit_btn.clicked.connect(self._on_fit)
        self.load_btn = QPushButton("Load CSV…")
        self.load_btn.setObjectName("ghost")
        self.load_btn.setCursor(Qt.PointingHandCursor)
        self.load_btn.clicked.connect(self._on_load_csv)
        buttons.addWidget(self.fit_btn, 1)
        buttons.addWidget(self.load_btn, 1)
        card.add_layout(buttons)
        box.addWidget(card)

        profile = Card("normal profile")
        self.profile_rows = [ProfileRow("—"), ProfileRow("—")]
        for row in self.profile_rows:
            profile.add(row)
        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedHeight(1)
        profile.add(divider)
        self.link_label = QLabel("")
        self.link_label.setStyleSheet(f"color:{TEXT_DIM}; font-size:11px;")
        self.link_label.setWordWrap(True)
        profile.add(self.link_label)
        self.fit_note = QLabel("")
        self.fit_note.setObjectName("faint")
        self.fit_note.setWordWrap(True)
        profile.add(self.fit_note)
        box.addWidget(profile)

        help_card = Card("how to read it")
        help_text = QLabel(
            "Blue points are the normal traffic the profile was learned from. "
            "The blue ring is the normal region: anything outside it is flagged in "
            "orange. The curves on the edges are the normal curve of each measurement "
            "— the orange tails are where a connection counts as too far out."
        )
        help_text.setWordWrap(True)
        help_text.setStyleSheet(f"color:{TEXT_DIM}; font-size:11px;")
        help_card.add(help_text)
        box.addWidget(help_card)
        box.addStretch(1)
        return area

    def _labelled_combo(self, card, caption):
        label = QLabel(caption)
        label.setObjectName("faint")
        card.add(label)
        combo = QComboBox()
        combo.setCursor(Qt.PointingHandCursor)
        card.add(combo)
        return combo

    # ---- centre --------------------------------------------------------
    def _build_center(self):
        column = QWidget()
        box = QVBoxLayout(column)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)

        bar = QWidget()
        bar_row = QHBoxLayout(bar)
        bar_row.setContentsMargins(4, 0, 4, 0)
        bar_row.setSpacing(22)

        sens = QVBoxLayout()
        sens.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(8)
        cap = QLabel("SENSITIVITY  ·  how far out still counts as normal")
        cap.setObjectName("cardTitle")
        head.addWidget(cap)
        head.addStretch(1)
        self.flag_chip = Chip("—")
        head.addWidget(self.flag_chip)
        self.thr_value = QLabel("2.20σ")
        self.thr_value.setObjectName("paramValue")
        head.addWidget(self.thr_value)
        sens.addLayout(head)
        self.slider = NiceSlider()
        self.slider.setRange(0, 1000)
        self.slider.valueChanged.connect(self._on_sensitivity)
        sens.addWidget(self.slider)
        bar_row.addLayout(sens, 1)

        spread = QVBoxLayout()
        spread.setSpacing(4)
        cap2 = QLabel("SPREAD")
        cap2.setObjectName("cardTitle")
        spread.addWidget(cap2)
        self.spread_seg = Segmented(["Independent", "Linked"])
        self.spread_seg.setFixedWidth(228)
        self.spread_seg.changed.connect(self._on_spread)
        spread.addWidget(self.spread_seg)
        bar_row.addLayout(spread, 0)
        box.addWidget(bar)

        self.plot = PlotPanel()
        self.plot.pointSelected.connect(self._on_point_selected)
        box.addWidget(self.plot, 1)

        self.hint = QLabel("")
        self.hint.setObjectName("hint")
        self.hint.setContentsMargins(4, 0, 4, 0)
        box.addWidget(self.hint)
        return column

    # ---- right column --------------------------------------------------
    def _build_right(self):
        area, box = self._scroll_column(372)

        self.sel_card = Card("selected connection")
        head = QHBoxLayout()
        head.setSpacing(8)
        self.sel_id = QLabel("—")
        self.sel_id.setStyleSheet(
            f"color:{TEXT_DIM}; font-size:11.5px; font-family:'DejaVu Sans Mono', monospace;"
        )
        head.addWidget(self.sel_id)
        head.addStretch(1)
        self.sel_chip = Chip("—")
        head.addWidget(self.sel_chip)
        self.sel_card.add_layout(head)

        self.sel_values = QLabel("")
        self.sel_values.setStyleSheet(
            f"color:{TEXT}; font-size:11.5px; font-family:'DejaVu Sans Mono', monospace;"
        )
        self.sel_values.setWordWrap(True)
        self.sel_card.add(self.sel_values)

        self.sel_distance = QLabel("—")
        self.sel_distance.setStyleSheet(f"color:{TEXT}; font-size:20px; font-weight:700;")
        self.sel_card.add(self.sel_distance)

        self.sel_reason = QLabel("")
        self.sel_reason.setWordWrap(True)
        self.sel_reason.setStyleSheet(f"color:{TEXT_DIM}; font-size:11.5px;")
        self.sel_card.add(self.sel_reason)
        box.addWidget(self.sel_card)

        result = Card("result")
        top = QHBoxLayout()
        top.setSpacing(10)
        self.flag_big = QLabel("—")
        self.flag_big.setObjectName("big")
        top.addWidget(self.flag_big)
        sub = QVBoxLayout()
        sub.setSpacing(0)
        self.flag_sub = QLabel("connections flagged")
        self.flag_sub.setObjectName("muted")
        self.flag_total = QLabel("")
        self.flag_total.setObjectName("faint")
        sub.addWidget(self.flag_sub)
        sub.addWidget(self.flag_total)
        top.addLayout(sub)
        top.addStretch(1)
        result.add_layout(top)

        self.rates = QLabel("")
        self.rates.setWordWrap(True)
        self.rates.setStyleSheet(f"color:{TEXT_DIM}; font-size:11.5px;")
        result.add(self.rates)

        self.table = FlagTable()
        result.add(self.table)
        note = QLabel("rows: what it really was  ·  columns: what the app marked")
        note.setObjectName("faint")
        note.setWordWrap(True)
        result.add(note)

        self.compare = QLabel("")
        self.compare.setWordWrap(True)
        self.compare.setStyleSheet(f"color:{TEXT_DIM}; font-size:11px;")
        result.add(self.compare)
        box.addWidget(result)

        self.tradeoff_card = Card("the trade-off")
        note = QLabel("Loosen the slider and both lines rise: more attacks caught, more false alarms.")
        note.setWordWrap(True)
        note.setObjectName("faint")
        self.tradeoff_card.add(note)
        self.tradeoff = TradeoffChart()
        self.tradeoff_card.add(self.tradeoff)
        box.addWidget(self.tradeoff_card)
        box.addStretch(1)
        return area

    # -------------------------------------------------------------- loading
    def _bootstrap(self):
        self.spread_seg.set_index(1 if not self.independent else 0)
        self.slider.blockSignals(True)
        self.slider.setValue(self._thr_to_slider(self.threshold))
        self.slider.blockSignals(False)
        if os.path.exists(SAMPLE_PATH):
            self._open_csv(SAMPLE_PATH)
        else:
            QMessageBox.warning(self, "Data", "ملف الداتا مش موجود جنب البرنامج.")

    def _open_csv(self, path):
        try:
            info = inspect_csv(path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "CSV", f"مش قادر أقرا الملف:\n{exc}")
            return
        self.csv_path = path
        self.file_label.setText(os.path.basename(path))
        self.file_label.setStyleSheet(f"color:{TEXT_DIM}; font-size:11px;")

        for combo, values in (
            (self.combo_x, info["numeric"]),
            (self.combo_y, info["numeric"]),
            (self.combo_label, info["labels"]),
        ):
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(values)
            combo.blockSignals(False)

        try:
            data = load_traffic(path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "CSV", f"مش قادر أبني الداتا:\n{exc}")
            return
        self._set_data(data, reset_selection=True)

        for combo, value in (
            (self.combo_x, data.feature_names[0]),
            (self.combo_y, data.feature_names[1]),
            (self.combo_label, data.label_name),
        ):
            index = combo.findText(value)
            if index >= 0:
                combo.blockSignals(True)
                combo.setCurrentIndex(index)
                combo.blockSignals(False)

    def _set_data(self, data: TrafficData, reset_selection=False):
        self.data = data
        self.data_chip.setText(
            f"{data.source} · {data.n:,} connections · {data.n_attack:,} attacks"
        )
        self.data_chip.set_tone(TEXT_DIM, "#F3F5FA", BORDER)
        self.profile_rows[0].name.setText(data.feature_names[0].replace("_", " "))
        self.profile_rows[1].name.setText(data.feature_names[1].replace("_", " "))
        if reset_selection:
            self.selected = 0
        self._refresh(pick_outlier=reset_selection)

    # ---------------------------------------------------------------- model
    def _refresh(self, pick_outlier=False):
        data = self.data
        Xn = data.normal_X
        self.mu, self.cov, self.used = fit_profile(Xn, diagonal=self.independent)
        self.d = distances(data.X, self.mu, self.used)

        # how the other spread model would do, for the comparison line
        _mu_i, _cov_i, used_i = fit_profile(Xn, diagonal=True)
        d_i = distances(data.X, self.mu, used_i)
        self.caught_independent = self._caught(d_i)
        self.caught_linked = self._caught(self.d)

        if pick_outlier and len(self.d):
            flagged = np.where((self.d > self.threshold) & data.is_attack)[0]
            if len(flagged):
                order = flagged[np.argsort(self.d[flagged])]
                self.selected = int(order[len(order) // 2])
            else:
                self.selected = int(np.argmax(self.d))
        self.selected = int(np.clip(self.selected, 0, data.n - 1))

        self.plot.set_data(data, self.mu, self.used, self.threshold, selected=self.selected)
        self._update_profile()
        self._update_result()
        self._update_selection()
        self.hint.setText(
            f"{data.feature_names[0].replace('_', ' ')} against "
            f"{data.feature_names[1].replace('_', ' ')} · "
            f"{data.n:,} connections · click any point to see why it was flagged"
        )

    def _caught(self, d):
        flagged = d > self.threshold
        attacks = self.data.is_attack
        if attacks.sum() == 0:
            return 0.0
        return float((flagged & attacks).sum()) / float(attacks.sum())

    def _update_profile(self):
        sd = np.sqrt(np.clip(np.diag(self.used), 1e-12, None))
        for index in range(2):
            self.profile_rows[index].set_values(float(self.mu[index]), float(sd[index]))
        rho = correlation(self.cov)
        if abs(rho) < 0.08:
            link = "the two measurements move independently."
        elif rho > 0:
            link = f"when one goes up the other usually goes up too ({rho:+.2f})."
        else:
            link = f"when one goes up the other usually goes down ({rho:+.2f})."
        self.link_label.setText(f"Together: {link}")
        self.fit_note.setText(
            f"learned from {self.data.n_normal:,} normal connections"
            + ("" if self.data.has_labels else " (no label column, so everything counts as normal)")
        )

    def _update_result(self):
        data = self.data
        flagged = self.d > self.threshold
        false_alarm = int((flagged & ~data.is_attack).sum())
        caught = int((flagged & data.is_attack).sum())
        missed = int((~flagged & data.is_attack).sum())
        true_normal = int((~flagged & ~data.is_attack).sum())
        total = int(flagged.sum())

        self.flag_big.setText(f"{total:,}")
        self.flag_total.setText(f"of {data.n:,} connections")
        self.flag_chip.setText(f"{total:,} flagged")
        self.flag_chip.set_tone(FLAG_INK, "#FDEDEA", "#F7D5CE")

        if data.n_attack:
            caught_pct = 100.0 * caught / data.n_attack
            fa_pct = 100.0 * false_alarm / max(data.n_normal, 1)
            self.rates.setText(
                f"Caught <b>{caught_pct:.0f}%</b> of the attacks · "
                f"<b>{fa_pct:.1f}%</b> of normal traffic flagged by mistake"
            )
            self.table.build(true_normal, false_alarm, missed, caught)
        else:
            self.rates.setText("No label column, so only the flagged count is shown.")
            self.table.build(true_normal, false_alarm, 0, 0)

        if data.n_attack:
            thresholds = np.linspace(1.5, 2.8, 44)
            caught_curve = [(self.d[data.is_attack] > t).mean() * 100 for t in thresholds]
            fa_curve = [(self.d[~data.is_attack] > t).mean() * 100 for t in thresholds]
            self.tradeoff_card.setVisible(True)
            self.tradeoff.set_data(thresholds, caught_curve, fa_curve, self.threshold)
        else:
            self.tradeoff_card.setVisible(False)

        active_ind = self.independent
        ind_style = f"color:{ACCENT}; font-weight:700;" if active_ind else f"color:{TEXT_DIM};"
        lnk_style = f"color:{TEXT_FAINT};" if active_ind else f"color:{ACCENT}; font-weight:700;"
        self.compare.setText(
            f'<span style="{ind_style}">independent · {self.caught_independent * 100:.0f}% caught</span>'
            f'<span style="color:{TEXT_FAINT}">   vs   </span>'
            f'<span style="{lnk_style}">linked · {self.caught_linked * 100:.0f}% caught</span>'
        )

    def _update_selection(self):
        data = self.data
        index = self.selected
        x = data.X[index]
        zs = feature_zs(x[None, :], self.mu, self.used)[0]
        d = float(self.d[index])
        flagged = d > self.threshold
        self.sel_id.setText(f"connection #{index + 1:,}")
        self.sel_chip.setText("flagged" if flagged else "normal")
        if flagged:
            self.sel_chip.set_tone(FLAG_INK, "#FDEDEA", "#F7D5CE")
        else:
            self.sel_chip.set_tone("#0B7A57", "#E8F7F1", "#C9EDE0")

        self.sel_values.setText(
            f"{data.feature_names[0]}   {x[0]:.2f}\n{data.feature_names[1]}   {x[1]:.2f}"
        )
        self.sel_distance.setText(f"{d:.2f}σ from normal")

        names = [n.replace("_", " ") for n in data.feature_names]
        biggest = int(np.argmax(np.abs(zs)))
        if flagged:
            if abs(zs[biggest]) > self.threshold:
                side = "above" if zs[biggest] > 0 else "below"
                text = (
                    f"{names[biggest]} is {abs(zs[biggest]):.1f}σ {side} the usual value "
                    f"for normal traffic."
                )
                other = 1 - biggest
                if abs(zs[other]) > self.threshold:
                    side2 = "above" if zs[other] > 0 else "below"
                    text += f" {names[other]} is {abs(zs[other]):.1f}σ {side2} as well."
            else:
                text = (
                    "each measurement on its own looks close to normal, but this pair "
                    "does not fit the usual pattern — the two normally move together."
                )
        else:
            text = "both measurements sit inside the normal pattern."
        self.sel_reason.setText(text)

    # -------------------------------------------------------------- actions
    def _thr_to_slider(self, value):
        return int(round((value - 1.0) / (2.8 - 1.0) * 1000))

    def _on_sensitivity(self, raw):
        self.threshold = 1.0 + (2.8 - 1.0) * raw / 1000.0
        self.threshold = round(self.threshold, 2)
        self.thr_value.setText(f"{self.threshold:.2f}σ")
        if self.data is None:
            return
        self.plot.threshold = self.threshold
        self.plot.render()
        self._update_result()
        self._update_selection()

    def _on_spread(self, index):
        self.independent = index == 0
        if self.data is not None:
            self._refresh()

    def _on_point_selected(self, index):
        self.selected = int(index)
        self._update_selection()

    def _on_columns_changed(self, _index):
        if not self.csv_path or self.data is None:
            return
        fx, fy = self.combo_x.currentText(), self.combo_y.currentText()
        if fx == fy:
            return
        try:
            data = load_traffic(self.csv_path, fx, fy, self.combo_label.currentText())
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "CSV", f"مش قادر أبني الداتا:\n{exc}")
            return
        self._set_data(data, reset_selection=True)

    def _on_fit(self):
        self._refresh()
        self.fit_btn.setText("Fitted ✓")
        QTimer.singleShot(1100, lambda: self.fit_btn.setText("Fit profile"))

    def _on_load_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open CSV", "", "CSV files (*.csv);;All files (*)")
        if path:
            self._open_csv(path)

    def _save_shot(self, path):
        self.resize(1400, 900)
        QApplication.processEvents()
        self.grab().save(path)
        QApplication.instance().quit()


def main():
    args = sys.argv[1:]
    shot = None
    if "--shot" in args:
        shot = args[args.index("--shot") + 1]
    QApplication.setAttribute(Qt.AA_DontUseNativeMenuBar, True)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    font = QFont()
    font.setFamilies(["Segoe UI", "Inter", "DejaVu Sans"])
    font.setPointSizeF(9.5)
    app.setFont(font)
    app.setStyleSheet(QSS)

    window = MainWindow(shot=shot, independent="--independent" in args)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
