# -*- coding: utf-8 -*-
"""Lock-screen probe: logs session-lock state + ectool results while locking
through rundll32 (the planned production path).  Run with the bundled python.
"""
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "locktest.log")
ECTOOL = r"C:\Program Files\crosec\ectool.exe"
CNW = 0x08000000

wts = ctypes.WinDLL("wtsapi32", use_last_error=True)
wts.WTSQuerySessionInformationW.argtypes = [wt.HANDLE, wt.DWORD, ctypes.c_int,
                                            ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wt.DWORD)]
wts.WTSQuerySessionInformationW.restype = wt.BOOL
wts.WTSFreeMemory.argtypes = [ctypes.c_void_p]
u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.OpenInputDesktop.restype = ctypes.c_void_p
u32.OpenInputDesktop.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
u32.CloseDesktop.argtypes = [ctypes.c_void_p]
u32.GetUserObjectInformationW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD)]


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))
        f.flush()


def wts_raw():
    buf = ctypes.c_void_p()
    n = wt.DWORD(0)
    if not wts.WTSQuerySessionInformationW(None, 0xFFFFFFFF, 25, ctypes.byref(buf), ctypes.byref(n)):
        return None
    try:
        return ctypes.string_at(buf.value, min(n.value, 24)).hex(" ")
    finally:
        wts.WTSFreeMemory(buf)


def input_desktop():
    h = u32.OpenInputDesktop(0, False, 0x0001)
    if not h:
        return "ERR%d" % ctypes.get_last_error()
    try:
        buf = ctypes.create_unicode_buffer(64)
        need = wt.DWORD(0)
        if u32.GetUserObjectInformationW(h, 2, buf, ctypes.sizeof(buf), ctypes.byref(need)):
            return buf.value
        return "ERR%d" % ctypes.get_last_error()
    finally:
        u32.CloseDesktop(h)


def ectool():
    t = time.monotonic()
    try:
        r = subprocess.run([ECTOOL, "pwmgetduty", "kb"], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=4, creationflags=CNW)
        return "rc=%s out=%r err=%r %.2fs" % (r.returncode, r.stdout.strip(), r.stderr.strip(), time.monotonic() - t)
    except Exception as e:  # noqa: BLE001
        return "EXC %r" % (e,)


def main():
    open(LOG, "w", encoding="utf-8").close()
    log("start, python=%s" % sys.executable)
    log("pre  wts=%s desk=%s" % (wts_raw(), input_desktop()))
    log("pre  ectool: %s" % ectool())
    lock_at = time.monotonic() + 5.0
    locked_sent = False
    t_end = time.monotonic() + 110.0
    last_state = None
    while time.monotonic() < t_end:
        now = time.monotonic()
        if not locked_sent and now >= lock_at:
            locked_sent = True
            p = subprocess.Popen([r"C:\Windows\System32\rundll32.exe", "user32.dll,LockWorkStation"],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, creationflags=CNW)
            log("LOCK sent via rundll32 pid=%s" % p.pid)
        w = wts_raw()
        d = input_desktop()
        state = (w, d)
        if state != last_state:
            log("state wts=%s desk=%s" % (w, d))
            last_state = state
        log("ec   %s" % ectool())
        time.sleep(1.5)
    log("done")


if __name__ == "__main__":
    main()
