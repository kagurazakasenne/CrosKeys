# -*- coding: utf-8 -*-
"""All pages of the control panel."""
from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu,
                               QPushButton, QScrollArea, QScroller, QScrollerProperties,
                               QSizePolicy, QVBoxLayout, QWidget)

from .. import autostart, i18n
from ..engine import action_choices, action_label
from ..i18n import binding_label, t
from ..keys import MOD_DISPLAY, MOD_ORDER, chord_label
from . import icons, theme
from .widgets import (Card, KeyCap, Segmented, Separator, Slider, ToggleSwitch,
                      hbox, label, make_button)

APP_VERSION = "1.6"

FAN_MODES = ["auto", "quiet", "balanced", "performance", "manual"]

# action picker groups (touch friendly: short menus instead of one long list)
ACTION_GROUPS = [
    ("menu.grp_volume", ["volume_up", "volume_down", "volume_mute"]),
    ("menu.grp_brightness", ["brightness_up", "brightness_down", "cycle_backlight",
                             "backlight_toggle", "backlight_up", "backlight_down"]),
    ("menu.grp_media", ["media_play_pause", "media_next", "media_prev", "media_stop", "mic_mute"]),
    ("menu.grp_system", ["toggle_function_mode", "open_panel", "task_view", "screenshot",
                         "lock_screen", "capslock_toggle", "touchpad_toggle", "charge_toggle"]),
    ("menu.grp_fan", ["fan_mode_cycle", "fan_auto"]),
    ("menu.grp_browser", ["browser_back", "browser_forward", "browser_refresh"]),
    ("menu.grp_send", ["send:F%d" % i for i in range(1, 13)] +
     ["send:Delete", "send:Insert", "send:PrintScreen", "send:Apps",
      "send:Home", "send:End", "send:PageUp", "send:PageDown"]),
]


def fan_mode_labels():
    return [t("fan.mode." + m) for m in FAN_MODES]


def fan_mode_caption(mode):
    return t("fan.cap." + mode)


def _set_text(lab, text):
    """QLabel.setText() repaints even for identical text; skip the no-op."""
    if lab.text() != text:
        lab.setText(text)


def find_binding(cfg, bid):
    for b in cfg.get("bindings", []):
        if b.get("id") == bid:
            return b
    return None


def assign_chord(cfg, target, chord, with_name=False):
    """Bind `chord` to `target`, clearing the same chord from other bindings."""
    for other in cfg.get("bindings", []):
        if other is target or not other.get("chord"):
            continue
        oc = other["chord"]
        if (oc.get("scan") == chord.get("scan") and oc.get("vk") == chord.get("vk")
                and sorted(oc.get("mods", [])) == sorted(chord.get("mods", []))):
            other["chord"] = None
    target["chord"] = {"vk": chord["vk"], "scan": chord["scan"],
                       "mods": sorted(chord.get("mods", []))}
    if with_name and chord.get("name"):
        target["chord"]["name"] = chord["name"]


def action_menu(parent, current, on_pick):
    """Grouped action picker: one short submenu per category."""
    m = QMenu(parent)
    m.setStyleSheet(theme.menu_qss())
    labels = dict(action_choices())

    def add_action(menu, aid):
        act = menu.addAction(labels.get(aid, aid))
        act.setCheckable(True)
        act.setChecked(aid == current)
        act.triggered.connect(lambda checked=False, a=aid: on_pick(a))

    add_action(m, "none")
    m.addSeparator()
    for tkey, ids in ACTION_GROUPS:
        title = t(tkey)
        if current in ids:
            title = "%s  ·  %s" % (title, labels.get(current, current))
        sub = m.addMenu(title)
        sub.setStyleSheet(theme.menu_qss())
        for aid in ids:
            add_action(sub, aid)
    return m


def _record_btn_style(active):
    if active:
        return ("QPushButton { background: %s; color: %s; border: 1px solid %s;"
                " border-radius: 10px; padding: 0 14px; font-size: 13px; font-weight: 500; }"
                "QPushButton:hover { background: %s; }"
                % (theme.ACCENT_SOFT, theme.ACCENT_SOFT_FG, theme.ACCENT_SOFT_BORDER,
                   theme.ACCENT_SOFT_HOVER))
    return ("QPushButton { background: %s; color: %s; border: 1px solid %s;"
            " border-radius: 10px; padding: 0 14px; font-size: 13px; font-weight: 500; }"
            "QPushButton:hover { background: %s; }"
            % (theme.FILL2, theme.TEXT2, theme.SEPARATOR, theme.FILL_HOVER))


def _dropdown_style(enabled=True):
    if not enabled:
        return ("QPushButton { background: %s; color: %s; border: 1px solid %s;"
                " border-radius: 10px; padding: 0 12px 0 14px; font-size: 13px; font-weight: 500; }"
                % (theme.BTN_DISABLED_BG, theme.TEXT3, theme.SEPARATOR))
    return ("QPushButton { background: %s; color: %s; border: 1px solid %s;"
            " border-radius: 10px; padding: 0 12px 0 14px; font-size: 13px; font-weight: 500; }"
            "QPushButton:hover { background: %s; } QPushButton:pressed { background: %s; }"
            % (theme.BTN_BG, theme.TEXT, theme.BTN_BORDER, theme.BTN_HOVER, theme.BTN_PRESS))


# ============================================================== base page ===
class Page(QWidget):
    def __init__(self, engine, cfg):
        super().__init__()
        self.engine = engine
        self.cfg = cfg
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.inner = QWidget()
        self.inner.setObjectName("pageInner")
        self.inner.setStyleSheet("QWidget#pageInner { background: transparent; }")
        self.lay = QVBoxLayout(self.inner)
        self.lay.setContentsMargins(34, 26, 34, 34)
        self.lay.setSpacing(18)
        self.scroll.setWidget(self.inner)
        # kinetic finger scrolling (touchscreen) with the same inertia as a phone
        vp = self.scroll.viewport()
        QScroller.grabGesture(vp, QScroller.ScrollerGestureType.TouchGesture)
        # pin the inertia timer to 60 fps (the platform default can be lower)
        scroller = QScroller.scroller(vp)
        props = scroller.scrollerProperties()
        props.setScrollMetric(QScrollerProperties.ScrollMetric.FrameRate,
                              QScrollerProperties.FrameRates.Fps60)
        scroller.setScrollerProperties(props)
        outer.addWidget(self.scroll)
        self.lay.addStretch(0)

    def title(self, text, subtitle=None):
        box = QVBoxLayout()
        box.setSpacing(4)
        box.addWidget(label(text, 28, QFont.Weight.Bold, theme.TEXT))
        if subtitle:
            box.addWidget(label(subtitle, 13, QFont.Weight.Normal, theme.TEXT2))
        w = QWidget()
        w.setLayout(box)
        box.setContentsMargins(2, 0, 0, 4)
        self.lay.addWidget(w)

    def finish(self):
        """Call after all widgets were added: move the trailing stretch."""
        self.lay.addStretch(1)

    def on_state(self, key):
        pass


