"""Validate release-specific fallback notices without building a Windows host."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from apps.desktop.windows import inventory


class DesktopNotices(unittest.TestCase):
    def test_repository_notices_are_pinned_to_licence_and_release(self):
        for ref, (licence, _, source) in inventory._UPSTREAM.items():
            with self.subTest(ref=ref):
                url, text = inventory.reviewed_notice(ref, licence, {})
                self.assertEqual(url, source)
                self.assertRegex(url, "/blob/[a-f0-9]{40}/")
                self.assertIn("Copyright", text)
                with self.assertRaises(ValueError):
                    inventory.reviewed_notice(ref, "changed", {})
                with self.assertRaises(ValueError):
                    inventory.reviewed_notice(ref + ".1", licence, {})

    def test_mpl_source_and_full_text_are_required(self):
        with self.assertRaises(ValueError):
            inventory.reviewed_notice("cargo/selectors@0.41.0", "MPL-2.0", {})
        mpl = "Mozilla Public License Version 2.0\nExample text"
        data = {mpl: ["cargo/cssparser@0.38.0 (LICENSE)"]}
        with self.assertRaises(ValueError):
            inventory.reviewed_notice("cargo/selectors@0.41.0", "MPL-2.0", data)
        with patch.object(inventory, "_MPL_HASH", inventory.sha256(mpl.encode()).hexdigest()):
            origin, body = inventory.reviewed_notice("cargo/selectors@0.41.0", "MPL-2.0", data)
            self.assertIn("/selectors/0.41.0/download", origin)
            self.assertEqual(body, mpl)

    def test_author_is_distinct_from_mit_permission_text(self):
        with TemporaryDirectory() as job:
            root = Path(job)
            desktop = root / "apps" / "desktop"
            (root / "LICENSE").write_bytes((inventory.DESKTOP.parents[1] / "LICENSE").read_bytes())
            with patch.object(inventory, "DESKTOP", desktop):
                for ref in inventory._MIT_PACKAGES:
                    name, version = ref[4:].split("@")
                    package = desktop / "node_modules" / name / "package.json"
                    package.parent.mkdir(parents=True)
                    meta = {"name": name, "author": "Rich Harris", "version": version, "license": "MIT"}
                    package.write_text(json.dumps(meta), encoding="utf-8")
                    url, text = inventory.reviewed_notice(ref, "MIT", {})
                    self.assertTrue(url.endswith("/" + version))
                    self.assertIn("Rich Harris", text)
                    self.assertIn("Permission is hereby granted", text)
                    self.assertNotIn("Ahmet Rida", text)
                    package.write_text(json.dumps(dict(meta, author="Different")), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        inventory.reviewed_notice(ref, "MIT", {})
