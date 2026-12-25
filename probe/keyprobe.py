# -*- coding: utf-8 -*-
"""Key probe: logs every low-level key event with modifier state and vk name."""
import ctypes
import ctypes.wintypes as wt
import sys
import time

user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

WH_KEYBOARD_LL = 13
WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x0100, 0x0101, 0x0104, 0x0105
PM_REMOVE = 0x0001


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [('vkCode', wt.DWORD), ('scanCode', wt.DWORD), ('flags', wt.DWORD),
                ('time', wt.DWORD), ('dwExtraInfo', ctypes.c_void_p)]


LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.CFUNCTYPE(LRESULT, ctypes.c_int, wt.WPARAM, wt.LPARAM)
user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, ctypes.c_void_p, wt.DWORD]
user32.CallNextHookEx.restype = LRESULT
user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wt.WPARAM, wt.LPARAM]
user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
user32.PeekMessageW.restype = wt.BOOL
user32.PeekMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT]
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
kernel32.GetModuleHandleW.restype = ctypes.c_void_p
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]

MODS = [(0x11, 'Ctrl'), (0x12, 'Alt'), (0x10, 'Shift'), (0x5B, 'Win')]


def mods():
    s = ''
    for vk, name in MODS:
        if user32.GetAsyncKeyState(vk) & 0x8000:
            s += name + '+'
    return s or '-'


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 90.0
    outfile = sys.argv[2] if len(sys.argv) > 2 else 'keyprobe.log'
    t0 = time.time()
    lines = []

    def proc(nCode, wParam, lParam):
        if nCode == 0:
            kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            ev = {WM_KEYDOWN: 'DN', WM_KEYUP: 'UP', WM_SYSKEYDOWN: 'SDN', WM_SYSKEYUP: 'SUP'}.get(wParam, str(wParam))
            lines.append('%6.2f %-3s vk=0x%02X scan=0x%02X flags=0x%02X mods=%s' % (
                time.time() - t0, ev, kb.vkCode, kb.scanCode, kb.flags, mods()))
        return user32.CallNextHookEx(None, nCode, wParam, lParam)

    cb = HOOKPROC(proc)
    hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, cb, kernel32.GetModuleHandleW(None), 0)
    with open(outfile, 'w', encoding='utf-8') as f:
        f.write('# hook_ok=%s\n' % bool(hook))
        f.flush()
        msg = wt.MSG()
        while time.time() - t0 < seconds:
            while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_REMOVE):
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
            if lines:
                while lines:
                    f.write(lines.pop(0) + '\n')
                f.flush()
            time.sleep(0.01)
        f.write('# END\n')
    if hook:
        user32.UnhookWindowsHookEx(hook)
    print('probe done hook_ok=%s' % bool(hook))


if __name__ == '__main__':
    main()
