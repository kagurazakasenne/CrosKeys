# -*- coding: utf-8 -*-
"""Chrome EC access through CoolStar's ectool.exe.

Rules learned the hard way:
  * every child process is created with CREATE_NO_WINDOW + DEVNULL stdin, so
    no console window can ever flash on screen;
  * a failed call must never trigger extra diagnostic child processes - the
    2.5 s poller plus retries turned a single EC error into a storm of console
    windows, so failures now open a circuit breaker with exponential back-off
    and polling simply pauses until the EC answers again;
  * the EC device is exclusive, so user-triggered writes retry once.

The crosec userland tools (ectool.exe, crosecservice.exe) and the crosec driver
packages are shipped inside CrosKeys (see vendor/crosec), so a fresh Windows
install needs no separate CoolStar crosec installation: ectool is looked up in
$CROSKEYS_CROSEC_DIR, then C:\\Program Files\\crosec, then the bundled copy,
which is unpacked once to %LOCALAPPDATA%\\CrosKeys\\crosec.
"""
import ctypes
import ctypes.wintypes as wt
import hashlib
import os
import re
import shutil
import subprocess
import sys
import threading
import time

SYSTEM_DIR = r"C:\Program Files\crosec"
ECTOOL = os.path.join(SYSTEM_DIR, "ectool.exe")
CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008
EC_BLOCKED = -1000            # sentinel rc while the breaker is open

_log_fn = None
_lock = threading.Lock()
_fail_streak = 0
_backoff_until = 0.0
_paths = {}                   # tool name -> resolved path (or None)


def set_log(fn):
    global _log_fn
    _log_fn = fn


def _emit(msg):
    fn = _log_fn
    if fn:
        try:
            fn(msg)
        except Exception:  # noqa: BLE001
            pass


# ------------------------------------------------------------ bundled tools ---
def _bundle_dir():
    """Folder holding the crosec files shipped with CrosKeys."""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", None) or os.path.dirname(sys.executable)
        return os.path.join(base, "crosec")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "vendor", "crosec")


def _cache_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, "CrosKeys", "crosec")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _unpack_bundled(name):
    """Stable on-disk path for a bundled tool, or None when it is not shipped.

    A PyInstaller onefile build unpacks its payload into a throw-away temp
    folder on every start; the tool is therefore copied once to
    %LOCALAPPDATA%\\CrosKeys\\crosec (refreshed only when the content changed)
    so ectool can be spawned from a permanent path and crosecservice keeps
    running after CrosKeys exits.
    """
    src = os.path.join(_bundle_dir(), name)
    if not os.path.isfile(src):
        return None
    if not getattr(sys, "frozen", False):
        return src
    dst = os.path.join(_cache_dir(), name)
    try:
        if (os.path.isfile(dst) and os.path.getsize(dst) == os.path.getsize(src)
                and _sha256(dst) == _sha256(src)):
            return dst
        os.makedirs(_cache_dir(), exist_ok=True)
        tmp = dst + ".tmp"
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
        return dst
    except OSError as e:
        _emit("ec: cannot unpack bundled %s: %s" % (name, e))
        return dst if os.path.isfile(dst) else None


def _resolve(name):
    """Resolve a crosec tool: env override > system install > bundled copy."""
    p = _paths.get(name)
    if p and os.path.isfile(p):
        return p
    cands = []
    override = os.environ.get("CROSKEYS_CROSEC_DIR")
    if override:
        cands.append(os.path.join(override, name))
    cands.append(os.path.join(SYSTEM_DIR, name))
    p = None
    for c in cands:
        if os.path.isfile(c):
            p = c
            break
    if p is None:
        p = _unpack_bundled(name)
    _paths[name] = p
    return p


def ectool_path():
    return _resolve("ectool.exe")


def crosec_service_path():
    return _resolve("crosecservice.exe")


def available():
    return ectool_path() is not None


# ------------------------------------------------------------ circuit breaker ---
def reset_breaker():
    global _fail_streak, _backoff_until
    with _lock:
        _fail_streak = 0
        _backoff_until = 0.0


