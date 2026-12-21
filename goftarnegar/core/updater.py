"""In-app update support backed by GitHub Releases.

The repository is configured in one place: ``config.UPDATE_REPO`` (or the
``GOFTARNEGAR_UPDATE_REPO`` environment variable). Format: ``owner/repo`` or a
full GitHub URL.

Flow for an installed (PyInstaller) build:
  1. check_latest() reads ``/releases/latest`` from GitHub.
  2. download_file() streams the release asset (GoftarNegar-Setup.exe) to temp.
  3. launch_installer() starts a detached helper script that waits for the app
     to exit, runs the installer silently, then relaunches the installed app.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests

API_ROOT = "https://api.github.com/repos/"
RELEASES_URL = "https://github.com/{}/releases"
USER_AGENT = "GoftarNegar-Updater"
HTTP_TIMEOUT = (6, 20)
DOWNLOAD_TIMEOUT = (10, 60)


class UpdateError(Exception):
    def __init__(self, kind: str, detail: str = ""):
        super().__init__(detail or kind)
        self.kind = kind
        self.detail = str(detail or "")


@dataclass
class ReleaseInfo:
    tag: str
    version: str
    html_url: str
    notes: str = ""
    asset_name: str = ""
    asset_url: str = ""
    asset_size: int = 0


def normalize_repo(value: Any) -> str:
    """Accept owner/repo, https://github.com/owner/repo(.git) or trailing /."""
    text = str(value or "").strip()
    if not text:
        raise UpdateError("repo_missing")
    text = text.rstrip("/")
    match = re.match(r"^(?:https?://)?(?:www\.)?github\.com/([^/?#]+)/([^/?#]+)$", text, re.I)
    if match:
        text = "{}/{}".format(match.group(1), match.group(2))
    if text.lower().endswith(".git"):
        text = text[:-4]
    if not re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", text):
        raise UpdateError("repo_invalid")
    return text


def parse_version(value: Any) -> Tuple[int, ...]:
    match = re.search(r"(\d+(?:\.\d+)*)", str(value or ""))
    if not match:
        return ()
    return tuple(int(part) for part in match.group(1).split("."))


def is_newer(remote: Any, current: Any) -> bool:
    remote_parts = parse_version(remote)
    if not remote_parts:
        return False
    current_parts = parse_version(current)
    width = max(len(remote_parts), len(current_parts))
    remote_parts = remote_parts + (0,) * (width - len(remote_parts))
    current_parts = current_parts + (0,) * (width - len(current_parts))
    return remote_parts > current_parts


def _pick_setup_asset(assets: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(assets, list):
        return None
    candidates: List[Dict[str, Any]] = []
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name", "") or "")
        url = str(asset.get("browser_download_url", "") or "").strip()
        if not name or not url.lower().startswith("https://"):
            continue
        low = name.lower()
        if low == "goftarnegar-setup.exe":
            return asset
        if low.endswith("setup.exe"):
            candidates.append(asset)
    if candidates:
        return candidates[0]
    for asset in assets:
        if isinstance(asset, dict):
            name = str(asset.get("name", "") or "").lower()
            url = str(asset.get("browser_download_url", "") or "").strip()
            if name.endswith(".exe") and "setup" in name and url.lower().startswith("https://"):
                return asset
    return None


def check_latest(repo: Any, current_version: str) -> Tuple[ReleaseInfo, bool]:
    """Return (latest release, update_available). Raises UpdateError."""
    full_repo = normalize_repo(repo)
    url = API_ROOT + full_repo + "/releases/latest"
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT}
    try:
        response = requests.get(url, headers=headers, timeout=HTTP_TIMEOUT)
    except requests.Timeout:
        raise UpdateError("network")
    except requests.ConnectionError:
        raise UpdateError("network")
    except requests.RequestException as exc:
        raise UpdateError("network", str(exc))

    status = int(getattr(response, "status_code", 0) or 0)
    if status == 404:
        raise UpdateError("not_found")
    if status in (403, 429):
        raise UpdateError("rate_limit")
    if status >= 400:
        raise UpdateError("http", "HTTP {}".format(status))
    try:
        data = response.json()
    except ValueError:
        raise UpdateError("invalid")
    if not isinstance(data, dict):
        raise UpdateError("invalid")

    tag = str(data.get("tag_name") or data.get("name") or "").strip()
    if not tag:
        raise UpdateError("invalid")
    asset = _pick_setup_asset(data.get("assets"))
    release = ReleaseInfo(
        tag=tag,
        version=tag.lstrip("vV"),
        html_url=str(data.get("html_url") or RELEASES_URL.format(full_repo)),
        notes=str(data.get("body") or ""),
        asset_name=str(asset.get("name", "")) if asset else "",
        asset_url=str(asset.get("browser_download_url", "")) if asset else "",
        asset_size=int(asset.get("size", 0) or 0) if asset else 0,
    )
    return release, is_newer(tag, current_version)


