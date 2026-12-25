# -*- coding: utf-8 -*-
"""Render each page to PNG for visual review (dev tool).

usage: shot.py [outdir] [light|dark] [zh|en|ru]
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from croskeys import i18n  # noqa: E402
from croskeys.config import Config  # noqa: E402
from croskeys.engine import Engine  # noqa: E402
from croskeys.ui import theme  # noqa: E402
from croskeys.ui.main import MainWindow  # noqa: E402


def pump(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "shots")
    th = sys.argv[2] if len(sys.argv) > 2 else "light"
    lg = sys.argv[3] if len(sys.argv) > 3 else "zh"
    os.makedirs(out, exist_ok=True)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    theme.apply(th)
    i18n.set_lang(lg)
    app.setFont(theme.font(13))
    app.setStyleSheet(theme.APP_QSS)
    cfg = Config.load()
    engine = Engine(cfg)
    win = MainWindow(engine, cfg, app)
    engine.start()
    win.show()
    pump(2600)
    for key in ["control", "keyboard", "device", "settings", "about"]:
        win.go(key)
        pump(500)
        path = os.path.join(out, "%s_%s_%s.png" % (key, th, lg))
        win.grab().save(path)
        print("saved", path)
    engine.stop()
    app.quit()


if __name__ == "__main__":
    main()
