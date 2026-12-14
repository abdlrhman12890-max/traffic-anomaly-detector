"""One place for the palette and the stylesheet.

Light surface, dark text, one restrained accent per class.
"""

PAGE = "#F3F5FA"
CARD = "#FFFFFF"
CARD_ALT = "#FAFBFE"
BORDER = "#E2E7F0"
BORDER_SOFT = "#EDF0F6"
TEXT = "#111827"
TEXT_DIM = "#5A6B84"
TEXT_FAINT = "#96A1B5"
ACCENT = "#2B55E8"
ACCENT_DARK = "#1E42C4"
ACCENT_SOFT = "#E9EEFF"
GOOD = "#0E9F6E"
WARN = "#D97706"
TRACK = "#E6EAF3"

FONT_UI = '"Segoe UI", "Inter", "Helvetica Neue", "DejaVu Sans", sans-serif'
FONT_MONO = '"Cascadia Mono", "Consolas", "SF Mono", "DejaVu Sans Mono", monospace'


QSS = f"""
QMainWindow, QWidget#page {{
    background: {PAGE};
}}
QWidget {{
    font-family: {FONT_UI};
    font-size: 12px;
    color: {TEXT};
}}
QToolTip {{
    background: {TEXT};
    color: #FFFFFF;
    border: none;
    padding: 5px 8px;
    border-radius: 6px;
}}

QFrame#card {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}
QFrame#header {{
    background: {CARD};
    border: none;
    border-bottom: 1px solid {BORDER};
}}
QFrame#divider {{
    background: {BORDER_SOFT};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

QLabel#appTitle {{
    font-size: 19px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#appSub {{
    font-size: 12px;
    color: {TEXT_DIM};
}}
QLabel#cardTitle {{
    font-size: 10px;
    font-weight: 700;
    color: {TEXT_FAINT};
}}
QLabel#muted {{
    color: {TEXT_DIM};
    font-size: 11px;
}}
QLabel#faint {{
    color: {TEXT_FAINT};
    font-size: 11px;
}}
QLabel#big {{
    font-size: 27px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#mono {{
    font-family: {FONT_MONO};
    font-size: 11px;
    color: {TEXT};
}}
QLabel#monoDim {{
    font-family: {FONT_MONO};
    font-size: 11px;
    color: {TEXT_FAINT};
}}
QLabel#paramName {{
    color: {TEXT_DIM};
    font-size: 12px;
}}
QLabel#paramValue {{
    font-family: {FONT_MONO};
    font-size: 12px;
    font-weight: 600;
    color: {ACCENT};
}}
QLabel#hint {{
    color: {TEXT_FAINT};
    font-size: 11px;
}}

QPushButton#primary {{
    background: {ACCENT};
    color: #FFFFFF;
    border: none;
    border-radius: 9px;
    padding: 9px 14px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#primary:hover {{ background: {ACCENT_DARK}; }}
QPushButton#primary:pressed {{ background: #16349B; }}

QPushButton#ghost {{
    background: {CARD};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 9px;
    padding: 9px 12px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#ghost:hover {{ background: #F6F8FD; border-color: #D2DAE8; }}
QPushButton#ghost:pressed {{ background: #EDF1F9; }}

QPushButton#mini {{
    background: {CARD};
    color: {TEXT_DIM};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 11.5px;
    font-weight: 600;
}}
QPushButton#mini:hover {{ background: #F6F8FD; color: {TEXT}; }}

QPushButton#segBtn {{
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 7px 10px;
    font-size: 12px;
    font-weight: 600;
    color: {TEXT_DIM};
}}
QPushButton#segBtn:hover {{ color: {TEXT}; }}
QPushButton#segBtn:checked {{
    background: {CARD};
    color: {ACCENT};
}}

QFrame#seg {{
    background: #EDF1F8;
    border: none;
    border-radius: 10px;
}}

QComboBox {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px 8px;
    font-size: 12px;
    color: {TEXT};
}}
QComboBox:hover {{ border-color: #CFD8E6; }}
QComboBox::drop-down {{ border: none; width: 18px; }}
QComboBox::down-arrow {{
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid {TEXT_FAINT};
    width: 0;
    height: 0;
    margin-right: 6px;
}}
QComboBox QAbstractItemView {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 4px;
    outline: none;
    selection-background-color: {ACCENT_SOFT};
    selection-color: {ACCENT};
}}

QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px 0 2px 0;
}}
QScrollBar::handle:vertical {{
    background: #D5DCE8;
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: #C2CBD9; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ height: 0px; }}
"""
