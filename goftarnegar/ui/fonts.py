"""Bundle-safe font loading for the app.

Vazirmatn (SIL Open Font License) ships in ``assets/fonts`` and is registered
for the current process only, so the app never needs fonts installed on the
user's machine. Works both from source and from a PyInstaller bundle.
"""
from __future__ import annotations

import ctypes
import sys
from pathlib import Path
from typing import List, Optional

FR_PRIVATE = 0x10
FR_NOT_ENUM = 0x20
FONT_FAMILY = "Vazirmatn"
_FALLBACKS = ("Vazirmatn", "IRANSansXFaNum", "IRANYekanXFaNum", "Vazir", "Tahoma", "Segoe UI")

_registered = False
_resolved: Optional[str] = None


def assets_dir() -> Path:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / "assets"
    return Path(__file__).resolve().parents[2] / "assets"


def _font_files() -> List[Path]:
    folder = assets_dir() / "fonts"
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.glob("*.ttf") if p.is_file())


def register() -> None:
    """Register bundled TTFs for this process (idempotent)."""
    global _registered
    if _registered:
        return
    _registered = True
    try:
        gdi32 = ctypes.windll.gdi32
    except Exception:
        return
    for path in _font_files():
        try:
            gdi32.AddFontResourceExW(str(path), FR_PRIVATE | FR_NOT_ENUM, 0)
        except Exception:
            pass


def resolve_family(root=None) -> str:
    """Return the first font family that is actually available to Tk."""
    global _resolved
    if _resolved:
        return _resolved
    register()
    available = set()
    try:
        import tkinter.font as tkfont

        available = {name.lower() for name in tkfont.families(root)}
    except Exception:
        available = set()
    if available:
        for name in _FALLBACKS:
            if name.lower() in available:
                _resolved = name
                return _resolved
    _resolved = FONT_FAMILY
    return _resolved
