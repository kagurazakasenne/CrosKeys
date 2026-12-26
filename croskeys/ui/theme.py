# -*- coding: utf-8 -*-
"""Apple-like visual language: colours, fonts, QSS — light and dark appearance.

Colours are module-level globals so widgets can keep using ``theme.TEXT`` etc.
``apply("dark")`` swaps every colour and rebuilds ``APP_QSS``; the UI is then
re-created (see MainWindow.reload_ui) so custom-painted widgets pick them up.
"""
from PySide6.QtGui import QFont, QFontDatabase

LIGHT = {
    "BG": "#F5F5F7",
    "SIDEBAR": "#EFEFF4",
    "CARD": "#FFFFFF",
    "CARD_BORDER": "rgba(0, 0, 0, 0.06)",
    "TEXT": "#1D1D1F",
    "TEXT2": "#6E6E73",
    "TEXT3": "#8E8E93",
    "SEPARATOR": "rgba(60, 60, 67, 0.10)",
    "ACCENT": "#0071E3",
    "ACCENT_HOVER": "#0077ED",
    "ACCENT_PRESS": "#0062C4",
    "GREEN": "#34C759",
    "RED": "#FF3B30",
    "ORANGE": "#FF9F0A",
    "YELLOW": "#FFD60A",
    "FILL": "#E9E9EB",
    "FILL2": "#F2F2F7",
    "FILL_HOVER": "#E8E8ED",
    "TRACK": "#E5E5EA",
    "TOGGLE_OFF": "#E3E3E8",
    "KNOB": "#FFFFFF",
    "SEG_TRACK": "#E4E4E9",
    "SEG_PILL": "#FFFFFF",
    "SEG_SHADOW": 26,
    "BTN_BG": "#FFFFFF",
    "BTN_BORDER": "#D2D2D7",
    "BTN_HOVER": "#F7F7F9",
    "BTN_PRESS": "#ECECEF",
    "BTN_DISABLED_BG": "#F5F5F7",
    "BTN_DISABLED_FG": "#B0B0B5",
    "KEYCAP_BG": "#FFFFFF",
    "KEYCAP_BORDER": "#D2D2D7",
    "KEYCAP_BOTTOM": "#C0C0C6",
    "KEYCAP_FG": "#1D1D1F",
    "KEYCAP_ACCENT_BG": "#EAF3FF",
    "KEYCAP_ACCENT_BORDER": "#BFD9F7",
    "KEYCAP_ACCENT_BOTTOM": "#A9CCF3",
    "KEYCAP_ACCENT_FG": "#0071E3",
    "ACCENT_SOFT": "#F2F7FE",
    "ACCENT_SOFT_HOVER": "#DCEBFF",
    "ACCENT_SOFT_BORDER": "#C9E0FF",
    "ACCENT_SOFT_FG": "#0064D2",
    "NAV_SEL_RGB": (0, 0, 0),
    "NAV_SEL_A": 24,
    "NAV_HOVER_RGB": (0, 0, 0),
    "NAV_HOVER_A": 10,
    "NAV_TEXT": "#3A3A3C",
    "SCROLL_HANDLE": "rgba(60, 60, 67, 0.28)",
    "SCROLL_HANDLE_HOVER": "rgba(60, 60, 67, 0.45)",
    "MENU_BG": "#FFFFFF",
    "MENU_BORDER": "rgba(0, 0, 0, 0.10)",
    "MENU_FG": "#1D1D1F",
    "MENU_SEP": "rgba(60, 60, 67, 0.12)",
    "TOOLTIP_BG": "#1D1D1F",
    "TOOLTIP_FG": "#FFFFFF",
    "NOTICE_BG": "#FFF6E5",
    "NOTICE_BORDER": "rgba(255, 159, 10, 0.45)",
    "NOTICE_FG": "#8A5300",
    "NOTICE_ICON": "#D97A00",
}