# ======================================================== device notice ===
class DeviceNotice(QFrame):
    """Amber banner: this app only applies to the Redrix device."""

    def __init__(self):
        super().__init__()
        self.setObjectName("notice")
        self.setStyleSheet(
            "QFrame#notice { background: %s; border: 1px solid %s; border-radius: 12px; }"
            % (theme.NOTICE_BG, theme.NOTICE_BORDER))
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(12)
        ic = QLabel()
        ic.setFixedSize(22, 22)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic.setPixmap(icons.pixmap("info", theme.NOTICE_ICON, 18, 1.9))
        ic.setStyleSheet("background: transparent;")
        row.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label(t("redrix.title"), 13, QFont.Weight.DemiBold, theme.NOTICE_FG))
        col.addWidget(label(t("redrix.body"), 12, QFont.Weight.Normal, theme.NOTICE_FG, wrap=True))
        row.addLayout(col, 1)


# ========================================================== shared rows ===
class TopRowWidget(QWidget):
    def __init__(self, binding, engine, cfg, on_changed):
        super().__init__()
        self.b, self.engine, self.cfg, self.on_changed = binding, engine, cfg, on_changed
        self._capturing = False
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 6, 0, 6)
        row.setSpacing(12)
        box = QLabel()
        box.setFixedSize(34, 34)
        box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.setPixmap(icons.pixmap(binding.get("icon", "keyboard"), theme.ACCENT, 18, 1.8))
        box.setStyleSheet("background: %s; border-radius: 9px;" % theme.ACCENT_SOFT)
        row.addWidget(box)
        col = QVBoxLayout()
        col.setSpacing(1)
        self.name_lab = label(binding_label(binding), 13.5, QFont.Weight.DemiBold, theme.TEXT)
        self.cap_lab = label("", 11.5, QFont.Weight.Normal, theme.TEXT3)
        col.addWidget(self.name_lab)
        col.addWidget(self.cap_lab)
        row.addLayout(col)
        row.addStretch(1)
        self.key_btn = make_button(t("common.record_key"), "tinted", small=True)
        self.key_btn.setFixedWidth(142)
        self.key_btn.clicked.connect(self._record)
        row.addWidget(self.key_btn)
        self.btn = QPushButton()
        self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn.setFixedHeight(36)
        self.btn.setFixedWidth(190)
        self.btn.setIcon(icons.pixmap("chevron_down", theme.TEXT2, 12, 2.0))
        self.btn.setIconSize(QSize(12, 12))
        self.btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.btn.setStyleSheet(_dropdown_style(True))
        self.btn.clicked.connect(self._open_menu)
        row.addWidget(self.btn)
        self.refresh()

    # ------------------------------------------------------------- capture ---
    def _record(self):
        if self._capturing:
            self.engine.cancel_capture()
            self._set_capture_ui(False)
            return
        self._set_capture_ui(True)

        def done(chord):
            self._set_capture_ui(False)
            if not chord:
                return
            assign_chord(self.cfg, self.b, chord)
            self.cfg.save()
            self.engine.rebuild_lookup()
            self.on_changed()

        self.engine.start_capture(done)

    def _set_capture_ui(self, on):
        self._capturing = on
        if on:
            self.key_btn.setText(t("common.press_key"))
            self.cap_lab.setText(t("common.waiting_key"))
        self.refresh()

    def _open_menu(self):
        cur = self.b.get("action", "none")
        m = action_menu(self, cur, self._pick)
        m.exec(self.btn.mapToGlobal(QPoint(0, self.btn.height() + 4)))

    def _pick(self, aid):
        self.b["action"] = aid
        self.cfg.save()
        self.engine.rebuild_lookup()
        self.refresh()
        self.on_changed()

    def refresh(self):
        ch = self.b.get("chord") or {}
        scan = ch.get("scan", 0)
        vk = ch.get("vk", 0)
        if self._capturing:
            self.key_btn.setEnabled(False)
            return
        self.key_btn.setEnabled(True)
        if ch:
            self.key_btn.setText(t("kb.key_x", key=chord_label({**ch, "mods": []})))
            self.key_btn.setStyleSheet(_record_btn_style(True))
        else:
            self.key_btn.setText(t("common.record_key"))
            self.key_btn.setStyleSheet(_record_btn_style(False))
        scan_txt = t("kb.scan", scan=scan, vk=vk) if ch else ""
        if self.engine.function_mode:
            alt = self.b.get("alt_action")
            self.btn.setText(t("kb.output_now", label=action_label(alt) if alt else action_label(self.b.get("action"))))
            self.btn.setEnabled(False)
            self.btn.setStyleSheet(_dropdown_style(False))
            self.cap_lab.setText(scan_txt or t("kb.unbound"))
        else:
            self.btn.setEnabled(True)
            self.btn.setStyleSheet(_dropdown_style(True))
            self.btn.setText(action_label(self.b.get("action")))
            self.cap_lab.setText(scan_txt if ch else t("kb.unbound_hint"))


