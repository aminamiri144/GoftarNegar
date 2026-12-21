"""OpenAI-compatible transcription provider.

POST {base_url}/audio/transcriptions with Bearer auth and a multipart WAV file.
"""
from __future__ import annotations

from typing import Any

import requests

from .base import BaseProvider, ProviderError


def _looks_like_json_error(resp: requests.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                return str(err.get("message") or err.get("code") or "")
            if isinstance(err, str):
                return err
            if isinstance(data.get("message"), str):
                return data["message"]
    except ValueError:
        pass
    return (resp.text or "").strip()[:300]


class OpenAICompatProvider(BaseProvider):
    type = "openai_compat"

    def _endpoint(self) -> str:
        base = str(self.cfg.get("base_url", "")).strip().rstrip("/")
        return base + "/audio/transcriptions"

    def transcribe(self, wav: bytes, model: str, language: str, timeout: Any = 30) -> str:
        headers = {}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key

        data = {"model": model, "response_format": "json"}
        if language:
            data["language"] = language

        files = {"file": ("audio.wav", wav, "audio/wav")}
        url = self._endpoint()
        try:
            resp = requests.post(url, headers=headers, data=data, files=files, timeout=timeout)
        except requests.Timeout:
            raise ProviderError("timeout", "Request timed out")
        except requests.ConnectionError:
            raise ProviderError("connection", "Could not reach the server")
        except requests.RequestException as exc:
            raise ProviderError("other", str(exc))

        if resp.status_code == 401:
            raise ProviderError("auth", "Unauthorized (401)", 401)
        if resp.status_code == 429:
            raise ProviderError("rate", "Rate limited (429)", 429)
        if 500 <= resp.status_code < 600:
            raise ProviderError("server", "Server error ({})".format(resp.status_code), resp.status_code)
        if not resp.ok:
            raise ProviderError(
                "other",
                "HTTP {}: {}".format(resp.status_code, _looks_like_json_error(resp)),
                resp.status_code,
            )

        try:
            payload = resp.json()
        except ValueError:
            raise ProviderError("other", "Invalid JSON in response")

        text = payload.get("text") if isinstance(payload, dict) else None
        if not isinstance(text, str):
            raise ProviderError("other", "Response has no 'text' field")
        return text.strip()