DARK = {
    "BG": "#1C1C1E",
    "SIDEBAR": "#242426",
    "CARD": "#2C2C2E",
    "CARD_BORDER": "rgba(255, 255, 255, 0.08)",
    "TEXT": "#F5F5F7",
    "TEXT2": "#AEAEB2",
    "TEXT3": "#8E8E93",
    "SEPARATOR": "rgba(255, 255, 255, 0.10)",
    "ACCENT": "#0A84FF",
    "ACCENT_HOVER": "#409CFF",
    "ACCENT_PRESS": "#0071E3",
    "GREEN": "#30D158",
    "RED": "#FF453A",
    "ORANGE": "#FF9F0A",
    "YELLOW": "#FFD60A",
    "FILL": "#3A3A3C",
    "FILL2": "#323234",
    "FILL_HOVER": "#3E3E40",
    "TRACK": "#48484A",
    "TOGGLE_OFF": "#48484A",
    "KNOB": "#FFFFFF",
    "SEG_TRACK": "#3A3A3C",
    "SEG_PILL": "#636366",
    "SEG_SHADOW": 70,
    "BTN_BG": "#3A3A3C",
    "BTN_BORDER": "#545458",
    "BTN_HOVER": "#444447",
    "BTN_PRESS": "#505054",
    "BTN_DISABLED_BG": "#2C2C2E",
    "BTN_DISABLED_FG": "#6E6E73",
    "KEYCAP_BG": "#48484A",
    "KEYCAP_BORDER": "#5A5A5E",
    "KEYCAP_BOTTOM": "#2C2C2E",
    "KEYCAP_FG": "#F5F5F7",
    "KEYCAP_ACCENT_BG": "#0F3A66",
    "KEYCAP_ACCENT_BORDER": "#1B5FA8",
    "KEYCAP_ACCENT_BOTTOM": "#0A2A4D",
    "KEYCAP_ACCENT_FG": "#7CC0FF",
    "ACCENT_SOFT": "#1F2E42",
    "ACCENT_SOFT_HOVER": "#27394F",
    "ACCENT_SOFT_BORDER": "#2C4A6B",
    "ACCENT_SOFT_FG": "#64B5FF",
    "NAV_SEL_RGB": (255, 255, 255),
    "NAV_SEL_A": 28,
    "NAV_HOVER_RGB": (255, 255, 255),
    "NAV_HOVER_A": 14,
    "NAV_TEXT": "#D1D1D6",
    "SCROLL_HANDLE": "rgba(255, 255, 255, 0.24)",
    "SCROLL_HANDLE_HOVER": "rgba(255, 255, 255, 0.42)",
    "MENU_BG": "#2C2C2E",
    "MENU_BORDER": "rgba(255, 255, 255, 0.14)",
    "MENU_FG": "#F5F5F7",
    "MENU_SEP": "rgba(255, 255, 255, 0.12)",
    "TOOLTIP_BG": "#F5F5F7",
    "TOOLTIP_FG": "#1D1D1F",
    "NOTICE_BG": "#3A2E1C",
    "NOTICE_BORDER": "rgba(255, 159, 10, 0.40)",
    "NOTICE_FG": "#FFD08A",
    "NOTICE_ICON": "#FFB340",
}

FONT_CANDIDATES = ["Segoe UI Variable Display", "Segoe UI Variable Text", "Segoe UI",
                   "Microsoft YaHei UI", "Microsoft YaHei"]

_THEME = "light"
APP_QSS = ""


def pick_fonts():
    fams = set(QFontDatabase.families())
    chosen = [f for f in FONT_CANDIDATES if f in fams]
    return chosen or ["Segoe UI"]


_FAMILIES = None


def families():
    global _FAMILIES
    if _FAMILIES is None:
        _FAMILIES = pick_fonts()
    return _FAMILIES


_FONT_CACHE = {}


def font(size=13, weight=QFont.Weight.Normal, spacing=0.0):
    """Cached QFont: custom-painted widgets call this from paintEvent, so a
    cache hit avoids rebuilding the font (and re-resolving the families) on
    every frame.  QFont is implicitly shared, callers must not mutate it."""
    key = (size, weight, spacing)
    f = _FONT_CACHE.get(key)
    if f is None:
        f = QFont()
        f.setFamilies(families())
        f.setPixelSize(int(size))
        f.setWeight(weight)
        if spacing:
            f.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 100 + spacing)
        f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        _FONT_CACHE[key] = f
    return f


def _build_qss():
    return f"""
QWidget {{
    color: {TEXT};
    background: transparent;
}}
QMainWindow, #root {{
    background: {BG};
}}
#sidebar {{
    background: {SIDEBAR};
    border-right: 1px solid {SEPARATOR};
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 14px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {SCROLL_HANDLE};
    border-radius: 5px;
    min-height: 48px;
}}
QScrollBar::handle:vertical:hover {{
    background: {SCROLL_HANDLE_HOVER};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QToolTip {{
    background: {TOOLTIP_BG};
    color: {TOOLTIP_FG};
    border: none;
    padding: 6px 10px;
    border-radius: 7px;
    font-size: 13px;
}}
"""


def menu_qss():
    """Menus are sized for fingers: taller rows, generous padding."""
    return f"""
QMenu {{ background: {MENU_BG}; border: 1px solid {MENU_BORDER}; border-radius: 12px; padding: 8px; }}
QMenu::item {{ padding: 10px 26px 10px 16px; border-radius: 8px; font-size: 13.5px; color: {MENU_FG}; background: transparent; }}
QMenu::item:selected {{ background: {ACCENT}; color: #FFFFFF; }}
QMenu::item:disabled {{ color: {TEXT3}; }}
QMenu::separator {{ height: 1px; background: {MENU_SEP}; margin: 6px 10px; }}
QMenu::indicator {{ width: 0px; }}
QMenu::right-arrow {{ width: 10px; height: 10px; margin-right: 8px; }}
"""


def apply(name):
    """Switch the active palette ('light' | 'dark') and rebuild the QSS."""
    global _THEME, APP_QSS
    _THEME = "dark" if name == "dark" else "light"
    pal = DARK if _THEME == "dark" else LIGHT
    g = globals()
    for k, v in pal.items():
        g[k] = v
    APP_QSS = _build_qss()
    return _THEME


def current():
    return _THEME


apply("light")
