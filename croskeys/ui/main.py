# -*- coding: utf-8 -*-
import ctypes
import ctypes.wintypes as wt
import os
import sys
import threading
import time
import traceback

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel,
                               QMainWindow, QMenu, QMessageBox, QStackedWidget,
                               QSystemTrayIcon, QVBoxLayout, QWidget)

from .. import i18n
from ..config import Config
from ..engine import Engine
from . import icons, theme
from .pages import (APP_VERSION, AboutPage, ControlPage, DevicePage,
                    KeyboardPage, SettingsPage)
from .widgets import NavItem, label

NAV = [
    ("control", "control", "nav.control"),
    ("keyboard", "keyboard", "nav.keyboard"),
    ("device", "sliders", "nav.device"),
    ("settings", "gear", "nav.settings"),
    ("about", "info", "nav.about"),
]

STATE_KEYS = ("kb", "fan", "fan_metrics", "brightness", "volume", "function_mode",
              "capslock", "touchpad", "power", "bindings")


class MainWindow(QMainWindow):
    def __init__(self, engine: Engine, cfg: Config, app: QApplication):
        super().__init__()
        self.engine = engine
        self.cfg = cfg
        self.app = app
        self.setWindowTitle("CrosKeys")
        self.setWindowIcon(QIcon(icons.app_icon_pixmap(64)))
        self.resize(1140, 760)
        self.setMinimumSize(1000, 680)
        self._really_quit = False
        self._current = "control"
        self.pages = {}
        self.nav_items = []
        self.tray = None

        # connected once: pages are re-created on theme / language changes
        engine.sig_state.connect(self._on_state)
        engine.sig_show_panel.connect(self.show_panel)

        self._build()
        self._sync_ec_status()
        QTimer.singleShot(600, self._refresh_about)

    # ---------------------------------------------------------------- build ---
    def _build(self):
        self._ec_shown = None          # last rendered sidebar EC state
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        # ---------------- sidebar ----------------
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(228)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 22, 14, 16)
        sl.setSpacing(4)

        head = QHBoxLayout()
        head.setSpacing(10)
        ic = QLabel()
        ic.setPixmap(icons.app_icon_pixmap(40))
        ic.setFixedSize(40, 40)
        head.addWidget(ic)
        tcol = QVBoxLayout()
        tcol.setSpacing(0)
        tcol.addWidget(label("CrosKeys", 19, QFont.Weight.Bold, theme.TEXT))
        tcol.addWidget(label(i18n.t("app.subtitle"), 11, QFont.Weight.Normal, theme.TEXT2))
        head.addLayout(tcol)
        head.addStretch(1)
        sl.addLayout(head)
        sl.addSpacing(18)

        self.nav_items = []
        for key, icon_name, tkey in NAV:
            item = NavItem(icon_name, i18n.t(tkey))
            item.clicked.connect(lambda checked=False, k=key: self.go(k))
            sl.addWidget(item)
            self.nav_items.append((key, item))

        sl.addStretch(1)
        foot = QHBoxLayout()
        foot.setSpacing(6)
        self.ec_dot = QLabel()
        self.ec_dot.setFixedSize(8, 8)
        self.ec_dot.setStyleSheet("background: %s; border-radius: 4px;" % theme.GREEN)
        foot.addWidget(self.ec_dot)
        self.ec_lab = label(i18n.t("sidebar.ec_ok"), 11.5, QFont.Weight.Normal, theme.TEXT2)
        foot.addWidget(self.ec_lab)
        foot.addStretch(1)
        foot.addWidget(label("v" + APP_VERSION, 11, QFont.Weight.Normal, theme.TEXT3))
        sl.addLayout(foot)
        h.addWidget(side)

        # ---------------- pages ----------------
        self.stack = QStackedWidget()
        h.addWidget(self.stack, 1)

        self.pages = {
            "control": ControlPage(self.engine, self.cfg),
            "keyboard": KeyboardPage(self.engine, self.cfg),
            "device": DevicePage(self.engine, self.cfg),
            "settings": SettingsPage(self.engine, self.cfg, on_prefs=self._prefs_changed),
            "about": AboutPage(self.engine, self.cfg, on_quit=self.quit_app),
        }
        for key, _, _ in NAV:
            self.stack.addWidget(self.pages[key])
        self.go(self._current if self._current in self.pages else "control")

        # ---------------- tray ----------------
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(QIcon(icons.app_icon_pixmap(64)), self)
            self.tray.setToolTip(i18n.t("tray.tip"))
            tm = QMenu()
            tm.setStyleSheet(theme.menu_qss())
            a_open = tm.addAction(i18n.t("tray.open"))
            a_open.triggered.connect(self.show_panel)
            tm.addSeparator()
            a_quit = tm.addAction(i18n.t("tray.quit"))
            a_quit.triggered.connect(self.quit_app)
            self.tray.setContextMenu(tm)
            self.tray.activated.connect(self._tray_activated)
            self.tray.show()

    def _refresh_about(self):
        p = self.pages.get("about")
        if p is not None:
            p.refresh_status()

    # ------------------------------------------------------------ navigation ---
    def go(self, key):
        if key not in self.pages:
            return
        self._current = key
        self.stack.setCurrentWidget(self.pages[key])
        for k, item in self.nav_items:
            item.setChecked(k == key)

    def _prefs_changed(self):
        """Theme or language changed: rebuild the whole UI in place."""
        self.reload_ui()

    def reload_ui(self, page_key=None):
        key = page_key or self._current
        # a pending key recording belongs to the old widgets; drop it first
        self.engine.cancel_capture()
        ui = self.cfg.get("ui", {})
        theme.apply(ui.get("theme", "light"))
        i18n.set_lang(ui.get("language", i18n.DEFAULT_LANG))
        self.app.setStyleSheet(theme.APP_QSS)
        old = self.takeCentralWidget()
        if old is not None:
            old.hide()
            old.deleteLater()
        if self.tray is not None:
            self.tray.hide()
            self.tray.setContextMenu(None)
            self.tray.deleteLater()
            self.tray = None
        self._current = key
        self._build()
        self._sync_ec_status()
        for k in STATE_KEYS:
            self._on_state(k)
        QTimer.singleShot(300, self._refresh_about)

    def _tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_panel()

    def show_panel(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_app(self):
        self._really_quit = True
        self.engine.stop()
        self.cfg.save()
        if self.tray:
            self.tray.hide()
        self.app.quit()

    def closeEvent(self, event):
        if not self._really_quit and self.cfg.get("ui", {}).get("close_to_tray", True) and self.tray:
            event.ignore()
            self.hide()
            if not self.cfg.get("ui", {}).get("tray_hint_shown", False):
                self.tray.showMessage(i18n.t("tray.running_title"), i18n.t("tray.running_body"),
                                      QIcon(icons.app_icon_pixmap(64)), 4000)
                self.cfg.setdefault("ui", {})["tray_hint_shown"] = True
                self.cfg.save()
            return
        event.accept()
        self.quit_app()

    # ---------------------------------------------------------------- state ---
    def _sync_ec_status(self):
        ok = bool(self.engine.available.get("ec")) and bool(self.engine.ec_ok)
        if ok == self._ec_shown:
            return                      # called on every poll tick; skip the restyle
        self._ec_shown = ok
        self.ec_dot.setStyleSheet("background: %s; border-radius: 4px;" % (theme.GREEN if ok else theme.RED))
        self.ec_lab.setText(i18n.t("sidebar.ec_ok") if ok else i18n.t("sidebar.ec_bad"))

    def _on_state(self, key):
        if key == "reset_bindings":
            self.reload_ui("keyboard")
            return
        for page in self.pages.values():
            try:
                page.on_state(key)
            except Exception:  # noqa: BLE001
                self.engine._log_exc("page %s failed on %s:\n%s"
                                     % (type(page).__name__, key, traceback.format_exc()))
        if key in ("fan_metrics", "ec"):
            self._sync_ec_status()


def _single_instance():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, "Local\\CrosKeysAppSingleInstance")
    return ctypes.get_last_error() != 183, handle


