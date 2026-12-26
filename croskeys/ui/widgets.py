# -*- coding: utf-8 -*-
"""Custom Apple-style widgets."""
from PySide6.QtCore import (QEvent, QEasingCurve, QRectF, QSize, Qt, QVariantAnimation,
                            Signal)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from . import icons, theme


def label(text="", size=13, weight=QFont.Weight.Normal, color=None, wrap=False):
    lab = QLabel(text)
    lab.setFont(theme.font(size, weight))
    lab.setStyleSheet("color: %s; background: transparent;" % (color or theme.TEXT))
    if wrap:
        lab.setWordWrap(True)
    return lab


def icon_label(name, color=None, size=18, stroke=1.8):
    lab = QLabel()
    lab.setPixmap(icons.pixmap(name, color or theme.TEXT2, size, stroke))
    lab.setFixedSize(size + 2, size + 2)
    lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lab.setStyleSheet("background: transparent;")
    return lab


class Card(QFrame):
    """Rounded surface with a hairline border.

    Deliberately flat: a QGraphicsDropShadowEffect costs a software blur on
    every repaint (60-85 ms per frame at 2x DPI, i.e. ~15 fps while scrolling),
    while the border keeps the same grouped-list look for free.
    """

    def __init__(self, parent=None, padding=(22, 20, 22, 20), spacing=14, radius=18):
        super().__init__(parent)
        self.setObjectName("card")
        self.setStyleSheet(
            "QFrame#card { background: %s; border-radius: %dpx; border: 1px solid %s; }"
            % (theme.CARD, radius, theme.CARD_BORDER))
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(*padding)
        self.body.setSpacing(spacing)

    def header(self, icon_name, title, subtitle=None, right=None, icon_color=None):
        row = QHBoxLayout()
        row.setSpacing(10)
        if icon_name:
            ic = icon_label(icon_name, icon_color or theme.ACCENT, 20)
            row.addWidget(ic)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(label(title, 15, QFont.Weight.DemiBold, theme.TEXT))
        if subtitle:
            texts.addWidget(label(subtitle, 12, QFont.Weight.Normal, theme.TEXT2))
        row.addLayout(texts)
        row.addStretch(1)
        if right is not None:
            row.addWidget(right, 0, Qt.AlignmentFlag.AlignVCenter)
        self.body.addLayout(row)
        return row


class Separator(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(1)
        self.setStyleSheet("background: %s; border: none;" % theme.SEPARATOR)


# ------------------------------------------------------------- ToggleSwitch ---
class ToggleSwitch(QAbstractButton):
    """Pill switch sized for touch (60 x 38)."""

    W, H = 60, 38

    def __init__(self, checked=False, parent=None, color=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._offset = 1.0 if checked else 0.0
        self._on_color = QColor(color or theme.GREEN)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._anim_step)
        self.toggled.connect(self._start)

    def _anim_step(self, v):
        self._offset = float(v)
        self.update()

    def _start(self, on):
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        off = QColor(theme.TOGGLE_OFF)
        on = self._on_color
        t = self._offset
        col = QColor(int(off.red() + (on.red() - off.red()) * t),
                     int(off.green() + (on.green() - off.green()) * t),
                     int(off.blue() + (on.blue() - off.blue()) * t))
        if not self.isEnabled():
            col.setAlpha(120)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), h / 2.0, h / 2.0)
        knob = h - 8.0
        kx = 4.0 + t * (w - h)
        p.setBrush(QColor(0, 0, 0, 28))
        p.drawEllipse(QRectF(kx + 1.5, 3.0, knob, knob))
        p.setBrush(QColor(theme.KNOB))
        p.drawEllipse(QRectF(kx, 2.0, knob, knob))
        p.end()

    def sizeHint(self):
        return QSize(self.W, self.H)


