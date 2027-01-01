"""Memory evidence is historical and local. It never requires another inference."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from localinferencelab.comparison import COMPARISON_VERSION
from localinferencelab.core import run
from localinferencelab.desktop import Desktop
from localinferencelab.hardware import run_memory
from localinferencelab.history import History
from localinferencelab.ollama import runtime_observation
from localinferencelab.reports import FORMATS, shareable_report


TAG = "fixture:1"
DIGEST = "c" * 64
MODEL = {"name": TAG, "digest": DIGEST}
ALLOCATION = {**MODEL, "model": TAG, "size": 829834517, "size_vram": 198457621, "context_length": 4096}
OBSERVED = "2026-03-01T10:20:30.123456+00:00"


class ReadingTests(TestCase):
    def test_require_one_tag_with_matching_identity(self):
        for rows in ([], [ALLOCATION, ALLOCATION], [{**ALLOCATION, "digest": "b" * 64}],
                     [{**ALLOCATION, "model": "other"}], [{**ALLOCATION, "name": "other"}]):
            self.assertIsNone(runtime_observation({"models": rows}, TAG, DIGEST))
        for digest in (None, "", " "):
            self.assertIsNone(runtime_observation({"models": [ALLOCATION]}, TAG, digest))
        value = runtime_observation({"models": [{"name": "other"}, ALLOCATION]}, TAG, DIGEST)
        self.assertEqual(value["resident_bytes"], 829834517)
        self.assertEqual(value["vram_bytes"], 198457621)

    def test_zeros_are_real_and_impossible_or_unrepresentable_amounts_are_unknown(self):
        for size, graphics, expected in (
            (100, 0, (100, 0, False)), (0, 0, (0, 0, False)),
            (100, 100, (100, 100, True)), (100, 101, (None, None, None)),
            (100, None, (100, None, None)), (None, 42, (None, 42, True)),
            (-1, True, (None, None, None)), (2**53, 2**53, (None, None, None)),
            (8.5, "41", (None, None, None)),
        ):
            entry = {**MODEL, "size": size, "size_vram": graphics, "context_length": True}
            actual = runtime_observation({"models": [entry]}, TAG, DIGEST)
            self.assertEqual((actual["resident_bytes"], actual["vram_bytes"], actual["vram_reported"]), expected)
            self.assertIsNone(actual["context_length"])

    def test_earlier_records_keep_only_the_evidence_they_contain(self):
        observation = runtime_observation({"models": [ALLOCATION]}, TAG, DIGEST)
        old = {"model_digest": DIGEST, "model_identity": "matched_at_start_and_end",
               "runtime_observation": observation, "preflight_available_ram_bytes": 0}
        self.assertEqual(run_memory(old), {
            "state": "recorded", "preflight_at": None, "available_bytes": 0,
            "resident_bytes": 829834517, "vram_bytes": 198457621, "runtime_at": None,
        })
        self.assertEqual(run_memory({})["state"], "not_recorded")
        for override in ({"model_digest": None}, {"model_identity": "changed"},
                         {"runtime_observation": {**observation, "source": "other"}}):
            value = run_memory({**old, **override})
            self.assertEqual(value["state"], "unverified")
            self.assertIsNone(value["resident_bytes"])
        for invalid in ("", "private", OBSERVED[:19], False, [], "9999-12-31T23:59:59-05:00"):
            record = {**old, "preflight_checked_at": invalid,
                      "runtime_observation": {**observation, "observed_at": invalid, "vram_reported": False}}
            memory = run_memory(record)
            self.assertEqual(memory["state"], "incomplete")
            self.assertIsNone(memory["preflight_at"])
            self.assertIsNone(memory["runtime_at"])
            self.assertIsNone(memory["vram_bytes"])


class SavedMemoryTests(TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "history.sqlite3"
        self.history = History(self.path)
        self.enterContext(patch("localinferencelab.core.available_ram_bytes", return_value=7621345632))
        self.enterContext(patch("localinferencelab.core.processor_name", return_value="fixture"))
        self.enterContext(patch("localinferencelab.core.utc_now", return_value=OBSERVED))
        sample = dict(prompt_tokens=5, prompt_eval_ns=10, output_tokens=2, generation_ns=30,
                      elapsed_ns=100, has_answer=True, done_reason="stop")
        self.enterContext(patch("localinferencelab.core.generate", side_effect=lambda *a, **k: sample.copy()))

    def record(self, snapshot, enabled=True):
        models = {"models": [MODEL]}
        replies = [models, {"version": "1.0.0"}, models, snapshot]
        with patch("localinferencelab.core.request", side_effect=replies) as request:
            row = run(TAG, ["test"], "hash", 1, 8, observe_runtime=enabled, history=self.history)
        self.assertEqual(row["status"], "complete")
        self.assertEqual(len(row["samples"]), 2)
        calls = [call.args[0] for call in request.call_args_list]
        self.assertEqual(calls, ["/api/tags", "/api/version", "/api/tags"] + (["/api/ps"] if enabled else []))
        return row

    def test_snapshot_failure_and_disabled_recording_preserve_trials(self):
        for response, enabled, state in (
            (RuntimeError("service unavailable"), True, "unavailable"),
            ({"models": []}, True, "unmatched"),
            ({"models": [MODEL]}, True, "incomplete"),
            ({"models": [ALLOCATION]}, False, "off"),
        ):
            row = self.record(response, enabled)
            values = run_memory(self.history.get(row["run_id"]))
            self.assertEqual(values["state"], state)
            self.assertEqual(values["available_bytes"], 7621345632)
            self.assertIsNone(values["vram_bytes"])
            self.assertIsNone(values["resident_bytes"])

    def test_reopened_details_use_saved_values_and_keep_all_exports_private(self):
        first = self.record({"models": [ALLOCATION]})
        second = self.record({"models": [{**ALLOCATION, "size_vram": 0}]})
        ids = [row["run_id"] for row in (first, second)]
        app = Desktop(History(self.path))
        self.addCleanup(app.close)
        with (patch("localinferencelab.core.request", side_effect=AssertionError),
              patch("localinferencelab.hardware.host_memory", side_effect=AssertionError)):
            local = app.execute("detail", {"id": ids[0]})["memory"]
            self.assertEqual(local, {
                "state": "recorded", "preflight_at": OBSERVED, "available_bytes": 7621345632,
                "runtime_at": OBSERVED, "resident_bytes": 829834517, "vram_bytes": 198457621,
            })
            self.assertEqual(app.execute("detail", {"id": ids[1]})["memory"]["vram_bytes"], 0)
            public = [json.dumps(shareable_report(first))]
            for kind in FORMATS:
                public.append(app.execute("export", {"id": ids[0], "format": kind})["content"])
                public.append(app.execute("export_comparison", {
                    "ids": ids, "method": COMPARISON_VERSION, "format": kind,
                })["content"])
        for value in (OBSERVED, "7621345632", "829834517", "198457621", "resident_bytes", "vram_bytes",
                      "observed_at", "preflight_checked_at"):
            self.assertNotIn(value, "".join(public))
