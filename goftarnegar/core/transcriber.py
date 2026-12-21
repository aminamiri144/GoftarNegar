"""High-level transcription: pick active provider, retry, friendly errors.

The transcriber only performs the network call. Persisting a failed recording
so it can be retried later is the job of ``pending`` / ``main`` — that keeps a
single failed clip from being overwritten by the next recording.
"""
from __future__ import annotations

import time
from typing import Any, Dict, Tuple

from goftarnegar.providers.base import ProviderError
from goftarnegar.providers.registry import get_active
from goftarnegar import i18n


class TranscribeError(Exception):
    def __init__(self, message: str, kind: str = "other"):
        super().__init__(message)
        self.message = message
        self.kind = kind


_FRIENDLY = {
    "timeout": "trans_error_timeout",
    "connection": "trans_error_connection",
    "auth": "trans_error_auth",
    "rate": "trans_error_rate",
    "server": "trans_error_server",
}


def friendly_error(err: ProviderError) -> str:
    key = _FRIENDLY.get(err.kind)
    if key:
        return i18n.t(key)
    return i18n.t("trans_error_prefix") + (err.message or i18n.t("trans_error_unknown"))


def _timeouts(settings: Dict[str, Any]) -> Tuple[float, float]:
    try:
        connect = float(settings.get("connect_timeout_seconds", 10) or 10)
    except (TypeError, ValueError):
        connect = 10.0
    try:
        read = float(settings.get("read_timeout_seconds", 120) or 120)
    except (TypeError, ValueError):
        read = 120.0
    return max(3.0, connect), max(15.0, read)


class Transcriber:
    def transcribe(
        self,
        wav: bytes,
        settings: Dict[str, Any],
        providers_doc: Dict[str, Any],
        allow_retry: bool = True,
    ) -> str:
        provider, model_cfg = get_active(settings, providers_doc)
        if provider is None or model_cfg is None:
            raise TranscribeError(i18n.t("trans_error_no_provider"), "config")

        model_id = str(model_cfg.get("id", ""))
        language = str(settings.get("language", "") or "")
        timeout = _timeouts(settings)
        attempts = 2 if allow_retry else 1

        for attempt in range(attempts):
            try:
                text = provider.transcribe(wav, model_id, language, timeout=timeout)
                if not text:
                    raise TranscribeError(i18n.t("trans_error_empty"), "empty")
                return text
            except ProviderError as err:
                retryable = err.kind in ("timeout", "server", "connection")
                if retryable and attempt < attempts - 1:
                    time.sleep(0.6)
                    continue
                raise TranscribeError(friendly_error(err), err.kind)
            except TranscribeError:
                raise
            except Exception as exc:  # defensive: never crash the worker thread
                raise TranscribeError(i18n.t("trans_error_unexpected", exc), "other")

        raise TranscribeError(i18n.t("trans_error_unknown_kind"), "other")

    def make_stream(self, settings: Dict[str, Any], providers_doc: Dict[str, Any]):
        """Return a StreamingSession if the active model supports live streaming."""
        provider, model_cfg = get_active(settings, providers_doc)
        if provider is None or model_cfg is None:
            return None
        return provider.stream(model_cfg, str(settings.get("language", "") or ""))
