from unittest import TestCase
from unittest.mock import patch

from localinferencelab.catalogue import MODELS
from localinferencelab.core import run
from localinferencelab.library import catalogue, describe_models
from localinferencelab.ollama import installed_models, local_capabilities
from localinferencelab.presets import PRESETS

MACHINE = {"ram_available": None, "gpus": []}


class LibraryTests(TestCase):
    def test_only_the_four_approved_manifests_are_downloadable(self):
        rows = describe_models({}, MACHINE)
        self.assertEqual(len(rows), 16)
        self.assertEqual({row["tag"] for row in rows if row["downloadable"]}, MODELS.keys())
        for tag, model in MODELS.items():
            item = catalogue()[tag]
            self.assertEqual(item["manifest"], model.manifest)
            self.assertEqual(item["download_bytes"], model.download_bytes)
            self.assertEqual(item["weight_bytes"], model.weight_bytes)

    def test_external_or_changed_models_do_not_inherit_fit_or_task_recommendations(self):
        for tag in ("smollm2:135m", "studio/local:latest"):
            entry = {"name": tag, "digest": "a" * 64, "size": 128, "details": {"parent_model": "private"}}
            rows = describe_models({tag: entry}, {"ram_available": 12 * 1024**3, "gpus": []})
            local, = [r for r in rows if r["local"]]
            self.assertEqual(local["tasks"], [])
            self.assertTrue(local["external"])
            self.assertEqual(local["fit"], "Unverified")
            self.assertFalse(local["downloadable"])
            self.assertNotIn("private", str(rows))

    def test_duplicate_remote_malformed_and_embedding_models(self):
        self.assertEqual(installed_models({"models": [
            {"name": "tag:cloud"}, {"name": "studio/demo-cloud:latest"}, {"name": "remote", "remote_host": "external"},
            {"name": "remote2", "remote_model": "cloud"}, {"name": "../not-local"}, {"name": "https://example.org"},
        ]}), {})
        with self.assertRaisesRegex(RuntimeError, "twice"):
            installed_models({"models": [{"name": "tag"}, {"name": "tag"}]})
        for details in ({}, {"capabilities": ["embedding"]},
                        {"capabilities": ["completion"], "remote_host": "external"}):
            with self.assertRaises(ValueError):
                local_capabilities("alias", details, context=2048, think=None)

    def test_unsupported_thinking_and_context_are_blocked(self):
        details = {"capabilities": ["completion"], "model_info": {"llama.context_length": 8192}}
        with self.assertRaisesRegex(ValueError, "thinking control"):
            local_capabilities("alias", details, context=2048, think=False)
        with self.assertRaisesRegex(ValueError, "8,192"):
            local_capabilities("alias", details, context=9000, think=None)

    @patch("localinferencelab.core.available_ram_bytes", return_value=None)
    @patch("localinferencelab.core.generate")
    @patch("localinferencelab.core.request")
    def test_digest_is_rechecked_before_the_first_prompt(self, probe, generate, memory):
        prompts, fingerprint = PRESETS["exact-check-v1"].workload()
        probe.side_effect = [{"models": [{"name": "alias", "digest": "b" * 64}]}, {"version": "1"}]
        with self.assertRaisesRegex(ValueError, "changed after review"):
            run("alias", prompts, fingerprint, 3, 128, expected_digest="a" * 64)
        generate.assert_not_called()
