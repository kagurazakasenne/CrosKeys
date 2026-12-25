# -*- coding: utf-8 -*-
"""Key tables, chord helpers and SendInput wrappers."""
import ctypes
import ctypes.wintypes as wt
import time

user32 = ctypes.WinDLL("user32", use_last_error=True)

# ---------------------------------------------------------------- modifiers ---
MOD_ORDER = ["ctrl", "alt", "shift", "win"]
MOD_DISPLAY = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win"}
MOD_LEFT_VK = {"ctrl": 0xA2, "alt": 0xA4, "shift": 0xA0, "win": 0x5B}

_VK_MOD = {
    0xA2: ("ctrl", False), 0xA3: ("ctrl", True),
    0xA4: ("alt", False), 0xA5: ("alt", True),
    0xA0: ("shift", False), 0xA1: ("shift", True),
    0x5B: ("win", False), 0x5C: ("win", True),
}


def vk_to_mod(vk):
    """Return (mod_name, is_right) for a modifier vk, else None."""
    return _VK_MOD.get(vk)


# -------------------------------------------------------------- vk tables ---
VK_NAMES = {
    0x08: ("Backspace", "⌫"), 0x09: ("Tab", "⇥"), 0x0D: ("Enter", "↩"),
    0x1B: ("Esc", "⎋"), 0x20: ("Space", "Space"), 0x2E: ("Delete", "⌦"),
    0x2D: ("Insert", "Ins"), 0x24: ("Home", "Home"), 0x23: ("End", "End"),
    0x21: ("PageUp", "PgUp"), 0x22: ("PageDown", "PgDn"),
    0x25: ("Left", "←"), 0x26: ("Up", "↑"), 0x27: ("Right", "→"), 0x28: ("Down", "↓"),
    0x5D: ("Apps", "≣"),
    # media / system
    0xAF: ("VolumeUp", "音量+"), 0xAE: ("VolumeDown", "音量−"), 0xAD: ("VolumeMute", "静音"),
    0xB3: ("MediaPlayPause", "播放/暂停"), 0xB0: ("MediaNext", "下一曲"), 0xB1: ("MediaPrev", "上一曲"),
    0xB2: ("MediaStop", "停止"),
    0xAB: ("BrowserFavorites", "收藏"), 0xAC: ("BrowserHome", "主页"),
    0xA6: ("BrowserBack", "后退"), 0xA7: ("BrowserForward", "前进"),
    0xA8: ("BrowserRefresh", "刷新"), 0xA9: ("BrowserStop", "停止"),
    0xAA: ("BrowserSearch", "搜索"),
    0x5E: ("BrowserLaunch", "浏览器"),
    0x5F: ("Sleep", "睡眠"), 0xB5: ("MediaSelect", "媒体"),
    0x2C: ("PrintScreen", "截图"), 0x90: ("NumLock", "Num"),
}
for _i in range(1, 25):
    VK_NAMES[0x70 + _i - 1] = ("F%d" % _i, "F%d" % _i)
for _c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    VK_NAMES[ord(_c)] = (_c, _c)
for _d in "0123456789":
    VK_NAMES[ord(_d)] = (_d, _d)

VK_NAME_SET = {v[0] for v in VK_NAMES.values()}

# generic scancode -> key for synthesizing keys
SCAN_TABLE = {
    "F1": (0x3B, 0x70, False), "F2": (0x3C, 0x71, False), "F3": (0x3D, 0x72, False),
    "F4": (0x3E, 0x73, False), "F5": (0x3F, 0x74, False), "F6": (0x40, 0x75, False),
    "F7": (0x41, 0x76, False), "F8": (0x42, 0x77, False), "F9": (0x43, 0x78, False),
    "F10": (0x44, 0x79, False), "F11": (0x57, 0x7A, False), "F12": (0x58, 0x7B, False),
    "Delete": (0x53, 0x2E, True), "Insert": (0x52, 0x2D, True),
    "Home": (0x47, 0x24, True), "End": (0x4F, 0x23, True),
    "PageUp": (0x49, 0x21, True), "PageDown": (0x51, 0x22, True),
    "PrintScreen": (0x37, 0x2C, True),
    "MediaPlayPause": (0x22, 0xB3, True), "MediaNext": (0x19, 0xB0, True),
    "MediaPrev": (0x10, 0xB1, True), "MediaStop": (0x24, 0xB2, True),
    "VolumeUp": (0x30, 0xAF, True), "VolumeDown": (0x2E, 0xAE, True), "VolumeMute": (0x20, 0xAD, True),
    "Esc": (0x01, 0x1B, False), "Tab": (0x0F, 0x09, False), "Enter": (0x1C, 0x0D, False),
    "Backspace": (0x0E, 0x08, False), "Space": (0x39, 0x20, False),
    "Left": (0x4B, 0x25, True), "Up": (0x48, 0x26, True),
    "Right": (0x4D, 0x27, True), "Down": (0x50, 0x28, True),
    "Apps": (0x5D, 0x5D, True),
    "BrowserBack": (0x6A, 0xA6, True), "BrowserForward": (0x69, 0xA7, True),
    "BrowserRefresh": (0x67, 0xA8, True), "BrowserStop": (0x68, 0xA9, True),
    "BrowserSearch": (0x65, 0xAA, True), "BrowserFavorites": (0x66, 0xAB, True),
    "BrowserHome": (0x32, 0xAC, True),
}