def poll_blocked():
    """True while the breaker is open (polls should be skipped)."""
    return time.monotonic() < _backoff_until


def _trip_breaker(args, last):
    global _fail_streak, _backoff_until
    with _lock:
        _fail_streak += 1
        streak = _fail_streak
        delay = min(60.0, 4.0 * (2 ** min(streak - 1, 4)))
        _backoff_until = time.monotonic() + delay
    if streak <= 3 or streak % 5 == 0:
        _emit("ec: ectool %s failed rc=%s out=%r (streak=%d, pausing EC polling for %.0fs)" % (
            " ".join(args), last[0], (last[1] or "")[:120], streak, delay))


def _run(*args, timeout=4, attempts=1, force=False):
    """Run ectool -> (rc, combined output).

    Non-forced calls return (EC_BLOCKED, "") instantly while the breaker is
    open.  Forced calls (explicit user actions) bypass the breaker and try
    `attempts` times.
    """
    global _fail_streak, _backoff_until
    if not force and time.monotonic() < _backoff_until:
        return (EC_BLOCKED, "")
    last = (1, "")
    exe = ectool_path()
    if exe is None:
        return (1, "ectool.exe not found")
    for i in range(max(1, attempts)):
        try:
            r = subprocess.run([exe, *args], capture_output=True, text=True,
                               encoding="utf-8", errors="replace",
                               stdin=subprocess.DEVNULL, timeout=timeout,
                               creationflags=CREATE_NO_WINDOW)
            last = (r.returncode, ((r.stdout or "") + (r.stderr or "")).strip())
            if last[0] == 0:
                if _fail_streak:
                    _emit("ec: ectool recovered after %d failure(s)" % _fail_streak)
                    reset_breaker()
                return last
        except Exception as e:  # noqa: BLE001
            last = (1, repr(e))
        if i + 1 < attempts:
            time.sleep(0.1)
    _trip_breaker(args, last)
    return last


# --------------------------------------------- CoolStar auto-backlight daemon ---
# crosecservice.exe fades the keyboard backlight to 100% on every key press and
# fades it out when idle, overriding any level we set through the EC.  CrosKeys
# stops it while it manages the backlight itself, keeps it stopped (Windows
# re-launches it from the Startup folder at logon, which used to race with the
# first kill), and starts it again on exit.
CROSEC_SERVICE = "C:\\Program Files\\crosec\\crosecservice.exe"
CROSEC_EXE = "crosecservice.exe"

# ---- fast process enumeration (ctypes, no tasklist child per check) ----------
TH32CS_SNAPPROCESS = 0x00000002
PROCESS_TERMINATE = 0x0001
_INVALID_HANDLE = ctypes.c_void_p(-1).value


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD),
                ("cntUsage", wt.DWORD),
                ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wt.DWORD),
                ("cntThreads", wt.DWORD),
                ("th32ParentProcessID", wt.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wt.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
_k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
_k32.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PROCESSENTRY32W)]
_k32.Process32FirstW.restype = wt.BOOL
_k32.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PROCESSENTRY32W)]
_k32.Process32NextW.restype = wt.BOOL
_k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
_k32.OpenProcess.restype = ctypes.c_void_p
_k32.TerminateProcess.argtypes = [ctypes.c_void_p, wt.UINT]
_k32.TerminateProcess.restype = wt.BOOL
_k32.CloseHandle.argtypes = [ctypes.c_void_p]
_k32.CloseHandle.restype = wt.BOOL


def _pids_for(exe_name):
    """PIDs of running processes with this image name (case-insensitive)."""
    want = exe_name.lower()
    pids = []
    snap = _k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == _INVALID_HANDLE:
        return pids
    try:
        ent = _PROCESSENTRY32W()
        ent.dwSize = ctypes.sizeof(ent)
        ok = _k32.Process32FirstW(snap, ctypes.byref(ent))
        while ok:
            if ent.szExeFile.lower() == want:
                pids.append(int(ent.th32ProcessID))
            ok = _k32.Process32NextW(snap, ctypes.byref(ent))
    finally:
        _k32.CloseHandle(snap)
    return pids


