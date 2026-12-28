# -*- coding: utf-8 -*-
"""Global low-level keyboard hook engine + action dispatcher."""
import ctypes
import ctypes.wintypes as wt
import threading
import time
import traceback
from collections import deque

from PySide6.QtCore import QObject, Signal

from . import ec, i18n, session, touchpad
from .keys import (INJECT_MAGIC, MOD_ORDER, VK_NAMES, VK_NAME_SET, tap_combo,
                   tap_named, tap_task_view, tap_key, vk_to_mod)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

WH_KEYBOARD_LL = 13
WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x0100, 0x0101, 0x0104, 0x0105
WM_QUIT = 0x0012
WM_APP = 0x8000
WM_HOOK_REINSTALL = WM_APP + 1

LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.CFUNCTYPE(LRESULT, ctypes.c_int, wt.WPARAM, wt.LPARAM)

# EC poll cadence: every ectool query is a child process (30-150 ms), so the
# interval is stretched and the display-only metrics are skipped while the
# panel is hidden in the tray.
POLL_MS_VISIBLE = 2500
POLL_MS_HIDDEN = 5000
BR_SYNC_VISIBLE = 15.0
BR_SYNC_HIDDEN = 60.0

user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, ctypes.c_void_p, wt.DWORD]
user32.CallNextHookEx.restype = LRESULT
user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wt.WPARAM, wt.LPARAM]
user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.GetMessageW.restype = ctypes.c_int
user32.PostThreadMessageW.argtypes = [wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM]
kernel32.GetModuleHandleW.restype = ctypes.c_void_p
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.GetCurrentThreadId.restype = wt.DWORD


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wt.DWORD), ("scanCode", wt.DWORD), ("flags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_void_p)]


# ------------------------------------------------------------------ actions ---
# action id -> (i18n key, repeatable)
ACTIONS = {
    "volume_up": ("act.volume_up", True),
    "volume_down": ("act.volume_down", True),
    "volume_mute": ("act.volume_mute", False),
    "brightness_up": ("act.brightness_up", True),
    "brightness_down": ("act.brightness_down", True),
    "media_play_pause": ("act.media_play_pause", False),
    "media_next": ("act.media_next", False),
    "media_prev": ("act.media_prev", False),
    "media_stop": ("act.media_stop", False),
    "cycle_backlight": ("act.cycle_backlight", False),
    "backlight_toggle": ("act.backlight_toggle", False),
    "backlight_up": ("act.backlight_up", True),
    "backlight_down": ("act.backlight_down", True),
    "fan_mode_cycle": ("act.fan_mode_cycle", False),
    "fan_auto": ("act.fan_auto", False),
    "toggle_function_mode": ("act.toggle_function_mode", False),
    "open_panel": ("act.open_panel", False),
    "browser_back": ("act.browser_back", False),
    "browser_forward": ("act.browser_forward", False),
    "browser_refresh": ("act.browser_refresh", False),
    "task_view": ("act.task_view", False),
    "screenshot": ("act.screenshot", False),
    "mic_mute": ("act.mic_mute", False),
    "lock_screen": ("act.lock_screen", False),
    "capslock_toggle": ("act.capslock_toggle", False),
    "touchpad_toggle": ("act.touchpad_toggle", False),
    "charge_toggle": ("act.charge_toggle", False),
    "none": ("act.none", False),
}

SEND_PREFIX = "send:"

# Actions that must feel instant: they run on a dedicated worker thread instead
# of the main runner (which is busy talking to the EC every 2.5 s).
FAST_ACTIONS = {"brightness_up", "brightness_down", "volume_up", "volume_down", "volume_mute"}

FAN_CYCLE_ORDER = ("auto", "quiet", "balanced", "performance")

# action id -> SendInput key name (sent with physical modifiers lifted)
TAP_ACTIONS = {
    "media_play_pause": "MediaPlayPause", "media_next": "MediaNext",
    "media_prev": "MediaPrev", "media_stop": "MediaStop",
    "browser_back": "BrowserBack", "browser_forward": "BrowserForward",
    "browser_refresh": "BrowserRefresh",
}


def action_label(action_id):
    if not action_id:
        return i18n.t("act.unset")
    if action_id in ACTIONS:
        return i18n.t(ACTIONS[action_id][0])
    if action_id.startswith(SEND_PREFIX):
        name = action_id[len(SEND_PREFIX):]
        if name in VK_NAME_SET:
            return name
        return i18n.t("act.send_key", name=name)
    return action_id


def is_repeatable(action_id):
    if action_id in ACTIONS:
        return ACTIONS[action_id][1]
    return False


def action_choices():
    """List of (action_id, label) for pickers."""
    common = [
        "none", "volume_up", "volume_down", "volume_mute",
        "brightness_up", "brightness_down",
        "media_play_pause", "media_next", "media_prev",
        "cycle_backlight", "backlight_toggle", "backlight_up", "backlight_down",
        "fan_mode_cycle", "fan_auto", "toggle_function_mode", "open_panel",
        "browser_back", "browser_forward", "browser_refresh", "task_view",
        "screenshot", "mic_mute", "lock_screen",
        "capslock_toggle", "touchpad_toggle", "charge_toggle",
    ]
    out = [(a, i18n.t(ACTIONS[a][0])) for a in common]
    out += [("send:F%d" % i, "F%d" % i) for i in range(1, 13)]
    out += [("send:Delete", i18n.t("act.send_delete")), ("send:Insert", i18n.t("act.send_insert")),
            ("send:PrintScreen", i18n.t("act.send_printscreen")), ("send:Apps", i18n.t("act.send_apps")),
            ("send:Home", "Home"), ("send:End", "End"),
            ("send:PageUp", "Page Up"), ("send:PageDown", "Page Down")]
    return out


# ------------------------------------------------------------------- runner ---
class Runner(threading.Thread):
    """Single worker thread executing submitted callables in order."""

    def __init__(self, on_error=None):
        super().__init__(daemon=True)
        self._q = deque()
        self._latest = {}
        self._pending = set()      # coalesce keys already queued
        self._cond = threading.Condition()
        self._stop = False
        self._on_error = on_error

    def submit(self, fn, coalesce=None):
        with self._cond:
            if coalesce is None:
                self._q.append(fn)
            else:
                self._latest[coalesce] = fn
                if coalesce not in self._pending:
                    self._pending.add(coalesce)
                    self._q.append(coalesce)
            self._cond.notify()

    def stop(self):
        with self._cond:
            self._stop = True
            self._cond.notify_all()

    def run(self):
        while True:
            with self._cond:
                while not self._q and not self._stop:
                    self._cond.wait()
                if self._stop and not self._q:
                    return
                item = self._q.popleft()
            try:
                if isinstance(item, str):
                    with self._cond:
                        self._pending.discard(item)
                        fn = self._latest.pop(item, None)
                    if fn is not None:
                        fn()
                else:
                    item()
            except Exception:  # noqa: BLE001
                if self._on_error is not None:
                    try:
                        self._on_error("worker error:\n" + traceback.format_exc())
                    except Exception:  # noqa: BLE001
                        pass
                else:
                    traceback.print_exc()


# ------------------------------------------------------------------- engine ---
class Engine(QObject):
    sig_action = Signal(str)          # action id fired (for UI toast / status)
    sig_capture = Signal(object)      # captured chord dict, or None if cancelled
    sig_state = Signal(str)           # something in state changed
    sig_show_panel = Signal()

    def __init__(self, cfg, log=None):
        super().__init__()
        self.cfg = cfg
        self.log = log or (lambda *a: None)
        self.runner = Runner(self._log_exc)
        self.runner.start()
        # dedicated worker for latency-sensitive actions (brightness / volume)
        self.fast = Runner(self._log_exc)
        self.fast.start()

        # hardware handles (used only from the runner thread)
        self._audio = None
        self._mic = None
        self._bright = None

        # hook state (touched only from hook thread)
        self._hook_thread = None
        self._hook_thread_id = 0
        self._hook = None
        self._proc_ref = None
        self._mods_down = set()
        self._swallowed = {}
        self._capturing = False
        self._capture_cb = None
        self._lookup_scan = {}
        self._lookup_vk = {}
        self._key_names = {}
        self._scan_names = {}

        # runtime state
        self.kb_duty = 0
        self._bl_target = None      # duty the user asked for (survives EC resets)
        # the saved level is restored at startup when takeover is on: the EC
        # PWM may transiently read 0 (crosecservice zeroes it while stopping),
        # which used to lose the user's level across a restart / reboot
        tgt = cfg.get("backlight", {}).get("target")
        if (self.takeover_enabled() and isinstance(tgt, (int, float))
                and not isinstance(tgt, bool) and 0 <= tgt <= 100):
            self._bl_target = ec.pct_to_duty(tgt)
        self.fan_mode = cfg.get("fan", {}).get("mode", "auto")
        self.function_mode = cfg.get("function_mode", False)
        self.volume = 50
        self.muted = False
        self.mic_muted = False
        self.brightness = 50
        self.fan_rpms = []
        self.fan_duties = []
        self.temps = []
        self.available = {"ec": ec.available()}
        self._fan_timer = None
        # session / device state
        self._locked = False
        self._last_reinstall = 0.0
        self._last_br_sync = 0.0
        self._last_crosec_chk = 0.0
        self._crosec_kills = 0
        self._stopped = False
        self._br_gen = 0
        self._poll_tick = 0
        self.ui_visible = True
        self._ac_last = None
        self._charge_busy = False
        self.ec_ok = bool(self.available["ec"])
        self.capslock = False
        self.touchpad_on = True
        self.charge_enabled = bool(cfg.get("power", {}).get("charge_enabled", True))
        self.charge_mode = None
        self.battery = {}
        self.sig_capture.connect(self._on_capture_main)
        self.rebuild_lookup()

    # ------------------------------------------------------------- helpers ---
    def _log_exc(self, msg):
        try:
            self.log(msg.replace("\n", " | "))
        except Exception:  # noqa: BLE001
            pass

    def rebuild_lookup(self):
        scan_map, vk_map, names, scan_names = {}, {}, {}, {}
        for b in self.cfg.get("bindings", []):
            ch = b.get("chord")
            if not ch or not b.get("enabled", True):
                continue
            mods = tuple(sorted(m for m in ch.get("mods", []) if m in MOD_ORDER))
            if ch.get("name"):
                names[(ch.get("scan", 0), ch.get("vk", 0))] = ch["name"]
                if ch.get("scan"):
                    scan_names[ch["scan"]] = ch["name"]
            if ch.get("scan"):
                scan_map[(ch["scan"], mods)] = b
            elif ch.get("vk"):
                vk_map[(ch["vk"], mods)] = b
        self._lookup_scan = scan_map
        self._lookup_vk = vk_map
        self._key_names = names
        self._scan_names = scan_names

    def _active_mods(self):
        s = set()
        for vk in self._mods_down:
            m = vk_to_mod(vk)
            if m:
                s.add(m[0])
        return s

    def _lookup(self, scan, vk, mods):
        key = tuple(sorted(mods))
        b = self._lookup_scan.get((scan, key))
        if b is None:
            b = self._lookup_vk.get((vk, key))
        return b

    def key_name(self, scan, vk):
        n = self._key_names.get((scan, vk))
        if n:
            return n
        if scan and scan in self._scan_names:
            return self._scan_names[scan]
        if vk in VK_NAMES:
            return VK_NAMES[vk][1]
        return None

    # -------------------------------------------------------------- capture ---
    def start_capture(self, cb):
        old, self._capture_cb = self._capture_cb, cb
        self._capturing = True
        if old is not None and old is not cb:
            # switching the recording target: let the previous widget reset
            try:
                old(None)
            except Exception:  # noqa: BLE001
                pass

    def cancel_capture(self):
        cb, self._capture_cb = self._capture_cb, None
        self._capturing = False
        if cb is not None:
            try:
                cb(None)
            except Exception:  # noqa: BLE001
                pass

    def _on_capture_main(self, chord):
        cb, self._capture_cb = self._capture_cb, None
        if cb:
            cb(chord)

    # ----------------------------------------------------------- hook thread ---
    def start(self):
        from PySide6.QtCore import QTimer
        ec.set_log(self.log)
        self.log("ec: tool=%s" % (ec.ectool_path() or "missing"))
        self._hook_thread = threading.Thread(target=self._hook_loop, daemon=True)
        self._hook_thread.start()
        if self.takeover_enabled():
            ok = ec.crosec_stop()
            self.log("takeover backlight: stopped crosecservice=%s" % ok)
        self.runner.submit(self._startup_apply)
        # warm up COM objects off the main runner so the first key press is fast
        self.fast.submit(self._warm_fast)
        self._fan_timer = QTimer(self)
        self._fan_timer.setInterval(self._poll_interval())
        self._fan_timer.timeout.connect(lambda: self.runner.submit(self._poll_fans, coalesce="poll"))
        self._fan_timer.start()
        self._hook_timer = QTimer(self)
        self._hook_timer.setInterval(1000)
        self._hook_timer.timeout.connect(self._watch_hook)
        self._hook_timer.start()

    def _poll_interval(self):
        return POLL_MS_VISIBLE if self.ui_visible else POLL_MS_HIDDEN

    def set_ui_visible(self, on):
        """Panel shown / hidden in the tray: slow down background polling and
        skip display-only queries while hidden."""
        on = bool(on)
        if on == self.ui_visible:
            return
        self.ui_visible = on
        t = self._fan_timer
        if t is not None:
            t.setInterval(self._poll_interval())
        if on:
            if self._bright is not None:
                self.runner.submit(self._sync_brightness, coalesce="brsync")
            if self.available["ec"] and not self._locked:
                self.runner.submit(self._poll_fans, coalesce="poll")

    def _warm_fast(self):
        try:
            br = self._get_bright()
            cur = br.get()
            if cur is not None:
                self.brightness = cur
                self.sig_state.emit("brightness")
        except Exception:  # noqa: BLE001
            pass
        try:
            self._get_audio()
        except Exception:  # noqa: BLE001
            pass

    def _sync_brightness(self):
        """Slow background re-sync of the cached level (external changes).

        Runs on the EC runner (a WMI get costs ~140 ms, which must never block
        the fast worker).  A generation counter discards the result when a key
        press or slider move happened while the query was in flight.
        """
        try:
            br = self._bright
            if br is None:
                return
            gen = self._br_gen
            g = br.get()
            if g is not None and gen == self._br_gen and g != self.brightness:
                self.brightness = g
                self.sig_state.emit("brightness")
        except Exception:  # noqa: BLE001
            pass

    def _startup_apply(self):
        self._ensure_ec_driver()
        self.refresh_all()
        # re-apply the remembered battery-charging preference (persists across
        # shutdown / reboot through config.json)
        self.apply_saved_power()

    def _ensure_ec_driver(self):
        """Clean Windows install: install the crosec driver shipped in CrosKeys.

        No-op (one stat call) when CoolStar's crosec package is already there.
        """
        if not self.available["ec"] or ec.driver_installed() or not ec.ec_device_present():
            return
        self.log("ec: crosecbus driver missing, installing bundled driver")
        if ec.install_driver():
            ec.reset_breaker()
            time.sleep(1.5)          # let PnP start the freshly bound device
            self.log("ec: crosecbus driver ready")

    def _poll_fans(self):
        if not self.available["ec"] or self._locked or ec.poll_blocked():
            return
        visible = self.ui_visible
        self._poll_tick += 1
        tick = self._poll_tick
        if visible:
            rpms = ec.fan_rpms()
            if not rpms and ec.poll_blocked():
                self._set_ec_ok(False)
                self.sig_state.emit("fan_metrics")
                return
            self.fan_rpms = rpms
        # keyboard-backlight guard: a single cheap query, always runs so the
        # level is restored even while the panel is hidden in the tray
        d = ec.kb_get()
        if d is not None:
            target = self._bl_target
            if self.takeover_enabled() and target is not None and abs(d - target) > 200:
                # something outside CrosKeys changed the EC duty (crosecservice
                # racing at logon, firmware reset): put the wanted level back
                ok, out = ec.kb_set(target)
                d2 = ec.kb_get()
                self.log("backlight: EC duty %s != target %s, restored ok=%s read=%s" % (
                    d, target, ok, d2))
                d = d2 if d2 is not None else target
            if abs(d - self.kb_duty) > 200:
                self.kb_duty = d
                self.sig_state.emit("kb")
        if visible:
            # slow display-only metrics: duties + temperatures every 4th tick
            # (10 s), fan RPMs every tick (2.5 s)
            if tick % 4 == 0:
                self.fan_duties = ec.fan_duties()
                self.temps = ec.temps()
            self.sig_state.emit("fan_metrics")
        # battery / charger guard: every 2nd tick when visible (5 s); while
        # hidden the battery is checked every tick (5 s) and the charge mode
        # every tick when "charging off" is saved (else every 2nd tick) or
        # immediately when AC presence changes
        if not visible:
            self._poll_power(check_mode=(tick % 2 == 0 or not self.charge_enabled))
        elif tick % 2 == 0:
            self._poll_power()
        self._set_ec_ok(not ec.poll_blocked())

    def _refresh_fan_duties(self):
        """Immediate duty read after the user changes the fan mode/duty."""
        if not self.available["ec"] or self._locked or ec.poll_blocked():
            return
        self.fan_duties = ec.fan_duties()
        self.sig_state.emit("fan_metrics")

    def _poll_power(self, check_mode=True):
        """Battery percentage + charge-mode guard.

        The EC resets chargecontrol to NORMAL whenever the charger is plugged
        in, so a saved "charging off" preference has to be written back after
        every replug; a mismatch is also repaired if something else changes
        the mode behind our back.
        """
        b = ec.battery_info()
        ac_changed = False
        if b:
            ac = b.get("ac")
            prev = self._ac_last
            self._ac_last = ac
            self.battery = b
            if prev is not None and ac != prev:
                ac_changed = True
                self.log("power: AC %s" % ("plugged" if ac else "unplugged"))
        m = ec.charge_mode(force=False) if (check_mode or ac_changed) else None
        if m is not None:
            self.charge_mode = m
            want = "normal" if self.charge_enabled else "idle"
            if m != want and not self._charge_busy:
                self._restore_charge(m)
        self.sig_state.emit("power")

    def _restore_charge(self, seen):
        want = "normal" if self.charge_enabled else "idle"
        ok = ec.charge_set(want)
        cur = ec.charge_mode(force=True)
        self.charge_mode = cur
        self.log("power: charge mode was %s, restored %s ok=%s mode=%s" % (
            seen, want, ok, cur))
        self.sig_state.emit("power")

    def _set_ec_ok(self, ok):
        if bool(ok) != bool(self.ec_ok):
            self.ec_ok = bool(ok)
            self.log("ec: ok=%s" % self.ec_ok)
            self.sig_state.emit("ec")

    def _hook_proc(self, ncode, wparam, lparam):
        try:
            if ncode == 0:
                return self._on_key(ncode, wparam, lparam)
        except Exception:  # noqa: BLE001
            self._log_exc("hook error:\n" + traceback.format_exc())
        return user32.CallNextHookEx(None, ncode, wparam, lparam)

    def _install_hook(self):
        self._proc_ref = HOOKPROC(self._hook_proc)
        self._hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc_ref,
                                              kernel32.GetModuleHandleW(None), 0)
        return bool(self._hook)

    def _hook_loop(self):
        self._hook_thread_id = kernel32.GetCurrentThreadId()
        self.log("hook installed: %s" % self._install_hook())
        msg = wt.MSG()
        while True:
            r = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if r <= 0:
                self.log("hook loop ended r=%s err=%s" % (r, ctypes.get_last_error()))
                break
            if msg.message == WM_HOOK_REINSTALL:
                # Windows drops low-level hooks across lock/unlock or when a
                # callback is slow; re-install them on a steady heartbeat.
                if self._hook:
                    user32.UnhookWindowsHookEx(self._hook)
                    self._hook = None
                self._mods_down.clear()
                self._swallowed.clear()
                if not self._install_hook():
                    self.log("hook reinstall FAILED")
        if self._hook:
            user32.UnhookWindowsHookEx(self._hook)
            self._hook = None

    def takeover_enabled(self):
        return bool(self.cfg.get("backlight", {}).get("takeover", True))

    def _stop_crosec(self, why):
        """Kill a crosecservice instance that came back while takeover is on."""
        ok = ec.crosec_stop()
        self._crosec_kills += 1
        self.log("takeover backlight: crosecservice reappeared (%s), stopped=%s" % (why, ok))
        if ok and self.available["ec"]:
            self.runner.submit(self._restore_backlight_target, coalesce="kb_set")

    def _restore_backlight_target(self):
        """Put the EC back to the level the user asked for after an external change."""
        target = self._bl_target
        if target is None or not self.available["ec"]:
            return
        cur = ec.kb_get(force=True)
        if cur is None or abs(cur - target) <= 200:
            return
        ok, out = ec.kb_set(target)
        d = ec.kb_get(force=True)
        self.log("backlight: EC duty %s != target %s, restored ok=%s read=%s" % (
            cur, target, ok, d))
        self.kb_duty = d if d is not None else target
        self.sig_state.emit("kb")

    def set_takeover(self, on):
        on = bool(on)
        self.cfg.setdefault("backlight", {})["takeover"] = on
        self.cfg.save()
        self.log("takeover backlight: enabled=%s" % on)
        self.runner.submit(lambda v=on: self._apply_takeover(v), coalesce="takeover")

    def _apply_takeover(self, on):
        if on:
            if ec.crosec_running():
                ok = ec.crosec_stop()
                self.log("takeover backlight: stopped crosecservice=%s" % ok)
            self._restore_backlight_target()
        else:
            ok = ec.crosec_start()
            self.log("takeover backlight: started crosecservice=%s" % ok)

    def _watch_hook(self):
        if self._hook_thread is None or not self._hook_thread.is_alive():
            self.log("hook thread not alive, restarting")
            self._hook_thread_id = 0
            self._hook_thread = threading.Thread(target=self._hook_loop, daemon=True)
            self._hook_thread.start()
            return
        now = time.monotonic()
        # ---- backlight takeover guard: Windows' Startup folder launches
        # crosecservice at logon, racing with the first kill; kill it again
        # whenever it shows up so the backlight stays where the user set it.
        if self.takeover_enabled() and now - self._last_crosec_chk >= 1.0:
            self._last_crosec_chk = now
            if ec.crosec_running():
                self._stop_crosec("watchdog")
        # ---- session lock / unlock tracking (lock screen, Win+L) ----------
        st = session.lock_state()
        if st is not None and st != self._locked:
            was = self._locked
            self._locked = st
            self.log("session %s" % ("locked" if st else "unlocked"))
            if was and not st:
                # unlock: fresh hook (Windows drops low-level hooks across a
                # lock), reset the EC breaker and refresh everything
                ec.reset_breaker()
                self._last_reinstall = time.monotonic()
                if self._hook_thread_id:
                    user32.PostThreadMessageW(self._hook_thread_id, WM_HOOK_REINSTALL, 0, 0)
                self.runner.submit(self._startup_apply)
                self.runner.submit(self._poll_fans, coalesce="poll")
            self.sig_state.emit("lock")
        # ---- CapsLock LED state (no LED on this keyboard, UI mirrors it) --
        cap = self._read_capslock()
        if cap != self.capslock:
            self.capslock = cap
            self.sig_state.emit("capslock")
        # ---- safety heartbeat: Windows silently drops LL hooks after a slow
        # callback, so re-install on a slow tick while unlocked -------------
        if not self._locked and self._hook_thread_id:
            if now - self._last_reinstall >= 15.0:
                self._last_reinstall = now
                user32.PostThreadMessageW(self._hook_thread_id, WM_HOOK_REINSTALL, 0, 0)
            # keep the cached brightness in step with external changes; runs on
            # the EC runner so the slow WMI get never delays a brightness key
            every = BR_SYNC_VISIBLE if self.ui_visible else BR_SYNC_HIDDEN
            if now - self._last_br_sync >= every:
                self._last_br_sync = now
                self.runner.submit(self._sync_brightness, coalesce="brsync")

    def stop(self):
        if self._stopped:
            return
        self._stopped = True
        if self.takeover_enabled():
            ec.crosec_start()
        self._capturing = False
        if self._hook_thread_id:
            user32.PostThreadMessageW(self._hook_thread_id, WM_QUIT, 0, 0)
        self.runner.stop()
        self.fast.stop()

    def _on_key(self, ncode, wparam, lparam):
        kb = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
        # Events we injected ourselves (SendInput) must pass through untouched,
        # otherwise an action like "send F11" would be re-captured by a binding.
        if kb.dwExtraInfo == INJECT_MAGIC:
            return user32.CallNextHookEx(None, ncode, wparam, lparam)
        # While the session is locked every key goes straight to the lock
        # screen untouched: no remapping, no synthetic input there.
        if self._locked:
            return user32.CallNextHookEx(None, ncode, wparam, lparam)
        vk, scan = kb.vkCode, kb.scanCode
        down = wparam in (WM_KEYDOWN, WM_SYSKEYDOWN)
        up = wparam in (WM_KEYUP, WM_SYSKEYUP)

        m = vk_to_mod(vk)
        if m:
            if down:
                self._mods_down.add(vk)
            else:
                self._mods_down.discard(vk)
            return user32.CallNextHookEx(None, ncode, wparam, lparam)

        key = (scan, vk)

        # ---- capture mode -------------------------------------------------
        if self._capturing:
            if not down:
                # key-up of a key pressed before recording started: never
                # swallow it, otherwise the target would see a stuck key
                return user32.CallNextHookEx(None, ncode, wparam, lparam)
            mods = self._active_mods()
            if vk == 0x1B and not mods and scan == 0x01:
                self._capturing = False
                self.sig_capture.emit(None)
                return 1
            chord = {"vk": vk, "scan": scan, "mods": sorted(mods),
                     "name": self.key_name(scan, vk)}
            self._capturing = False
            # swallow the auto-repeats and the key-up of the recorded key
            self._swallowed[key] = {"action": "none"}
            self.sig_capture.emit(chord)
            return 1

        # ---- normal dispatch ---------------------------------------------
        if down:
            b = self._swallowed.get(key)
            if b is not None:  # auto-repeat of a swallowed key
                if self._binding_repeatable(b):
                    self._fire(b, repeat=True)
                return 1
            b = self._lookup(scan, vk, self._active_mods())
            if b is not None:
                self._swallowed[key] = b
                self._fire(b, repeat=False)
                return 1
            return user32.CallNextHookEx(None, ncode, wparam, lparam)
        if up:
            if self._swallowed.pop(key, None) is not None:
                return 1
        return user32.CallNextHookEx(None, ncode, wparam, lparam)

    def _binding_action(self, b):
        act = b.get("action") or "none"
        if b.get("group") == "top" and self.function_mode and b.get("alt_action"):
            return b["alt_action"]
        return act

    def _binding_repeatable(self, b):
        return is_repeatable(self._binding_action(b))

    def _fire(self, b, repeat=False):
        act = self._binding_action(b)
        if not act or act == "none":
            return
        if act == "toggle_function_mode":
            self.set_function_mode(not self.function_mode)
            self.sig_action.emit(act)
            return
        if act == "open_panel":
            self.sig_show_panel.emit()
            return
        self.log("fire %s (repeat=%s)" % (act, repeat))
        target = self.fast if act in FAST_ACTIONS else self.runner
        target.submit(lambda a=act: self.run_action(a, repeat))
        self.sig_action.emit(act)

    def set_function_mode(self, on):
        """Single place that flips multimedia-keys <-> F1-F12 mode."""
        on = bool(on)
        if on == self.function_mode:
            return
        self.function_mode = on
        self.cfg["function_mode"] = on
        # disk I/O is kept off the hook thread; the exit path saves as well
        self.runner.submit(self.cfg.save, coalesce="cfgsave")
        self.sig_state.emit("function_mode")

    # ----------------------------------------------------------- actions run ---
    def _get_audio(self):
        if self._audio is None:
            from .audio import Audio
            self._audio = Audio()
        return self._audio

    def _get_mic(self):
        if self._mic is None:
            from .audio import Mic
            self._mic = Mic()
        return self._mic

    def _get_bright(self):
        if self._bright is None:
            from .brightness import Brightness
            self._bright = Brightness()
        return self._bright

    def run_action(self, action_id, repeat=False):
        self.log("run_action %s" % action_id)
        if action_id.startswith(SEND_PREFIX):
            name = action_id[len(SEND_PREFIX):]
            # modifiers physically held are lifted so the target key is clean
            tap_named(name, lift_vks=sorted(self._mods_down))
            return
        if action_id in TAP_ACTIONS:
            tap_named(TAP_ACTIONS[action_id], lift_vks=sorted(self._mods_down))
            return
        if action_id in ("volume_up", "volume_down"):
            a = self._get_audio()
            cur = int(self.volume)
            step = 6 if repeat else 8
            cur = max(0, min(100, cur + (step if action_id == "volume_up" else -step)))
            a.set(cur)
            self.volume = cur
            self.sig_state.emit("volume")
        elif action_id == "volume_mute":
            a = self._get_audio()
            a.toggle_mute()
            self.muted = a.get_mute()
            self.sig_state.emit("volume")
        elif action_id in ("brightness_up", "brightness_down"):
            # Step from the cached value: a WMI get() costs ~140 ms while a
            # set() costs a few ms, and pressing the key should feel instant.
            br = self._get_bright()
            cur = int(self.brightness)
            # configurable granularity (Settings → 亮度步进, default 5 %);
            # holding the key repeats at half the step for smooth sweeps
            try:
                base = int((self.cfg.get("brightness") or {}).get("step", 5) or 5)
            except (TypeError, ValueError):
                base = 5
            base = max(1, min(50, base))
            step = max(1, base // 2) if repeat else base
            cur = max(0, min(100, cur + (step if action_id == "brightness_up" else -step)))
            ok = br.set(cur)
            if not ok:
                g = br.get()
                if g is not None:
                    cur = max(0, min(100, g + (step if action_id == "brightness_up" else -step)))
                    ok = br.set(cur)
            self._br_gen += 1
            self.brightness = cur
            self.log("brightness -> %s ok=%s" % (cur, ok))
            self.sig_state.emit("brightness")
        elif action_id == "cycle_backlight":
            self.cycle_backlight()
        elif action_id == "backlight_toggle":
            self.set_backlight(0 if self.kb_duty > 0 else self.cfg.get("backlight", {}).get("last", 60))
        elif action_id in ("backlight_up", "backlight_down"):
            step = 10 if repeat else 20
            self.set_backlight(ec.duty_to_pct(self.kb_duty) + (step if action_id == "backlight_up" else -step))
        elif action_id == "fan_mode_cycle":
            try:
                i = FAN_CYCLE_ORDER.index(self.fan_mode)
            except ValueError:
                i = 0
            self.set_fan_mode(FAN_CYCLE_ORDER[(i + 1) % len(FAN_CYCLE_ORDER)])
        elif action_id == "fan_auto":
            self.set_fan_mode("auto")
        elif action_id == "task_view":
            tap_task_view()
        elif action_id == "screenshot":
            tap_combo(("win", "shift"), 0x53, 0x1F)      # Win + Shift + S
        elif action_id == "lock_screen":
            # Windows ignores synthetic Win+L (SendInput), so lock through the
            # API - in a helper process: calling LockWorkStation inside our own
            # process made every later ectool call fail with rc=5 after unlock.
            ok = ec.lock_workstation()
            self.log("lock_screen helper=%s" % ok)
            if not ok:
                threading.Thread(target=user32.LockWorkStation, daemon=True).start()
        elif action_id == "capslock_toggle":
            self.toggle_capslock()
        elif action_id == "touchpad_toggle":
            self.set_touchpad(not self.touchpad_on, save=False)
        elif action_id == "charge_toggle":
            self.set_charge(not self.charge_enabled)
        elif action_id == "mic_mute":
            m = self._get_mic()
            ok = m.toggle()
            self.mic_muted = m.get_mute()
            self.log("mic_mute ok=%s muted=%s" % (ok, self.mic_muted))
            self.sig_state.emit("mic")

    # ------------------------------------------------------- capslock / touchpad / charge ---
    def toggle_capslock(self):
        """Synthesise a clean CapsLock tap; the OS toggles the lock state."""
        tap_key(0x14, 0x3A, lift_vks=sorted(self._mods_down))
        self.log("capslock tap")
        self.sig_state.emit("capslock")

    def set_capslock(self, on):
        """Coalesced: the worker re-checks the real OS state before tapping,
        so two quick UI toggles always end in the state the user asked for."""
        self.runner.submit(lambda v=bool(on): self._apply_capslock(v), coalesce="caps")

    def _apply_capslock(self, on):
        if self._read_capslock() != on:
            self.toggle_capslock()

    def set_touchpad(self, on, save=True):
        on = bool(on)
        self.touchpad_on = on
        if save:
            self.cfg.setdefault("touchpad", {})["enabled"] = on
            self.cfg.save()
        self.sig_state.emit("touchpad")
        self.runner.submit(lambda v=on: self._apply_touchpad(v), coalesce="tp")

    def _apply_touchpad(self, on):
        prev_duty = ec.kb_get(force=True) if self.available["ec"] else None
        if prev_duty is None:
            prev_duty = self.kb_duty
        ok, msg = touchpad.set_enabled(on)
        actual = touchpad.get_enabled()
        if actual is not None:
            self.touchpad_on = actual
        self.log("touchpad set_enabled(%s) ok=%s actual=%s msg=%s" % (on, ok, actual, msg))
        self.sig_state.emit("touchpad")
        # Re-enabling the touchpad makes the keyboard stack zero the EC
        # backlight PWM about a second later; put the wanted level back
        # afterwards.  The wait happens on a helper thread so the EC worker
        # stays responsive; the target is read when the timer fires so a level
        # set during that second is not lost either.
        if on and ok:
            def _delayed(duty=prev_duty):
                time.sleep(1.6)
                self.runner.submit(lambda: self._restore_backlight_after_touchpad(duty))
            threading.Thread(target=_delayed, daemon=True).start()

    def _restore_backlight_after_touchpad(self, prev_duty):
        cur = ec.kb_get(force=True)
        target = self._bl_target if self._bl_target is not None else prev_duty
        if cur is not None and target and target > 300 and cur < target - 1000:
            self.log("touchpad: backlight was reset to %s, restoring %s" % (cur, target))
            ok2, out2 = ec.kb_set(target)
            d = ec.kb_get(force=True)
            self.log("touchpad: restore ok=%s out=%r read=%s" % (ok2, out2, d))
            self.kb_duty = d if d is not None else target
            self.sig_state.emit("kb")

    def set_charge(self, enabled, save=True):
        self.charge_enabled = bool(enabled)
        self._charge_busy = True
        self.cfg.setdefault("power", {})["charge_enabled"] = self.charge_enabled
        if save:
            self.cfg.save()
        self.sig_state.emit("power")
        self.runner.submit(lambda e=bool(enabled): self._apply_charge(e), coalesce="charge")

    def _apply_charge(self, enabled):
        try:
            if not self.available["ec"]:
                return
            ok = ec.charge_set("normal" if enabled else "idle")
            cur = ec.charge_mode(force=True)
            self.charge_mode = cur
            self.log("charge: enabled=%s ok=%s mode=%s" % (enabled, ok, cur))
            self.sig_state.emit("power")
        finally:
            self._charge_busy = False

    def apply_saved_power(self):
        """Re-apply the persisted charging preference after startup/unlock."""
        if not self.available["ec"]:
            return
        self._charge_busy = True
        try:
            want = bool(self.cfg.get("power", {}).get("charge_enabled", True))
            self.charge_enabled = want
            want_mode = "normal" if want else "idle"
            cur = ec.charge_mode(force=True)
            if cur != want_mode:
                ok = ec.charge_set(want_mode)
                cur = ec.charge_mode(force=True)
                self.log("power: re-applied charge_enabled=%s ok=%s mode=%s" % (want, ok, cur))
            self.charge_mode = cur
            self.sig_state.emit("power")
        finally:
            self._charge_busy = False

    def _read_capslock(self):
        return bool(user32.GetKeyState(0x14) & 1)

    # ------------------------------------------------------------- hardware ---
    def refresh_all(self):
        if self.available["ec"]:
            d = ec.kb_get(force=True)
            if d is not None:
                self.kb_duty = d
                if self._bl_target is None:
                    self._bl_target = d
                elif self.takeover_enabled() and abs(d - self._bl_target) > 200:
                    self._restore_backlight_target()
            self._set_ec_ok(d is not None)
            m = ec.charge_mode(force=True)
            if m is not None:
                self.charge_mode = m
            b = ec.battery_info()
            if b:
                self.battery = b
                self._ac_last = b.get("ac")
            self.sig_state.emit("kb")
            self.sig_state.emit("power")
        self.capslock = self._read_capslock()
        self.sig_state.emit("capslock")
        try:
            tp = touchpad.get_enabled()
        except Exception:  # noqa: BLE001
            tp = None
        if tp is not None:
            self.touchpad_on = tp
        self.sig_state.emit("touchpad")
        a = self._get_audio()
        v, m = a.get()
        if v is not None:
            self.volume, self.muted = v, m
            self.sig_state.emit("volume")
        br = self._get_bright()
        cur = br.get()
        if cur is not None:
            self.brightness = cur
            self.sig_state.emit("brightness")
        self.sig_state.emit("fan")

    def levels(self):
        return self.cfg.get("backlight", {}).get("levels", [0, 20, 40, 60, 80, 100])

    # read-only views for the UI (keeps private handles private)
    @property
    def hook_installed(self):
        return bool(self._hook)

    @property
    def bright_ready(self):
        return self._bright is not None

    @property
    def audio_ready(self):
        return self._audio is not None

    def set_backlight(self, pct):
        pct = max(0, min(100, int(round(pct))))
        self._bl_target = ec.pct_to_duty(pct)
        if self.available["ec"]:
            ok, out = ec.kb_set(self._bl_target)
            d = ec.kb_get()
            self.log("set_backlight pct=%s duty=%s ok=%s out=%r read=%s" % (
                pct, self._bl_target, ok, out, d))
            self.kb_duty = d if d is not None else self._bl_target
        # persist the wanted level (0 included) so a restart / reboot restores
        # exactly this level instead of whatever the EC happens to report
        bl = self.cfg.setdefault("backlight", {})
        dirty = False
        if bl.get("target") != pct:
            bl["target"] = pct
            dirty = True
        if pct > 0 and bl.get("last") != pct:
            bl["last"] = pct
            dirty = True
        if dirty:
            self.cfg.save()
        self.sig_state.emit("kb")

    def set_backlight_async(self, pct):
        pct = max(0, min(100, int(round(pct))))
        self._bl_target = ec.pct_to_duty(pct)
        self.kb_duty = self._bl_target  # optimistic UI value
        self.sig_state.emit("kb")
        self.runner.submit(lambda p=pct: self.set_backlight(p), coalesce="kb_set")

    def cycle_backlight(self):
        lv = self.levels()
        cur = ec.duty_to_pct(self.kb_duty)
        # next level strictly above current, else wrap to first
        nxt = lv[0]
        for x in lv:
            if x > cur + 2:
                nxt = x
                break
        self.set_backlight(nxt)

    def set_fan_mode(self, mode):
        if not self.available["ec"]:
            return
        fan = self.cfg.setdefault("fan", {})
        if mode == "auto":
            ec.fan_auto()
        elif mode == "manual":
            ec.fan_set_duty(int(fan.get("manual_duty", 45)))
        else:
            pct = fan.get("presets", {}).get(mode, 40)
            ec.fan_set_duty(int(pct))
        self.fan_mode = mode
        fan["mode"] = mode
        self.cfg.save()
        self.sig_state.emit("fan")
        self._refresh_fan_duties()

    def set_volume(self, pct):
        pct = max(0, min(100, int(round(pct))))
        self.volume = pct
        self.sig_state.emit("volume")
        self.fast.submit(lambda p=pct: self._get_audio().set(p), coalesce="vol")

    def set_mute(self, muted):
        self.muted = bool(muted)
        self.sig_state.emit("volume")
        self.fast.submit(lambda m=bool(muted): self._get_audio().set_mute(m), coalesce="mute")

    def set_brightness(self, pct):
        pct = max(0, min(100, int(round(pct))))
        self._br_gen += 1
        self.brightness = pct
        self.sig_state.emit("brightness")
        self.fast.submit(lambda p=pct: self._get_bright().set(p), coalesce="bright")

    def set_fan_duty_manual(self, pct):
        pct = max(0, min(100, int(round(pct))))
        self.cfg.setdefault("fan", {})["manual_duty"] = pct
        self.cfg.setdefault("fan", {})["mode"] = "manual"
        self.fan_mode = "manual"
        self.sig_state.emit("fan")
        self.runner.submit(lambda p=pct: self._apply_fan_duty(p), coalesce="fan")

    def _apply_fan_duty(self, pct):
        if not self.available["ec"]:
            return
        ec.fan_set_duty(pct)
        self._refresh_fan_duties()