def tap_combo(mods, vk, scan=0, ext=False):
    """Send a clean modifier combo, e.g. tap_combo(("win", "shift"), 0x53, 0x1F)."""
    seq = []
    for m in mods:
        seq.append(_key_input(vk=MOD_LEFT_VK[m]))
    seq.append(_key_input(vk=vk, scan=scan, ext=ext))
    seq.append(_key_input(vk=vk, scan=scan, up=True, ext=ext))
    for m in reversed(mods):
        seq.append(_key_input(vk=MOD_LEFT_VK[m], up=True))
    send_inputs(seq)


def tap_task_view():
    """Win + Tab."""
    seq = [_key_input(vk=0x5B), _key_input(vk=0x09, scan=0x0F),
           _key_input(vk=0x09, scan=0x0F, up=True), _key_input(vk=0x5B, up=True)]
    send_inputs(seq)


def vk_display(vk):
    if vk in VK_NAMES:
        return VK_NAMES[vk][1]
    return "键 0x%02X" % vk


# ------------------------------------------------------------- chord label ---
def chord_label(chord):
    """chord: {"vk":int,"scan":int,"mods":[...], "name": optional}"""
    if not chord:
        return "未设置"
    parts = [MOD_DISPLAY[m] for m in MOD_ORDER if m in chord.get("mods", [])]
    name = chord.get("name")
    parts.append(name if name else vk_display(chord.get("vk", 0)))
    return " + ".join(parts)


# ---------------------------------------------------------------- SendInput ---
ULONG_PTR = ctypes.c_size_t


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


# Marker put in dwExtraInfo of every synthetic key event so our own hook can
# recognise (and ignore) events that we injected ourselves.
INJECT_MAGIC = 0x434B5349  # 'CKSI'

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0004
INPUT_KEYBOARD = 1


def _key_input(vk=0, scan=0, up=False, ext=False):
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.u.ki.wVk = vk
    inp.u.ki.wScan = scan
    flags = 0
    if up:
        flags |= KEYEVENTF_KEYUP
    if ext:
        flags |= KEYEVENTF_EXTENDEDKEY
    inp.u.ki.dwFlags = flags
    inp.u.ki.time = 0
    inp.u.ki.dwExtraInfo = INJECT_MAGIC
    return inp


def send_inputs(inputs):
    n = len(inputs)
    arr = (INPUT * n)(*inputs)
    user32.SendInput(n, arr, ctypes.sizeof(INPUT))


def tap_key(vk, scan, ext=False, lift_vks=()):
    """Press+release a key. lift_vks: modifier vk codes that are physically
    held and should be temporarily lifted so the target sees a clean key press."""
    seq = []
    for mvk in lift_vks:
        seq.append(_key_input(vk=mvk, up=True))
    seq.append(_key_input(vk=vk, scan=scan, ext=ext))
    seq.append(_key_input(vk=vk, scan=scan, up=True, ext=ext))
    for mvk in lift_vks:
        seq.append(_key_input(vk=mvk, up=False))
    send_inputs(seq)


def tap_named(name, lift_vks=()):
    if name not in SCAN_TABLE:
        return False
    scan, vk, ext = SCAN_TABLE[name]
    tap_key(vk, scan, ext, lift_vks)
    return True
