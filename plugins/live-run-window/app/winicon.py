"""Gives the Live window a sharp taskbar icon.

Browsers hand Windows a small picture of the page's icon, and a tall taskbar enlarges it into a blur.
The server therefore sets the window's icon itself, from icons/live-run-window.ico, and sets it again
whenever the browser puts its own back. It leaves ordinary browser windows alone. The icon lives as long as this process: the server keeps it.
Windows only; anywhere else, and on any error, it does nothing.
"""
import re
import sys
import time
from pathlib import Path

ICO = Path(__file__).resolve().parent / "icons" / "live-run-window.ico"
TITLE = re.compile(r"(● )?Live run window for DSPX(, .*)?")
TAB = re.compile(r" [-—] [^-—]*(Chrome|Chromium|Brave|Edge)[^-—]*$")     # an ordinary window adds the browser's name
BIG, SMALL = 256, 32          # pixels asked from the .ico: the taskbar scales the big one down


def keep(period=2.0):
    """Runs for ever: every `period` seconds, puts our icon on each Live window that lost it."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes as W
    u = ctypes.WinDLL("user32")
    u.SendMessageTimeoutW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM, W.UINT, W.UINT, ctypes.POINTER(ctypes.c_size_t)]
    u.LoadImageW.argtypes = [W.HINSTANCE, W.LPCWSTR, W.UINT, ctypes.c_int, ctypes.c_int, W.UINT]
    u.LoadImageW.restype = W.HANDLE
    icons = {1: u.LoadImageW(None, str(ICO), 1, BIG, BIG, 0x10), 0: u.LoadImageW(None, str(ICO), 1, SMALL, SMALL, 0x10)}
    if not all(icons.values()):
        return

    def send(h, msg, which, value):
        out = ctypes.c_size_t(0)                      # never hang on a window that does not answer
        ok = u.SendMessageTimeoutW(h, msg, which, value, 0x2, 500, ctypes.byref(out))
        return out.value if ok else None

    found = []

    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(h, _):
        cls, txt = ctypes.create_unicode_buffer(64), ctypes.create_unicode_buffer(256)
        u.GetClassNameW(h, cls, 64)
        if cls.value.startswith("Chrome_WidgetWin") and u.IsWindowVisible(h):
            u.GetWindowTextW(h, txt, 256)
            if TITLE.fullmatch(txt.value) and not TAB.search(txt.value):
                found.append(h)
        return True

    while True:
        try:
            del found[:]
            u.EnumWindows(each, 0)
            for h in found:
                for which, icon in icons.items():
                    if send(h, 0x7F, which, 0) != icon:      # WM_GETICON
                        send(h, 0x80, which, icon)           # WM_SETICON
        except Exception:
            pass
        time.sleep(period)


if __name__ == "__main__":
    keep()