# ------------------------------------------------------------------- Slider ---
class Slider(QWidget):
    valueChanged = Signal(int)

    def __init__(self, minimum=0, maximum=100, value=0, accent=None, parent=None):
        super().__init__(parent)
        self._min, self._max = minimum, maximum
        self._value = value
        self._accent = QColor(accent or theme.ACCENT)
        self._drag = False
        self._touch_id = None
        self.setFixedHeight(42)          # comfortable finger target
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # take touch events directly so a finger drag adjusts the value instead
        # of scrolling the page underneath
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self._pad = 14

    def value(self):
        return self._value

    def setValue(self, v, emit=False):
        v = max(self._min, min(self._max, int(round(v))))
        if v != self._value:
            self._value = v
            self.update()
            if emit:
                self.valueChanged.emit(v)
        return self._value

    def _x_to_value(self, x):
        w = max(1, self.width() - 2 * self._pad)
        t = max(0.0, min(1.0, (x - self._pad) / w))
        return self._min + t * (self._max - self._min)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self._drag = True
            self.setValue(self._x_to_value(e.position().x()), emit=True)

    def mouseMoveEvent(self, e):
        if self._drag and self.isEnabled():
            self.setValue(self._x_to_value(e.position().x()), emit=True)

    def mouseReleaseEvent(self, e):
        self._drag = False

    def touchEvent(self, e):
        pts = e.points()
        if not pts:
            e.ignore()
            return
        pt = pts[0]
        if e.type() == QEvent.Type.TouchBegin:
            if not self.isEnabled():
                e.ignore()
                return
            self._touch_id = pt.id()
            self._drag = True
            self.setValue(self._x_to_value(pt.position().x()), emit=True)
        elif e.type() == QEvent.Type.TouchUpdate:
            if self._drag and pt.id() == self._touch_id:
                self.setValue(self._x_to_value(pt.position().x()), emit=True)
        elif e.type() in (QEvent.Type.TouchEnd, QEvent.Type.TouchCancel):
            self._drag = False
            self._touch_id = None
        e.accept()

    def wheelEvent(self, e):
        if self.isEnabled():
            step = 1 if (e.modifiers() & Qt.KeyboardModifier.ShiftModifier) else 3
            d = step if e.angleDelta().y() > 0 else -step
            self.setValue(self._value + d, emit=True)
            e.accept()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = self.width()
        cy = self.height() / 2.0
        x0, x1 = self._pad, w - self._pad
        t = (self._value - self._min) / float(max(1, self._max - self._min))
        kx = x0 + t * (x1 - x0)
        track_h = 8.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.TRACK))
        p.drawRoundedRect(QRectF(x0, cy - track_h / 2, x1 - x0, track_h), 4, 4)
        accent = QColor(self._accent)
        if not self.isEnabled():
            accent.setAlpha(90)
        p.setBrush(accent)
        p.drawRoundedRect(QRectF(x0, cy - track_h / 2, max(0.0, kx - x0), track_h), 4, 4)
        # knob
        p.setBrush(QColor(0, 0, 0, 30))
        p.drawEllipse(QRectF(kx - 13, cy - 11, 28, 28))
        p.setBrush(QColor(theme.KNOB))
        p.setPen(QPen(QColor(0, 0, 0, 22), 1))
        p.drawEllipse(QRectF(kx - 14, cy - 14, 28, 28))
        p.end()


# --------------------------------------------------------------- Segmented ---
class Segmented(QWidget):
    changed = Signal(int)
    H = 40

    def __init__(self, items, current=0, parent=None, min_seg=64, pad=26, max_width=None):
        super().__init__(parent)
        self._items = list(items)
        self._index = current
        self._min_seg = min_seg
        self._pad = pad
        self._max_width = max_width
        self.setFixedHeight(self.H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self._hover = -1
        self._w = None

    def current(self):
        return self._index

    def setCurrent(self, i, emit=False):
        i = max(0, min(len(self._items) - 1, int(i)))
        if i != self._index:
            self._index = i
            self.update()
            if emit:
                self.changed.emit(i)

    def _seg_width(self):
        if self._w is None:
            fm = QFontMetrics(theme.font(13, QFont.Weight.DemiBold))
            w = max(self._min_seg, max(fm.horizontalAdvance(t) for t in self._items) + self._pad)
            if self._max_width and self._items:
                w = min(w, int(self._max_width) // len(self._items))
            self._w = w
        return self._w

    def sizeHint(self):
        return QSize(self._seg_width() * len(self._items) + 4, self.H)

    def _index_at(self, x):
        sw = self.width() / float(len(self._items))
        return max(0, min(len(self._items) - 1, int(x // sw)))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            i = self._index_at(e.position().x())
            if i != self._index:
                self._index = i
                self.update()
                self.changed.emit(i)

    def mouseMoveEvent(self, e):
        h = self._index_at(e.position().x())
        if h != self._hover:
            self._hover = h
            self.update()

    def leaveEvent(self, e):
        self._hover = -1
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.SEG_TRACK))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 11, 11)
        n = len(self._items)
        sw = w / float(n)
        sel = QRectF(2 + self._index * sw, 2, sw - 4, h - 4)
        # shadow + pill
        p.setBrush(QColor(0, 0, 0, theme.SEG_SHADOW))
        p.drawRoundedRect(sel.adjusted(0, 1.2, 0, 1.2), 9, 9)
        p.setBrush(QColor(theme.SEG_PILL))
        p.drawRoundedRect(sel, 9, 9)
        for i, t in enumerate(self._items):
            r = QRectF(i * sw, 0, sw, h)
            f = theme.font(13.5, QFont.Weight.DemiBold if i == self._index else QFont.Weight.Medium)
            p.setFont(f)
            p.setPen(QColor(theme.TEXT if i == self._index else theme.TEXT2))
            fm = QFontMetrics(f)
            txt = fm.elidedText(t, Qt.TextElideMode.ElideRight, int(sw) - 8)
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, txt)
        p.end()


# ---------------------------------------------------------------- KeyCap ---
class KeyCap(QLabel):
    def __init__(self, text, parent=None, accent=False):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFont(theme.font(12.5, QFont.Weight.DemiBold))
        self._accent = accent
        self.setStyleSheet(
            "QLabel { background: %s; color: %s; border: 1px solid %s; border-bottom: 2px solid %s;"
            " border-radius: 8px; padding: 4px 10px; }"
            % (theme.KEYCAP_ACCENT_BG if accent else theme.KEYCAP_BG,
               theme.KEYCAP_ACCENT_FG if accent else theme.KEYCAP_FG,
               theme.KEYCAP_ACCENT_BORDER if accent else theme.KEYCAP_BORDER,
               theme.KEYCAP_ACCENT_BOTTOM if accent else theme.KEYCAP_BOTTOM))
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)


