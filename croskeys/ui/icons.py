# -*- coding: utf-8 -*-
"""SF-Symbols-like line icons rendered from inline SVG."""
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# 24x24 viewBox, stroke based
ICONS = {
    "control": '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="14" width="8" height="6" rx="2"/><rect x="13" y="14" width="8" height="6" rx="2"/>',
    "keyboard": '<rect x="2.5" y="6" width="19" height="12" rx="2.5"/><path d="M6.5 10h.01M10 10h.01M13.5 10h.01M17 10h.01M7.5 14h9"/>',
    "fan": '<circle cx="12" cy="12" r="2.2"/><path d="M12 9.8c0-3.2 1.3-5.3 3.4-5.3 1.8 0 2.9 1.5 2.9 3.2 0 2.2-2.4 3.1-6.3 2.1z"/><path d="M14.2 12c3.2 0 5.3 1.3 5.3 3.4 0 1.8-1.5 2.9-3.2 2.9-2.2 0-3.1-2.4-2.1-6.3z"/><path d="M9.8 12c0 3.2-1.3 5.3-3.4 5.3-1.8 0-2.9-1.5-2.9-3.2 0-2.2 2.4-3.1 6.3-2.1z"/><path d="M12 14.2c0 3.2-1.3 5.3-3.4 5.3"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M18.7 5.3l-1.6 1.6M6.9 17.1l-1.6 1.6"/>',
    "light": '<path d="M12 3.5a5.5 5.5 0 0 0-3.2 9.9c.5.4.8.9.8 1.5v.6h4.8v-.6c0-.6.3-1.1.8-1.5A5.5 5.5 0 0 0 12 3.5z"/><path d="M9.8 18.2h4.4M10.6 20.6h2.8"/>',
    "speaker": '<path d="M4 9.5v5h3.2l4.3 3.8V5.7L7.2 9.5H4z"/><path d="M15.2 9.2a4 4 0 0 1 0 5.6M17.8 6.8a7.4 7.4 0 0 1 0 10.4"/>',
    "speaker_mute": '<path d="M4 9.5v5h3.2l4.3 3.8V5.7L7.2 9.5H4z"/><path d="M15.5 9.5l5 5M20.5 9.5l-5 5"/>',
    "command": '<path d="M9 9V6.8A2.8 2.8 0 1 0 6.2 9.6H9zm0 0h6m-6 0v6m6-6V6.8A2.8 2.8 0 1 1 17.8 9.6H15zm0 0v6m0 0v2.2a2.8 2.8 0 1 0 2.8-2.8H15zm0 0H9m0 0v2.2A2.8 2.8 0 1 1 6.2 14.4H9z"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6h.01"/>',
    "chevron_down": '<path d="M6 9.5l6 6 6-6"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><path d="M12 3.2v2.3M12 18.5v2.3M3.2 12h2.3M18.5 12h2.3M5.8 5.8l1.6 1.6M16.6 16.6l1.6 1.6M18.2 5.8l-1.6 1.6M7.4 16.6l-1.6 1.6"/>',
    "sliders": '<path d="M5 7h14M5 12h14M5 17h14"/><circle cx="9" cy="7" r="1.8" fill="white"/><circle cx="15" cy="12" r="1.8" fill="white"/><circle cx="8" cy="17" r="1.8" fill="white"/>',
    "fullscreen": '<path d="M4 9V5h4M20 9V5h-4M4 15v4h4M20 15v4h-4"/>',
    "reload": '<path d="M19.5 12a7.5 7.5 0 1 1-2.4-5.5"/><path d="M19.5 5v4.5H15"/>',
    "arrow_left": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    "overview": '<rect x="4" y="5" width="7" height="6" rx="1.5"/><rect x="13" y="5" width="7" height="6" rx="1.5"/><rect x="4" y="13" width="7" height="6" rx="1.5"/><rect x="13" y="13" width="7" height="6" rx="1.5"/>',
    "moon": '<path d="M19 14.5A7.8 7.8 0 0 1 9.5 5 7.8 7.8 0 1 0 19 14.5z"/>',
    "escape": '<path d="M9 8l-4 4 4 4"/><path d="M5 12h9a5 5 0 0 0 5-5"/>',
    "delete": '<path d="M9 5h10.5v14H9L3.5 12 9 5z"/><path d="M12.5 9.5l4 5M16.5 9.5l-4 5"/>',
    "sparkle": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z"/>',
    "camera": '<rect x="3.5" y="5.5" width="17" height="13" rx="2.5"/><circle cx="12" cy="12" r="3.2"/>',
    "mic": '<rect x="9" y="3.5" width="6" height="10.5" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v2.5"/>',
    "mic_mute": '<rect x="9" y="3.5" width="6" height="10.5" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v2.5"/><path d="M4.5 4.5l15 15"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="9.5" rx="2.5"/><path d="M8.2 10.5V8a3.8 3.8 0 0 1 7.6 0v2.5"/>',
    "play_pause": '<path d="M6.5 5.2v13.6L14 12 6.5 5.2z"/><path d="M16.8 5.5v13M19.8 5.5v13"/>',
    "capslock": '<path d="M12 4.5l6.5 6.5h-3.8v4.2H9.3V11H5.5L12 4.5z"/><path d="M8 19h8"/>',
    "touchpad": '<rect x="5.5" y="3.5" width="13" height="17" rx="2.5"/><path d="M5.5 16h13"/><path d="M9.5 16v4.5M14.5 16v4.5"/>',
    "battery": '<rect x="2.5" y="7.5" width="16.5" height="9" rx="2.2"/><path d="M21.5 10.5v3"/><path d="M6 12h5.5"/>',
}

_cache = {}


def pixmap(name, color="#1D1D1F", size=20, stroke=1.8, dpr=2.0):
    key = (name, color, size, stroke, dpr)
    if key in _cache:
        return _cache[key]
    inner = ICONS.get(name, ICONS["info"])
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           'stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round">%s</svg>'
           % (color, stroke, inner))
    r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    r.render(p)
    p.end()
    pm.setDevicePixelRatio(dpr)
    _cache[key] = pm
    return pm


def app_icon_pixmap(size=256):
    """Squircle blue gradient with a white keyboard glyph (for window/tray)."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPen
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    m = size * 0.06
    rect = QRectF(m, m, size - 2 * m, size - 2 * m)
    g = QLinearGradient(rect.topLeft(), rect.bottomRight())
    g.setColorAt(0.0, QColor("#3AA0FF"))
    g.setColorAt(1.0, QColor("#0055D4"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(rect, size * 0.225, size * 0.225)

    # keyboard glyph
    kw, kh = size * 0.52, size * 0.34
    kx, ky = (size - kw) / 2, (size - kh) / 2 + size * 0.01
    p.setPen(QPen(QColor(255, 255, 255, 240), size * 0.045, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(kx, ky, kw, kh), size * 0.06, size * 0.06)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 240))
    r = size * 0.022
    for row, n in ((0.28, 5), (0.5, 5)):
        for i in range(n):
            cx = kx + kw * (0.14 + 0.72 * i / (n - 1))
            cy = ky + kh * row
            p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))
    # space bar
    p.drawRoundedRect(QRectF(kx + kw * 0.3, ky + kh * 0.7, kw * 0.4, size * 0.04), r, r)
    p.end()
    return pm