class HotkeyRow(QWidget):
    def __init__(self, binding, engine, cfg, on_changed, caption=None, compact=False, label_text=None):
        super().__init__()
        self.b, self.engine, self.cfg, self.on_changed = binding, engine, cfg, on_changed
        self._capturing = False
        self.compact = compact
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 2 if compact else 6, 0, 2 if compact else 6)
        row.setSpacing(8 if compact else 12)
        if not compact:
            box = QLabel()
            box.setFixedSize(34, 34)
            box.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.setPixmap(icons.pixmap(binding.get("icon", "command"), theme.TEXT2, 18, 1.8))
            box.setStyleSheet("background: %s; border-radius: 9px;" % theme.FILL2)
            row.addWidget(box)
        col = QVBoxLayout()
        col.setSpacing(1)
        self.title_lab = label(label_text or binding_label(binding), 12.5 if compact else 13.5,
                               QFont.Weight.DemiBold, theme.TEXT)
        col.addWidget(self.title_lab)
        cap_text = caption if caption is not None else action_label(binding.get("action"))
        self.cap = label(cap_text, 11.5, QFont.Weight.Normal, theme.TEXT3)
        if compact:
            self.cap.setVisible(False)
            self.title_lab.setToolTip(cap_text)
            self.setToolTip(cap_text)
        else:
            self.cap.setVisible(bool(cap_text))
            col.addWidget(self.cap)
        row.addLayout(col)
        row.addStretch(1)
        self.keys_box = QHBoxLayout()
        self.keys_box.setSpacing(5 if compact else 6)
        row.addLayout(self.keys_box)
        self.rec_btn = make_button(t("common.record"), "tinted", small=True)
        self.rec_btn.clicked.connect(self._record)
        row.addWidget(self.rec_btn)
        self.clear_btn = make_button(t("common.clear"), "plain", small=True)
        self.clear_btn.clicked.connect(self._clear)
        row.addWidget(self.clear_btn)
        self._keys_sig = object()
        self.refresh()

    def _set_capture_ui(self, on):
        self._capturing = on
        self.rec_btn.setText(t("common.press_hotkey") if on else t("common.record"))
        self.clear_btn.setEnabled(not on)

    def _record(self):
        if self._capturing:
            self.engine.cancel_capture()
            self._set_capture_ui(False)
            return
        self._set_capture_ui(True)

        def done(chord):
            self._set_capture_ui(False)
            if not chord:
                return
            assign_chord(self.cfg, self.b, chord, with_name=True)
            self.cfg.save()
            self.engine.rebuild_lookup()
            self.on_changed()

        self.engine.start_capture(done)

    def _clear(self):
        self.b["chord"] = None
        self.cfg.save()
        self.engine.rebuild_lookup()
        self.on_changed()

    def refresh(self):
        ch = self.b.get("chord")
        sig = None
        if ch:
            sig = (ch.get("vk"), ch.get("scan"), tuple(ch.get("mods", [])), ch.get("name"))
        if sig != self._keys_sig:
            self._keys_sig = sig
            while self.keys_box.count():
                it = self.keys_box.takeAt(0)
                w = it.widget()
                if w:
                    w.deleteLater()
            if not ch:
                self.keys_box.addWidget(label(t("common.not_set"), 12.5, QFont.Weight.Normal, theme.TEXT3))
            else:
                mods = ch.get("mods", [])
                for m in MOD_ORDER:
                    if m in mods:
                        self.keys_box.addWidget(KeyCap(MOD_DISPLAY[m]))
                self.keys_box.addWidget(KeyCap(ch.get("name") or chord_label({**ch, "mods": []}), accent=True))
        self.clear_btn.setEnabled(bool(ch) and not self._capturing)


