# -*- coding: utf-8 -*-
"""Functional test for the new features against the installed app:
CapsLock hotkey, touchpad hotkey, backlight key, charge persistence."""
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from croskeys import ec, touchpad  # noqa: E402

u = ctypes.windll.user32
LOG = os.path.join(os.environ["APPDATA"], "CrosKeys", "app.log")
CFG = os.path.join(os.environ["APPDATA"], "CrosKeys", "config.json")


def tap(vk, scan, hold=0.06):
    u.keybd_event(vk, scan, 0, 0)
    time.sleep(hold)
    u.keybd_event(vk, scan, 2, 0)


def combo(mods, vk, scan):
    for m in mods:
        u.keybd_event(m[0], m[1], 0, 0)
        time.sleep(0.04)
    tap(vk, scan)
    for m in reversed(mods):
        u.keybd_event(m[0], m[1], 2, 0)


def log_lines():
    try:
        with open(LOG, encoding="utf-8") as f:
            return [x.strip() for x in f.readlines()]
    except OSError:
        return []


def wait_log(sub, timeout=3.0, start=0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        for line in log_lines()[start:]:
            if sub in line:
                return True
        time.sleep(0.05)
    return False


def capslock():
    msg = wt.MSG()
    while u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
        pass
    return bool(u.GetKeyState(0x14) & 1)


def main():
    print("admin:", touchpad.is_admin(), "touchpad:", touchpad.get_enabled(), "charge:", ec.charge_mode())
    n0 = len(log_lines())

    # 1. CapsLock via Ctrl+Alt+C
    c0 = capslock()
    combo([(0xA2, 0x1D), (0xA4, 0x38)], 0x43, 0x2E)
    fired = wait_log("run_action capslock_toggle", 2.5, n0)
    time.sleep(0.6)
    c1 = capslock()
    combo([(0xA2, 0x1D), (0xA4, 0x38)], 0x43, 0x2E)
    time.sleep(1.0)
    c2 = capslock()
    print("Ctrl+Alt+C  capslock: %s -> %s -> %s  fired=%s" % (c0, c1, c2, fired))

    # 2. touchpad via Ctrl+Alt+T
    n1 = len(log_lines())
    combo([(0xA2, 0x1D), (0xA4, 0x38)], 0x54, 0x14)
    fired = wait_log("run_action touchpad_toggle", 2.5, n1)
    wait_log("touchpad set_enabled(False)", 2.5, n1)
    time.sleep(0.5)
    tp1 = touchpad.pnp_state()
    combo([(0xA2, 0x1D), (0xA4, 0x38)], 0x54, 0x14)
    wait_log("touchpad set_enabled(True)", 3.0, n1)
    time.sleep(0.5)
    tp2 = touchpad.pnp_state()
    print("Ctrl+Alt+T  touchpad: on -> %s -> %s  fired=%s" % (tp1, tp2, fired))

    # 3. F8 backlight cycle
    d0 = ec.kb_get(force=True)
    n2 = len(log_lines())
    tap(0x77, 0x42)
    fired = wait_log("set_backlight", 3.0, n2)
    time.sleep(0.8)
    d1 = ec.kb_get(force=True)
    print("F8 backlight: duty %s -> %s  fired=%s" % (d0, d1, fired))

    print("\n--- app.log (new lines) ---")
    for line in log_lines()[n0:]:
        print("  ", line)


if __name__ == "__main__":
    main()