# ---------------------------------------------------------------- Buttons ---
def make_button(text, kind="secondary", icon_name=None, small=False, parent=None):
    btn = QPushButton(text, parent)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    h = 34 if small else 38
    radius = h // 2
    fs = 12.5 if small else 13.5
    pad = "0 14px" if small else "0 18px"
    if icon_name:
        btn.setIcon(icons.pixmap(icon_name, "#FFFFFF" if kind == "primary" else theme.ACCENT, 15, 2.0))
        btn.setIconSize(QSize(15, 15))
    styles = {
        "secondary": ("background: %s; color: %s; border: 1px solid %s;" % (theme.BTN_BG, theme.TEXT, theme.BTN_BORDER),
                      "background: %s; color: %s; border: 1px solid %s;" % (theme.BTN_HOVER, theme.TEXT, theme.BTN_BORDER),
                      "background: %s; color: %s; border: 1px solid %s;" % (theme.BTN_PRESS, theme.TEXT, theme.BTN_BORDER),
                      "background: %s; color: %s; border: 1px solid %s;" % (theme.BTN_DISABLED_BG, theme.BTN_DISABLED_FG, theme.SEPARATOR)),
        "tinted": ("background: rgba(0, 113, 227, 0.10); color: %s; border: none;" % theme.ACCENT,
                   "background: rgba(0, 113, 227, 0.17); color: %s; border: none;" % theme.ACCENT,
                   "background: rgba(0, 113, 227, 0.24); color: %s; border: none;" % theme.ACCENT,
                   "background: rgba(0, 113, 227, 0.05); color: #9DC2EA; border: none;"),
        "plain": ("background: transparent; color: %s; border: none;" % theme.ACCENT,
                  "background: rgba(0, 113, 227, 0.08); color: %s; border: none;" % theme.ACCENT,
                  "background: rgba(0, 113, 227, 0.15); color: %s; border: none;" % theme.ACCENT,
                  "background: transparent; color: #9DC2EA; border: none;"),
        "danger": ("background: rgba(255, 59, 48, 0.10); color: %s; border: none;" % theme.RED,
                   "background: rgba(255, 59, 48, 0.17); color: %s; border: none;" % theme.RED,
                   "background: rgba(255, 59, 48, 0.24); color: %s; border: none;" % theme.RED,
                   "background: rgba(255, 59, 48, 0.05); color: #F2A8A3; border: none;"),
    }
    n, hv, pr, dis = styles[kind]
    btn.setStyleSheet(
        "QPushButton { %s border-radius: %dpx; padding: %s; font-size: %dpx; font-weight: 600; }"
        "QPushButton:hover { %s } QPushButton:pressed { %s } QPushButton:disabled { %s }"
        % (n, radius, pad, fs, hv, pr, dis))
    btn.setFixedHeight(h)
    return btn


# ---------------------------------------------------------------- NavItem ---
class NavItem(QAbstractButton):
    def __init__(self, icon_name, text, parent=None):
        super().__init__(parent)
        self._icon = icon_name
        self._text = text
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedHeight(46)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._hover = False

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        sel = self.isChecked()
        if sel:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.NAV_SEL_RGB[0], theme.NAV_SEL_RGB[1], theme.NAV_SEL_RGB[2], theme.NAV_SEL_A))
            p.drawRoundedRect(QRectF(0, 0, w, h), 11, 11)
        elif self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.NAV_HOVER_RGB[0], theme.NAV_HOVER_RGB[1], theme.NAV_HOVER_RGB[2], theme.NAV_HOVER_A))
            p.drawRoundedRect(QRectF(0, 0, w, h), 11, 11)
        col = theme.ACCENT if sel else theme.TEXT2
        pm = icons.pixmap(self._icon, col, 20, 1.9)
        p.drawPixmap(int(13), int((h - 20) / 2), pm)
        p.setFont(theme.font(14, QFont.Weight.DemiBold if sel else QFont.Weight.Medium))
        p.setPen(QColor(theme.TEXT if sel else theme.NAV_TEXT))
        p.drawText(QRectF(44, 0, w - 50, h), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self._text)
        p.end()


# ------------------------------------------------------------- small helpers ---
def hbox(*widgets, spacing=10, margins=(0, 0, 0, 0), align=None):
    lay = QHBoxLayout()
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    for w in widgets:
        if w is None:
            lay.addStretch(1)
            continue
        if isinstance(w, int):
            lay.addSpacing(w)
            continue
        if isinstance(w, tuple):  # (widget, stretch)
            lay.addWidget(w[0], w[1])
            continue
        if align is not None:
            lay.addWidget(w, 0, align)
        else:
            lay.addWidget(w)
    return lay
