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
"""
import os
import re
import subprocess
import threading
import time

ECTOOL = r"C:\Program Files\crosec\ectool.exe"
CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008
EC_BLOCKED = -1000            # sentinel rc while the breaker is open

_log_fn = None
_lock = threading.Lock()
_fail_streak = 0
_backoff_until = 0.0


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


def available():
    return os.path.isfile(ECTOOL)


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
    for i in range(max(1, attempts)):
        try:
            r = subprocess.run([ECTOOL, *args], capture_output=True, text=True,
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
# stops it while it manages the backlight itself and starts it again on exit.
CROSEC_SERVICE = "C:\\Program Files\\crosec\\crosecservice.exe"


def crosec_running():
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq crosecservice.exe", "/NH"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           stdin=subprocess.DEVNULL, timeout=4, creationflags=CREATE_NO_WINDOW)
        return "crosecservice.exe" in (r.stdout or "").lower()
    except Exception:  # noqa: BLE001
        return False


def crosec_stop():
    try:
        subprocess.run(["taskkill", "/IM", "crosecservice.exe", "/F"],
                       capture_output=True, stdin=subprocess.DEVNULL,
                       timeout=5, creationflags=CREATE_NO_WINDOW)
    except Exception:  # noqa: BLE001
        pass
    return not crosec_running()


def crosec_start():
    if crosec_running():
        return True
    try:
        if not os.path.isfile(CROSEC_SERVICE):
            return False
        subprocess.Popen([CROSEC_SERVICE], cwd=os.path.dirname(CROSEC_SERVICE),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL,
                         creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS)
        return True
    except Exception:  # noqa: BLE001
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