_log_lock = threading.Lock()
_log_fh = None
_log_path = None
_log_size = 0
_LOG_MAX = 1024 * 1024


def _open_log():
    global _log_fh, _log_path, _log_size
    d = os.path.join(os.environ.get("APPDATA", "."), "CrosKeys")
    os.makedirs(d, exist_ok=True)
    _log_path = os.path.join(d, "app.log")
    try:
        if os.path.getsize(_log_path) > _LOG_MAX:
            os.replace(_log_path, _log_path + ".1")
    except OSError:
        pass
    _log_fh = open(_log_path, "a", encoding="utf-8")
    _log_size = os.path.getsize(_log_path)


def _file_log(msg):
    """Append one line to %APPDATA%\\CrosKeys\\app.log, keeping the file open
    (the hook logs several lines per key press).  Rotates at 1 MB."""
    global _log_fh, _log_size
    try:
        with _log_lock:
            if _log_fh is None:
                _open_log()
            line = time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg) + "\n"
            _log_fh.write(line)
            _log_fh.flush()
            _log_size += len(line.encode("utf-8", "replace"))
            if _log_size > _LOG_MAX:
                _log_fh.close()
                _log_fh = None
    except Exception:  # noqa: BLE001
        try:
            if _log_fh is not None:
                _log_fh.close()
        except Exception:  # noqa: BLE001
            pass
        _log_fh = None


def run():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("CrosKeys")
    app.setOrganizationName("CrosKeys")
    app.setWindowIcon(QIcon(icons.app_icon_pixmap(64)))
    app.setFont(theme.font(13))

    cfg = Config.load()
    ui = cfg.get("ui", {})
    theme.apply(ui.get("theme", "light"))
    i18n.set_lang(ui.get("language", i18n.DEFAULT_LANG))
    app.setStyleSheet(theme.APP_QSS)

    first, _mutex = _single_instance()
    if not first:
        QMessageBox.information(None, "CrosKeys", i18n.t("app.running"))
        return 0

    engine = Engine(cfg, log=_file_log)
    try:
        from .. import touchpad as _tp
        _file_log("CrosKeys start: admin=%s frozen=%s" % (_tp.is_admin(), getattr(sys, "frozen", False)))
    except Exception:  # noqa: BLE001
        pass
    win = MainWindow(engine, cfg, app)
    engine.start()
    if "--minimized" in sys.argv:
        win.hide()
    else:
        win.show()
    rc = app.exec()
    try:
        engine.stop()
        cfg.save()
    except Exception:  # noqa: BLE001
        pass
    return rc