# ============================================================== control ===
class ControlPage(Page):
    def __init__(self, engine, cfg):
        super().__init__(engine, cfg)
        self.title(t("control.title"), t("control.subtitle"))
        self.lay.addWidget(DeviceNotice())
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(18)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.lay.addLayout(grid)
        self._syncing = False
        self.hk_rows = []

        # ---- keyboard backlight ------------------------------------------
        kb = Card()
        kb.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        kb.header("light", t("control.kb_title"), t("control.kb_sub"))
        self.kb_toggle = ToggleSwitch()
        self.kb_pct = label("0%", 26, QFont.Weight.DemiBold, theme.TEXT)
        self.kb_pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        kb.body.addLayout(hbox(self.kb_toggle, None, self.kb_pct, spacing=10))
        self.kb_slider = Slider(0, 100, 0)
        kb.body.addWidget(self.kb_slider)
        self.kb_hint = label("", 11.5, QFont.Weight.Normal, theme.TEXT3, wrap=True)
        kb.body.addWidget(self.kb_hint)
        kb.body.addStretch(1)
        self.kb_toggle.toggled.connect(self._kb_toggle)
        self.kb_slider.valueChanged.connect(self._kb_slide)
        grid.addWidget(kb, 0, 0)

        # ---- fan ---------------------------------------------------------
        fan = Card()
        fan.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.fan_seg = Segmented(fan_mode_labels(), 0, min_seg=42, pad=14, max_width=336)
        fan.header("fan", t("control.fan_title"), t("control.fan_sub"))
        fan.body.addWidget(self.fan_seg)
        self.fan_cap = label(fan_mode_caption("auto"), 11.5, QFont.Weight.Normal, theme.TEXT3)
        fan.body.addWidget(self.fan_cap)
        rpm_row = QHBoxLayout()
        rpm_row.setSpacing(18)
        self.fan_rpm_labels = []
        self.fan_duty_labels = []
        for i in range(2):
            col = QVBoxLayout()
            col.setSpacing(0)
            val = label("—", 30, QFont.Weight.DemiBold, theme.TEXT)
            unit = label(t("control.fan_rpm", n=i + 1), 11.5, QFont.Weight.Normal, theme.TEXT2)
            duty = label(t("control.fan_duty_na"), 11, QFont.Weight.Normal, theme.TEXT3)
            col.addWidget(val)
            col.addWidget(unit)
            col.addWidget(duty)
            holder = QWidget()
            holder.setLayout(col)
            holder.setMinimumWidth(150)
            col.setContentsMargins(0, 0, 0, 0)
            rpm_row.addWidget(holder)
            self.fan_rpm_labels.append(val)
            self.fan_duty_labels.append(duty)
        rpm_row.addStretch(1)
        fan.body.addLayout(rpm_row)
        self.fan_temp = label(t("control.fan_temp_na"), 11.5, QFont.Weight.Normal, theme.TEXT2, wrap=True)
        fan.body.addWidget(self.fan_temp)
        self.fan_manual_box = QWidget()
        mb = QHBoxLayout(self.fan_manual_box)
        mb.setContentsMargins(0, 4, 0, 0)
        mb.setSpacing(10)
        mb.addWidget(label(t("control.fan_manual"), 12, QFont.Weight.Medium, theme.TEXT2))
        self.fan_slider = Slider(0, 100, 45)
        mb.addWidget(self.fan_slider, 1)
        self.fan_manual_pct = label("45%", 12, QFont.Weight.DemiBold, theme.TEXT)
        self.fan_manual_pct.setFixedWidth(40)
        self.fan_manual_pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        mb.addWidget(self.fan_manual_pct)
        fan.body.addWidget(self.fan_manual_box)
        b = find_binding(cfg, "hk_fan_cycle")
        if b is not None:
            r = HotkeyRow(b, engine, cfg, self._changed, caption=t("control.fan_hotkey_cap"),
                          compact=True, label_text=t("common.toggle_hotkey"))
            self.hk_rows.append(r)
            fan.body.addWidget(r)
        fan.body.addStretch(1)
        self.fan_seg.changed.connect(self._fan_mode)
        self.fan_slider.valueChanged.connect(self._fan_manual)
        grid.addWidget(fan, 0, 1)

        # ---- brightness ----------------------------------------------------
        br = Card()
        br.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        br.header("sun", t("control.br_title"), t("control.br_sub"))
        self.br_pct = label("—", 26, QFont.Weight.DemiBold, theme.TEXT)
        self.br_pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.br_slider = Slider(0, 100, 50)
        br.body.addLayout(hbox(self.br_slider, self.br_pct, spacing=14))
        br.body.addStretch(1)
        self.br_slider.valueChanged.connect(lambda v: self.engine.set_brightness(v))
        grid.addWidget(br, 1, 0)

        # ---- volume --------------------------------------------------------
        vol = Card()
        vol.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.mute_btn = QPushButton()
        self.mute_btn.setFixedSize(40, 40)
        self.mute_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mute_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.mute_btn.setStyleSheet("QPushButton { background: %s; border: none; border-radius: 20px; }"
                                    "QPushButton:hover { background: %s; }" % (theme.FILL2, theme.FILL_HOVER))
        self.mute_btn.clicked.connect(self._toggle_mute)
        vol.header("speaker", t("control.vol_title"), t("control.vol_sub"), right=self.mute_btn)
        self.vol_pct = label("—", 26, QFont.Weight.DemiBold, theme.TEXT)
        self.vol_pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.vol_slider = Slider(0, 100, 50)
        vol.body.addLayout(hbox(self.vol_slider, self.vol_pct, spacing=14))
        vol.body.addStretch(1)
        self.vol_slider.valueChanged.connect(lambda v: self.engine.set_volume(v))
        grid.addWidget(vol, 1, 1)

        # ---- function mode -------------------------------------------------
        fm = Card()
        fm.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.fm_toggle = ToggleSwitch()
        fm.header("keyboard", t("control.fm_title"), t("control.fm_sub"), right=self.fm_toggle)
        fm.body.addWidget(label(t("control.fm_desc"), 12, QFont.Weight.Normal, theme.TEXT2, wrap=True))
        b = find_binding(cfg, "hk_function_toggle")
        if b is not None:
            r = HotkeyRow(b, engine, cfg, self._changed, caption=t("control.fm_hotkey_cap"),
                          compact=True, label_text=t("common.toggle_hotkey"))
            self.hk_rows.append(r)
            fm.body.addWidget(r)
        fm.body.addStretch(1)
        self.fm_toggle.toggled.connect(self._fm_toggle)
        grid.addWidget(fm, 2, 0)

        # ---- quick actions ---------------------------------------------------
        qa = Card()
        qa.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        qa.header("sparkle", t("control.qa_title"), t("control.qa_sub"))
        qrow = QGridLayout()
        qrow.setHorizontalSpacing(10)
        qrow.setVerticalSpacing(8)
        b1 = make_button(t("control.qa_backlight"), "secondary", small=True)
        b1.clicked.connect(lambda: self.engine.runner.submit(lambda: self.engine.cycle_backlight()))
        b2 = make_button(t("control.qa_fan_cycle"), "secondary", small=True)
        b2.clicked.connect(lambda: self.engine.runner.submit(
            lambda: self.engine.run_action("fan_mode_cycle")))
        b3 = make_button(t("control.qa_fan_auto"), "secondary", small=True)
        b3.clicked.connect(lambda: self.engine.runner.submit(lambda: self.engine.set_fan_mode("auto")))
        qrow.addWidget(b1, 0, 0)
        qrow.addWidget(b2, 0, 1)
        qrow.addWidget(b3, 1, 0)
        qrow.setColumnStretch(2, 1)
        qa.body.addLayout(qrow)
        qa.body.addStretch(1)
        grid.addWidget(qa, 2, 1)

        grid.setRowStretch(0, 5)
        grid.setRowStretch(1, 4)
        grid.setRowStretch(2, 4)
        self.finish()
        for k in ("kb", "fan", "fan_metrics", "brightness", "volume", "function_mode"):
            self.refresh(k)

    # callbacks -------------------------------------------------------------
    def _changed(self):
        self.engine.sig_state.emit("bindings")

    def _kb_toggle(self, on):
        if self._syncing:
            return
        if on:
            last = self.cfg.get("backlight", {}).get("last", 60) or 60
            self.engine.set_backlight_async(last)
        else:
            self.engine.set_backlight_async(0)

    def _kb_slide(self, v):
        if self._syncing:
            return
        self.engine.set_backlight_async(v)

    def _fan_mode(self, idx):
        mode = FAN_MODES[idx]
        # EC writes spawn ectool; keep them off the UI thread
        self.engine.runner.submit(lambda m=mode: self.engine.set_fan_mode(m), coalesce="fan_mode")

    def _fan_manual(self, v):
        if self._syncing:
            return
        self.engine.set_fan_duty_manual(v)

    def _toggle_mute(self):
        self.engine.set_mute(not self.engine.muted)

    def _fm_toggle(self, on):
        if self._syncing:
            return
        self.engine.set_function_mode(bool(on))

    # state -----------------------------------------------------------------
    def on_state(self, key):
        self.refresh(key)

    def refresh(self, key):
        if key == "kb":
            pct = round(self.engine.kb_duty * 100.0 / 65535)
            self._syncing = True
            self.kb_slider.setValue(pct)
            _set_text(self.kb_pct, "%d%%" % pct)
            self.kb_toggle.setChecked(pct > 0)
            self._syncing = False
            levels = " / ".join("%d%%" % x for x in self.engine.levels())
            _set_text(self.kb_hint, t("control.kb_hint_off") if pct == 0
                      else t("control.kb_hint_on", levels=levels, pct=pct))
        elif key == "fan":
            mode = self.engine.fan_mode if self.engine.fan_mode in FAN_MODES else "auto"
            self._syncing = True
            self.fan_seg.setCurrent(FAN_MODES.index(mode))
            _set_text(self.fan_cap, fan_mode_caption(mode))
            self.fan_manual_box.setVisible(mode == "manual")
            md = int(self.cfg.get("fan", {}).get("manual_duty", 45))
            self.fan_slider.setValue(md)
            _set_text(self.fan_manual_pct, "%d%%" % md)
            self._syncing = False
        elif key == "fan_metrics":
            rpms = self.engine.fan_rpms or []
            duties = self.engine.fan_duties or []
            for i in range(2):
                _set_text(self.fan_rpm_labels[i], str(rpms[i]) if i < len(rpms) else "—")
                if i < len(duties) and duties[i] is not None:
                    _set_text(self.fan_duty_labels[i],
                              t("control.fan_duty", pct=round(duties[i] * 100.0 / 65535)))
                else:
                    _set_text(self.fan_duty_labels[i], t("control.fan_duty_na"))
            temps = self.engine.temps or []
            if temps:
                _set_text(self.fan_temp,
                          t("control.fan_temp", temps="   ".join("%s %d°C" % (n, x) for n, x in temps)))
            else:
                _set_text(self.fan_temp, t("control.fan_temp_na"))
        elif key == "brightness":
            v = int(self.engine.brightness)
            self._syncing = True
            self.br_slider.setValue(v)
            self._syncing = False
            _set_text(self.br_pct, "%d%%" % v)
        elif key == "volume":
            v = int(self.engine.volume)
            self._syncing = True
            self.vol_slider.setValue(v)
            self._syncing = False
            _set_text(self.vol_pct, t("control.vol_muted") if self.engine.muted else "%d%%" % v)
            name = "speaker_mute" if self.engine.muted else "speaker"
            self.mute_btn.setIcon(icons.pixmap(name, theme.RED if self.engine.muted else theme.TEXT, 20, 1.9))
            self.mute_btn.setIconSize(QSize(20, 20))
        elif key == "function_mode":
            self._syncing = True
            self.fm_toggle.setChecked(bool(self.engine.function_mode))
            self._syncing = False
        elif key == "bindings":
            for r in self.hk_rows:
                r.refresh()


