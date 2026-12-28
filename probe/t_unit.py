# -*- coding: utf-8 -*-
"""Unit checks for the debug/cleanup pass (no hardware access)."""
import ctypes
import json
import os
import shutil
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from croskeys import config as cfgmod
from croskeys import ec, i18n, keys
from croskeys import engine as engmod
from croskeys.engine import (KBDLLHOOKSTRUCT, WM_KEYDOWN, WM_KEYUP, Engine, Runner,
                             action_label)
from croskeys.ui.pages import assign_chord

fails = []


def check(name, cond, extra=""):
    print("%-46s %s %s" % (name, "OK" if cond else "FAIL", extra))
    if not cond:
        fails.append(name)


# ------------------------------------------------------------------ Runner ---
out = []
r = Runner(lambda m: out.append(m))
r.start()
r.submit(lambda: out.append(1))
r.submit(lambda: out.append(2))
r.submit(lambda: 1 / 0)
r.submit(lambda: out.append(3))
# coalesce: only the latest callable for a key runs
for i in range(20):
    r.submit(lambda i=i: out.append(("c", i)), coalesce="k")
time.sleep(0.3)
r.stop()
check("runner order + error isolation", [x for x in out if isinstance(x, int)] == [1, 2, 3], str(out[:4]))
check("runner coalesce latest only", [x for x in out if isinstance(x, tuple)] == [("c", 19)])
check("runner on_error called", any(isinstance(m, str) and "ZeroDivisionError" in m for m in out))
r.join(1.0)
check("runner thread stopped", not r.is_alive())

