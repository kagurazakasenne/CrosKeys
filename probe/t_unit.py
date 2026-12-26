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

# poll alternation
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
    calls.clear()
    eng._poll_fans()
    check("poll tick1: temps, no battery", "temps" in calls and "battery" not in calls, str(calls))
    check("poll tick1: no numfans query", "pwmgetnumfans" not in calls)
    calls.clear()
    eng._poll_fans()
    check("poll tick2: battery+charge, no temps", "battery" in calls and "chargecontrol" in calls
          and "temps" not in calls, str(calls))
finally:
    ec._run, ec._fan_count = orig_run2, orig_cnt2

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

print("\nRESULT:", "ALL PASS" if not fails else "FAILED: %s" % fails)
sys.exit(1 if fails else 0)
