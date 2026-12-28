# -*- coding: utf-8 -*-
"""Touchscreen adaptation checks (no hardware access, in-memory config)."""
import copy
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QEventLoop, QPoint, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QInputDevice  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (QApplication, QMenu, QScroller,  # noqa: E402
                               QScrollerProperties)

from croskeys import i18n  # noqa: E402
from croskeys.config import defaults  # noqa: E402
from croskeys.engine import Engine  # noqa: E402
from croskeys.ui import theme  # noqa: E402
from croskeys.ui.main import MainWindow  # noqa: E402
from croskeys.ui.pages import (ACTION_GROUPS, action_menu)  # noqa: E402
from croskeys.ui.widgets import NavItem, Segmented, Slider, ToggleSwitch, make_button  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print("%-44s %s %s" % (name, "OK" if cond else "FAIL", extra))
    if not cond:
        fails.append(name)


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
    engine.available["ec"] = False     # pure UI test: never touch real EC hardware
    win = MainWindow(engine, cfg, app)
    win.resize(1140, 760)
    win.show()
    pump(700)
    dev = QTest.createTouchDevice(QInputDevice.DeviceType.TouchScreen)

    # ---- 1. pages are built lazily; every page has kinetic touch scrolling --
    check("pages built lazily", set(win.pages) == {"control"}, str(list(win.pages)))
    for key in ("control", "keyboard", "device", "settings", "about"):
        win.pages[key]                      # built on first access
    for key, page in win.pages.items():
        vp = page.scroll.viewport()
        rate = QScroller.scroller(vp).scrollerProperties().scrollMetric(
            QScrollerProperties.ScrollMetric.FrameRate)
        ok = (vp.testAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents)
              and QScroller.hasScroller(vp) and bool(QScroller.grabbedGesture(vp))
              and rate == QScrollerProperties.FrameRates.Fps60)
        check("scroll gesture armed: %s" % key, ok)

    # ---- 1b. hidden in tray: polling slows down, widget updates deferred ---
    win.go("device")
    pump(120)
    dpage = win.pages["device"]
    win.hide()
    pump(120)
    check("hide slows background polling", engine.ui_visible is False)
    engine.kb_duty = 65535
    engine.sig_state.emit("kb")
    pump(60)
    check("hidden: page update deferred", dpage.bl_big.text() != "100%", dpage.bl_big.text())
    win.show()
    pump(150)
    check("show flushes deferred updates",
          engine.ui_visible is True and dpage.bl_big.text() == "100%", dpage.bl_big.text())
    engine.kb_duty = 0
    engine.sig_state.emit("kb")
    pump(60)
    check("visible: page updates immediately", dpage.bl_big.text() == "0%", dpage.bl_big.text())

    # ---- 1b. paint helpers are cached (scroll hot path) -------------------
    from PySide6.QtGui import QFont as _QFont
    check("theme.font cached", theme.font(13.5, _QFont.Weight.DemiBold)
          is theme.font(13.5, _QFont.Weight.DemiBold))

    # ---- 2. finger swipe scrolls a real page (over a card / label) -------
    win.go("keyboard")
    pump(300)
    page = win.pages["keyboard"]
    sb = page.scroll.verticalScrollBar()
    check("keyboard page scrollable", sb.maximum() > 100, "max=%d" % sb.maximum())
    seq = QTest.touchEvent(win, dev)
    seq.press(0, QPoint(620, 620), win).commit()
    pump(20)
    for y in (540, 460, 380, 300, 220):
        seq.move(0, QPoint(620, y), win).commit()
        pump(20)
    seq.release(0, QPoint(620, 220), win).commit()
    pump(600)
    check("finger swipe scrolls page", sb.value() > 100, "value=%d" % sb.value())
    # swipe back down
    v_before = sb.value()
    seq = QTest.touchEvent(win, dev)
    seq.press(0, QPoint(620, 200), win).commit()
    pump(20)
    for y in (280, 360, 440, 520, 600):
        seq.move(0, QPoint(620, y), win).commit()
        pump(20)
    seq.release(0, QPoint(620, 600), win).commit()
    pump(600)
    check("finger swipe scrolls back", sb.value() < v_before, "value=%d" % sb.value())

    # ---- 3. slider follows the finger and does not scroll the page --------
    win.go("control")
    pump(400)
    cpage = win.pages["control"]
    csb = cpage.scroll.verticalScrollBar()
    s0 = csb.value()
    sl = cpage.kb_slider
    sl.setValue(0)
    got = []
    sl.valueChanged.connect(got.append)
    tl = sl.mapTo(win, QPoint(0, 0))
    y = tl.y() + sl.height() // 2
    x1 = tl.x() + 14 + int((sl.width() - 28) * 0.2)
    x2 = tl.x() + 14 + int((sl.width() - 28) * 0.8)
    seq = QTest.touchEvent(win, dev)
    seq.press(0, QPoint(x1, y), win).commit()
    pump(20)
    seq.move(0, QPoint(x2, y), win).commit()
    pump(20)
    seq.release(0, QPoint(x2, y), win).commit()
    pump(200)
    check("slider drags with finger", abs(sl.value() - 80) <= 4 and len(got) >= 2,
          "value=%d events=%d" % (sl.value(), len(got)))
    check("slider drag does not scroll page", csb.value() == s0,
          "%d -> %d" % (s0, csb.value()))

    # ---- 4. finger tap on a toggle switch ---------------------------------
    t = ToggleSwitch(False)
    t.show()
    pump(100)
    before = t.isChecked()
    seq = QTest.touchEvent(t, dev)
    seq.press(0, QPoint(t.width() // 2, t.height() // 2), t).commit()
    pump(30)
    seq.release(0, QPoint(t.width() // 2, t.height() // 2), t).commit()
    pump(150)
    check("finger tap toggles switch", t.isChecked() != before)
    t.close()

    # ---- 5. touch target sizes --------------------------------------------
    check("toggle size >= 60x38", t.width() >= 60 and t.height() >= 38, "%dx%d" % (t.width(), t.height()))
    check("slider height >= 42", sl.height() >= 42, str(sl.height()))
    seg = cpage.fan_seg
    check("segmented height >= 40", seg.height() >= 40, str(seg.height()))
    b_small = make_button("x", small=True)
    b_norm = make_button("y")
    check("button heights >= 34/38", b_small.height() >= 34 and b_norm.height() >= 38,
          "%d/%d" % (b_small.height(), b_norm.height()))
    nav = win.nav_items[0][1]
    check("nav item height >= 46", nav.height() >= 46, str(nav.height()))
    # every button on the control page is at least 34 px tall
    small = [b for b in cpage.findChildren(type(b_small))
             if b.isVisible() and b.height() < 34]
    check("no tiny buttons on control page", not small, str([(b.text(), b.height()) for b in small][:4]))

    # ---- 6. grouped action menu -------------------------------------------
    picked = []
    m = action_menu(None, "brightness_up", picked.append)
    acts = m.actions()
    subs = [a for a in acts if a.menu() is not None]
    check("action menu has 7 groups", len(subs) == len(ACTION_GROUPS) == 7, str(len(subs)))
    check("action menu top-level short", len(acts) <= 10, str(len(acts)))
    check("action menu has none entry", acts[0].text() == i18n.t("act.none"), acts[0].text())
    cur_label = i18n.t("act.brightness_up")
    br_sub = [a for a in subs if i18n.t("menu.grp_brightness") in a.text()]
    check("current action shown on group", bool(br_sub) and cur_label in br_sub[0].text(),
          br_sub[0].text() if br_sub else "")
    send_sub = [a for a in subs if i18n.t("menu.grp_send") in a.text()][0].menu()
    send_texts = [a.text() for a in send_sub.actions()]
    check("send-key submenu complete", "F1" in send_texts and "F12" in send_texts and "Home" in send_texts,
          str(len(send_texts)))
    send_sub.actions()[0].trigger()
    check("submenu action fires callback", picked == ["send:F1"], str(picked))
    m.deleteLater()

    # ---- 7. every page reachable by tapping the sidebar --------------------
    for key, item in win.nav_items:
        tl = item.mapTo(win, QPoint(item.width() // 2, item.height() // 2))
        seq = QTest.touchEvent(win, dev)
        seq.press(0, tl, win).commit()
        pump(30)
        seq.release(0, tl, win).commit()
        pump(200)
        if win._current != key:
            check("tap nav %s" % key, False, win._current)
            break
    else:
        check("sidebar taps switch pages", True)

    engine.runner.stop()
    engine.fast.stop()
    win.close()
    app.quit()
    print("\nRESULT:", "ALL PASS" if not fails else "FAILED: %s" % fails)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
