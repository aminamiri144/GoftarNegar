"""RTL-friendly hotkey picker: a clear current-shortcut chip, presets and a
click-to-record modal that captures the next key combination.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import List, Optional

from goftarnegar import i18n
from goftarnegar.ui import theme
from goftarnegar.core.hotkey import parse_hotkey, vk_to_token

_MODS = {
    "control_l": "ctrl",
    "control_r": "ctrl",
    "alt_l": "alt",
    "alt_r": "alt",
    "shift_l": "shift",
    "shift_r": "shift",
    "super_l": "win",
    "super_r": "win",
    "win_l": "win",
    "win_r": "win",
}
_SPECIAL = {
    "return": "enter",
    "prior": "pageup",
    "next": "pagedown",
    "backspace": "backspace",
    "tab": "tab",
    "space": "space",
}
_ORDER = ["ctrl", "alt", "shift", "win"]


def format_hotkey(combo: str) -> str:
    mods, key = parse_hotkey(combo)
    labels = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win"}
    ordered = [labels[m] for m in _ORDER if m in mods]
    if key:
        ordered.append(key.upper() if len(key) == 1 else key.capitalize())
    return " + ".join(ordered)


class HotkeyRecorder(tk.Frame):
    PRESETS = [
        "ctrl+alt+space",
        "ctrl+shift+space",
        "alt+space",
        "ctrl+alt+r",
        "ctrl+alt+d",
        "f8",
        "f9",
    ]

    def __init__(self, master, value: str = "ctrl+alt+space", **kw):
        super().__init__(master, bg=theme.C.SURFACE, **kw)
        self._value = value or ""
        self._capturing = False

        self.display = tk.Label(
            self,
            text=format_hotkey(self._value),
            bg=theme.C.ACCENT_SOFT,
            fg=theme.C.ACCENT,
            font=theme.f(10, "bold"),
            anchor=theme.text_anchor(),
            justify=theme.text_justify(),
            padx=14,
            pady=8,
        )
        self.display.pack(side=theme.lead_side(), fill="x", expand=True, padx=theme.after_pad(8))

        self.record_btn = theme.GhostButton(self, text=i18n.t("hk_capture"), command=self.start_capture)
        self.record_btn.pack(side=theme.trail_side())

        self.combo = ttk.Combobox(
            self, values=[format_hotkey(p) for p in self.PRESETS], state="readonly", width=18
        )
        self.combo.pack(side=theme.trail_side(), padx=theme.before_pad(8))
        self.combo.bind("<<ComboboxSelected>>", self._on_preset)
        self._sync_combo()

    # ------------------------------------------------------------- public API
    def get(self) -> str:
        return self._value

    def set(self, value: str) -> None:
        self._value = value or ""
        self.display.configure(text=format_hotkey(self._value) or "—")
        self._sync_combo()

    # -------------------------------------------------------------- internals
    def _sync_combo(self) -> None:
        try:
            self.combo.set(format_hotkey(self._value) if self._value else "")
        except Exception:
            pass

    def _on_preset(self, _event=None) -> None:
        for preset in self.PRESETS:
            if format_hotkey(preset) == self.combo.get():
                self.set(preset)
                return

    def start_capture(self) -> None:
        if self._capturing:
            return
        self._capturing = True
        CaptureDialog(self.winfo_toplevel(), on_done=self._captured)

    def _captured(self, combo: Optional[str]) -> None:
        self._capturing = False
        if combo:
            self.set(combo)


class CaptureDialog(tk.Toplevel):
    """Small centered modal that listens for the next key combination."""

    def __init__(self, master, on_done):
        super().__init__(master)
        self._on_done = on_done
        self._mods: List[str] = []
        self._result: Optional[str] = None

        self.overrideredirect(True)
        self.configure(
            bg=theme.C.SURFACE,
            highlightbackground=theme.C.ACCENT,
            highlightthickness=2,
        )
        self.attributes("-topmost", True)
        self.transient(master)

        wrap = tk.Frame(self, bg=theme.C.SURFACE, padx=30, pady=24)
        wrap.pack(fill="both", expand=True)
        tk.Label(
            wrap,
            text=i18n.t("hk_press_combo"),
            bg=theme.C.SURFACE,
            fg=theme.C.TEXT,
            font=theme.f(12, "bold"),
            anchor=theme.text_anchor(),
            justify=theme.text_justify(),
        ).pack(fill="x")
        self._preview = tk.Label(
            wrap,
            text="…",
            bg=theme.C.ACCENT_SOFT,
            fg=theme.C.ACCENT,
            font=theme.f(15, "bold"),
            anchor="center",
            justify="center",
            padx=18,
            pady=12,
        )
        self._preview.pack(fill="x", pady=(12, 10))
        tk.Label(
            wrap,
            text=i18n.t("hk_cancel_hint"),
            bg=theme.C.SURFACE,
            fg=theme.C.MUTED,
            font=theme.f(9),
            anchor=theme.text_anchor(),
            justify=theme.text_justify(),
        ).pack(fill="x")

        self._center(master)
        self.bind("<KeyPress>", self._on_press)
        self.bind("<KeyRelease>", self._on_release)
        self.bind("<Escape>", lambda _e: self._finish(None))
        self.protocol("WM_DELETE_WINDOW", lambda: self._finish(None))
        self.after(10, lambda: self.focus_force())
        try:
            self.grab_set()
        except Exception:
            pass

    def _center(self, master) -> None:
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        try:
            mx, my = master.winfo_rootx(), master.winfo_rooty()
            mw, mh = master.winfo_width(), master.winfo_height()
            x, y = mx + (mw - w) // 2, my + (mh - h) // 2
        except Exception:
            x = (self.winfo_screenwidth() - w) // 2
            y = (self.winfo_screenheight() - h) // 2
        self.geometry("+{}+{}".format(max(0, x), max(0, y)))

    def _update_preview(self, extra: Optional[str] = None) -> None:
        parts = [m.capitalize() for m in _ORDER if m in self._mods]
        if extra:
            parts.append(extra.upper() if len(extra) == 1 else extra.capitalize())
        self._preview.configure(text=" + ".join(parts) if parts else "…")

    def _on_press(self, event) -> None:
        ks = str(event.keysym).lower()
        if ks == "escape":
            self._finish(None)
            return
        if ks in _MODS:
            mod = _MODS[ks]
            if mod not in self._mods:
                self._mods.append(mod)
            self._update_preview()
            return
        # Prefer the physical key code so a Persian layout still records the
        # intended Latin key (e.g. the physical "K" key stores "k").
        key = None
        try:
            key = vk_to_token(int(event.keycode))
        except (TypeError, ValueError):
            key = None
        if not key:
            ch = str(getattr(event, "char", "") or "")
            if len(ch) == 1 and ch.isascii() and ch.isalnum():
                key = ch.lower()
        if not key:
            key = _SPECIAL.get(ks) or (ks if ks not in ("??", "") else None)
        if not key:
            return
        parts = [m for m in _ORDER if m in self._mods]
        parts.append(key)
        self._result = "+".join(parts)
        self._update_preview(key)
        self.after(120, lambda: self._finish(self._result))

    def _on_release(self, event) -> None:
        ks = str(event.keysym).lower()
        if ks in _MODS:
            mod = _MODS[ks]
            if mod in self._mods:
                self._mods.remove(mod)
            self._update_preview()

    def _finish(self, combo: Optional[str]) -> None:
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
        try:
            self._on_done(combo)
        except Exception:
            pass