def crosec_pids():
    return _pids_for(CROSEC_EXE)


def crosec_running():
    return bool(crosec_pids())


def crosec_stop():
    """Terminate every crosecservice.exe instance -> True when none is left."""
    pids = crosec_pids()
    if not pids:
        return True
    for pid in pids:
        h = _k32.OpenProcess(PROCESS_TERMINATE, False, pid)
        if not h:
            continue
        try:
            _k32.TerminateProcess(h, 1)
        finally:
            _k32.CloseHandle(h)
    deadline = time.monotonic() + 1.0
    while crosec_pids() and time.monotonic() < deadline:
        time.sleep(0.03)
    if not crosec_pids():
        return True
    # fallback for a process OpenProcess could not touch
    try:
        subprocess.run(["taskkill", "/IM", CROSEC_EXE, "/F"],
                       capture_output=True, stdin=subprocess.DEVNULL,
                       timeout=5, creationflags=CREATE_NO_WINDOW)
    except Exception:  # noqa: BLE001
        pass
    return not crosec_running()


def crosec_start():
    if crosec_running():
        return True
    exe = crosec_service_path()
    if not exe:
        return False
    try:
        subprocess.Popen([exe], cwd=os.path.dirname(exe),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL,
                         creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS)
        return True
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------- crosec kernel driver ---
# ectool only reaches the EC once CoolStar's crosecbus driver owns
# ACPI\GOOG0004.  A fresh Windows install has no such driver, so the signed
# driver packages travel inside CrosKeys and are installed on demand (the app
# already runs elevated).  When crosec is installed normally this is a single
# os.path.isfile() check.
_DRIVERS_DIR = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                            "System32", "drivers")
EC_DRIVER = os.path.join(_DRIVERS_DIR, "crosecbus.sys")
_EC_DEVICE_KEY = r"SYSTEM\CurrentControlSet\Enum\ACPI\GOOG0004"


def driver_installed():
    return os.path.isfile(EC_DRIVER)


def ec_device_present():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _EC_DEVICE_KEY):
            return True
    except OSError:
        return False


def _bundled_drivers():
    d = os.path.join(_bundle_dir(), "drivers")
    try:
        if any(f.lower().endswith(".inf") for f in os.listdir(d)):
            return d
    except OSError:
        pass
    return None


