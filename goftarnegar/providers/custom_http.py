"""Fully configurable HTTP transcription provider.

The user defines: endpoint URL, auth header name + prefix, the multipart file
field name, extra form fields, and the JSON path where the text lives.
"""
from __future__ import annotations

from typing import Any, Dict

import requests

from .base import BaseProvider, ProviderError


def get_by_path(data: Any, path: str) -> Any:
    """Resolve a dotted path like ``result.0.transcript`` against JSON data."""
    if not path:
        return data
    cur = data
    for part in path.split("."):
        if isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return None
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
        if cur is None:
            return None
    return cur


class CustomHTTPProvider(BaseProvider):
    type = "custom_http"

    def _headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {}
        header_name = str(self.cfg.get("auth_header", "")).strip()
        if header_name and self.api_key:
            prefix = str(self.cfg.get("auth_prefix", "Bearer "))
            headers[header_name] = prefix + self.api_key
        return headers

    def _form_fields(self, model: str, language: str) -> Dict[str, str]:
        fields: Dict[str, Any] = {}
        extra = self.cfg.get("extra_fields")
        if isinstance(extra, dict):
            fields.update(extra)
        # Default behaviour: pass model/language unless the user's extra fields
        # already define them.
        if model and "model" not in fields:
            fields["model"] = model
        if language and "language" not in fields:
            fields["language"] = language
        return {k: str(v) for k, v in fields.items()}

    def transcribe(self, wav: bytes, model: str, language: str, timeout: Any = 30) -> str:
        url = str(self.cfg.get("url", "")).strip()
        if not url:
            raise ProviderError("other", "Provider URL is not configured")

        file_field = str(self.cfg.get("file_field", "file") or "file")
        files = {file_field: ("audio.wav", wav, "audio/wav")}
        data = self._form_fields(model, language)

        try:
            resp = requests.post(url, headers=self._headers(), data=data, files=files, timeout=timeout)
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
                "HTTP {}: {}".format(resp.status_code, (resp.text or "").strip()[:300]),
                resp.status_code,
            )

        try:
            payload = resp.json()
        except ValueError:
            raise ProviderError("other", "Invalid JSON in response")

        text = get_by_path(payload, str(self.cfg.get("text_path", "text") or "text"))
        if text is None:
            raise ProviderError("other", "Text not found at configured JSON path")
        if isinstance(text, (int, float)):
            text = str(text)
        if not isinstance(text, str):
            raise ProviderError("other", "Response text is not a string")
        return text.strip()
