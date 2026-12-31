from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from localinferencelab.core import run
from localinferencelab.history import History
from localinferencelab.library import catalogue, describe_models
from localinferencelab.variants import observed_format, quantization


TAG = "smollm2:135m"
DIGEST = catalogue()[TAG]["manifest"]
ENTRY = {"name": TAG, "digest": DIGEST, "details": {"quantization_level": "f16"}}
MACHINE = {"ram_available": 6 * 1024**3, "gpus": [{"free": 4 * 1024**3}]}


class VariantTests(TestCase):
    def test_verified_format_and_separate_memory_budgets(self):
        row = describe_models({TAG: ENTRY}, MACHINE)[0]
        self.assertEqual(row["listed_quant"], row["quant"])
        self.assertEqual(row["quant"], "F16")
        self.assertEqual(row["fit"], "Recommended")
        self.assertEqual(row["host_budget"], row["weights"] + (768 + 384) * 1024**2)
        self.assertEqual(row["gpu_budget"], row["weights"] + (512 + 384) * 1024**2)

    def test_missing_or_conflicting_format_never_inherits_fit(self):
        for quant in (None, 0, "parent/path", "Q4_K_M", "-", "x" * 65):
            with self.subTest(quant=quant):
                entry = {**ENTRY, "details": {"quantization_level": quant}}
                row = describe_models({TAG: entry}, MACHINE)[0]
                self.assertEqual(row["fit"], "Unverified")
                self.assertEqual(row["tasks"], [])
                self.assertIsNone(row["weights"])
                if quant == "Q4_K_M":
                    self.assertIn("conflicts", row["problem"])
                    with self.assertRaisesRegex(ValueError, "two formats"):
                        observed_format(entry, ENTRY)
                else:
                    self.assertIsNone(quantization(entry))
                    self.assertEqual(observed_format(entry, ENTRY), "F16")

    @patch("localinferencelab.core.generate")
    @patch("localinferencelab.core.request")
    def test_change_between_review_and_start_stops_before_prompts(self, request, generate):
        request.side_effect = [
            {"models": [ENTRY]}, {"version": "1.0"}, {"capabilities": ["completion"]},
        ]
        with self.assertRaisesRegex(ValueError, "weight format changed"):
            run(TAG, ["one"], "hash", 1, 32, expected_digest=DIGEST, expected_quant="Q8_0")
        generate.assert_not_called()

    def test_context_history_uses_only_comparable_complete_snapshots_without_ids(self):
        with TemporaryDirectory() as root:
            history = History(Path(root) / "history.sqlite3")
            plan = dict(model=TAG, digest=DIGEST, version="1.0", quant="F16", settings={"context_length": 4096})
            stamp = "2026-12-30T18:00:00+00:00"
            snap = dict(source="ollama_ps_after_trials", context_length=4096, observed_at=stamp,
                        resident_bytes=400000000, vram_bytes=0, vram_reported=False)
            data = dict(model=TAG, model_digest=DIGEST, engine="ollama", engine_version="1.0",
                        quantization="F16", created_at=stamp, observe_runtime=True, title="private",
                        model_identity="matched_at_start_and_end", runtime_observation=snap,
                        generation_options={"num_ctx": 4096})
            for change in [
                {"model": "other"}, {"model_digest": "b" * 64}, {"engine_version": "2.0"},
                {"quantization": "Q4_K_M"}, {"model_identity": "changed"}, {"observe_runtime": False},
                {"generation_options": {"num_ctx": 1024}}, {"runtime_observation": None},
                {"runtime_observation": {**snap, "vram_bytes": 500000000}},
                {"runtime_observation": {**snap, "observed_at": None}},
                {"extra": "a" * 66000},
            ]:
                history.finish(history.start({**data, **change}), "complete", None)
            history.finish(history.start(data), "cancelled", None)
            self.assertEqual(history.allocations(plan), [])
            ids = []
            for length in (1024, 2048, 4096, 8192, 32768):
                key = history.start({**data, "generation_options": {"num_ctx": length},
                                     "runtime_observation": {**snap, "context_length": length}})
                history.finish(key, "complete", None)
                ids.append(key)
            found = history.allocations(plan)
            self.assertEqual([n["context"] for n in found], [1024, 2048, 4096])
            self.assertEqual(found[-1], {"context": 4096, "resident": 400000000,
                                         "graphics": 0, "observed_at": stamp})
            self.assertEqual(history.allocations({**plan, "quant": None}), [])
            history.delete(ids[2])
            self.assertEqual([n["context"] for n in history.allocations(plan)], [1024, 2048, 8192])
