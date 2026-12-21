"""UI smoke tests: build every page/state and verify key contract behavior."""
from __future__ import annotations

import copy
import sys
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from goftarnegar import config, i18n
from goftarnegar.ui.floating_bar import FloatingBar
from goftarnegar.ui.settings_ui import SettingsWindow
from goftarnegar.ui.wizard import WizardWindow


class DummyApp:
    def __init__(self):
        self.settings = copy.deepcopy(config.DEFAULT_SETTINGS)
        self.settings.update(
            {
                "active_provider": "hormouz",
                "active_model": "model-a",
                "onboarded": True,
            }
        )
        self.providers_doc = {
            "providers": [
                {
                    "id": "hormouz",
                    "name": "Hormouz",
                    "type": "custom_http",
                    "url": "https://example.com/v1/audio/transcriptions",
                    "auth_header": "Authorization",
                    "auth_prefix": "Bearer ",
                    "file_field": "file",
                    "text_path": "text",
                    "models": [{"id": "model-a", "name": "Model A", "streaming": False, "stream_url": ""}],
                },
                {
                    "id": "openai",
                    "name": "OpenAI",
                    "type": "openai_compat",
                    "base_url": "https://api.openai.com/v1",
                    "models": [{"id": "whisper-1", "name": "whisper-1", "streaming": False, "stream_url": ""}],
                },
            ]
        }
        self.wizard_opened = False

    def apply_settings_and_providers(self, settings, providers):
        self.settings = settings
        self.providers_doc = providers

    def open_wizard(self):
        self.wizard_opened = True


class UiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        i18n.set_language("fa")
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def test_settings_pages_and_language_switch(self):
        app = DummyApp()
        sw = SettingsWindow(app, self.root)
        try:
            for page in ("record", "provider", "history", "help"):
                sw._show_page(page)
                self.root.update()
                self.assertTrue(sw._pages[page].winfo_ismapped(), page)
            # Provider panel loaded both providers and shows type-aware fields.
            sw._show_page("provider")
            self.root.update()
            panel = sw._provider_panel
            self.assertEqual(set(panel.prov_tree.get_children()), {"hormouz", "openai"})
            panel.prov_tree.selection_set("hormouz")
            panel._load_provider_form()
            self.root.update()
            self.assertEqual(panel.p_vars["type"].get(), "custom_http")
            self.assertTrue(panel._p_http_box.winfo_ismapped())
            self.assertFalse(panel._p_openai_box.winfo_ismapped())
            self.assertEqual(panel.model_tree.get_children(), ("model-a",))
            # RTL prov tree anchors + help panels exist on every page.
            sw._on_ui_language_changed("en")
            self.root.update()
            self.assertEqual(sw._built_lang, "en")
            sw._on_ui_language_changed("fa")
            self.root.update()
            self.assertEqual(sw._built_lang, "fa")
        finally:
            sw._close()
            self.root.update()

    def test_help_controls_present_on_every_page(self):
        app = DummyApp()
        sw = SettingsWindow(app, self.root)
        try:
            def find_help(widget):
                found = 0
                for c in widget.winfo_children():
                    if c.__class__.__name__ == "HelpPanel":
                        found += 1
                    found += find_help(c)
                return found

            for page in ("record", "provider", "history"):
                self.assertGreaterEqual(find_help(sw._pages[page]), 1, page)
        finally:
            sw._close()
            self.root.update()

    def test_wizard_steps_and_upsert(self):
        app = DummyApp()
        wz = WizardWindow(app, self.root)
        try:
            self.assertEqual(len(wz._frames), 4)
            for i in range(4):
                wz._show_step(i)
                self.root.update()
                visible = [j for j, f in enumerate(wz._frames) if f.winfo_ismapped()]
                self.assertEqual(visible, [i])
            wz.v_name.set("Hormouz")
            wz.v_url.set("https://example.com/v1")
            wz.v_model.set("model-b")
            wz._show_step(3)
            cfg = wz._build_docs()
            self.assertIsNotNone(cfg)
            merged = wz._merge_providers(cfg)
            ids = [p["id"] for p in merged["providers"]]
            self.assertIn("openai", ids)  # existing provider preserved
            self.assertIn("hormouz", ids)  # existing merged, not duplicated
            self.assertEqual(len(ids), 2)
        finally:
            wz._close()
            self.root.update()

    def test_floating_bar_states_and_no_transcript(self):
        bar = FloatingBar(self.root, on_retry=lambda: None)
        try:
            bar.show_recording()
            self.root.update()
            self.assertEqual(bar._state, "recording")
            bar.update_wave([0.05, 0.4, 0.8, 0.2])
            self.root.update()
            bar._draw_meter()
            items = bar.canvas.find_all()
            self.assertEqual([bar.canvas.type(i) for i in items], ["line"])
            bar.show_partial("SECRET-TRANSCRIPT-TEXT")
            self.assertNotIn("SECRET-TRANSCRIPT-TEXT", str(bar.status_label.cget("text")))
            bar.show_processing()
            self.root.update()
            self.assertEqual(bar._state, "processing")
            bar.show_success("OK")
            self.root.update()
            self.assertIn("OK", str(bar.status_label.cget("text")))
            bar.show_error("boom", show_retry=True)
            self.root.update()
            self.assertEqual(bar._state, "error")
            self.assertTrue(bar.actions.winfo_ismapped())
            bar.set_pending_count(2)
            self.assertIn(i18n.digits("2"), str(bar.pending_label.cget("text")))
            bar.hide()
        finally:
            try:
                bar.hide()
            except Exception:
                pass

    def test_history_entry_rendering(self):
        app = DummyApp()
        sw = SettingsWindow(app, self.root)
        try:
            sw._history_entries = [
                {
                    "ts": "2026-12-21T10:20:30",
                    "text": "سلام این یک متن آزمایشی است",
                    "provider": "hormouz",
                    "model": "model-a",
                    "duration": 2.5,
                }
            ]
            sw.hist_tree.insert("", "end", iid="0", values=("x", "y", "z"))
            sw.hist_tree.selection_set("0")
            sw._on_history_select()
            self.assertEqual(sw._history_text, "سلام این یک متن آزمایشی است")
            self.assertIn("hormouz / model-a", str(sw._hist_meta.cget("text")))
            preview = sw._make_preview(sw._history_text, 20)
            sw._selected_preview = preview
            with patch("goftarnegar.ui.settings_ui.output.set_clipboard") as copy_mock:
                sw._copy_history_preview()
                copy_mock.assert_called_once_with(preview)
        finally:
            sw._close()
            self.root.update()

    def test_update_card_and_not_configured_message(self):
        app = DummyApp()
        sw = SettingsWindow(app, self.root)
        old_repo = config.UPDATE_REPO
        try:
            sw._show_page("help")
            self.root.update()
            self.assertTrue(hasattr(sw, "_update_status"))
            config.UPDATE_REPO = ""
            sw._check_update()
            self.root.update()
            self.assertFalse(sw._update_busy)
            self.assertEqual(str(sw._update_status.cget("text")), i18n.t("update_not_configured"))
        finally:
            config.UPDATE_REPO = old_repo
            sw._close()
            self.root.update()


if __name__ == "__main__":
    unittest.main()
