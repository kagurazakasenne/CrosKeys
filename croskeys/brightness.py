# -*- coding: utf-8 -*-
"""Display brightness via WMI (root/WMI: WmiMonitorBrightness / Methods).

Note: win32com's dynamic dispatch passes plain Python ints as VT_VARIANT and
the WMI provider rejects them ("无效的参数"); invoking IDispatch::Invoke with
explicit VT_I4 VARIANTs works.

Brightness is read from the EC runner thread and written from the fast worker
thread, so each thread gets its own COM-initialised WMI session.
"""
import threading

import pythoncom
import win32com.client
from win32com.client import VARIANT


class _Session:
    """Per-thread WMI connection state."""

    def __init__(self):
        pythoncom.CoInitialize()
        self.svc = None
        self.methods = None
        self.dispid = None
        try:
            self.svc = win32com.client.GetObject("winmgmts:root\\wmi")
        except Exception:  # noqa: BLE001
            self.svc = None


class Brightness:
    def __init__(self):
        self._local = threading.local()

    def _session(self):
        s = getattr(self._local, "s", None)
        if s is None:
            s = _Session()
            self._local.s = s
        return s

    def get(self):
        s = self._session()
        if s.svc is None:
            return None
        try:
            for inst in s.svc.ExecQuery("SELECT CurrentBrightness FROM WmiMonitorBrightness"):
                return int(inst.CurrentBrightness)
        except Exception:  # noqa: BLE001
            return None
        return None

    def set(self, pct):
        pct = max(0, min(100, int(round(pct))))
        s = self._session()
        if s.svc is None:
            return False
        try:
            if not s.methods:
                s.methods = list(s.svc.ExecQuery("SELECT * FROM WmiMonitorBrightnessMethods"))
            if not s.methods:
                return False
            for m in s.methods:
                ole = m._oleobj_
                if s.dispid is None:
                    s.dispid = ole.GetIDsOfNames("WmiSetBrightness")
                ole.Invoke(s.dispid, 0, pythoncom.DISPATCH_METHOD, 1,
                           VARIANT(pythoncom.VT_I4, 1), VARIANT(pythoncom.VT_I4, pct))
            return True
        except Exception:  # noqa: BLE001
            s.methods = None
            s.dispid = None
            return False
