"""Base provider contract + shared error type."""
from __future__ import annotations

import io
import wave
from typing import Any, Dict, Optional


class ProviderError(Exception):
    """Raised by adapters. ``kind`` drives the user-facing message.

    kind: timeout | connection | auth | rate | server | other
    """

    def __init__(self, kind: str, message: str, status: Optional[int] = None):
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.status = status


class BaseProvider:
    type = "base"

    def __init__(self, cfg: Dict[str, Any], api_key: Optional[str] = None):
        self.cfg = cfg
        self.api_key = api_key

    @property
    def id(self) -> str:
        return str(self.cfg.get("id", ""))

    @property
    def name(self) -> str:
        return str(self.cfg.get("name", self.id))

    def transcribe(self, wav: bytes, model: str, language: str, timeout: Any = 30) -> str:
        raise NotImplementedError

    def stream(self, model_cfg: Dict[str, Any], language: str):
        """Return a StreamingSession when streaming is enabled for the model."""
        if not model_cfg or not model_cfg.get("streaming"):
            return None
        url = str(model_cfg.get("stream_url") or self.cfg.get("stream_url") or "").strip()
        if not url:
            return None

        from goftarnegar.core.streaming import StreamingSession

        return StreamingSession(
            url=url,
            api_key=self.api_key,
            model=str(model_cfg.get("id", "")),
            language=language,
        )

    # Used by the settings "Test connection" button.
    def test_connection(self, model: str, language: str, timeout: int = 15) -> str:
        return self.transcribe(_silence_wav(0.35), model, language, timeout=timeout)


def _silence_wav(seconds: float, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * int(sample_rate * seconds))
    return buf.getvalue()
