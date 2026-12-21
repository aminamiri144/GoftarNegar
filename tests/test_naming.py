"""Guard that the legacy product name is fully gone from shipped files."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from goftarnegar import config


BINARY_EXT = {".png", ".ico", ".ttf", ".exe", ".zip", ".pyc", ".wav", ".pdb"}
SKIP_DIRS = {".git", "build", "dist", "Output", "__pycache__", "superpowers", "tests"}
FORBIDDEN = ("speech" + "2text", "speech " + "2 text")


class NamingTests(unittest.TestCase):
    def test_config_uses_new_name(self):
        self.assertEqual(config.APP_NAME, "GoftarNegar")
        self.assertEqual(config.APP_DIR.name, "GoftarNegar")
        self.assertEqual(config.AUTOSTART_VALUE, "GoftarNegar")
        self.assertEqual(config.PORT_FILE.name, "goftar_negar_port.txt")

    def test_registry_service_and_env_prefix(self):
        from goftarnegar.providers import registry

        self.assertEqual(registry.KEYRING_SERVICE, "GoftarNegar")
        self.assertTrue(registry._env_name("my-provider").startswith("GOFTARNEGAR_KEY_"))

    def test_no_legacy_name_in_project_files(self):
        offenders = []
        for path in ROOT.rglob("*"):
            if not path.is_file() or path.suffix.lower() in BINARY_EXT:
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore").lower()
            except OSError:
                continue
            for word in FORBIDDEN:
                if word in text:
                    offenders.append("{} ({})".format(path.relative_to(ROOT), word))
        self.assertEqual(offenders, [])

    def test_old_spec_removed_new_spec_present(self):
        self.assertTrue((ROOT / "packaging" / "GoftarNegar.spec").is_file())
        self.assertFalse((ROOT / ("speech" + "2text.spec")).exists())


if __name__ == "__main__":
    unittest.main()
