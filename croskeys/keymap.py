# -*- coding: utf-8 -*-
"""Default key map for the Chromebook keyboard on Windows."""
import copy

DEFAULT_BACKLIGHT = [0, 20, 40, 60, 80, 100]
DEFAULT_FAN = {"mode": "auto", "manual_duty": 45,
               "presets": {"quiet": 25, "balanced": 40, "performance": 85}}


def _c(vk, scan, mods=(), name=None):
    d = {"vk": vk, "scan": scan, "mods": list(mods)}
    if name:
        d["name"] = name
    return d


# Chromebook top row, left to right.  Filled in from the hardware key probe.
# Physical key codes captured from the real Dragonfly Chromebook (Redrix):
# the EC / CoolStar driver reports the top row as F1..F12 in ChromeOS order,
# volume-up as CapsLock (0x14/0x3A) and the lock key as Win+L.
TOP_ROW = [
    {"id": "top_0", "name": "Esc", "icon": "escape", "chord": _c(0x1B, 0x01),
     "action": "send:Esc", "alt_action": None},
    {"id": "top_1", "name": "后退", "icon": "arrow_left", "chord": _c(0x70, 0x3B),
     "action": "browser_back", "alt_action": "send:F1"},
    {"id": "top_2", "name": "刷新", "icon": "reload", "chord": _c(0x71, 0x3C),
     "action": "browser_refresh", "alt_action": "send:F2"},
    {"id": "top_3", "name": "全屏", "icon": "fullscreen", "chord": _c(0x72, 0x3D),
     "action": "send:F11", "alt_action": "send:F3"},
    {"id": "top_4", "name": "窗口概览", "icon": "overview", "chord": _c(0x73, 0x3E),
     "action": "task_view", "alt_action": "send:F4"},
    {"id": "top_5", "name": "截屏", "icon": "camera", "chord": _c(0x74, 0x3F),
     "action": "screenshot", "alt_action": "send:F5"},
    {"id": "top_6", "name": "亮度 −", "icon": "sun", "chord": _c(0x75, 0x40),
     "action": "brightness_down", "alt_action": "send:F6"},
    {"id": "top_7", "name": "亮度 +", "icon": "sun", "chord": _c(0x76, 0x41),
     "action": "brightness_up", "alt_action": "send:F7"},
    {"id": "top_8", "name": "键盘背光", "icon": "light", "chord": _c(0x77, 0x42),
     "action": "cycle_backlight", "alt_action": "send:F8"},
    {"id": "top_9", "name": "播放 / 暂停", "icon": "play_pause", "chord": _c(0x78, 0x43),
     "action": "media_play_pause", "alt_action": "send:F9"},
    {"id": "top_10", "name": "麦克风静音", "icon": "mic_mute", "chord": _c(0x79, 0x44),
     "action": "mic_mute", "alt_action": "send:F10"},
    {"id": "top_11", "name": "静音", "icon": "speaker_mute", "chord": _c(0x7A, 0x57),
     "action": "volume_mute", "alt_action": "send:F11"},
    {"id": "top_12", "name": "音量 −", "icon": "speaker", "chord": _c(0x7B, 0x58),
     "action": "volume_down", "alt_action": "send:F12"},
    {"id": "top_13", "name": "音量 +", "icon": "speaker", "chord": _c(0x14, 0x3A),
     "action": "volume_up", "alt_action": None},
    {"id": "top_14", "name": "锁屏", "icon": "lock", "chord": _c(0x4C, 0x26, ("win",)),
     "action": "lock_screen", "alt_action": None},
]

HOTKEYS = [
    {"id": "hk_delete", "label": "Delete 键", "icon": "delete", "action": "send:Delete",
     "chord": _c(0x08, 0x0E, ("ctrl",))},
    {"id": "hk_cycle_backlight", "label": "键盘背光 循环切换", "icon": "light",
     "action": "cycle_backlight", "chord": None},
    {"id": "hk_fan_cycle", "label": "风扇模式 循环切换", "icon": "fan", "action": "fan_mode_cycle", "chord": None},
    {"id": "hk_capslock", "label": "大小写锁定 (CapsLock) 切换", "icon": "capslock",
     "action": "capslock_toggle", "chord": _c(0x43, 0x2E, ("ctrl", "alt"))},
    {"id": "hk_touchpad", "label": "触摸板 开 / 关", "icon": "touchpad",
     "action": "touchpad_toggle", "chord": _c(0x54, 0x14, ("ctrl", "alt"))},
    {"id": "hk_function_toggle", "label": "功能键模式 切换", "icon": "keyboard",
     "action": "toggle_function_mode", "chord": _c(0x46, 0x21, ("ctrl", "alt"))},
    {"id": "hk_open_panel", "label": "打开控制面板", "icon": "control", "action": "open_panel", "chord": None},
]

# v1.2 removed the separate "Shortcuts" page: these global hotkeys duplicated
# actions that already live on the top-row keys, so their entries are dropped
# from saved configs (they had no default chord anyway).
RETIRED_HOTKEYS = {
    "hk_volume_up", "hk_volume_down", "hk_volume_mute",
    "hk_brightness_up", "hk_brightness_down",
    "hk_play_pause", "hk_next", "hk_prev",
}


def default_bindings():
    out = []
    for t in TOP_ROW:
        out.append({"id": t["id"], "group": "top", "label": t["name"], "icon": t["icon"],
                    "chord": copy.deepcopy(t["chord"]), "action": t["action"],
                    "alt_action": t["alt_action"], "enabled": True})
    for h in HOTKEYS:
        out.append({"id": h["id"], "group": "hotkey", "label": h["label"], "icon": h["icon"],
                    "chord": copy.deepcopy(h["chord"]), "action": h["action"], "enabled": True})
    return out
