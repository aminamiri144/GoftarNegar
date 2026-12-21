"""Build provider adapters and manage API keys in Windows Credential Manager."""
from __future__ import annotations

import os
from typing import Any, Dict, Optional, Tuple

from .base import BaseProvider
from .custom_http import CustomHTTPProvider
from .openai_compat import OpenAICompatProvider

KEYRING_SERVICE = "GoftarNegar"

_ADAPTERS = {
    "openai_compat": OpenAICompatProvider,
    "custom_http": CustomHTTPProvider,
}


class KeyStoreError(Exception):
    pass


def _env_name(provider_id: str) -> str:
    safe = "".join(c if c.isalnum() else "_" for c in provider_id).upper()
    return "GOFTARNEGAR_KEY_" + safe


def get_api_key(provider_id: str) -> Optional[str]:
    env = os.environ.get(_env_name(provider_id))
    if env:
        return env
    try:
        import keyring

        value = keyring.get_password(KEYRING_SERVICE, provider_id)
        return value or None
    except Exception:
        return None


def set_api_key(provider_id: str, key: str) -> None:
    try:
        import keyring

        if key:
            keyring.set_password(KEYRING_SERVICE, provider_id, key)
        else:
            delete_api_key(provider_id)
    except Exception as exc:  # keyring backend may be unavailable
        raise KeyStoreError(str(exc))


def delete_api_key(provider_id: str) -> None:
    try:
        import keyring

        keyring.delete_password(KEYRING_SERVICE, provider_id)
    except Exception:
        pass


_UNSET = object()


def build_provider(provider_cfg: Dict[str, Any], api_key: Any = _UNSET) -> Optional[BaseProvider]:
    adapter = _ADAPTERS.get(provider_cfg.get("type", "openai_compat"))
    if adapter is None:
        return None
    key = get_api_key(str(provider_cfg.get("id", ""))) if api_key is _UNSET else api_key
    return adapter(provider_cfg, key)


def get_active(
    settings: Dict[str, Any], providers_doc: Dict[str, Any]
) -> Tuple[Optional[BaseProvider], Optional[Dict[str, Any]]]:
    """Return (provider_adapter, model_cfg) for the active selection."""
    from goftarnegar.config import find_model, find_provider

    providers = providers_doc.get("providers", [])
    if not providers:
        return None, None

    pid = settings.get("active_provider")
    provider_cfg = find_provider(providers_doc, pid)
    if provider_cfg is None:
        provider_cfg = providers[0]

    mid = settings.get("active_model")
    model_cfg = find_model(provider_cfg, mid)
    if model_cfg is None and provider_cfg.get("models"):
        model_cfg = provider_cfg["models"][0]

    return build_provider(provider_cfg), model_cfg
