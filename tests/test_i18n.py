"""Translation coverage and use-site checks."""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from goftarnegar import i18n

SOURCE_FILES = [
    "goftarnegar/main.py",
    "goftarnegar/ui/tray.py",
    "goftarnegar/ui/wizard.py",
    "goftarnegar/ui/hotkey_widget.py",
    "goftarnegar/ui/settings_ui.py",
    "goftarnegar/ui/provider_panel.py",
    "goftarnegar/ui/floating_bar.py",
]


class I18nTests(unittest.TestCase):
    def setUp(self):
        i18n.set_language("fa")

    def tearDown(self):
        i18n.set_language("fa")

    def test_parity(self):
        fa = set(i18n._STRINGS["fa"].keys())
        en = set(i18n._STRINGS["en"].keys())
        self.assertEqual(fa - en, set(), "keys missing from English")
        self.assertEqual(en - fa, set(), "keys missing from Persian")

    def test_all_values_non_empty(self):
        for lang in ("fa", "en"):
            for key, value in i18n._STRINGS[lang].items():
                self.assertTrue(str(value).strip(), "empty value: {} / {}".format(lang, key))

    def test_used_keys_exist(self):
        fa = set(i18n._STRINGS["fa"].keys())
        used = set()
        for name in SOURCE_FILES:
            text = (ROOT / name).read_text(encoding="utf-8")
            used.update(re.findall(r'i18n\.t\("([a-zA-Z0-9_]+)"', text))
        self.assertEqual(sorted(k for k in used if k not in fa), [])

    def test_placeholders_match(self):
        fa = i18n._STRINGS["fa"]
        en = i18n._STRINGS["en"]
        for key in fa:
            if key not in en:
                continue
            fa_ph = sorted(re.findall(r"\{[^{}]*\}", str(fa[key])))
            en_ph = sorted(re.findall(r"\{[^{}]*\}", str(en[key])))
            self.assertEqual(fa_ph, en_ph, "placeholder mismatch: " + key)

    def test_switch_language_live(self):
        i18n.set_language("en")
        self.assertEqual(i18n.t("nav_record"), "Recording")
        i18n.set_language("fa")
        self.assertEqual(i18n.t("nav_record"), "ضبط")


if __name__ == "__main__":
    unittest.main()
