"""Cross-platform tests for the Windows validation archive. No executable is launched."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "apps/desktop/windows"), *sys.path]):
    from portable import MANIFEST, archive, check_executable, checksums


class PortableTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.stage = self.root / "Build folder"
        worker = self.stage / "resources/worker"
        (worker / "empty folder").mkdir(parents=True)
        (worker / ".meridian-worker").write_bytes(b"marker")
        (worker / "data.bin").write_bytes(b"worker")
        self.host = self.stage / "Meridian.exe"
        self.host.write_bytes(b"MZ" + b"\0" * 58 + (64).to_bytes(4, "little") + b"PE\0\0\x64\x86")
        self.output = self.root / "test.zip"
        self.unpacked = self.root / "Test build"

    def test_round_trip_keeps_the_complete_worker_and_detects_changed_bytes(self):
        archive(self.stage, self.output, self.unpacked)
        expected = (self.unpacked / MANIFEST).read_text(encoding="utf-8")
        self.assertIn("resources/worker/.meridian-worker", expected)
        self.assertTrue((self.unpacked / "resources/worker/empty folder").is_dir())
        self.assertEqual(expected, checksums(self.unpacked))
        (self.unpacked / "Meridian.exe").write_bytes(b"replacement")
        self.assertNotEqual(expected, checksums(self.unpacked))
        with self.assertRaises(FileExistsError):
            archive(self.stage, self.output, self.unpacked)

    def test_rejects_wrong_architectures_and_malformed_headers(self):
        check_executable(self.host)
        original = self.host.read_bytes()
        for data in (original[:-2] + b"\x64\xaa", b"MZ", b"invalid"):
            self.host.write_bytes(data)
            with self.assertRaises(ValueError):
                check_executable(self.host)

    def test_local_build_paths_and_profile_files_do_not_enter_the_archive(self):
        for leaf in ("history.sqlite3", "direct_url.json", "secret.key", "model.gguf", "app.log", ".env"):
            with self.subTest(leaf=leaf):
                path = self.stage / leaf
                path.write_text("private", encoding="utf-8")
                with self.assertRaises(ValueError):
                    archive(self.stage, self.output, self.unpacked)
                self.assertFalse(self.output.exists())
                path.unlink()

    @unittest.skipIf(sys.platform == "win32", "Creating a link may require Windows developer mode")
    def test_rejects_redirected_files_and_folders(self):
        for target in (self.root, self.host):
            link = self.stage / "redirect"
            link.symlink_to(target)
            with self.assertRaises(ValueError):
                checksums(self.stage)
            link.unlink()
