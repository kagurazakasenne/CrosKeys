# -*- coding: utf-8 -*-
"""Headless engine test for the new features (capslock / touchpad / charge)."""
import os
import sys
import time

ROOT = r"C:\Users\Administrator\WorkBuddy AI\2026-12-25-17-17-07\croskeys"
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
LOG = os.path.join(ROOT, "probe", "t_engine2.log")
open(LOG, "w", encoding="utf-8").close()


def log(m):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + str(m) + "\n")


from PySide6.QtCore import QCoreApplication  # noqa: E402
from croskeys.config import Config  # noqa: E402
from croskeys.engine import Engine  # noqa: E402
from croskeys import ec, touchpad  # noqa: E402

app = QCoreApplication(sys.argv)
cfg = Config.load()
print("new bindings:", [(b["id"], b.get("action")) for b in cfg["bindings"] if b["id"] in ("hk_capslock", "hk_touchpad")])
print("power cfg:", cfg.get("power"))
e = Engine(cfg, log=log)
e.start()


def pump(sec):
    t0 = time.time()
    while time.time() - t0 < sec:
        app.processEvents()
        time.sleep(0.04)


pump(4.0)
print("startup: ec_ok=%s kb=%s charge_mode=%s charge_enabled=%s batt=%s caps=%s tp=%s" % (
    e.ec_ok, e.kb_duty, e.charge_mode, e.charge_enabled, e.battery, e.capslock, e.touchpad_on))

c0 = e.capslock
e.toggle_capslock()
pump(2.5)
print("capslock: before=%s after_engine=%s GetKeyState=%s" % (c0, e.capslock, e._read_capslock()))
e.toggle_capslock()
pump(2.5)
print("capslock: back engine=%s GetKeyState=%s" % (e.capslock, e._read_capslock()))

e.set_touchpad(False)
pump(2.0)
print("touchpad off: engine=%s pnp=%s" % (e.touchpad_on, touchpad.pnp_state()))
e.set_touchpad(True)
pump(2.0)
print("touchpad on: engine=%s pnp=%s" % (e.touchpad_on, touchpad.pnp_state()))

e.set_charge(False)
pump(2.5)
print("charge off: ec_mode=%s engine=%s cfg=%s" % (ec.charge_mode(), e.charge_mode, cfg.get("power")))
e.set_charge(True)
pump(2.5)
print("charge on: ec_mode=%s engine=%s cfg=%s" % (ec.charge_mode(), e.charge_mode, cfg.get("power")))

e.stop()
pump(0.5)
print("done")