def install_driver():
    """Install the bundled crosec driver packages (needs admin) -> True on success."""
    if driver_installed():
        return True
    d = _bundled_drivers()
    if not d:
        _emit("ec: crosec driver packages are not bundled")
        return False
    try:
        r = subprocess.run(["pnputil", "/add-driver", os.path.join(d, "*.inf"), "/install"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           stdin=subprocess.DEVNULL, timeout=120,
                           creationflags=CREATE_NO_WINDOW)
        ok = driver_installed()
        out = ((r.stdout or "") + (r.stderr or "")).strip().replace("\r", " ").replace("\n", " | ")
        _emit("ec: crosec driver install rc=%s installed=%s out=%s" % (r.returncode, ok, out[:300]))
        return ok
    except Exception as e:  # noqa: BLE001
        _emit("ec: crosec driver install failed: %r" % (e,))
        return False


# -------------------------------------------------------------- lock screen ---
def lock_workstation():
    """Lock the session from a helper process.

    Calling user32!LockWorkStation inside our own process (even on a worker
    thread) left every later ectool child exiting with rc=5 after unlock, so
    the call is delegated to rundll32 instead.
    """
    try:
        rundll = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                              "System32", "rundll32.exe")
        subprocess.Popen([rundll, "user32.dll,LockWorkStation"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True,
                         creationflags=CREATE_NO_WINDOW)
        return True
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------ keyboard light ---
def kb_get(force=False):
    rc, out = _run("pwmgetduty", "kb", force=force)
    m = re.search(r"Current PWM duty:\s*(\d+)", out or "")
    return int(m.group(1)) if rc == 0 and m else None


def kb_set(duty):
    duty = max(0, min(65535, int(duty)))
    rc, out = _run("pwmsetduty", "kb", str(duty), attempts=2, force=True)
    return rc == 0, "rc=%s %s" % (rc, out)


def pct_to_duty(pct):
    return int(round(max(0, min(100, pct)) * 65535 / 100.0))


def duty_to_pct(duty):
    return int(round((duty or 0) * 100.0 / 65535))


# ---------------------------------------------------------------------- fans ---
_fan_count = None


def fan_count(force=False):
    """Number of fans; cached after the first successful query (it never changes)."""
    global _fan_count
    if _fan_count is not None and not force:
        return _fan_count
    rc, out = _run("pwmgetnumfans", force=force)
    m = re.search(r"Number of fans = (\d+)", out or "")
    if rc == 0 and m:
        _fan_count = int(m.group(1))
        return _fan_count
    return _fan_count if _fan_count is not None else 2


def fan_rpms():
    rc, out = _run("pwmgetfanrpm", "all")
    vals = [int(x) for x in re.findall(r"RPM:\s*(\d+)", out or "")]
    return vals if rc == 0 else []


def fan_duties():
    res = []
    for i in range(fan_count()):
        rc, out = _run("pwmgetduty", str(i + 1))
        m = re.search(r"Current PWM duty:\s*(\d+)", out or "")
        res.append(int(m.group(1)) if rc == 0 and m else None)
    return res


def fan_set_duty(pct):
    pct = max(0, min(100, int(round(pct))))
    rc, out = _run("fanduty", str(pct), attempts=2, force=True)
    return rc == 0, out


def fan_auto():
    ok = True
    for i in range(fan_count(force=True)):
        rc, _ = _run("autofanctrl", str(i), attempts=2, force=True)
        ok = ok and rc == 0
    return ok


def temps():
    """-> list of (name, celsius)"""
    rc, out = _run("temps", "all")
    res = []
    if rc == 0:
        for line in (out or "").splitlines():
            m = re.match(r"\s*(\S+)\s+(\d+)\s*K\s*\(=\s*(\d+)\s*C\)", line)
            if m:
                res.append((m.group(1), int(m.group(3))))
    return res


# ------------------------------------------------------------------- battery ---
def charge_mode(force=True):
    """-> 'normal' | 'idle' | 'discharge' | None"""
    rc, out = _run("chargecontrol", force=force)
    if rc != 0:
        return None
    m = re.search(r"Charge mode\s*=\s*(\w+)", out or "")
    return m.group(1).lower() if m else None


def charge_set(mode):
    """mode: 'normal' (allow charging) or 'idle' (stop charging)."""
    if mode not in ("normal", "idle", "discharge"):
        return False
    rc, out = _run("chargecontrol", mode, attempts=2, force=True)
    if rc != 0:
        _emit("ec: chargecontrol %s failed rc=%s out=%r" % (mode, rc, out))
    return rc == 0


def battery_info():
    """-> dict with the fields we display, or {} when unavailable."""
    rc, out = _run("battery")
    if rc != 0:
        return {}
    out = out or ""
    info = {}
    m = re.search(r"Remaining capacity\s+(\d+)\s*mAh", out)
    if m:
        info["remaining_mah"] = int(m.group(1))
    m = re.search(r"Last full charge:\s*(\d+)\s*mAh", out)
    if m:
        info["full_mah"] = int(m.group(1))
    m = re.search(r"Present current\s+(-?\d+)\s*mA", out)
    if m:
        info["current_ma"] = int(m.group(1))
    m = re.search(r"Flags\s+(.+)$", out, re.M)
    flags = m.group(1).strip() if m else ""
    info["flags"] = flags
    if info.get("full_mah"):
        info["percent"] = max(0, min(100, int(round(
            100.0 * info.get("remaining_mah", 0) / info["full_mah"]))))
    info["ac"] = "AC_PRESENT" in flags
    info["charging"] = info.get("current_ma", 0) > 20
    return info
