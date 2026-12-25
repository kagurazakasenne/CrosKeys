# -*- coding: utf-8 -*-
"""Detect whether the interactive session is locked (Win+L / lock screen)."""
import ctypes
import ctypes.wintypes as wt

wtsapi32 = ctypes.WinDLL("wtsapi32", use_last_error=True)
wtsapi32.WTSQuerySessionInformationW.argtypes = [
    wt.HANDLE, wt.DWORD, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wt.DWORD)]
wtsapi32.WTSQuerySessionInformationW.restype = wt.BOOL
wtsapi32.WTSFreeMemory.argtypes = [ctypes.c_void_p]

WTS_CURRENT_SESSION = 0xFFFFFFFF
WTSSessionInfoEx = 25
WTS_SESSIONSTATE_LOCKED = 0
WTS_SESSIONSTATE_UNLOCKED = 1


class _WTSINFOEX_LEVEL1(ctypes.Structure):
    # Layout verified on Windows 11 (Redrix): Level, SessionId, SessionState,
    # <pad>, SessionFlags (0 = locked, 1 = unlocked), WinStationName...
    _fields_ = [("SessionId", wt.ULONG),
                ("SessionState", ctypes.c_int),
                ("_Pad", ctypes.c_long),
                ("SessionFlags", ctypes.c_long)]


class _WTSINFOEX(ctypes.Structure):
    _fields_ = [("Level", wt.DWORD), ("Data", _WTSINFOEX_LEVEL1)]


def lock_state():
    """-> True (locked), False (unlocked) or None (unknown).  Never raises."""
    try:
        buf = ctypes.c_void_p()
        n = wt.DWORD(0)
        if not wtsapi32.WTSQuerySessionInformationW(
                None, WTS_CURRENT_SESSION, WTSSessionInfoEx,
                ctypes.byref(buf), ctypes.byref(n)):
            return None
        try:
            if not buf.value or n.value < ctypes.sizeof(_WTSINFOEX):
                return None
            info = ctypes.cast(buf, ctypes.POINTER(_WTSINFOEX)).contents
            if info.Level != 1:
                return None
            if info.Data.SessionFlags == WTS_SESSIONSTATE_LOCKED:
                return True
            if info.Data.SessionFlags == WTS_SESSIONSTATE_UNLOCKED:
                return False
            return None
        finally:
            wtsapi32.WTSFreeMemory(buf)
    except Exception:  # noqa: BLE001
        return None
