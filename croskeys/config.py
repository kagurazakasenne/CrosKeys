# -*- coding: utf-8 -*-
"""Configuration persistence (%APPDATA%/CrosKeys/config.json)."""
import copy
import json
import os
import threading

from .keymap import RETIRED_HOTKEYS, default_bindings, DEFAULT_BACKLIGHT, DEFAULT_FAN

APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "CrosKeys")
CONFIG_PATH = os.path.join(APP_DIR, "config.json")

# dict sections whose saved values are merged over the defaults
_SECTIONS = ("backlight", "fan", "ui", "power", "touchpad", "brightness")
# top-level keys from older schema versions that are no longer used
_RETIRED_KEYS = {"top_labels"}
# serialises writes (UI thread and worker threads may save at the same time)
_save_lock = threading.Lock()


def defaults():
    return {
        "version": 4,
        "function_mode": False,
        "backlight": {"levels": list(DEFAULT_BACKLIGHT), "last": 60, "target": None,
                      "takeover": True},
        # screen-brightness hotkey granularity in percent (1 / 2 / 5 / 10)
        "brightness": {"step": 5},
        "fan": copy.deepcopy(DEFAULT_FAN),
        # charge_enabled is remembered across reboots and re-applied at startup
        "power": {"charge_enabled": True},
        "touchpad": {"enabled": True},
        "bindings": default_bindings(),
        "ui": {"close_to_tray": True, "tray_hint_shown": False,
               "theme": "light", "language": "zh"},
    }


def _merge_bindings(saved):
    """Keep user edits but append default bindings added by newer versions."""
    out = [b for b in saved if isinstance(b, dict) and b.get("id") not in RETIRED_HOTKEYS]
    have = {b.get("id") for b in out}
    for b in default_bindings():
        if b["id"] not in have:
            out.append(b)
    return out


class Config(dict):
    def __init__(self, data=None):
        super().__init__(data if data is not None else defaults())

    @classmethod
    def load(cls):
        base = defaults()
        migrated = False
        try:
            # utf-8-sig tolerates a BOM added by external editors / PowerShell
            with open(CONFIG_PATH, "r", encoding="utf-8-sig") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                for k, v in saved.items():
                    if k in _RETIRED_KEYS:
                        migrated = True      # rewrite the file without it
                        continue
                    if k == "bindings":
                        # an empty / broken list falls back to the defaults
                        if isinstance(v, list) and v:
                            base["bindings"] = _merge_bindings(v)
                    elif k in _SECTIONS and isinstance(v, dict):
                        base[k].update(v)
                    else:
                        base[k] = v
                # bump the stored schema version for older configs
                try:
                    ver = int(base.get("version") or 0)
                except (TypeError, ValueError):
                    ver = 0
                if ver < defaults()["version"]:
                    base["version"] = defaults()["version"]
                    migrated = True
        except Exception:  # noqa: BLE001
            pass
        inst = cls(base)
        if migrated:
            # persist newly added default sections (e.g. brightness.step) once
            inst.save()
        return inst

    def save(self):
        with _save_lock:
            try:
                os.makedirs(APP_DIR, exist_ok=True)
                tmp = CONFIG_PATH + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(copy.deepcopy(dict(self)), f, ensure_ascii=False, indent=2)
                os.replace(tmp, CONFIG_PATH)
            except Exception:  # noqa: BLE001
                pass

    def reset_bindings(self):
        self["bindings"] = default_bindings()
        self.save()