# ============================================================== keyboard ===
class KeyboardPage(Page):
    def __init__(self, engine, cfg):
        super().__init__(engine, cfg)
        self.title(t("kb.title"), t("kb.subtitle"))
        self._syncing = False

        # ---- intro -----------------------------------------------------------
        intro = Card(padding=(20, 16, 20, 16), spacing=8)
        intro.header("info", t("kb.intro_title"), None)
        intro.body.addWidget(label(t("kb.intro_body"), 12.5, QFont.Weight.Normal, theme.TEXT2, wrap=True))
        self.lay.addWidget(intro)

        # ---- top row ---------------------------------------------------------
        card = Card()
        self.mode_seg = Segmented([t("kb.seg_media"), t("kb.seg_f")], 0, min_seg=84)
        card.header("keyboard", t("kb.top_title"), t("kb.top_sub"), right=self.mode_seg)
        self.fm_row = None
        b = find_binding(cfg, "hk_function_toggle")
        if b is not None:
            self.fm_row = HotkeyRow(b, engine, cfg, self._changed, caption=t("kb.fm_cap"))
            card.body.addWidget(self.fm_row)
            card.body.addWidget(Separator())
        self.rows = []
        top = [b for b in cfg.get("bindings", []) if b.get("group") == "top"]
        for i, b in enumerate(top):
            if i:
                card.body.addWidget(Separator())
            r = TopRowWidget(b, engine, cfg, self._changed)
            self.rows.append(r)
            card.body.addWidget(r)
        self.mode_seg.changed.connect(self._mode_changed)
        self.lay.addWidget(card)

        # ---- delete key ------------------------------------------------------
        dcard = Card()
        dcard.header("delete", t("kb.del_title"), t("kb.del_sub"))
        self.hk_rows = []
        b = find_binding(cfg, "hk_delete")
        if b is not None:
            r = HotkeyRow(b, engine, cfg, self._changed, caption=t("kb.del_cap"))
            self.hk_rows.append(r)
            dcard.body.addWidget(r)
        dcard.body.addWidget(label(t("kb.del_desc"), 12, QFont.Weight.Normal, theme.TEXT2, wrap=True))
        self.lay.addWidget(dcard)

        # ---- CapsLock --------------------------------------------------------
        ccard = Card()
        self.cap_toggle = ToggleSwitch()
        ccard.header("capslock", t("kb.cap_title"), t("kb.cap_sub"), right=self.cap_toggle)
        self.cap_state = label(t("kb.cap_off"), 15, QFont.Weight.DemiBold, theme.TEXT)
        ccard.body.addWidget(self.cap_state)
        ccard.body.addWidget(label(t("kb.cap_desc"), 12, QFont.Weight.Normal, theme.TEXT2, wrap=True))
        ccard.body.addWidget(Separator())
        self.cap_row = None
        b = find_binding(cfg, "hk_capslock")
        if b is not None:
            self.cap_row = HotkeyRow(b, engine, cfg, self._changed, caption=t("kb.cap_cap"))
            self.hk_rows.append(self.cap_row)
            ccard.body.addWidget(self.cap_row)
        self.lay.addWidget(ccard)

        # ---- footer ----------------------------------------------------------
        foot = QHBoxLayout()
        foot.addWidget(label(t("common.saved_at"), 11.5, QFont.Weight.Normal, theme.TEXT3))
        foot.addStretch(1)
        rst = make_button(t("common.reset_defaults"), "secondary", small=True)
        rst.clicked.connect(self._reset)
        foot.addWidget(rst)
        self.lay.addLayout(foot)
        self.finish()
        self.cap_toggle.toggled.connect(self._cap_toggled)
        self.refresh("function_mode")
        self.refresh("capslock")
        self.refresh("bindings")

    def _mode_changed(self, idx):
        if self._syncing:
            return
        self.engine.set_function_mode(idx == 1)

    def _cap_toggled(self, on):
        if self._syncing:
            return
        self.engine.set_capslock(bool(on))

    def _changed(self):
        self.engine.sig_state.emit("bindings")

    def _reset(self):
        self.cfg.reset_bindings()
        self.engine.rebuild_lookup()
        self.engine.set_function_mode(False)
        self.engine.sig_state.emit("reset_bindings")

    def on_state(self, key):
        self.refresh(key)

    def refresh(self, key):
        if key == "function_mode":
            self._syncing = True
            self.mode_seg.setCurrent(1 if self.engine.function_mode else 0)
            self._syncing = False
            for r in self.rows:
                r.refresh()
        elif key == "capslock":
            on = bool(self.engine.capslock)
            self._syncing = True
            self.cap_toggle.setChecked(on)
            self._syncing = False
            self.cap_state.setText(t("kb.cap_on") if on else t("kb.cap_off"))
        elif key == "bindings":
            if self.fm_row:
                self.fm_row.refresh()
            for r in self.rows:
                r.refresh()
            for r in self.hk_rows:
                r.refresh()


