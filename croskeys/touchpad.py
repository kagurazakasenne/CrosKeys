# -*- coding: utf-8 -*-
"""Touchpad enable / disable.

Two mechanisms:
  * registry toggle - the same per-user switch the Windows Settings app uses
    (HKCU\\...\\PrecisionTouchpad\\Status\\Enabled); needs no admin rights;
  * PnP disable of the touchpad HID collection (usage page 0x0D usage 0x05)
    via SetupAPI DIF_PROPERTYCHANGE; needs an elevated process, used as the
    fallback when the registry switch has no effect on this touchpad.
"""
import ctypes
import ctypes.wintypes as wt
import winreg

REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\PrecisionTouchpad\Status"
REG_VALUE = "Enabled"


# ------------------------------------------------------------------ registry ---
def reg_get():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
            v, _ = winreg.QueryValueEx(k, REG_VALUE)
            return bool(v)
    except FileNotFoundError:
        return True
    except Exception:  # noqa: BLE001
        return True


def reg_set(on):
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, REG_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, REG_VALUE, 0, winreg.REG_DWORD, 1 if on else 0)
        return True
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------ SetupAPI ---
class GUID(ctypes.Structure):
    _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class SP_DEVINFO_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("ClassGuid", GUID), ("DevInst", wt.DWORD),
                ("Reserved", ctypes.c_size_t)]


class SP_CLASSINSTALL_HEADER(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("InstallFunction", wt.DWORD)]


class SP_PROPCHANGE_PARAMS(ctypes.Structure):
    _fields_ = [("ClassInstallHeader", SP_CLASSINSTALL_HEADER),
                ("StateChange", wt.DWORD), ("Scope", wt.DWORD), ("HwProfile", wt.DWORD)]


DIF_PROPERTYCHANGE = 0x12
DICS_ENABLE, DICS_DISABLE = 1, 2
DICS_FLAG_GLOBAL, DICS_FLAG_CONFIGSPECIFIC = 1, 2
DIGCF_PRESENT = 0x2
SPDRP_HARDWAREID = 0x1
SPDRP_COMPATIBLEIDS = 0x2
SPDRP_FRIENDLYNAME = 0xD
DN_HAS_PROBLEM = 0x00000400
CM_PROB_DISABLED = 22
CR_SUCCESS = 0


def _guid(s):
    import uuid
    g = GUID()
    u = uuid.UUID(s)
    g.Data1, g.Data2, g.Data3 = u.fields[0], u.fields[1], u.fields[2]
    g.Data4[:] = u.bytes[8:]
    return g


HID_CLASS_GUID = _guid("745a17a0-74d3-11d0-b6fe-00a0c90f57da")

try:
    _setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
    _cfgmgr = ctypes.WinDLL("cfgmgr32", use_last_error=True)
    _setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
    _setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wt.LPCWSTR, wt.HWND, wt.DWORD]
    _setupapi.SetupDiEnumDeviceInfo.restype = wt.BOOL
    _setupapi.SetupDiEnumDeviceInfo.argtypes = [ctypes.c_void_p, wt.DWORD, ctypes.POINTER(SP_DEVINFO_DATA)]
    _setupapi.SetupDiGetDeviceInstanceIdW.restype = wt.BOOL
    _setupapi.SetupDiGetDeviceInstanceIdW.argtypes = [ctypes.c_void_p, ctypes.POINTER(SP_DEVINFO_DATA),
                                                      wt.LPWSTR, wt.DWORD, ctypes.POINTER(wt.DWORD)]
    _setupapi.SetupDiGetDeviceRegistryPropertyW.restype = wt.BOOL
    _setupapi.SetupDiGetDeviceRegistryPropertyW.argtypes = [ctypes.c_void_p, ctypes.POINTER(SP_DEVINFO_DATA),
                                                            wt.DWORD, ctypes.POINTER(wt.DWORD),
                                                            ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD)]
    _setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
    _setupapi.SetupDiSetClassInstallParamsW.restype = wt.BOOL
    _setupapi.SetupDiSetClassInstallParamsW.argtypes = [ctypes.c_void_p, ctypes.POINTER(SP_DEVINFO_DATA),
                                                        ctypes.c_void_p, wt.DWORD]
    _setupapi.SetupDiCallClassInstaller.restype = wt.BOOL
    _setupapi.SetupDiCallClassInstaller.argtypes = [wt.DWORD, ctypes.c_void_p, ctypes.POINTER(SP_DEVINFO_DATA)]
    _cfgmgr.CM_Locate_DevNodeW.restype = wt.DWORD
    _cfgmgr.CM_Locate_DevNodeW.argtypes = [ctypes.POINTER(wt.DWORD), wt.LPCWSTR, wt.DWORD]
    _cfgmgr.CM_Get_DevNode_Status.restype = wt.DWORD
    _cfgmgr.CM_Get_DevNode_Status.argtypes = [ctypes.POINTER(wt.DWORD), ctypes.POINTER(wt.DWORD),
                                              wt.DWORD, wt.DWORD]
    _HAVE_SETUPAPI = True
except Exception:  # noqa: BLE001
    _HAVE_SETUPAPI = False


