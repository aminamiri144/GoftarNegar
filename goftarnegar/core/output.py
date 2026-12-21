"""Clipboard + simulated Ctrl+V into the previously active window."""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes
from typing import List, Optional

user32 = ctypes.windll.user32

VK_CONTROL = 0x11
VK_V = 0x56
KEYEVENTF_KEYUP = 0x0002
INPUT_KEYBOARD = 1
_ULONG_PTR = ctypes.c_size_t


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", _ULONG_PTR),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", _ULONG_PTR),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


class _POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


GA_ROOT = 2
GA_ROOTOWNER = 3


def get_foreground_window() -> int:
    try:
        return int(user32.GetForegroundWindow())
    except Exception:
        return 0


def get_window_under_cursor() -> int:
    """Top-level window currently under the mouse pointer (0 on failure)."""
    try:
        pt = _POINT()
        if not user32.GetCursorPos(ctypes.byref(pt)):
            return 0
        hwnd = int(user32.WindowFromPoint(pt))
        if not hwnd:
            return 0
        root = int(user32.GetAncestor(hwnd, GA_ROOT))
        return root or hwnd
    except Exception:
        return 0


def window_pid(hwnd: int) -> int:
    try:
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(int(hwnd), ctypes.byref(pid))
        return int(pid.value)
    except Exception:
        return 0


def set_clipboard(text: str) -> None:
    import pyperclip

    pyperclip.copy(text)


def _key(vk: int, up: bool) -> _INPUT:
    item = _INPUT()
    item.type = INPUT_KEYBOARD
    item.u.ki.wVk = vk
    item.u.ki.wScan = 0
    item.u.ki.dwFlags = KEYEVENTF_KEYUP if up else 0
    item.u.ki.time = 0
    item.u.ki.dwExtraInfo = 0
    return item


def _send(items: List[_INPUT]) -> int:
    arr = (_INPUT * len(items))(*items)
    return int(user32.SendInput(len(items), arr, ctypes.sizeof(_INPUT)))


def paste_into(hwnd: Optional[int] = None, delay: float = 0.06) -> None:
    """Restore the target window (if known) then send Ctrl+V once."""
    if hwnd:
        try:
            user32.SetForegroundWindow(int(hwnd))
        except Exception:
            pass
        time.sleep(0.08)
    time.sleep(delay)
    _send([_key(VK_CONTROL, False), _key(VK_V, False), _key(VK_V, True), _key(VK_CONTROL, True)])