# ================================================================ device ===
def _chip_style(active):
    if active:
        return ("QPushButton { background: %s; color: #FFFFFF; border: none; border-radius: 17px;"
                " padding: 0 14px; font-size: 13px; font-weight: 600; }" % theme.ACCENT)
    return ("QPushButton { background: %s; color: %s; border: 1px solid %s; border-radius: 17px;"
            " padding: 0 14px; font-size: 13px; font-weight: 600; }"
            "QPushButton:hover { background: %s; }"
            % (theme.BTN_BG, theme.TEXT, theme.BTN_BORDER, theme.BTN_HOVER))


class DevicePage(Page):
    def __init__(self, engine, cfg):
        super().__init__(engine, cfg)
        self.title(t("dev.title"), t("dev.subtitle"))
        self._syncing = False
        self.hk_rows = []

        # ---- keyboard backlight -------------------------------------------
        bl = Card()
        self.bl_toggle = ToggleSwitch()
        bl.header("light", t("dev.bl_title"), t("dev.bl_sub"), right=self.bl_toggle)
        self.bl_big = label("0%", 42, QFont.Weight.DemiBold, theme.TEXT)
        self.bl_big.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bl.body.addWidget(self.bl_big)
        self.bl_slider = Slider(0, 100, 0)
        bl.body.addWidget(self.bl_slider)
        chip_row = QHBoxLayout()
        chip_row.setSpacing(8)
        chip_row.addWidget(label(t("dev.bl_levels"), 12, QFont.Weight.Medium, theme.TEXT2))
        self.bl_chips = []
        for lv in engine.levels():
            btn = make_button(t("dev.bl_off") if lv == 0 else "%d%%" % lv, "secondary", small=True)
            btn.setMinimumWidth(56)
            btn.clicked.connect(lambda checked=False, v=lv: self.engine.set_backlight_async(v))
            chip_row.addWidget(btn)
            self.bl_chips.append((lv, btn))
        chip_row.addStretch(1)
        bl.body.addLayout(chip_row)
        bl.body.addWidget(label(t("dev.bl_desc"), 12, QFont.Weight.Normal, theme.TEXT2, wrap=True))
        bl.body.addWidget(Separator())

        tk_head = QHBoxLayout()
        tk_head.setSpacing(10)
        tk_col = QVBoxLayout()
        tk_col.setSpacing(1)
        tk_col.addWidget(label(t("dev.takeover_title"), 13.5, QFont.Weight.DemiBold, theme.TEXT))
        tk_col.addWidget(label(t("dev.takeover_sub"), 11.5, QFont.Weight.Normal, theme.TEXT3, wrap=True))
        tk_head.addLayout(tk_col, 1)
        self.takeover_toggle = ToggleSwitch()
        tk_head.addWidget(self.takeover_toggle, 0, Qt.AlignmentFlag.AlignVCenter)
        bl.body.addLayout(tk_head)
        bl.body.addWidget(label(t("dev.takeover_desc"), 12, QFont.Weight.Normal, theme.TEXT2, wrap=True))
        bl.body.addWidget(Separator())

        bl.body.addWidget(label(t("dev.bl_hk_title"), 13.5, QFont.Weight.DemiBold, theme.TEXT))
        bl.body.addWidget(label(t("dev.bl_hk_sub"), 11.5, QFont.Weight.Normal, theme.TEXT3, wrap=True))
        self.bl_hk_row = None
        b = find_binding(cfg, "hk_cycle_backlight")
        if b is not None:
            self.bl_hk_row = HotkeyRow(b, engine, cfg, self._changed, caption=t("dev.bl_hk_cap"))
            self.hk_rows.append(self.bl_hk_row)
            bl.body.addWidget(self.bl_hk_row)
        self.lay.addWidget(bl)

        # ---- touchpad ------------------------------------------------------
        tp = Card()
        self.tp_toggle = ToggleSwitch()
        tp.header("touchpad", t("dev.tp_title"), t("dev.tp_sub"), right=self.tp_toggle)
        self.tp_state = label(t("dev.tp_on"), 15, QFont.Weight.DemiBold, theme.TEXT)
        tp.body.addWidget(self.tp_state)
        tp.body.addWidget(label(t("dev.tp_desc"), 12, QFont.Weight.Normal, theme.TEXT2, wrap=True))
        tp.body.addWidget(Separator())
        self.tp_row = None
        b = find_binding(cfg, "hk_touchpad")
        if b is not None:
            self.tp_row = HotkeyRow(b, engine, cfg, self._changed, caption=t("dev.tp_cap"))
            self.hk_rows.append(self.tp_row)
            tp.body.addWidget(self.tp_row)
        self.lay.addWidget(tp)

        # ---- battery charging ----------------------------------------------
        ch = Card()
        self.charge_toggle = ToggleSwitch()
        ch.header("battery", t("dev.ch_title"), t("dev.ch_sub"), right=self.charge_toggle)
        row = QHBoxLayout()
        row.setSpacing(28)
        col1 = QVBoxLayout()
        col1.setSpacing(2)
        self.batt_pct = label("—", 34, QFont.Weight.DemiBold, theme.TEXT)
        col1.addWidget(self.batt_pct)
        col1.addWidget(label(t("dev.ch_pct"), 11.5, QFont.Weight.Normal, theme.TEXT2))
        col2 = QVBoxLayout()
        col2.setSpacing(2)
        self.charge_state = label("—", 17, QFont.Weight.DemiBold, theme.TEXT)
        col2.addWidget(self.charge_state)
        self.charge_cap = label("", 11.5, QFont.Weight.Normal, theme.TEXT2)
        col2.addWidget(self.charge_cap)
        row.addLayout(col1)
        row.addLayout(col2)
        row.addStretch(1)
        ch.body.addLayout(row)
        ch.body.addWidget(label(t("dev.ch_desc"), 12, QFont.Weight.Normal, theme.TEXT2, wrap=True))
        self.lay.addWidget(ch)

        self.finish()
        self.bl_toggle.toggled.connect(self._bl_toggled)
        self.takeover_toggle.toggled.connect(self._takeover)
        self.bl_slider.valueChanged.connect(self._bl_slid)
        self.tp_toggle.toggled.connect(self._tp_toggled)
        self.charge_toggle.toggled.connect(self._charge_toggled)
        for k in ("kb", "touchpad", "power", "bindings"):
            self.refresh(k)

    def _changed(self):
        self.engine.sig_state.emit("bindings")

    def _bl_toggled(self, on):
        if self._syncing:
            return
        self.engine.set_backlight_async((self.cfg.get("backlight", {}).get("last", 60) or 60) if on else 0)

    def _bl_slid(self, v):
        if self._syncing:
            return
        self.engine.set_backlight_async(v)

    def _takeover(self, on):
        if self._syncing:
            return
        self.engine.set_takeover(bool(on))

    def _tp_toggled(self, on):
        if self._syncing:
            return
        self.engine.set_touchpad(bool(on))

    def _charge_toggled(self, on):
        if self._syncing:
            return
        self.engine.set_charge(bool(on))

    def on_state(self, key):
        self.refresh(key)

    def refresh(self, key):
        if key == "kb":
            pct = round(self.engine.kb_duty * 100.0 / 65535)
            self._syncing = True
            self.bl_slider.setValue(pct)
            self.bl_toggle.setChecked(pct > 0)
            self.takeover_toggle.setChecked(self.engine.takeover_enabled())
            self._syncing = False
            _set_text(self.bl_big, "%d%%" % pct)
            if pct != getattr(self, "_chip_pct", None):
                self._chip_pct = pct
                for lv, btn in self.bl_chips:
                    btn.setStyleSheet(_chip_style(abs(lv - pct) <= 2))
        elif key == "touchpad":
            on = bool(self.engine.touchpad_on)
            self._syncing = True
            self.tp_toggle.setChecked(on)
            self._syncing = False
            self.tp_state.setText(t("dev.tp_on") if on else t("dev.tp_off"))
        elif key == "power":
            want = bool(self.engine.charge_enabled)
            self._syncing = True
            self.charge_toggle.setChecked(want)
            self._syncing = False
            mode = self.engine.charge_mode
            b = self.engine.battery or {}
            if mode is None:
                st, cap = "—", t("dev.ch_cap_na")
            elif mode == "idle":
                st, cap = t("dev.ch_idle"), t("dev.ch_idle_cap")
            elif mode == "discharge":
                st, cap = t("dev.ch_discharge"), "chargecontrol = DISCHARGE"
            else:
                st = t("dev.ch_charging") if b.get("charging") else t("dev.ch_allowed")
                cap = "chargecontrol = NORMAL"
            _set_text(self.charge_state, st)
            _set_text(self.charge_cap, cap)
            _set_text(self.batt_pct, "%d%%" % b["percent"] if b.get("percent") is not None else "—")
        elif key == "bindings":
            for r in self.hk_rows:
                r.refresh()


