"""Updater unit tests (no real network access)."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from goftarnegar.core import updater


class FakeResponse:
    def __init__(self, status=200, data=None, content=b"", headers=None):
        self.status_code = status
        self._data = data
        self._content = content
        self.headers = headers if headers is not None else {"Content-Length": str(len(content))}

    def json(self):
        if self._data is None:
            raise ValueError("no json")
        return self._data

    def iter_content(self, chunk_size=65536):
        for i in range(0, len(self._content), chunk_size):
            yield self._content[i : i + chunk_size]

    def close(self):
        pass


class UpdaterTests(unittest.TestCase):
    def test_normalize_repo(self):
        self.assertEqual(updater.normalize_repo("owner/repo"), "owner/repo")
        self.assertEqual(updater.normalize_repo("https://github.com/owner/repo/"), "owner/repo")
        self.assertEqual(updater.normalize_repo("https://github.com/owner/repo.git"), "owner/repo")
        with self.assertRaises(updater.UpdateError) as ctx:
            updater.normalize_repo("")
        self.assertEqual(ctx.exception.kind, "repo_missing")
        with self.assertRaises(updater.UpdateError) as ctx:
            updater.normalize_repo("not a repo")
        self.assertEqual(ctx.exception.kind, "repo_invalid")

    def test_version_compare(self):
        self.assertEqual(updater.parse_version("v1.2.3"), (1, 2, 3))
        self.assertTrue(updater.is_newer("v1.2.0", "1.1.9"))
        self.assertTrue(updater.is_newer("1.10.0", "1.2.0"))
        self.assertFalse(updater.is_newer("v1.2.0", "1.2.0"))
        self.assertFalse(updater.is_newer("v1.1.9", "1.2.0"))
        self.assertFalse(updater.is_newer("not-a-version", "1.0.0"))

    @mock.patch("goftarnegar.core.updater.requests.get")
    def test_check_latest_available_and_asset_selection(self, mocked_get):
        payload = {
            "tag_name": "v1.3.0",
            "html_url": "https://github.com/owner/repo/releases/tag/v1.3.0",
            "body": "Changes in this release",
            "assets": [
                {"name": "GoftarNegar-Portable.zip", "browser_download_url": "https://github.com/x/portable.zip"},
                {"name": "GoftarNegar-Setup.exe", "browser_download_url": "https://github.com/x/GoftarNegar-Setup.exe", "size": 1234},
            ],
        }
        mocked_get.return_value = FakeResponse(200, data=payload)
        release, available = updater.check_latest("owner/repo", "1.2.0")
        self.assertTrue(available)
        self.assertEqual(release.tag, "v1.3.0")
        self.assertEqual(release.asset_name, "GoftarNegar-Setup.exe")
        self.assertEqual(release.asset_url, "https://github.com/x/GoftarNegar-Setup.exe")
        self.assertEqual(release.notes, "Changes in this release")
        called_url = mocked_get.call_args[0][0]
        self.assertEqual(called_url, "https://api.github.com/repos/owner/repo/releases/latest")

    @mock.patch("goftarnegar.core.updater.requests.get")
    def test_check_latest_same_version(self, mocked_get):
        mocked_get.return_value = FakeResponse(
            200,
            data={
                "tag_name": "v1.2.0",
                "assets": [{"name": "GoftarNegar-Setup.exe", "browser_download_url": "https://github.com/x/setup.exe"}],
            },
        )
        release, available = updater.check_latest("owner/repo", "1.2.0")
        self.assertFalse(available)
        self.assertEqual(release.tag, "v1.2.0")

    @mock.patch("goftarnegar.core.updater.requests.get")
    def test_check_latest_errors(self, mocked_get):
        mocked_get.return_value = FakeResponse(404)
        with self.assertRaises(updater.UpdateError) as ctx:
            updater.check_latest("owner/repo", "1.0.0")
        self.assertEqual(ctx.exception.kind, "not_found")

        mocked_get.return_value = FakeResponse(403)
        with self.assertRaises(updater.UpdateError) as ctx:
            updater.check_latest("owner/repo", "1.0.0")
        self.assertEqual(ctx.exception.kind, "rate_limit")

        mocked_get.return_value = FakeResponse(200, data=None)
        with self.assertRaises(updater.UpdateError) as ctx:
            updater.check_latest("owner/repo", "1.0.0")
        self.assertEqual(ctx.exception.kind, "invalid")

        mocked_get.side_effect = updater.requests.Timeout()
        with self.assertRaises(updater.UpdateError) as ctx:
            updater.check_latest("owner/repo", "1.0.0")
        self.assertEqual(ctx.exception.kind, "network")

    @mock.patch("goftarnegar.core.updater.requests.get")
    def test_download_file(self, mocked_get):
        content = b"x" * 150000
        mocked_get.return_value = FakeResponse(200, content=content)
        progress_calls = []
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "sub" / "setup.exe"
            result = updater.download_file(
                "https://github.com/x/setup.exe", dest, progress=lambda d, t: progress_calls.append((d, t))
            )
            self.assertEqual(result, dest)
            self.assertEqual(dest.read_bytes(), content)
            self.assertFalse(dest.with_suffix(dest.suffix + ".part").exists())
            self.assertTrue(progress_calls)
            self.assertEqual(progress_calls[-1], (len(content), len(content)))

    def test_download_rejects_non_https(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(updater.UpdateError) as ctx:
                updater.download_file("http://example.com/x.exe", Path(tmp) / "x.exe")
            self.assertEqual(ctx.exception.kind, "download")

    def test_launch_installer_writes_helper_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            installer = Path(tmp) / "GoftarNegar-Setup-v1.3.0.exe"
            installer.write_bytes(b"MZ")
            with mock.patch("goftarnegar.core.updater.subprocess.Popen") as popen:
                script = updater.launch_installer(
                    installer, new_exe=Path(tmp) / "GoftarNegar.exe", wait_seconds=1
                )
            self.assertTrue(script.exists())
            text = script.read_text(encoding="mbcs", errors="replace")
            self.assertIn("/VERYSILENT", text)
            self.assertIn("tasklist", text)
            self.assertIn("GoftarNegar-Setup-v1.3.0.exe", text)
            self.assertIn("GoftarNegar.exe", text)
            self.assertTrue(popen.called)
            self.assertEqual(popen.call_args[0][0][0], "cmd.exe")

    def test_release_page(self):
        self.assertEqual(
            updater.release_page("https://github.com/owner/repo"),
            "https://github.com/owner/repo/releases",
        )


if __name__ == "__main__":
    unittest.main()
