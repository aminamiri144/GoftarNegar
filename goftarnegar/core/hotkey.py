"""Global hotkey listener built on pynput.

Emits an edge-triggered press when the full combo becomes held, and an edge
release when the combo stops being held (needed for push-to-talk).
"""
from __future__ import annotations

import threading
from typing import Callable, FrozenSet, Optional, Set

from pynput import keyboard

_MODIFIERS = {"ctrl", "alt", "shift", "win"}

_VK_LETTERS = {0x41 + i: chr(0x61 + i) for i in range(26)}
_VK_DIGITS = {0x30 + i: chr(0x30 + i) for i in range(10)}
_VK_SPECIAL = {
    0x20: "space",
    0x0D: "enter",
    0x09: "tab",
    0x08: "backspace",
    0x1B: "esc",
    0x21: "pageup",
    0x22: "pagedown",
    0x23: "end",
    0x24: "home",
    0x25: "left",
    0x26: "up",
    0x27: "right",
    0x28: "down",
    0x2D: "insert",
    0x2E: "delete",
}


def vk_to_token(vk: int) -> Optional[str]:
    """Map a Windows virtual-key code to a layout-independent key token.

    Using the physical key (VK) instead of the produced character keeps the
    hotkey working on a Persian keyboard layout, where pressing the physical
    "K" key would otherwise yield a Persian character.
    """
    if vk in _VK_LETTERS:
        return _VK_LETTERS[vk]
    if vk in _VK_DIGITS:
        return _VK_DIGITS[vk]
    if 0x70 <= vk <= 0x87:  # F1..F24
        return "f{}".format(vk - 0x6F)
    return _VK_SPECIAL.get(vk)


def parse_hotkey(combo: str) -> "tuple[FrozenSet[str], Optional[str]]":
    mods: Set[str] = set()
    key: Optional[str] = None
    for token in combo.replace(" ", "").split("+"):
        token = token.strip().lower()
        if not token:
            continue
        if token in ("ctrl", "control"):
            mods.add("ctrl")
        elif token == "alt":
            mods.add("alt")
        elif token == "shift":
            mods.add("shift")
        elif token in ("win", "cmd", "super", "meta", "windows"):
            mods.add("win")
        else:
            key = token
    return frozenset(mods), key


def _key_to_token(key) -> Optional[str]:
    name = getattr(key, "name", None)
    if name:
        name = name.lower()
        if name.startswith("ctrl"):
            return "ctrl"
        if name.startswith("alt"):
            return "alt"
        if name.startswith("shift"):
            return "shift"
        if name in ("cmd", "cmd_l", "cmd_r"):
            return "win"
        if name.startswith("f") and name[1:].isdigit():
            return name
        return name
    # Prefer the physical key code so Persian layouts still match.
    vk = getattr(key, "vk", None)
    if isinstance(vk, int):
        token = vk_to_token(vk)
        if token:
            return token
    char = getattr(key, "char", None)
    if char:
        return char.lower()
    return None


class HotkeyListener:
    def __init__(
        self,
        combo: str,
        on_press: Callable[[], None],
        on_release: Callable[[], None],
        on_error: Optional[Callable[[str], None]] = None,
    ):
        self._combo = combo
        self._mods, self._key = parse_hotkey(combo)
        self._on_press = on_press
        self._on_release = on_release
        self._on_error = on_error
        self._pressed: Set[str] = set()
        self._satisfied = False
        self._listener = None
        self._lock = threading.Lock()

    @property
    def valid(self) -> bool:
        return self._key is not None

    def start(self) -> None:
        if not self.valid:
            if self._on_error:
                self._on_error("Hotkey must include a non-modifier key: " + self._combo)
            return
        self._pressed = set()
        self._satisfied = False
        self._listener = keyboard.Listener(on_press=self._handle_press, on_release=self._handle_release)
        self._listener.daemon = True
        self._listener.start()

    def stop(self) -> None:
        listener = self._listener
        self._listener = None
        if listener is not None:
            try:
                listener.stop()
            except Exception:
                pass

    def _check(self) -> None:
        with self._lock:
            now = self._mods.issubset(self._pressed) and (self._key in self._pressed)
            if now and not self._satisfied:
                self._satisfied = True
                fire_press = True
            elif not now and self._satisfied:
                self._satisfied = False
                fire_press = False
            else:
                return
        if fire_press:
            self._on_press()
        else:
            self._on_release()

    def _handle_press(self, key) -> None:
        token = _key_to_token(key)
        if token is None:
            return
        entry = "ctrl" if token.startswith("ctrl") else "alt" if token.startswith("alt") else "shift" if token.startswith("shift") else token
        with self._lock:
            self._pressed.add(entry)
        self._check()

    def _handle_release(self, key) -> None:
        token = _key_to_token(key)
        if token is None:
            return
        entry = "ctrl" if token.startswith("ctrl") else "alt" if token.startswith("alt") else "shift" if token.startswith("shift") else token
        with self._lock:
            self._pressed.discard(entry)
        self._check()