def download_file(
    url: str,
    dest: Path,
    progress: Optional[Callable[[int, int], None]] = None,
    timeout: Any = DOWNLOAD_TIMEOUT,
) -> Path:
    """Stream an https asset to ``dest`` atomically; returns the final path."""
    target = Path(dest)
    if not str(url or "").strip().lower().startswith("https://"):
        raise UpdateError("download", "URL must use https")
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(target.suffix + ".part")
    headers = {"User-Agent": USER_AGENT}
    response = None
    try:
        response = requests.get(
            url, stream=True, timeout=timeout, headers=headers
        )
        status = int(getattr(response, "status_code", 0) or 0)
        if status >= 400:
            raise UpdateError("download", "HTTP {}".format(status))
        try:
            total = int(response.headers.get("Content-Length") or 0)
        except (TypeError, ValueError, AttributeError):
            total = 0
        done = 0
        with open(part, "wb") as fh:
            for chunk in response.iter_content(chunk_size=65536):
                if not chunk:
                    continue
                fh.write(chunk)
                done += len(chunk)
                if progress is not None:
                    try:
                        progress(done, total)
                    except Exception:
                        pass
        if target.exists():
            target.unlink()
        part.replace(target)
        return target
    except UpdateError:
        _safe_unlink(part)
        raise
    except requests.RequestException as exc:
        _safe_unlink(part)
        raise UpdateError("download", str(exc))
    except OSError as exc:
        _safe_unlink(part)
        raise UpdateError("download", str(exc))
    finally:
        try:
            if response is not None:
                response.close()
        except Exception:
            pass


def _safe_unlink(path: Path) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


def release_page(repo: Any) -> str:
    return RELEASES_URL.format(normalize_repo(repo))


def can_self_update() -> bool:
    """True only for a frozen PyInstaller build (source runs open releases)."""
    return bool(getattr(sys, "frozen", False))


def install_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local) / "Programs" / "GoftarNegar"


def installed_exe() -> Path:
    return install_dir() / "GoftarNegar.exe"


def launch_installer(
    installer_path: Path,
    new_exe: Optional[Path] = None,
    wait_seconds: int = 2,
) -> Path:
    """Spawn a detached helper that waits, installs silently and relaunches."""
    installer = Path(installer_path).resolve()
    if not installer.is_file():
        raise FileNotFoundError(str(installer))
    exe = Path(new_exe).resolve() if new_exe else installed_exe()
    script = installer.parent / "install-update.cmd"
    max_tries = max(1, int(wait_seconds) * 5)
    lines = [
        "@echo off",
        "setlocal",
        "set /a tries=0",
        ":wait",
        'tasklist /FI "IMAGENAME eq GoftarNegar.exe" 2>nul | find /I "GoftarNegar.exe" >nul',
        "if errorlevel 1 goto install",
        "if %tries% GEQ {} goto install".format(max_tries),
        "set /a tries+=1",
        "ping 127.0.0.1 -n 2 >nul",
        "goto wait",
        ":install",
        'start "" /wait "{}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART'.format(installer),
        'start "" "{}"'.format(exe),
        'del /f /q "{}" >nul 2>&1'.format(installer),
        'del /f /q "%~f0" >nul 2>&1',
    ]
    try:
        script.write_text("\r\n".join(lines) + "\r\n", encoding="mbcs", errors="replace")
    except Exception:
        script.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
    flags = (
        getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    subprocess.Popen(["cmd.exe", "/c", str(script)], creationflags=flags, close_fds=True)
    return script
