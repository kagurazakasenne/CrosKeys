# -*- coding: utf-8 -*-
"""Flick probe: measures the real QScroller tick rate during inertia.

usage: bench_flick.py
"""
import copy
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QEventLoop, QPoint, QTimer  # noqa: E402
from PySide6.QtGui import QInputDevice  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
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
    engine = Engine(cfg)
    win = MainWindow(engine, cfg, app)
    win.resize(1140, 760)
    win.show()
    pump(700)
    win.go("keyboard")
    pump(300)
    page = win.pages["keyboard"]
    sb = page.scroll.verticalScrollBar()
    sb.setValue(0)
    stamps = []
    sb.valueChanged.connect(lambda v: stamps.append(time.perf_counter()))
    dev = QTest.createTouchDevice(QInputDevice.DeviceType.TouchScreen)
    seq = QTest.touchEvent(win, dev)
    seq.press(0, QPoint(620, 650), win).commit()
    pump(16)
    for y in (620, 580, 540, 500, 460, 420, 380, 340, 300, 260):
        seq.move(0, QPoint(620, y), win).commit()
        pump(12)
    t_release = time.perf_counter()
    seq.release(0, QPoint(620, 260), win).commit()
    pump(2500)
    after = [t for t in stamps if t >= t_release]
    print("total scroll events=%d inertia events=%d" % (len(stamps), len(after)))
    if len(after) > 2:
        deltas = [(b - a) * 1000.0 for a, b in zip(after, after[1:])]
        deltas.sort()
        span = after[-1] - after[0]
        print("inertia span=%.0f ms  rate=%.1f Hz  median delta=%.1f ms  p90=%.1f ms  final=%d"
              % (span * 1000, len(after) / span if span else 0, deltas[len(deltas) // 2],
                 deltas[int(len(deltas) * 0.9)], sb.value()))
    engine.runner.stop()
    engine.fast.stop()
    win.close()
    app.quit()


if __name__ == "__main__":
    main()
