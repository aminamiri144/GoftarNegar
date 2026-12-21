"""Durable queue of recordings that failed to transcribe.

Why this exists
---------------
Earlier the app kept only the *last* failed WAV in memory. Recording again (or
restarting the app) silently discarded it, so a long clip could be lost for
good. This module writes failed WAVs + metadata to disk under
``%APPDATA%\\GoftarNegar\\pending`` so the exact same audio can be retried
without re-recording, even after a restart.

Privacy: audio is personal data. Files live in the user's profile, are deleted
the moment a transcription succeeds, and are pruned by age automatically.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from goftarnegar import config

PENDING_DIR = config.APP_DIR / "pending"
_MAX_AGE_HOURS = 72


def _ensure() -> None:
    PENDING_DIR.mkdir(parents=True, exist_ok=True)


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)


def _meta_path(item_id: str) -> Path:
    return PENDING_DIR / "{}.json".format(item_id)


def _wav_path(item_id: str) -> Path:
    return PENDING_DIR / "{}.wav".format(item_id)


def add(
    wav: bytes,
    duration: float,
    target_hwnd: int = 0,
    provider: str = "",
    model: str = "",
    error: str = "",
) -> str:
    """Persist a failed recording and return its id. Never raises."""
    try:
        _ensure()
        item_id = "{}-{}".format(time.strftime("%Y%m%d-%H%M%S"), uuid.uuid4().hex[:8])
        _atomic_write(_wav_path(item_id), wav)
        meta = {
            "id": item_id,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "duration": round(float(duration or 0.0), 2),
            "target_hwnd": int(target_hwnd or 0),
            "provider": provider,
            "model": model,
            "tries": 1,
            "last_error": error,
            "size": len(wav),
        }
        _atomic_write(_meta_path(item_id), json.dumps(meta, ensure_ascii=False, indent=2).encode("utf-8"))
        return item_id
    except Exception:
        return ""


def list_items() -> List[Dict[str, Any]]:
    """Return metadata for all pending items, newest first, pruning stale/broken ones."""
    _ensure()
    items: List[Dict[str, Any]] = []
    cutoff = time.time() - _MAX_AGE_HOURS * 3600
    try:
        metas = list(PENDING_DIR.glob("*.json"))
    except OSError:
        return []
    for meta_file in metas:
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        item_id = str(meta.get("id", ""))
        wav = _wav_path(item_id)
        if not item_id or not wav.is_file():
            _safe_unlink(meta_file)
            continue
        try:
            if wav.stat().st_mtime < cutoff:
                remove(item_id)
                continue
        except OSError:
            pass
        items.append(meta)
    items.sort(key=lambda m: str(m.get("ts", "")), reverse=True)
    return items


def load_wav(item_id: str) -> Optional[bytes]:
    try:
        return _wav_path(item_id).read_bytes()
    except OSError:
        return None


def mark_attempt(item_id: str, error: str) -> None:
    meta_file = _meta_path(item_id)
    try:
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    meta["tries"] = int(meta.get("tries", 1)) + 1
    meta["last_error"] = error
    meta["last_try"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    try:
        _atomic_write(meta_file, json.dumps(meta, ensure_ascii=False, indent=2).encode("utf-8"))
    except OSError:
        pass


def remove(item_id: str) -> None:
    _safe_unlink(_meta_path(item_id))
    _safe_unlink(_wav_path(item_id))


def clear_all() -> int:
    n = 0
    for meta in list_items():
        remove(str(meta.get("id", "")))
        n += 1
    return n


def count() -> int:
    return len(list_items())


def _safe_unlink(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass
