# -*- coding: utf-8 -*-
"""Latency test for brightness hotkeys (F6 / F7) through the real hook."""
import ctypes
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from croskeys.config import Config  # noqa: E402
from croskeys.engine import Engine  # noqa: E402

u = ctypes.windll.user32


def tap(vk, scan):
    u.keybd_event(vk, scan, 0, 0)
    time.sleep(0.05)
    u.keybd_event(vk, scan, 2, 0)


def wait_change(eng, prev, timeout=3.0):
    t0 = time.perf_counter()
    while eng.brightness == prev and time.perf_counter() - t0 < timeout:
        time.sleep(0.002)
    return (time.perf_counter() - t0) * 1000.0


def main():
    cfg = Config.load()
    eng = Engine(cfg)
    eng.start()
    time.sleep(3.0)
    start_val = eng.brightness
    print("initial brightness:", start_val, "duty:", eng.kb_duty)

    delays = []
    for i in range(5):
        prev = eng.brightness
        t0 = time.perf_counter()
        tap(0x76, 0x41)  # F7 = brightness up
        while eng.brightness == prev and time.perf_counter() - t0 < 3.0:
            time.sleep(0.001)
        dt = (time.perf_counter() - t0) * 1000.0
        delays.append(dt)
        print("F7 #%d: %s -> %s  %.0f ms" % (i + 1, prev, eng.brightness, dt))
        time.sleep(0.4)

    # rapid burst: 5 presses 60 ms apart -> all steps should land quickly
    prev = eng.brightness
    t0 = time.perf_counter()
    for _ in range(5):
        tap(0x76, 0x41)
        time.sleep(0.01)
    first = wait_change(eng, prev)
    time.sleep(0.6)
    print("burst 5x: first change %.0f ms, brightness %s -> %s (expected +50 capped)" % (
        first, prev, eng.brightness))

    # back down with F6 to verify the other direction too
    prev = eng.brightness
    t0 = time.perf_counter()
    tap(0x75, 0x40)  # F6 = brightness down
    while eng.brightness == prev and time.perf_counter() - t0 < 3.0:
        time.sleep(0.001)
    print("F6: %s -> %s  %.0f ms" % (prev, eng.brightness, (time.perf_counter() - t0) * 1000.0))

    print("avg single-press latency: %.0f ms, max: %.0f ms" % (
        sum(delays) / len(delays), max(delays)))

    # restore the original level
    eng.set_brightness(start_val)
    time.sleep(0.4)
    eng.stop()
    time.sleep(0.3)


if __name__ == "__main__":
    main()
