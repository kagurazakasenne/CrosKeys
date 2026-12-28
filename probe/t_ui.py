# -*- coding: utf-8 -*-
"""In-process UI test: theme switch, language switch, reset bindings reload."""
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

SHOTS = os.path.join(ROOT, "probe", "shots")


def pump(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def main():
    os.makedirs(SHOTS, exist_ok=True)
    cfg = Config.load()
    orig_theme = cfg["ui"].get("theme", "light")
    orig_lang = cfg["ui"].get("language", "zh")
    theme.apply(orig_theme)
    i18n.set_lang(orig_lang)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(theme.font(13))
    app.setStyleSheet(theme.APP_QSS)
    engine = Engine(cfg)
    win = MainWindow(engine, cfg, app)
    engine.start()
    win.show()
    pump(1500)
    print("start nav:", [item._text for _, item in win.nav_items])
    print("pages:", list(win.pages.keys()))
    print("theme:", theme.current(), "lang:", i18n.lang())

    # ---- theme -> dark (simulate clicking the segmented control) -----------
    if theme.current() == "dark":           # start from light so the switch emits
        win.pages["settings"].theme_seg.setCurrent(0, emit=True)
        pump(600)
    old_control = win.pages["control"]
    sp = win.pages["settings"]
    sp.theme_seg.setCurrent(1, emit=True)
    pump(900)
    print("after dark: theme=%s cfg.ui=%s new_page_objects=%s" % (
        theme.current(), cfg["ui"], win.pages["control"] is not old_control))
    print("  app qss uses dark bg:", "#1C1C1E" in app.styleSheet())
    win.go("settings")
    pump(300)
    win.grab().save(os.path.join(SHOTS, "reload_settings_dark_%s.png" % orig_lang))

    # ---- language -> ru ---------------------------------------------------
    win.pages["settings"].lang_seg.setCurrent(2, emit=True)
    pump(900)
    print("after ru: lang=%s nav=%s" % (i18n.lang(), [item._text for _, item in win.nav_items]))
    print("  pages keys:", list(win.pages.keys()))
    win.go("control")
    pump(500)
    win.grab().save(os.path.join(SHOTS, "reload_control_dark_ru.png"))

    # ---- language -> en ---------------------------------------------------
    win.pages["settings"].lang_seg.setCurrent(1, emit=True)
    pump(900)
    print("after en: lang=%s nav=%s" % (i18n.lang(), [item._text for _, item in win.nav_items]))
    win.go("settings")
    pump(300)
    win.grab().save(os.path.join(SHOTS, "reload_settings_dark_en.png"))

    # ---- reset bindings triggers a reload ---------------------------------
    win.go("keyboard")
    pump(200)
    before = win.pages["keyboard"]
    win.pages["keyboard"]._reset()
    pump(700)
    print("after reset: page rebuilt=%s current=%s bindings=%d" % (
        win.pages["keyboard"] is not before, win._current, len(cfg["bindings"])))

    # ---- restore original prefs -------------------------------------------
    cfg["ui"]["theme"] = orig_theme
    cfg["ui"]["language"] = orig_lang
    cfg.save()
    theme.apply(orig_theme)
    i18n.set_lang(orig_lang)
    win.reload_ui("control")
    pump(600)
    print("restored: theme=%s lang=%s cfg.ui=%s" % (theme.current(), i18n.lang(), cfg["ui"]))
    engine.stop()
    app.quit()


if __name__ == "__main__":
    main()
