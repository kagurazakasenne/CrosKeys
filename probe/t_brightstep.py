# -*- coding: utf-8 -*-
"""Check brightness hotkey granularity (dev test, touches the real panel)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from croskeys.brightness import Brightness  # noqa: E402
from croskeys.config import Config, defaults  # noqa: E402
from croskeys.engine import Engine  # noqa: E402


def main():
    orig = Brightness().get()
    cfg = Config(defaults())
    e = Engine(cfg)
    for step in (5, 2, 1):
        cfg["brightness"]["step"] = step
        e.brightness = 20
        e.run_action("brightness_up")
        a = e.brightness
        e.run_action("brightness_up", repeat=True)
        b = e.brightness
        e.brightness = 20
        e.run_action("brightness_down")
        c = e.brightness
        print("step=%d single_up=%d repeat_up=%d single_down=%d" % (step, a, b, c))
    if orig is not None:
        Brightness().set(orig)
    print("restored:", Brightness().get())


if __name__ == "__main__":
    main()