# ============================================================== settings ===
class SettingsPage(Page):
    def __init__(self, engine, cfg, on_prefs=None):
        super().__init__(engine, cfg)
        self.on_prefs = on_prefs
        self.title(t("set.title"), t("set.subtitle"))
        self._syncing = False
        ui = cfg.get("ui", {})

        # ---- appearance ------------------------------------------------------
        appear = Card()
        appear.header("moon", t("set.appear_title"), t("set.appear_sub"))
        row = QHBoxLayout()
        row.addWidget(label(t("set.theme"), 13, QFont.Weight.Medium, theme.TEXT))
        row.addStretch(1)
        self.theme_seg = Segmented([t("set.theme_light"), t("set.theme_dark")],
                                   1 if ui.get("theme") == "dark" else 0, min_seg=84)
        row.addWidget(self.theme_seg)
        appear.body.addLayout(row)
        appear.body.addWidget(Separator())
        row2 = QHBoxLayout()
        row2.addWidget(label(t("set.lang"), 13, QFont.Weight.Medium, theme.TEXT))
        row2.addStretch(1)
        cur_lang = ui.get("language", i18n.DEFAULT_LANG)
        idx = next((i for i, (code, _) in enumerate(i18n.LANGS) if code == cur_lang), 0)
        self.lang_seg = Segmented([name for _, name in i18n.LANGS], idx, min_seg=92)
        row2.addWidget(self.lang_seg)
        appear.body.addLayout(row2)
        self.lay.addWidget(appear)

        # ---- general ---------------------------------------------------------
        gen = Card()
        gen.header("gear", t("set.general_title"), t("set.general_sub"))
        r1 = QHBoxLayout()
        r1.addWidget(label(t("set.autostart"), 13, QFont.Weight.Medium, theme.TEXT))
        r1.addStretch(1)
        self.auto_toggle = ToggleSwitch(autostart.is_enabled())
        self.auto_toggle.toggled.connect(self._auto)
        r1.addWidget(self.auto_toggle)
        gen.body.addLayout(r1)
        gen.body.addWidget(Separator())
        r2 = QHBoxLayout()
        r2.addWidget(label(t("set.tray"), 13, QFont.Weight.Medium, theme.TEXT))
        r2.addStretch(1)
        self.tray_toggle = ToggleSwitch(cfg.get("ui", {}).get("close_to_tray", True))
        self.tray_toggle.toggled.connect(self._tray)
        r2.addWidget(self.tray_toggle)
        gen.body.addLayout(r2)
        gen.body.addWidget(Separator())
        self.br_steps = [1, 2, 5, 10]
        try:
            cur_step = int(cfg.get("brightness", {}).get("step", 5) or 5)
        except (TypeError, ValueError):
            cur_step = 5
        br_idx = self.br_steps.index(cur_step) if cur_step in self.br_steps else 2
        rb = QHBoxLayout()
        rb.addWidget(label(t("set.br_step"), 13, QFont.Weight.Medium, theme.TEXT))
        rb.addStretch(1)
        self.br_seg = Segmented(["%d%%" % s for s in self.br_steps], br_idx, min_seg=52)
        rb.addWidget(self.br_seg)
        gen.body.addLayout(rb)
        gen.body.addWidget(label(t("set.br_step_cap"), 11.5, QFont.Weight.Normal, theme.TEXT3, wrap=True))
        gen.body.addWidget(Separator())
        gen.body.addWidget(label(t("set.open_panel"), 13.5, QFont.Weight.DemiBold, theme.TEXT))
        self.open_row = None
        b = find_binding(cfg, "hk_open_panel")
        if b is not None:
            self.open_row = HotkeyRow(b, engine, cfg, self._changed, caption=t("set.open_panel_cap"))
            gen.body.addWidget(self.open_row)
        self.lay.addWidget(gen)
        self.finish()
        self.theme_seg.changed.connect(self._theme)
        self.lang_seg.changed.connect(self._lang)
        self.br_seg.changed.connect(self._br_step)

    def _changed(self):
        self.engine.sig_state.emit("bindings")

    def _auto(self, on):
        if self._syncing:
            return
        if not autostart.set_enabled(bool(on)):
            # task + Run key both failed: show the real state again
            self._syncing = True
            self.auto_toggle.setChecked(not bool(on))
            self._syncing = False

    def _tray(self, on):
        self.cfg.setdefault("ui", {})["close_to_tray"] = bool(on)
        self.cfg.save()

    def _br_step(self, idx):
        if self._syncing:
            return
        self.cfg.setdefault("brightness", {})["step"] = self.br_steps[idx]
        self.cfg.save()

    def _theme(self, idx):
        if self._syncing:
            return
        self.cfg.setdefault("ui", {})["theme"] = "dark" if idx == 1 else "light"
        self.cfg.save()
        if self.on_prefs:
            self.on_prefs()

    def _lang(self, idx):
        if self._syncing:
            return
        self.cfg.setdefault("ui", {})["language"] = i18n.LANGS[idx][0]
        self.cfg.save()
        if self.on_prefs:
            self.on_prefs()

    def on_state(self, key):
        if key == "bindings" and self.open_row:
            self.open_row.refresh()