def _prop_multi(hdev, did, code):
    """Read a REG_MULTI_SZ device property as a list of strings."""
    buf = ctypes.create_unicode_buffer(1024)
    need = wt.DWORD(0)
    if not _setupapi.SetupDiGetDeviceRegistryPropertyW(hdev, ctypes.byref(did), code, None,
                                                       buf, ctypes.sizeof(buf), ctypes.byref(need)):
        return []
    n = max(0, need.value // 2 - 1)
    return [s for s in ctypes.wstring_at(ctypes.addressof(buf), n).split("\0") if s]


def _enum_touchpads():
    """-> list of instance ids of present HID touchpad collections."""
    if not _HAVE_SETUPAPI:
        return []
    out = []
    hdev = _setupapi.SetupDiGetClassDevsW(ctypes.byref(HID_CLASS_GUID), None, None, DIGCF_PRESENT)
    if not hdev or hdev == ctypes.c_void_p(-1).value:
        return out
    try:
        i = 0
        while True:
            did = SP_DEVINFO_DATA()
            did.cbSize = ctypes.sizeof(did)
            if not _setupapi.SetupDiEnumDeviceInfo(hdev, i, ctypes.byref(did)):
                break
            i += 1
            hw = _prop_multi(hdev, did, SPDRP_HARDWAREID) + _prop_multi(hdev, did, SPDRP_COMPATIBLEIDS)
            if not any("UP:000D_U:0005" in s.upper() for s in hw):
                continue
            inst = ctypes.create_unicode_buffer(256)
            need = wt.DWORD(0)
            if _setupapi.SetupDiGetDeviceInstanceIdW(hdev, ctypes.byref(did), inst, 256, ctypes.byref(need)):
                out.append(inst.value)
    finally:
        _setupapi.SetupDiDestroyDeviceInfoList(hdev)
    return out


def pnp_state():
    """-> True (enabled), False (disabled) or None (unknown / no touchpad)."""
    ids = _enum_touchpads()
    if not ids or not _HAVE_SETUPAPI:
        return None
    dev = wt.DWORD(0)
    if _cfgmgr.CM_Locate_DevNodeW(ctypes.byref(dev), ids[0], 0) != CR_SUCCESS:
        return None
    status = wt.DWORD(0)
    problem = wt.DWORD(0)
    if _cfgmgr.CM_Get_DevNode_Status(ctypes.byref(status), ctypes.byref(problem), dev, 0) != CR_SUCCESS:
        return None
    if problem.value == CM_PROB_DISABLED:
        return False
    return True


def pnp_set_enabled(on):
    """Disable / enable the touchpad HID collection.  Needs an elevated caller.
    -> (ok, message)"""
    if not _HAVE_SETUPAPI:
        return False, "setupapi unavailable"
    ids = _enum_touchpads()
    if not ids:
        return False, "touchpad HID collection not found"
    hdev = _setupapi.SetupDiGetClassDevsW(ctypes.byref(HID_CLASS_GUID), None, None, DIGCF_PRESENT)
    if not hdev or hdev == ctypes.c_void_p(-1).value:
        return False, "SetupDiGetClassDevs failed err=%s" % ctypes.get_last_error()
    try:
        target = ids[0].upper()
        i = 0
        while True:
            did = SP_DEVINFO_DATA()
            did.cbSize = ctypes.sizeof(did)
            if not _setupapi.SetupDiEnumDeviceInfo(hdev, i, ctypes.byref(did)):
                break
            i += 1
            inst = ctypes.create_unicode_buffer(256)
            need = wt.DWORD(0)
            if not _setupapi.SetupDiGetDeviceInstanceIdW(hdev, ctypes.byref(did), inst, 256, ctypes.byref(need)):
                continue
            if inst.value.upper() != target:
                continue
            scopes = (DICS_FLAG_GLOBAL,) if not on else (DICS_FLAG_GLOBAL, DICS_FLAG_CONFIGSPECIFIC)
            last_err = 0
            for scope in scopes:
                params = SP_PROPCHANGE_PARAMS()
                params.ClassInstallHeader.cbSize = ctypes.sizeof(SP_CLASSINSTALL_HEADER)
                params.ClassInstallHeader.InstallFunction = DIF_PROPERTYCHANGE
                params.StateChange = DICS_ENABLE if on else DICS_DISABLE
                params.Scope = scope
                params.HwProfile = 0
                if not _setupapi.SetupDiSetClassInstallParamsW(hdev, ctypes.byref(did),
                                                               ctypes.byref(params), ctypes.sizeof(params)):
                    last_err = ctypes.get_last_error()
                    continue
                if _setupapi.SetupDiCallClassInstaller(DIF_PROPERTYCHANGE, hdev, ctypes.byref(did)):
                    return True, "pnp %s ok" % ("enable" if on else "disable")
                last_err = ctypes.get_last_error()
            return False, "SetupDiCallClassInstaller failed err=%s" % last_err
        return False, "touchpad device vanished"
    finally:
        _setupapi.SetupDiDestroyDeviceInfoList(hdev)


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------- public ---
def get_enabled():
    """True / False, or None when the state cannot be determined."""
    st = pnp_state()
    if st is not None:
        return st
    return reg_get()


def set_enabled(on):
    """Disable / enable the touchpad -> (ok, message).

    PnP disable works on this ELAN precision touchpad but needs an elevated
    process; the per-user registry switch is tried as a fallback.
    """
    on = bool(on)
    ok, msg = pnp_set_enabled(on)
    if ok:
        return True, msg
    if reg_set(on):
        return True, "%s; fell back to registry toggle" % msg
    return False, msg
