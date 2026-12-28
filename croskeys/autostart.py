# -*- coding: utf-8 -*-
"""Start with Windows + per-user install helper.

Preferred: a Task Scheduler logon task with highest privileges, so the app
starts elevated (needed for touchpad enable/disable) without a UAC prompt.
Fallback: classic HKCU\\...\\Run value (works without admin, non-elevated).
"""
import os
import shutil
import sys
import winreg

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "CrosKeys"
TASK_NAME = "CrosKeys"
INSTALL_DIR = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"),
                           APP_NAME)
EXE_NAME = "CrosKeys.exe"


def installed_exe():
    return os.path.join(INSTALL_DIR, EXE_NAME)


def _install_candidates():
    """Preferred machine-wide location first, then the old per-user folder."""
    dirs = [INSTALL_DIR]
    lad = os.environ.get("LOCALAPPDATA")
    if lad:
        alt = os.path.join(lad, "Programs", APP_NAME)
        if os.path.normcase(alt) != os.path.normcase(INSTALL_DIR):
            dirs.append(alt)
    return dirs


def _copy_into(directory):
    src = sys.executable
    dst = os.path.join(directory, EXE_NAME)
    if os.path.normcase(os.path.abspath(src)) == os.path.normcase(os.path.abspath(dst)):
        return src
    os.makedirs(directory, exist_ok=True)
    tmp = dst + ".new"
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)
    return dst


def _ensure_installed():
    """Copy the running frozen exe into INSTALL_DIR (C:\\Program Files\\CrosKeys)
    so autostart points at a stable location instead of a Downloads / temp
    folder.  Falls back to the per-user folder when Program Files is not
    writable."""
    src = sys.executable
    for d in _install_candidates():
        if os.path.normcase(os.path.abspath(src)) == os.path.normcase(os.path.abspath(
                os.path.join(d, EXE_NAME))):
            return src
        try:
            return _copy_into(d)
        except OSError:
            continue
    return src


def _target():
    """-> (executable, arguments)"""
    if getattr(sys, "frozen", False):
        return _ensure_installed(), "--minimized"
    exe_dir = os.path.dirname(sys.executable)
    pyw = os.path.join(exe_dir, "pythonw.exe")
    if not os.path.isfile(pyw):
        pyw = sys.executable
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return pyw, '"%s" --minimized' % os.path.join(root, "app.py")


def _command():
    exe, args = _target()
    return '"%s" %s' % (exe, args)


# ----------------------------------------------------------- scheduled task ---
def _task_service():
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    svc = win32com.client.Dispatch("Schedule.Service")
    svc.Connect()
    return svc


def task_exists():
    try:
        svc = _task_service()
        svc.GetFolder("\\").GetTask(TASK_NAME)
        return True
    except Exception:  # noqa: BLE001
        return False


def _register_task():
    exe, args = _target()
    svc = _task_service()
    root = svc.GetFolder("\\")
    td = svc.NewTask(0)
    td.RegistrationInfo.Description = "CrosKeys - Chromebook 控制中心（开机自启）"
    s = td.Settings
    s.Enabled = True
    s.DisallowStartIfOnBatteries = False
    s.StopIfGoingOnBatteries = False
    s.ExecutionTimeLimit = "PT0S"
    s.MultipleInstances = 2          # ignore new instance while one is running
    s.StartWhenAvailable = True
    trig = td.Triggers.Create(9)     # TASK_TRIGGER_LOGON
    trig.UserId = "%s\\%s" % (os.environ.get("USERDOMAIN", ""), os.environ.get("USERNAME", ""))
    trig.Delay = "PT3S"
    act = td.Actions.Create(0)       # TASK_ACTION_EXEC
    act.Path = exe
    act.Arguments = args
    act.WorkingDirectory = os.path.dirname(exe)
    prin = td.Principal
    prin.UserId = trig.UserId
    prin.LogonType = 3               # TASK_LOGON_INTERACTIVE_TOKEN
    prin.RunLevel = 1                # TASK_RUNLEVEL_HIGHEST
    root.RegisterTaskDefinition(TASK_NAME, td, 6, None, None, 3)


def _unregister_task():
    try:
        svc = _task_service()
        svc.GetFolder("\\").DeleteTask(TASK_NAME, 0)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- Run value ---
def _run_value():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            val, _ = winreg.QueryValueEx(k, APP_NAME)
            return val
    except OSError:
        return None


def _set_run(on):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, _command())
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def is_enabled():
    return task_exists() or bool(_run_value())


def set_enabled(on):
    """-> True when autostart ends up enabled / disabled as requested."""
    if on:
        try:
            _register_task()
            _set_run(False)          # one autostart entry only
            return True
        except Exception:  # noqa: BLE001
            return _set_run(True)
    _unregister_task()
    _set_run(False)
    return not is_enabled()
