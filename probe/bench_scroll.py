# -*- coding: utf-8 -*-
"""Scroll performance probe: per-frame paint cost on every page.

usage: bench_scroll.py
Runs the real config-free UI (FakeCfg), forces the window through a full
scroll pass on each page and reports average / worst frame time.
"""
import copy
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from croskeys import i18n  # noqa: E402
from croskeys.config import defaults  # noqa: E402
from croskeys.engine import Engine  # noqa: E402
from croskeys.ui import theme  # noqa: E402
from croskeys.ui.main import MainWindow  # noqa: E402

class FakeCfg(dict):
    def save(self):
        pass


def pump(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def main():
    i18n.set_lang("zh")
    theme.apply("light")
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(theme.APP_QSS)
    cfg = FakeCfg(copy.deepcopy(defaults()))
    cfg["ui"]["theme"] = "light"
    engine = Engine(cfg)
    win = MainWindow(engine, cfg, app)
    win.resize(1140, 760)
    win.show()
    pump(700)
    print("window %dx%d dpr=%.2f" % (win.width(), win.height(), win.devicePixelRatio()))

    for key in ("control", "keyboard", "device", "settings", "about"):
        win.go(key)
        pump(300)
        page = win.pages[key]
        sb = page.scroll.verticalScrollBar()
        mx = sb.maximum()
        frames = []
        if mx <= 0:
            print("%-9s not scrollable" % key)
            continue
        steps = 24
        for i in range(steps + 1):
            sb.setValue(int(mx * i / steps))
            t0 = time.perf_counter()
            win.repaint()
            QApplication.processEvents()
            frames.append((time.perf_counter() - t0) * 1000.0)
        print("%-9s range=%-5d avg=%5.1f ms  med=%5.1f ms  p90=%5.1f ms  max=%5.1f ms  -> %4.0f fps"
              % (key, mx, statistics.mean(frames), statistics.median(frames),
                 sorted(frames)[int(len(frames) * 0.9)], max(frames),
                 1000.0 / max(0.001, statistics.median(frames))))

    engine.runner.stop()
    engine.fast.stop()
    win.close()
    app.quit()


if __name__ == "__main__":
    main()
