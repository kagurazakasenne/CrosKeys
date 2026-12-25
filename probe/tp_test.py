# -*- coding: utf-8 -*-
"""Touchpad toggle probe: flips HKCU PrecisionTouchpad\Status\Enabled and logs
whether any user input (GetLastInputInfo) arrives while it is 0.
"""
import ctypes
import ctypes.wintypes as wt
import os
import time
import winreg

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tp_test.log")
KEY = r"Software\Microsoft\Windows\CurrentVersion\PrecisionTouchpad\Status"
u32 = ctypes.WinDLL("user32", use_last_error=True)


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))


def set_enabled(v):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "Enabled", 0, winreg.REG_DWORD, int(v))


def get_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
            return winreg.QueryValueEx(k, "Enabled")[0]
    except Exception as e:  # noqa: BLE001
        return repr(e)


def last_input():
    li = LASTINPUTINFO()
    li.cbSize = ctypes.sizeof(li)
    u32.GetLastInputInfo(ctypes.byref(li))
    return li.dwTime


def main():
    open(LOG, "w", encoding="utf-8").close()
    log("start Enabled=%s last_input=%s" % (get_enabled(), last_input()))
    set_enabled(0)
    log("set Enabled=0 -> %s" % get_enabled())
    t0 = time.time()
    prev = last_input()
    changes = []
    while time.time() - t0 < 40:
        cur = last_input()
        if cur != prev:
            changes.append((round(time.time() - t0, 1), cur))
            prev = cur
        time.sleep(0.2)
    log("during Enabled=0: input changes=%r" % (changes,))
    set_enabled(1)
    log("set Enabled=1 -> %s" % get_enabled())
    t0 = time.time()
    prev = last_input()
    changes = []
    while time.time() - t0 < 25:
        cur = last_input()
        if cur != prev:
            changes.append((round(time.time() - t0, 1), cur))
            prev = cur
        time.sleep(0.2)
    log("during Enabled=1: input changes=%r" % (changes,))
    log("done")


if __name__ == "__main__":
    main()
