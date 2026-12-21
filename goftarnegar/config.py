"""Application configuration + small helpers.

All persistent state lives under %APPDATA%\\GoftarNegar:
  settings.json   - user settings
  providers.json  - provider/model definitions (never contains API keys)
  history.json    - last transcriptions

API keys live in Windows Credential Manager (see providers/registry.py).
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

APP_NAME = "GoftarNegar"
DISPLAY_NAME = "گفتارنگار"
DISPLAY_NAME_EN = "GoftarNegar"
VERSION = "1.2.0"

# GitHub repository used by the in-app updater (format: "owner/repo" or a
# full GitHub URL). Can also be set via the GOFTARNEGAR_UPDATE_REPO env var.
# Leave empty to disable update checks and configure it later.
UPDATE_REPO = os.environ.get("GOFTARNEGAR_UPDATE_REPO", "aminamiri144/GoftarNegar").strip()
APP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / APP_NAME
SETTINGS_PATH = APP_DIR / "settings.json"
PROVIDERS_PATH = APP_DIR / "providers.json"
HISTORY_PATH = APP_DIR / "history.json"
PORT_FILE = Path(tempfile.gettempdir()) / "goftar_negar_port.txt"
AUTOSTART_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_VALUE = "GoftarNegar"

DEFAULT_SETTINGS: Dict[str, Any] = {
    "language": "fa",
    "ui_language": "fa",
    "hotkey": "ctrl+alt+space",
    "settings_hotkey": "ctrl+alt+s",
    "mode": "toggle",              # toggle | ptt
    "send_mode": "after_stop",     # after_stop | live
    "auto_paste": True,
    "paste_target": "cursor",      # cursor | record_start | clipboard
    "start_with_windows": False,
    "max_record_seconds": 120,
    "input_device": None,          # sounddevice index or null for default
    "sounds": True,
    "active_provider": "",
    "active_model": "",
    "onboarded": False,
    # Reliability (failed-upload protection)
    "keep_audio_on_failure": True,
    "auto_retry": True,
    "auto_retry_max": 3,
    "pending_retention_hours": 72,
    "connect_timeout_seconds": 10,
    "read_timeout_seconds": 120,
}

# No hard-coded provider/endpoint: the first-run wizard asks the user. This
# keeps a public release independent of any single private service.
DEFAULT_PROVIDERS: Dict[str, Any] = {"providers": []}

_lock = threading.RLock()


# ---------------------------------------------------------------- json helpers
def ensure_dir() -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)


def _read_json(path: Path, default: Any) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return default
    except (json.JSONDecodeError, OSError):
        return default


def _atomic_write_json(path: Path, data: Any) -> None:
    ensure_dir()
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


# ------------------------------------------------------------------- settings
def _merged_settings(raw: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(DEFAULT_SETTINGS)
    if isinstance(raw, dict):
        merged.update({k: v for k, v in raw.items() if k in DEFAULT_SETTINGS})
    return merged


def load_settings() -> Dict[str, Any]:
    with _lock:
        return _merged_settings(_read_json(SETTINGS_PATH, {}))


def save_settings(settings: Dict[str, Any]) -> None:
    with _lock:
        _atomic_write_json(SETTINGS_PATH, _merged_settings(settings))


# ------------------------------------------------------------------ providers
def load_providers() -> Dict[str, Any]:
    with _lock:
        data = _read_json(PROVIDERS_PATH, None)
        if not isinstance(data, dict) or not isinstance(data.get("providers"), list):
            data = json.loads(json.dumps(DEFAULT_PROVIDERS))
        return data


def save_providers(data: Dict[str, Any]) -> None:
    with _lock:
        _atomic_write_json(PROVIDERS_PATH, data)


def find_provider(providers_doc: Dict[str, Any], provider_id: Optional[str]) -> Optional[Dict[str, Any]]:
    for prov in providers_doc.get("providers", []):
        if prov.get("id") == provider_id:
            return prov
    return None


def find_model(provider: Optional[Dict[str, Any]], model_id: Optional[str]) -> Optional[Dict[str, Any]]:
    if not provider:
        return None
    for model in provider.get("models", []):
        if model.get("id") == model_id:
            return model
    return None


# -------------------------------------------------------------------- history
def append_history(entry: Dict[str, Any], limit: int = 200) -> None:
    with _lock:
        history = _read_json(HISTORY_PATH, [])
        if not isinstance(history, list):
            history = []
        history.insert(0, entry)
        del history[limit:]
        _atomic_write_json(HISTORY_PATH, history)


def load_history() -> List[Dict[str, Any]]:
    with _lock:
        data = _read_json(HISTORY_PATH, [])
        return data if isinstance(data, list) else []


# ------------------------------------------------------------------ autostart
def _autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return '"{}"'.format(sys.executable)
    script = Path(sys.argv[0]).resolve()
    return '"{}" "{}"'.format(sys.executable, script)


def is_autostart_enabled() -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTOSTART_KEY) as key:
            try:
                winreg.QueryValueEx(key, AUTOSTART_VALUE)
                return True
            except FileNotFoundError:
                return False
    except OSError:
        return False


def apply_autostart(enabled: bool) -> None:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTOSTART_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, AUTOSTART_VALUE, 0, winreg.REG_SZ, _autostart_command())
            else:
                try:
                    winreg.DeleteValue(key, AUTOSTART_VALUE)
                except FileNotFoundError:
                    pass
    except OSError:
        pass
