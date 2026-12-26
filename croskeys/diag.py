# -*- coding: utf-8 -*-
"""Diagnostics: run with `CrosKeys.exe --diag` (or python app.py --diag)."""
import os
import subprocess
import sys
import time


def _log(f, msg):
    f.write(msg + "\n")
    f.flush()


def run_diag():
    d = os.path.join(os.environ.get("APPDATA", "."), "CrosKeys")
    os.makedirs(d, exist_ok=True)
    f = open(os.path.join(d, "diag.log"), "w", encoding="utf-8")
    try:
        from . import ec
        _log(f, "frozen=%s exe=%s" % (getattr(sys, "frozen", False), sys.executable))
        _log(f, "cwd=%s" % os.getcwd())
        for k in sorted(os.environ):
            if k.startswith("_PYI") or k in ("PATH", "TEMP", "TMP", "PYTHONHOME", "PYTHONPATH"):
                _log(f, "env %s=%s" % (k, os.environ[k][:300]))
        _log(f, "kb_get=%r" % (ec.kb_get(),))
        _log(f, "ectool=%s" % ec.ectool_path())

        def try_run(name, **kw):
            t0 = time.time()
            try:
                r = subprocess.run([ec.ectool_path() or ec.ECTOOL, "pwmgetduty", "kb"], capture_output=True,
                                   text=True, timeout=5, **kw)
                _log(f, "%-22s rc=%s out=%r err=%r (%.2fs)" % (name, r.returncode, r.stdout, r.stderr, time.time() - t0))
            except Exception as e:  # noqa: BLE001
                _log(f, "%-22s EXC %r" % (name, e))

        try_run("flags=no_window", creationflags=0x08000000)
        try_run("flags=no_window+stdin", creationflags=0x08000000, stdin=subprocess.DEVNULL)
        try_run("no flags", )
        try_run("no flags + stdin", stdin=subprocess.DEVNULL)
        env = {k: v for k, v in os.environ.items() if not k.startswith("_PYI")}
        try_run("clean env", env=env)
        try_run("clean env + stdin", env=env, stdin=subprocess.DEVNULL)
        env2 = dict(env)
        env2["PATH"] = os.environ.get("SystemRoot", r"C:\Windows") + r"\System32;" + os.environ.get("SystemRoot", r"C:\Windows")
        try_run("clean env/path", env=env2, stdin=subprocess.DEVNULL)
        _log(f, "kb_set=%r" % (ec.kb_set(6553),))
        _log(f, "done")
    except Exception:  # noqa: BLE001
        import traceback
        _log(f, traceback.format_exc())
    finally:
        f.close()


def run_diag_app():
    """Mimic the real app (Qt + hook thread + runner) and probe ectool from it."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    d = os.path.join(os.environ.get("APPDATA", "."), "CrosKeys")
    os.makedirs(d, exist_ok=True)
    f = open(os.path.join(d, "diag_app.log"), "w", encoding="utf-8")
    try:
        from PySide6.QtWidgets import QApplication
        from . import ec
        from .config import Config
        from .engine import Engine
        app = QApplication(sys.argv)  # noqa: F841
        logs = []
        cfg = Config.load()
        eng = Engine(cfg, log=lambda m: logs.append("LOG " + str(m)))
        eng.start()
        time.sleep(2.0)
        _log(f, "main kb_get=%r" % (ec.kb_get(),))
        eng.runner.submit(lambda: logs.append("runner kb_get=%r" % (ec.kb_get(),)))
        eng.runner.submit(lambda: logs.append("runner kb_set=%r" % (ec.kb_set(6553),)))
        eng.runner.submit(lambda: logs.append("runner kb_get2=%r" % (ec.kb_get(),)))
        time.sleep(4.0)
        logs.append("hook=%s available=%s" % (bool(eng._hook), eng.available))
        for line in logs:
            _log(f, line)
        eng.stop()
    except Exception:  # noqa: BLE001
        import traceback
        _log(f, traceback.format_exc())
    finally:
        f.close()
