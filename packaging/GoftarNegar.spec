# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build specification for GoftarNegar.

Run from the repository root:
    pyinstaller packaging/GoftarNegar.spec --noconfirm

Output: ``dist/GoftarNegar/GoftarNegar.exe`` (--onedir).
"""
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve().parent  # repository root (SPECPATH = packaging/)

datas = []
binaries = []
hiddenimports = []

# Bundled backends / native data (PortAudio DLL, tray + input backends, etc.).
for pkg in ("sounddevice", "pystray", "pynput", "PIL", "keyring", "websocket", "requests", "pyperclip"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

hiddenimports += [
    "pynput.keyboard._win32",
    "pynput.mouse._win32",
    "pystray._win32",
    "keyring.backends.Windows",
]

# Bundle the app's own assets (Vazirmatn fonts + OFL license, icons).
# At runtime ``goftarnegar.ui.fonts`` reads them from ``sys._MEIPASS/assets``.
datas += [(str(ROOT / "assets"), "assets")]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["numpy", "pandas", "matplotlib", "scipy", "PyQt5", "PySide2", "PySide6"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="GoftarNegar",
    icon=str(ROOT / "assets" / "icons" / "goftar.ico"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="GoftarNegar",
)
