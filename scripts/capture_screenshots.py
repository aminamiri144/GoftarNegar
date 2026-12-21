"""Regenerate documentation screenshots from the live Tkinter UI."""
from __future__ import annotations

import copy
import sys
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from goftarnegar import config, i18n
from goftarnegar.ui.floating_bar import FloatingBar
from goftarnegar.ui.settings_ui import SettingsWindow
from goftarnegar.ui.wizard import WizardWindow

OUT = ROOT / "docs" / "screenshots"


class DemoApp:
    def __init__(self):
        self.settings = copy.deepcopy(config.DEFAULT_SETTINGS)
        self.settings.update(
            {
                "active_provider": "hormouz",
                "active_model": "openai/whisper-large-v3",
                "onboarded": True,
                "hotkey": "ctrl+alt+d",
            }
        )
        self.providers_doc = {
            "providers": [
                {
                    "id": "hormouz",
                    "name": "Hormouz",
                    "type": "custom_http",
                    "url": "https://api.hormouz.net/v1/audio/transcriptions",
                    "auth_header": "Authorization",
                    "auth_prefix": "Bearer ",
                    "file_field": "file",
                    "text_path": "text",
                    "models": [
                        {"id": "openai/whisper-large-v3", "name": "Whisper Large v3", "streaming": False, "stream_url": ""},
                        {"id": "openai/gpt-4o-transcribe", "name": "GPT-4o Transcribe", "streaming": False, "stream_url": ""},
                    ],
                },
                {
                    "id": "openai",
                    "name": "OpenAI",
                    "type": "openai_compat",
                    "base_url": "https://api.openai.com/v1",
                    "models": [
                        {"id": "whisper-1", "name": "whisper-1", "streaming": False, "stream_url": ""}
                    ],
                },
            ]
        }

    def apply_settings_and_providers(self, settings, providers):
        self.settings = settings
        self.providers_doc = providers

    def open_wizard(self):
        pass


def pump(root: tk.Misc, ms: int = 450) -> None:
    end = time.time() + ms / 1000.0
    while time.time() < end:
        try:
            root.update()
        except Exception:
            break
        time.sleep(0.02)


def grab(win: tk.Misc, name: str) -> None:
    from PIL import ImageGrab

    win.update_idletasks()
    win.update()
    x = max(0, int(win.winfo_rootx()))
    y = max(0, int(win.winfo_rooty()))
    w = int(win.winfo_width())
    h = int(win.winfo_height())
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    img.save(path)
    print("saved", path)


def main() -> None:
    i18n.set_language("fa")
    app = DemoApp()

    root = tk.Tk()
    root.withdraw()
    sw = SettingsWindow(app, root)
    sw.win.geometry("1000x700+70+50")
    for key, name in (
        ("record", "settings-record.png"),
        ("provider", "settings-provider.png"),
        ("help", "settings-help.png"),
    ):
        sw._show_page(key)
        sw.win.attributes("-topmost", True)
        sw.win.lift()
        pump(root, 650)
        grab(sw.win, name)
    sw._close()
    pump(root, 150)

    wz = WizardWindow(app, root)
    wz.win.geometry("720x660+80+70")
    wz.win.attributes("-topmost", True)
    wz.win.lift()
    pump(root, 600)
    grab(wz.win, "wizard.png")
    wz._close()
    pump(root, 150)

    bar = FloatingBar(root, on_retry=lambda: None)
    bar.show_recording()
    bar.win.attributes("-topmost", True)
    for i in range(8):
        bar.update_wave([0.08, 0.22, 0.45, 0.75, 0.55, 0.25, 0.12, 0.05])
        pump(root, 110)
    grab(bar.win, "floating-bar.png")
    bar.hide()
    pump(root, 100)
    root.destroy()


if __name__ == "__main__":
    main()