# ================================================================= about ===
class AboutPage(Page):
    def __init__(self, engine, cfg, on_quit=None):
        super().__init__(engine, cfg)
        self.title(t("about.title"))
        self._status_sig = None
        card = Card(padding=(26, 26, 26, 24))
        head = QHBoxLayout()
        head.setSpacing(16)
        ic = QLabel()
        ic.setPixmap(icons.app_icon_pixmap(72))
        ic.setFixedSize(72, 72)
        head.addWidget(ic)
        col = QVBoxLayout()
        col.setSpacing(3)
        col.addWidget(label("CrosKeys", 24, QFont.Weight.Bold, theme.TEXT))
        col.addWidget(label(t("about.version", ver=APP_VERSION), 12.5, QFont.Weight.Normal, theme.TEXT2))
        col.addWidget(label(t("about.tagline"), 12.5, QFont.Weight.Normal, theme.TEXT2, wrap=True))
        head.addLayout(col)
        head.addStretch(1)
        card.body.addLayout(head)
        card.body.addWidget(DeviceNotice())
        card.body.addWidget(Separator())
        card.body.addWidget(label(t("about.deps_title"), 13, QFont.Weight.DemiBold, theme.TEXT))
        self.status_rows = {}
        for key, title in (("ec", t("about.ec")), ("hook", t("about.hook")),
                           ("bright", t("about.bright")), ("audio", t("about.audio"))):
            r = QHBoxLayout()
            r.addWidget(label(title, 13, QFont.Weight.Medium, theme.TEXT))
            r.addStretch(1)
            v = label(t("about.detecting"), 12.5, QFont.Weight.Normal, theme.TEXT2)
            r.addWidget(v)
            card.body.addLayout(r)
            self.status_rows[key] = v
        cfg_lab = label(t("about.cfg"), 11.5, QFont.Weight.Normal, theme.TEXT3)
        cfg_lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        card.body.addWidget(cfg_lab)
        self.lay.addWidget(card)

        row = QHBoxLayout()
        quit_btn = make_button(t("about.quit"), "danger", small=True)
        quit_btn.clicked.connect(lambda: on_quit and on_quit())
        row.addStretch(1)
        row.addWidget(quit_btn)
        self.lay.addLayout(row)
        self.finish()

    def on_state(self, key):
        if key in ("ec", "lock", "fan", "brightness"):
            self.refresh_status()

    def refresh_status(self):
        ok = lambda b: ((t("about.connected"), theme.GREEN) if b else (t("about.missing"), theme.RED))
        avail = lambda b: ((t("about.avail"), theme.GREEN) if b else (t("about.unavail"), theme.RED))
        e = ok(self.engine.available.get("ec") and self.engine.ec_ok)
        h = ok(self.engine.hook_installed)
        b = avail(self.engine.bright_ready and self.engine.brightness is not None)
        a = ((t("about.avail"), theme.GREEN) if self.engine.audio_ready
             else (t("about.not_init"), theme.ORANGE))
        sig = (e, h, b, a)
        if sig == self._status_sig:
            return
        self._status_sig = sig
        for key, (text, color) in zip(("ec", "hook", "bright", "audio"), sig):
            lab = self.status_rows[key]
            lab.setText(text)
            lab.setStyleSheet("color: %s;" % color)
