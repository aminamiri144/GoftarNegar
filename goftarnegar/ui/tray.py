"""System tray icon + menu (pystray), Persian labels."""
from __future__ import annotations

import threading
from typing import Any, List

import pystray
from PIL import Image, ImageDraw

from goftarnegar import config
from goftarnegar import i18n
from goftarnegar.core import pending
from goftarnegar.providers.registry import get_active


def _make_icon_image() -> Image.Image:
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # microphone pill on a rounded accent tile
    d.rounded_rectangle((6, 6, 58, 58), radius=16, fill=(59, 91, 219, 255))
    d.rounded_rectangle((26, 15, 38, 39), radius=6, fill=(255, 255, 255, 255))
    d.arc((20, 26, 44, 46), start=0, end=180, fill=(255, 255, 255, 255), width=3)
    d.line((32, 46, 32, 51), fill=(255, 255, 255, 255), width=3)
    d.line((25, 51, 39, 51), fill=(255, 255, 255, 255), width=3)
    return img


def _bind_action(callback, value):
    def action(icon, item):
        callback(value)

    return action


class Tray:
    def __init__(self, app):
        self.app = app
        self.icon = pystray.Icon(config.APP_NAME, _make_icon_image(), i18n.t("app_name"))
        self._thread = None

    def start(self) -> None:
        self._rebuild()
        self._thread = threading.Thread(target=self.icon.run, name="tray", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        try:
            self.icon.stop()
        except Exception:
            pass

    def refresh(self) -> None:
        try:
            self._rebuild()
            try:
                self.icon.title = i18n.t("app_name")
            except Exception:
                pass
            self.icon.update_menu()
        except Exception:
            pass

    # -------------------------------------------------------------- building
    def _rebuild(self) -> None:
        self.icon.menu = pystray.Menu(*self._items())

    def _provider_items(self) -> List[Any]:
        items = []
        providers = self.app.providers_doc.get("providers", [])
        for prov in providers:
            pid = str(prov.get("id", ""))
            name = str(prov.get("name", pid))
            items.append(
                pystray.MenuItem(
                    name,
                    _bind_action(self.app.set_active_provider, pid),
                    checked=(lambda item, _pid=pid: str(self.app.settings.get("active_provider")) == _pid),
                    radio=True,
                )
            )
        if not items:
            items.append(pystray.MenuItem(i18n.t("tray_no_provider"), None, enabled=False))
        return items

    def _model_items(self) -> List[Any]:
        items = []
        provider, model_cfg = get_active(self.app.settings, self.app.providers_doc)
        models = provider.cfg.get("models", []) if provider is not None else []
        active_model = str(model_cfg.get("id")) if model_cfg else None
        for model in models:
            mid = str(model.get("id", ""))
            label = str(model.get("name") or mid)
            items.append(
                pystray.MenuItem(
                    label,
                    _bind_action(self.app.set_active_model, mid),
                    checked=(lambda item, _mid=mid: active_model == _mid),
                    radio=True,
                )
            )
        if not items:
            items.append(pystray.MenuItem(i18n.t("tray_no_model"), None, enabled=False))
        return items

    def _items(self) -> List[Any]:
        n = pending.count()
        retry_label = i18n.t("tray_retry") if not n else i18n.t("tray_retry_n", n)
        return [
            pystray.MenuItem(i18n.t("tray_settings"), lambda icon, item: self.app.request_open_settings(), default=True),
            pystray.MenuItem(i18n.t("tray_help"), lambda icon, item: self.app.request_open_help()),
            pystray.MenuItem(i18n.t("tray_update"), lambda icon, item: self.app.request_open_update()),
            pystray.MenuItem(i18n.t("tray_wizard"), lambda icon, item: self.app.request_open_wizard()),
            pystray.MenuItem(retry_label, lambda icon, item: self.app.request_retry(), enabled=n > 0),
            pystray.MenuItem(
                i18n.t("tray_clear_pending"),
                lambda icon, item: self.app.request_clear_pending(),
                enabled=n > 0,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(i18n.t("tray_provider"), pystray.Menu(*self._provider_items())),
            pystray.MenuItem(i18n.t("tray_model"), pystray.Menu(*self._model_items())),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(i18n.t("tray_quit"), lambda icon, item: self.app.request_quit()),
        ]