# ------------------------------------------------------------------ config ---
tmp = tempfile.mkdtemp(prefix="ck_cfg_")
old_dir, old_path = cfgmod.APP_DIR, cfgmod.CONFIG_PATH
try:
    cfgmod.APP_DIR = tmp
    cfgmod.CONFIG_PATH = os.path.join(tmp, "config.json")
    old = {
        "version": 3, "function_mode": False, "top_labels": {"0x3b": "F1"},
        "bindings": [{"id": "top_f1", "chord": None, "action": "brightness_down"},
                     {"id": "hk_volume_up", "chord": None, "action": "none"}],
        "ui": {"theme": "dark", "language": "en"},
    }
    with open(cfgmod.CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(old, f)
    c = cfgmod.Config.load()
    check("config version bumped to 4", c["version"] == 4)
    check("config brightness.step default 5", c.get("brightness", {}).get("step") == 5)
    check("config top_labels dropped", "top_labels" not in c)
    check("config retired binding dropped", all(b["id"] != "hk_volume_up" for b in c["bindings"]))
    check("config defaults appended", any(b["id"] == "top_7" for b in c["bindings"]))
    with open(cfgmod.CONFIG_PATH, "r", encoding="utf-8") as f:
        disk = json.load(f)
    check("config migration saved to disk", disk.get("version") == 4 and "brightness" in disk)
    # empty bindings list must keep defaults
    with open(cfgmod.CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump({"version": 4, "bindings": [], "ui": {"theme": "light"}}, f)
    c2 = cfgmod.Config.load()
    check("config empty bindings -> defaults", len(c2["bindings"]) > 10)
    # concurrent saves must not corrupt the file
    c2["ui"]["language"] = "ru"
    ts = [threading.Thread(target=c2.save) for _ in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    with open(cfgmod.CONFIG_PATH, "r", encoding="utf-8") as f:
        check("config concurrent save valid json", json.load(f)["ui"]["language"] == "ru")
finally:
    cfgmod.APP_DIR, cfgmod.CONFIG_PATH = old_dir, old_path
    shutil.rmtree(tmp, ignore_errors=True)

# -------------------------------------------------------------------- keys ---
check("vk BrowserBack", keys.vk_display(0xA6) == "后退", keys.vk_display(0xA6))
check("vk BrowserForward", keys.vk_display(0xA7) == "前进", keys.vk_display(0xA7))
check("vk BrowserFavorites", keys.vk_display(0xAB) == "收藏", keys.vk_display(0xAB))
check("chord_label browser", keys.chord_label({"vk": 0xA8, "mods": ["ctrl"]}) == "Ctrl + 刷新")
check("vk_to_mod", keys.vk_to_mod(0xA0) == ("shift", False) and keys.vk_to_mod(0x5C) == ("win", True))
check("action_label send F1", action_label("send:F1") == "F1", action_label("send:F1"))
check("action_label send Delete", action_label("send:Delete") == "Delete", action_label("send:Delete"))
check("action_label send Apps", action_label("send:Apps") == "Apps", action_label("send:Apps"))

# ------------------------------------------------------------ assign_chord ---
cfg = {"bindings": [
    {"id": "a", "chord": {"vk": 0x70, "scan": 0x3B, "mods": [], "name": "F1"}, "action": "none"},
    {"id": "b", "chord": {"vk": 0x71, "scan": 0x3C, "mods": ["ctrl"]}, "action": "none"},
]}
tgt = cfg["bindings"][0]
assign_chord(cfg, tgt, {"vk": 0x71, "scan": 0x3C, "mods": ["ctrl"], "name": "F2"}, with_name=True)
check("assign_chord steals chord", cfg["bindings"][1]["chord"] is None)
check("assign_chord sets target", tgt["chord"]["vk"] == 0x71 and tgt["chord"]["name"] == "F2")
check("assign_chord mods sorted", tgt["chord"]["mods"] == ["ctrl"])

# ------------------------------------------------------------------ ec cache ---
calls = []


def fake_run(*args, **kw):
    calls.append(args)
    if args and args[0] == "pwmgetnumfans":
        return (0, "Number of fans = 3")
    return (0, "Current PWM duty: 1000")


orig_run, orig_cnt = ec._run, ec._fan_count
try:
    ec._run = fake_run
    ec._fan_count = None
    ec.reset_breaker()
    n1 = ec.fan_count()
    n2 = ec.fan_count()
    n3 = ec.fan_count(force=True)
    check("fan_count cached", (n1, n2, n3) == (3, 3, 3))
    check("fan_count one query", sum(1 for c in calls if c[0] == "pwmgetnumfans") == 2)
    calls.clear()
    ec.fan_duties()
    check("fan_duties uses cached count", len(calls) == 3 and not any(c[0] == "pwmgetnumfans" for c in calls))
finally:
    ec._run, ec._fan_count = orig_run, orig_cnt

# ----------------------------------------------------------- bundled tools ---
vend = os.path.join(ROOT, "vendor", "crosec")
vdrv = os.path.join(vend, "drivers")
check("vendor ectool shipped", os.path.isfile(os.path.join(vend, "ectool.exe")))
check("vendor crosecservice shipped", os.path.isfile(os.path.join(vend, "crosecservice.exe")))
check("vendor drivers shipped", ec._bundled_drivers() == vdrv
      and len([f for f in os.listdir(vdrv) if f.endswith(".inf")]) == 7)
saved_paths = dict(ec._paths)
saved_env = os.environ.get("CROSKEYS_CROSEC_DIR")
tmp3 = tempfile.mkdtemp(prefix="ck_ec_")
try:
    # 1) explicit env override wins
    os.environ["CROSKEYS_CROSEC_DIR"] = vend
    ec._paths.clear()
    check("ectool: env override", ec.ectool_path() == os.path.join(vend, "ectool.exe"), str(ec.ectool_path()))
    check("crosecservice: env override",
          ec.crosec_service_path() == os.path.join(vend, "crosecservice.exe"))
    # 2) no system install -> bundled copy
    os.environ.pop("CROSKEYS_CROSEC_DIR", None)
    orig_sys = ec.SYSTEM_DIR
    ec.SYSTEM_DIR = os.path.join(tmp3, "nope")
    ec._paths.clear()
    p = ec.ectool_path()
    check("ectool: falls back to bundled", p == os.path.join(vend, "ectool.exe"), str(p))
    # 3) frozen onefile: unpacked once into %LOCALAPPDATA%\CrosKeys\crosec
    meipass = os.path.join(tmp3, "mei")
    os.makedirs(os.path.join(meipass, "crosec"))
    shutil.copyfile(os.path.join(vend, "ectool.exe"), os.path.join(meipass, "crosec", "ectool.exe"))
    old_frozen = getattr(sys, "frozen", None)
    old_meipass = getattr(sys, "_MEIPASS", None)
    old_local = os.environ.get("LOCALAPPDATA")
    ec._paths.clear()
    try:
        sys.frozen = True
        sys._MEIPASS = meipass
        os.environ["LOCALAPPDATA"] = os.path.join(tmp3, "local")
        p = ec.ectool_path()
        want = os.path.join(tmp3, "local", "CrosKeys", "crosec", "ectool.exe")
        check("ectool: frozen unpacks to cache", p == want and os.path.isfile(p), str(p))
        check("ectool: unpacked copy identical",
              ec._sha256(p) == ec._sha256(os.path.join(vend, "ectool.exe")))
        mtime = os.path.getmtime(p)
        ec._paths.clear()
        ec.ectool_path()
        check("ectool: cached copy reused", os.path.getmtime(p) == mtime)
        with open(os.path.join(meipass, "crosec", "ectool.exe"), "ab") as f:
            f.write(b"x")
        ec._paths.clear()
        p2 = ec.ectool_path()
        check("ectool: changed bundle refreshed",
              os.path.getsize(p2) == os.path.getsize(os.path.join(meipass, "crosec", "ectool.exe")))
    finally:
        if old_frozen is None:
            del sys.frozen
        else:
            sys.frozen = old_frozen
        if old_meipass is None:
            del sys._MEIPASS
        else:
            sys._MEIPASS = old_meipass
        if old_local is None:
            os.environ.pop("LOCALAPPDATA", None)
        else:
            os.environ["LOCALAPPDATA"] = old_local
    ec.SYSTEM_DIR = orig_sys
    # 4) driver helpers
    check("driver_installed matches crosecbus.sys", ec.driver_installed() == os.path.isfile(ec.EC_DRIVER))
    check("ec ACPI device present on redrix", ec.ec_device_present())
    if ec.driver_installed():
        check("install_driver no-op when installed", ec.install_driver() is True)
finally:
    ec._paths.clear()
    ec._paths.update(saved_paths)
    if saved_env is None:
        os.environ.pop("CROSKEYS_CROSEC_DIR", None)
    else:
        os.environ["CROSKEYS_CROSEC_DIR"] = saved_env
    shutil.rmtree(tmp3, ignore_errors=True)

# ------------------------------------------------- crosecservice watchdog ---
own_exe = os.path.basename(sys.executable)
check("toolhelp finds own process", os.getpid() in ec._pids_for(own_exe), own_exe)
check("toolhelp missing process -> []", ec._pids_for("definitely_not_running_ck.exe") == [])
check("crosec_running mirrors crosec_pids", ec.crosec_running() == bool(ec.crosec_pids()))
if not ec.crosec_running():
    check("crosec_stop no-op when absent", ec.crosec_stop() is True)

# ------------------------------------------------------------------ engine ---
class FakeCfg(dict):
    def __init__(self):
        super().__init__({"function_mode": False, "brightness": {"step": 5}, "bindings": [],
                          "fan": {"mode": "auto"}, "power": {"charge_enabled": True}})
        self.saves = 0

    def save(self):
        self.saves += 1


i18n.set_lang("zh")
eng = Engine(FakeCfg())
eng.log = lambda *a: None
states = []
eng.sig_state.connect(states.append)

eng.set_function_mode(True)
eng.set_function_mode(True)
time.sleep(0.1)
check("set_function_mode no-op when same", eng.cfg["function_mode"] is True and eng.cfg.saves == 1
      and eng.function_mode is True)
check("set_function_mode emits", states.count("function_mode") == 1)
eng.cfg["function_mode"] = False
eng.function_mode = False
eng.cfg.saves = 0

# toggle_function_mode via _fire flips through the same path
eng._fire({"action": "toggle_function_mode"})
time.sleep(0.1)
check("_fire toggle_function_mode", eng.function_mode is True and eng.cfg["function_mode"] is True
      and eng.cfg.saves == 1)

# set_capslock coalescing: re-reads real state before tapping
caps = {"state": False, "taps": 0}
eng._read_capslock = lambda: caps["state"]
eng.toggle_capslock = lambda: (caps.__setitem__("taps", caps["taps"] + 1),
                               caps.__setitem__("state", not caps["state"]))
eng.set_capslock(True)
eng.set_capslock(False)
eng.set_capslock(True)
time.sleep(0.15)
check("capslock coalesce -> single tap", caps["taps"] == 1 and caps["state"] is True, str(caps))
eng.set_capslock(True)
time.sleep(0.1)
check("capslock already on -> no tap", caps["taps"] == 1)

# poll cadence (visible) and lightweight background polling (hidden)
calls.clear()


def fake_run2(*args, **kw):
    calls.append(args[0])
    if args[0] == "pwmgetfanrpm":
        return (0, "Fan 0 RPM: 2000\nFan 1 RPM: 2100")
    if args[0] == "pwmgetduty":
        return (0, "Current PWM duty: 1000")
    if args[0] == "temps":
        return (0, "x 300 K (= 27 C)")
    if args[0] == "chargecontrol":
        return (0, "Charge mode = normal")
    if args[0] == "battery":
        return (0, "Remaining capacity 1000 mAh")
    if args[0] == "pwmgetnumfans":
        return (0, "Number of fans = 2")
    return (0, "")


orig_run2, orig_cnt2 = ec._run, ec._fan_count
try:
    ec._run = fake_run2
    ec._fan_count = 2
    ec.reset_breaker()
    eng.available["ec"] = True
    eng._locked = False
    eng.charge_enabled = True
    eng._charge_busy = False
    eng._ac_last = None
    eng.ui_visible = True
    eng._poll_tick = 0
    calls.clear()
    eng._poll_fans()
    check("poll tick1: rpms + kb only", "pwmgetfanrpm" in calls and calls.count("pwmgetduty") == 1
          and "battery" not in calls and "temps" not in calls, str(calls))
    calls.clear()
    eng._poll_fans()
    check("poll tick2: battery+charge, no temps/duties", "battery" in calls and "chargecontrol" in calls
          and "temps" not in calls and calls.count("pwmgetduty") == 1, str(calls))
    calls.clear()
    eng._poll_fans()
    check("poll tick3: no temps/battery", "temps" not in calls and "battery" not in calls, str(calls))
    calls.clear()
    eng._poll_fans()
    check("poll tick4: duties + temps + battery", calls.count("pwmgetduty") == 3 and "temps" in calls
          and "battery" in calls and "chargecontrol" in calls, str(calls))
    # hidden in tray: no fan rpms / duties / temps, just the guards
    eng.ui_visible = False
    eng._poll_tick = 0
    calls.clear()
    eng._poll_fans()
    check("hidden poll: kb + battery only", calls == ["pwmgetduty", "battery"], str(calls))
    calls.clear()
    eng._poll_fans()
    check("hidden poll 2: + chargecontrol", calls == ["pwmgetduty", "battery", "chargecontrol"], str(calls))
    # with "charging off" saved the mode is verified on every hidden tick
    eng.charge_enabled = False
    calls.clear()
    eng._poll_fans()
    check("hidden poll checks mode every tick when charge off",
          calls[:3] == ["pwmgetduty", "battery", "chargecontrol"]
          and "pwmgetfanrpm" not in calls and "temps" not in calls, str(calls))
    eng.charge_enabled = True
    check("hidden poll interval is longer",
          eng._poll_interval() == engmod.POLL_MS_HIDDEN > engmod.POLL_MS_VISIBLE)
    # toggling visibility back must not queue a real-EC poll inside this test
    eng.available["ec"] = False
    eng.set_ui_visible(True)
    check("set_ui_visible toggles interval", eng.ui_visible is True
          and eng._poll_interval() == engmod.POLL_MS_VISIBLE)
    eng.available["ec"] = True
finally:
    ec._run, ec._fan_count = orig_run2, orig_cnt2
    eng.ui_visible = True

# capture mode: switching / cancelling notifies the old widget; key-ups pass
cap_events = []
eng.start_capture(lambda c: cap_events.append(("a", c)))
eng.start_capture(lambda c: cap_events.append(("b", c)))
check("capture switch resets previous widget", cap_events == [("a", None)], str(cap_events))
eng.cancel_capture()
check("capture cancel notifies widget", cap_events == [("a", None), ("b", None)]
      and eng._capturing is False, str(cap_events))

cap2 = []
eng.start_capture(cap2.append)
kbs = KBDLLHOOKSTRUCT(vkCode=0x41, scanCode=0x1E, flags=0, time=0, dwExtraInfo=0)
addr = ctypes.addressof(kbs)
r_up = eng._on_key(0, WM_KEYUP, addr)
check("capture: key-up passes through", r_up != 1 and cap2 == [] and eng._capturing)
r_down = eng._on_key(0, WM_KEYDOWN, addr)
check("capture: key-down captured", r_down == 1 and len(cap2) == 1
      and cap2[0]["vk"] == 0x41 and eng._capturing is False, str(cap2))
r_rep = eng._on_key(0, WM_KEYDOWN, addr)
r_rel = eng._on_key(0, WM_KEYUP, addr)
check("capture: repeat + key-up swallowed", r_rep == 1 and r_rel == 1 and len(cap2) == 1)

# takeover toggle + watchdog + EC drift restore
tk = {"start": 0, "stop": 0, "running": True}
orig_tk = (ec.crosec_running, ec.crosec_stop, ec.crosec_start)
try:
    ec.crosec_running = lambda: tk["running"]
    ec.crosec_stop = lambda: (tk.__setitem__("stop", tk["stop"] + 1),
                              tk.__setitem__("running", False), True)[2]
    ec.crosec_start = lambda: (tk.__setitem__("start", tk["start"] + 1),
                               tk.__setitem__("running", True), True)[2]
    eng.available["ec"] = False
    eng.cfg.setdefault("backlight", {})["takeover"] = True
    eng.set_takeover(False)
    time.sleep(0.15)
    check("takeover off starts crosecservice", tk["start"] == 1 and not eng.takeover_enabled()
          and eng.cfg["backlight"]["takeover"] is False)
    tk["running"] = True
    eng.set_takeover(True)
    time.sleep(0.15)
    check("takeover on stops crosecservice", tk["stop"] == 1 and eng.takeover_enabled()
          and tk["running"] is False)
    # watchdog: service reappears (e.g. Startup folder at logon) -> killed
    tk["running"] = True
    eng._last_crosec_chk = 0.0
    eng._hook_thread = type("T", (), {"is_alive": staticmethod(lambda: True)})()
    orig_lock_state, orig_read_cap = engmod.session.lock_state, eng._read_capslock
    engmod.session.lock_state = lambda: None
    eng._read_capslock = lambda: False
    try:
        eng._watch_hook()
    finally:
        engmod.session.lock_state = orig_lock_state
        eng._read_capslock = orig_read_cap
    check("watchdog stops reappeared crosecservice", tk["stop"] == 2 and tk["running"] is False)
    # watchdog disabled when takeover is off
    tk["running"] = True
    eng.cfg["backlight"]["takeover"] = False
    eng._last_crosec_chk = 0.0
    orig_lock_state, orig_read_cap = engmod.session.lock_state, eng._read_capslock
    engmod.session.lock_state = lambda: None
    eng._read_capslock = lambda: False
    try:
        eng._watch_hook()
    finally:
        engmod.session.lock_state = orig_lock_state
        eng._read_capslock = orig_read_cap
    check("watchdog idle when takeover off", tk["stop"] == 2 and tk["running"] is True)
    eng._hook_thread = None
    eng.cfg["backlight"]["takeover"] = True
finally:
    ec.crosec_running, ec.crosec_stop, ec.crosec_start = orig_tk

# EC drift restore when takeover is on
bl = {"duty": 65535, "sets": []}
orig_run3 = ec._run


def fake_run3(*args, **kw):
    if args[0] == "pwmgetduty":
        return (0, "Current PWM duty: %d" % bl["duty"])
    if args[0] == "pwmsetduty":
        bl["sets"].append(int(args[2]))
        bl["duty"] = int(args[2])
        return (0, "PWM set.")
    return (0, "")


try:
    ec._run = fake_run3
    ec.reset_breaker()
    eng.available["ec"] = True
    eng._bl_target = 13107
    eng.kb_duty = 65535
    eng._restore_backlight_target()
    check("drift restore writes target", bl["sets"] == [13107] and eng.kb_duty == 13107
          and bl["duty"] == 13107, str(bl))
    bl["sets"].clear()
    bl["duty"] = 13107
    eng._restore_backlight_target()
    check("drift restore no-op when equal", bl["sets"] == [])
    # poll path enforces the target too
    bl["duty"] = 0
    calls.clear()
    orig_run2, orig_cnt2 = ec._run, ec._fan_count

    def fake_run4(*args, **kw):
        if args[0] == "pwmgetduty" and args[1] == "kb":
            return (0, "Current PWM duty: %d" % bl["duty"])
        if args[0] == "pwmsetduty":
            bl["sets"].append(int(args[2]))
            bl["duty"] = int(args[2])
            return (0, "PWM set.")
        return fake_run2(*args, **kw)

    ec._run = fake_run4
    ec._fan_count = 2
    eng._locked = False
    eng._poll_fans()
    check("poll restores drifted backlight", bl["sets"] == [13107] and eng.kb_duty == 13107,
          str(bl))
    ec._run, ec._fan_count = orig_run2, orig_cnt2
finally:
    ec._run = orig_run3
    ec.reset_breaker()

# charge-mode guard: EC resets chargecontrol to normal on charger replug
chg = {"mode": "normal", "sets": [], "ac": True}
orig_run5 = ec._run


def fake_run5(*args, **kw):
    if args[0] == "battery":
        flags = "0x07 AC_PRESENT BATT_PRESENT" if chg["ac"] else "0x02 BATT_PRESENT"
        return (0, "Remaining capacity 1000 mAh\nLast full charge: 2000 mAh\nFlags %s" % flags)
    if args[0] == "chargecontrol":
        if len(args) > 1:
            chg["sets"].append(args[1])
            chg["mode"] = args[1]
        return (0, "Charge mode = %s" % chg["mode"].upper())
    if args[0] == "pwmgetduty":
        return (0, "Current PWM duty: 1000")
    return (0, "")


try:
    ec._run = fake_run5
    ec.reset_breaker()
    eng.available["ec"] = True
    eng._ac_last = True
    eng.charge_enabled = False
    eng._charge_busy = False
    chg.update(mode="normal", sets=[])
    eng._poll_power()
    check("charge guard restores idle after EC reset", chg["sets"] == ["idle"]
          and eng.charge_mode == "idle", str(chg))
    chg["sets"].clear()
    eng._poll_power()
    check("charge guard no-op when mode matches", chg["sets"] == [], str(chg))
    # replug: EC mode is normal again and AC presence comes back
    eng.charge_enabled = True
    eng._ac_last = False
    chg.update(mode="idle", sets=[])
    eng._poll_power(check_mode=False)
    check("AC plug-in forces charge-mode check", chg["sets"] == ["normal"]
          and eng.charge_mode == "normal", str(chg))
    # hidden polling (no periodic mode query) still reacts to the AC change
    eng.charge_enabled = False
    eng._ac_last = False
    chg.update(mode="normal", sets=[])
    eng._poll_power(check_mode=False)
    check("AC change restores idle even without mode poll", chg["sets"] == ["idle"], str(chg))
    # an in-flight user toggle suppresses the guard for that moment
    eng._ac_last = True
    eng._charge_busy = True
    chg.update(mode="normal", sets=[])
    eng._poll_power()
    check("charge guard skipped while apply pending", chg["sets"] == [] and eng._charge_busy)
    eng._charge_busy = False
    # startup / unlock path re-applies and clears the busy flag
    eng.cfg.setdefault("power", {})["charge_enabled"] = False
    chg.update(mode="normal", sets=[])
    eng.apply_saved_power()
    check("apply_saved_power restores saved idle", chg["sets"] == ["idle"]
          and eng.charge_mode == "idle" and eng._charge_busy is False, str(chg))
    # set_charge -> _apply_charge clears the busy flag again
    eng.set_charge(True, save=False)
    time.sleep(0.15)
    check("set_charge clears busy flag", eng.charge_enabled is True and eng._charge_busy is False
          and eng.charge_mode == "normal", str(chg))
finally:
    ec._run = orig_run5
    ec.reset_breaker()
    eng.charge_enabled = True

# saved backlight level survives restarts (config backlight.target)
class BlCfg(dict):
    def __init__(self, data):
        super().__init__(data)
        self.saves = 0

    def save(self):
        self.saves += 1


blcfg = BlCfg({"backlight": {"takeover": True, "target": 30, "last": 60,
                             "levels": [0, 20, 40, 60, 80, 100]},
               "power": {"charge_enabled": True}, "fan": {"mode": "auto"},
               "bindings": []})
eng2 = Engine(blcfg)
blstate = {"duty": 0}
orig_run6 = ec._run


def fake_run6(*args, **kw):
    if args[0] == "pwmsetduty":
        blstate["duty"] = int(args[2])
        return (0, "PWM set.")
    if args[0] == "pwmgetduty":
        return (0, "Current PWM duty: %d" % blstate["duty"])
    return (0, "")


try:
    check("saved backlight target restored", eng2._bl_target == ec.pct_to_duty(30),
          str(eng2._bl_target))
    ec._run = fake_run6
    ec.reset_breaker()
    eng2.available["ec"] = True
    eng2._locked = False
    eng2._restore_backlight_target()
    check("saved target restored over EC 0", blstate["duty"] == ec.pct_to_duty(30)
          and eng2.kb_duty == ec.pct_to_duty(30), str(blstate))
    eng2.set_backlight(0)
    check("set_backlight(0) persists target, keeps last", blcfg["backlight"]["target"] == 0
          and blcfg["backlight"]["last"] == 60 and blcfg.saves == 1, str(blcfg["backlight"]))
    eng2.set_backlight(45)
    check("set_backlight(45) persists target and last", blcfg["backlight"]["target"] == 45
          and blcfg["backlight"]["last"] == 45 and blcfg.saves == 2, str(blcfg["backlight"]))
finally:
    ec._run = orig_run6
    ec.reset_breaker()
    eng2.runner.stop()
    eng2.fast.stop()
blcfg2 = BlCfg({"backlight": {"takeover": False, "target": 30}, "power": {}, "fan": {}})
eng3 = Engine(blcfg2)
check("takeover off ignores saved target", eng3._bl_target is None, str(eng3._bl_target))
eng3.runner.stop()
eng3.fast.stop()

eng.runner.stop()
eng.fast.stop()
time.sleep(0.1)

# ----------------------------------------------------------------- file log ---
from croskeys.ui import main as uimain
tmp2 = tempfile.mkdtemp(prefix="ck_log_")
old_appdata = os.environ.get("APPDATA")
try:
    os.environ["APPDATA"] = tmp2
    uimain._log_fh = None
    uimain._LOG_MAX = 400
    for i in range(40):
        uimain._file_log("line %d " % i + "x" * 30)
    d = os.path.join(tmp2, "CrosKeys")
    files = sorted(os.listdir(d))
    check("log rotates", files == ["app.log", "app.log.1"], str(files))
    check("log small after rotation", os.path.getsize(os.path.join(d, "app.log")) <= 400)
    if uimain._log_fh:
        uimain._log_fh.close()
        uimain._log_fh = None
finally:
    if old_appdata is None:
        os.environ.pop("APPDATA", None)
    else:
        os.environ["APPDATA"] = old_appdata
    shutil.rmtree(tmp2, ignore_errors=True)

# ----------------------------------------------------------- autostart dir ---
from croskeys import autostart as aut
tmp3 = tempfile.mkdtemp(prefix="ck_auto_")
old_env = {k: os.environ.get(k) for k in ("ProgramFiles", "LOCALAPPDATA")}
old_exe = sys.executable
try:
    os.environ["ProgramFiles"] = os.path.join(tmp3, "PF")
    os.environ["LOCALAPPDATA"] = os.path.join(tmp3, "LAD")
    aut.INSTALL_DIR = os.path.join(tmp3, "PF", "CrosKeys")
    cands = aut._install_candidates()
    check("autostart prefers Program Files",
          cands == [os.path.join(tmp3, "PF", "CrosKeys"),
                    os.path.join(tmp3, "LAD", "Programs", "CrosKeys")], str(cands))
    # already running from the Program Files copy -> no copy at all
    sys.executable = os.path.join(tmp3, "PF", "CrosKeys", "CrosKeys.exe")
    check("autostart no-op when already installed", aut._ensure_installed() == sys.executable)
    check("autostart no copy when already installed", not os.path.exists(os.path.join(tmp3, "PF")))
    # running from elsewhere -> copied into Program Files first
    src = os.path.join(tmp3, "Downloads", "CrosKeys.exe")
    os.makedirs(os.path.dirname(src))
    with open(src, "wb") as f:
        f.write(b"MZ-test")
    sys.executable = src
    got = aut._ensure_installed()
    want = os.path.join(tmp3, "PF", "CrosKeys", "CrosKeys.exe")
    check("autostart copies into Program Files", got == want, got)
    check("autostart copy content", open(want, "rb").read() == b"MZ-test")
    check("autostart no per-user copy", not os.path.exists(os.path.join(tmp3, "LAD")))
    # Program Files unwritable -> falls back to the per-user folder
    os.remove(want)
    os.makedirs(os.path.join(tmp3, "PF", "CrosKeys"), exist_ok=True)
    orig_copy = aut._copy_into
    def fake_copy(directory):
        if os.path.normcase(directory) == os.path.normcase(os.path.join(tmp3, "PF", "CrosKeys")):
            raise OSError("denied")
        return orig_copy(directory)
    aut._copy_into = fake_copy
    try:
        got2 = aut._ensure_installed()
    finally:
        aut._copy_into = orig_copy
    check("autostart falls back to per-user",
          got2 == os.path.join(tmp3, "LAD", "Programs", "CrosKeys", "CrosKeys.exe"), got2)
finally:
    sys.executable = old_exe
    for k, v in old_env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    shutil.rmtree(tmp3, ignore_errors=True)

print("\nRESULT:", "ALL PASS" if not fails else "FAILED: %s" % fails)
sys.exit(1 if fails else 0)
