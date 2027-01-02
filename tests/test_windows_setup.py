"""Exercise the package safeguards without installing anything on the test host."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from apps.desktop.windows import installer, inventory, portable
from apps.desktop.worker.build_worker import windows_system_files


class WindowsSetup(unittest.TestCase):
    def setUp(self):
        job = TemporaryDirectory()
        self.addCleanup(job.cleanup)
        self.work = Path(job.name)
        self.payload = self.work / "payload"
        for path in ("Meridian.exe", "resources/worker/.meridian-worker",
                     "documents/01-terms.txt", *installer.PAPERS):
            file = self.payload / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(path, encoding="ascii")
        self.setup = self.work / installer.SETUP
        self.setup.write_bytes(b"example setup")

    def test_explicit_installer_and_uninstaller_paths(self):
        installer.instructions(self.work)
        add = (self.work / "install-files.nsh").read_text()
        remove = (self.work / "remove-files.nsh").read_text()
        folders = (self.work / "remove-folders.nsh").read_text().splitlines()
        guard = (self.work / "check-folders.nsh").read_text().splitlines()
        for file in portable.files(self.payload):
            path = "\\".join(file.relative_to(self.payload).parts)
            self.assertIn(f'File "payload\\{path}"', add)
            if path != "Meridian.exe":
                self.assertIn(f'Delete "$INSTDIR\\{path}"', remove)
        self.assertNotIn("*", remove)
        self.assertEqual(len(folders), len(guard))
        self.assertLess(folders.index('RMDir "$INSTDIR\\resources\\worker"'),
                        folders.index('RMDir "$INSTDIR\\resources"'))
        script = (self.work / "setup.nsi").read_text()
        self.assertIn("RequestExecutionLevel user", script)
        self.assertNotIn("RMDir /r", script)
        self.assertNotIn("WriteRegStr HKLM", script)

    def test_prevent_installer_instructions_from_filenames(self):
        for name in ("extra$0.txt", "Uninstall.exe", "test;result.txt"):
            with self.subTest(name=name):
                f = self.payload / name
                f.write_text("data")
                with self.assertRaises(ValueError):
                    installer.instructions(self.work)
                f.unlink()

    def test_webview_loader_has_its_own_reviewed_notices(self):
        with self.assertRaisesRegex(ValueError, "WebView2"):
            inventory.loader_notices([])
        packages = [{"name": "webview2-com-sys", "manifest_path": str(self.work / "Cargo.toml")}]
        lib = self.work / "x64/WebView2LoaderStatic.lib"
        lib.parent.mkdir()
        lib.write_bytes(b"example library")
        with self.assertRaisesRegex(ValueError, "Microsoft SDK"):
            inventory.loader_notices(packages)
        with patch.object(inventory, "_LOADER_SHA256", sha256(lib.read_bytes()).hexdigest()):
            licence, notices = inventory.loader_notices(packages)
            self.assertIn("Copyright (C) Microsoft Corporation", licence.read_text())
            self.assertIn("NOTICES AND INFORMATION", notices.read_text())
            with patch.dict(inventory._LOADER_NOTICES, {licence.name: "changed"}):
                with self.assertRaisesRegex(ValueError, "changed WebView2"):
                    inventory.loader_notices(packages)

    @patch.object(inventory.platform, "python_version", return_value="3.14.11")
    @patch.object(inventory.ssl, "OPENSSL_VERSION", "OpenSSL 3.5.10 1 Dec 2026")
    @patch.object(inventory.sqlite3, "sqlite_version", "3.50.4")
    def test_runtime_list_is_case_insensitive_and_closed(self, python_version):
        remove = ["api-ms-win-test.dll", "VCRUNTIME140_1.DLL", "VCRUNTIME140.dll", "ucrtbase.dll"]
        wanted = ["python314.dll", "libcrypto-3.dll", "libssl-3.dll", "sqlite3.dll", "libffi-8.dll"]
        self.assertEqual(windows_system_files("", remove + wanted), set(remove))
        for file in wanted:
            (self.payload / file).touch()
        licence = self.work / "licence"
        terms = (installer.WINDOWS / "notices/python-windows-conditions.txt").read_text()
        licence.write_text(terms + "libffi - Copyright\n")
        self.assertTrue(inventory.check_runtime(self.payload, licence).is_file())
        with patch.object(inventory.ssl, "OPENSSL_VERSION", "OpenSSL 3.0.16 11 Feb 2025"):
            with self.assertRaisesRegex(ValueError, "versions"):
                inventory.check_runtime(self.payload, licence)
        python_version.return_value = "3.12.10"
        with self.assertRaisesRegex(ValueError, "versions"):
            inventory.check_runtime(self.payload, licence)
        python_version.return_value = "3.14.11"
        licence.write_text("Changed")
        with self.assertRaisesRegex(ValueError, "conditions"):
            inventory.check_runtime(self.payload, licence)
        (self.payload / remove[0]).touch()
        with self.assertRaisesRegex(ValueError, "inventory"):
            inventory.check_runtime(self.payload, licence)

    def test_source_notice_requires_the_locked_archive(self):
        components = [{"bom-ref": "cargo/selectors@0.41.0", "name": "selectors",
                       "version": "0.41.0", "licenses": [{"license": {"name": "MPL-2.0"}}]}]
        lock = inventory.DESKTOP / "src-tauri/Cargo.lock"
        text = inventory.source_locations(components, lock)
        self.assertIn("https://static.crates.io/crates/selectors/selectors-0.41.0.crate", text)
        self.assertRegex(text, r"SHA-256 [a-f0-9]{64}")
        components[0]["version"] = "changed"
        with self.assertRaisesRegex(ValueError, "checksum"):
            inventory.source_locations(components, lock)

    def test_review_rejects_drift_and_has_no_binaries(self):
        zip_path = self.work / installer.NAME
        review = self.work / installer.REVIEW
        def archive(host, terms):
            with ZipFile(zip_path, "w") as z:
                z.writestr("Meridian.exe", host)
                z.writestr("documents/01-terms.txt", terms)
                for name in installer.PAPERS:
                    z.writestr(name, "test")
        archive("Meridian.exe", "documents/01-terms.txt")
        with self.assertRaisesRegex(ValueError, "distinct"):
            installer.review_archive(review, self.payload, self.setup, zip_path)
        archive("validation host", "different")
        with self.assertRaisesRegex(ValueError, "different documents"):
            installer.review_archive(self.work / "bad.zip", self.payload, self.setup, zip_path)
        archive("validation host", "documents/01-terms.txt")
        installer.review_archive(self.work / "ok.zip", self.payload, self.setup, zip_path)
        with ZipFile(self.work / "ok.zip") as z:
            self.assertFalse(any(p.endswith((".exe", ".dll")) for p in z.namelist()))
            self.assertIn(sha256(self.setup.read_bytes()).hexdigest().encode(), z.read("ARTIFACTS.sha256"))

    def test_new_or_modified_documents_require_review(self):
        documents = self.payload / "documents"
        for i in range(2, 9):
            (documents / f"0{i}.txt").write_text(str(i))
        (self.work / "windows").mkdir()
        (self.work / "windows/document-hashes.txt").write_text(portable.checksums(documents))
        with patch.object(portable, "DESKTOP", self.work):
            portable.review_documents(documents)
            (documents / "02.txt").write_text("correction")
            with self.assertRaisesRegex(ValueError, "Offline documents changed"):
                portable.review_documents(documents)
