"""Export real saved SQLite trials through the same offline desktop session as Compare."""

import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from localinferencelab.comparison import COMPARISON_VERSION, LEGACY_COMPARISON_VERSION, LEGACY_RATE_NOTE
from localinferencelab.comparison_reports import comparison_report
from localinferencelab.metrics import GENERATION_RATE_NOTE
from localinferencelab.desktop import Desktop
from localinferencelab.history import History, utc_now
from localinferencelab.presets import PRESETS
from localinferencelab.worker import serve


class ComparisonReportTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = History(Path(directory.name) / "reports.sqlite3")
        self.app = Desktop(self.store)
        self.addCleanup(self.app.close)

    def record(self, times=(4, 10, 7), *, state="complete", short=None, trial=None, **changes):
        run = {
            "created_at": utc_now(), "model": "secret-model", "model_digest": "secret-digest",
            "model_identity": "matched_at_start_and_end",
            "platform": "linux-secret-host", "engine": "ollama", "engine_version": "1.0.0",
            "protocol_version": "ollama-stream-v1", "observation_version": "visible-text-v1",
            "hardware": {"logical_cpus": 4, "machine": "secret-pc", "processor": "secret-processor"},
            "runtime_observation": {"context_length": 2048, "vram_reported": False, "source": "secret-log"},
            "generation_options": {"temperature": 0.2, "seed": 0, "num_predict": 128, "num_ctx": 2048},
            "load_policy": "warmup_and_repeat", "repeats": 3, "prompt_count": 1,
            "prompt_sha256": "secret-custom-hash", "limits": ["secret-limits"], **changes,
        }
        key = self.store.start(run)
        for repeat, duration in enumerate(times, start=1):
            self.store.add_trial(key, repeat, {
                "prompt_index": 0, "repeat": repeat, "elapsed_ns": duration * 1_000_000,
                "output_tokens": 10, "done_reason": "length" if short == repeat else "stop",
                "has_answer": True, "response": "secret-answer", "prompt": "secret-prompt",
                "error": "secret-error", "thinking": "secret-thinking",
                **(trial or {}),
            })
        if state != "running":
            self.store.finish(key, state, "secret-failure" if state != "complete" else None)
        return key

    def export(self, ids, kind="json", **overrides):
        args = {"ids": ids, "method": COMPARISON_VERSION, "format": kind, **overrides}
        return self.app.execute("export_comparison", args)["content"]

    def test_reopen_and_export_a_v2_comparison_then_save_v3_separately(self):
        trial = {"output_tokens": 1, "generation_ns": 1000, "generation_tokens_per_second": 1_000_000}
        ids = [self.record(trial=trial) for _ in range(3)]
        original = [self.store.get(key) for key in ids]
        with self.store.saved(create=True, edit=True) as records:
            saved = records.save(ids, "Older results", COMPARISON_VERSION)
            records.db.execute("UPDATE saved.comparisons SET method = ? WHERE id = ?",
                               (LEGACY_COMPARISON_VERSION, saved["id"]))
        old = self.app.execute("open_comparison", {"id": saved["id"]})
        self.assertEqual(old["saved"], {**saved, "method": LEGACY_COMPARISON_VERSION})
        self.assertEqual(old["comparison"]["legacy_notice"], LEGACY_RATE_NOTE)
        self.assertIsNone(self.app.execute("detail", {"id": ids[0]})["samples"][0]["generation_tokens_per_second"])
        for method, note, speed in [(LEGACY_COMPARISON_VERSION, LEGACY_RATE_NOTE, 1_000_000),
                                    (COMPARISON_VERSION, GENERATION_RATE_NOTE, None)]:
            report = json.loads(self.export(ids, method=method))
            self.assertEqual(report["method_version"], method)
            self.assertIn(note, report["limits"])
            for pair in report["pairs"]:
                rate = pair["prompts"][0]["metrics"]["generation_tokens_per_second"]
                self.assertEqual(rate["left"]["median"], speed)
                self.assertEqual(rate["right"]["median"], speed)
                self.assertEqual(rate["paired_measurements"], 3 if speed else 0)
            csv_rows = list(csv.DictReader(io.StringIO(self.export(ids, "csv", method=method))))
            self.assertTrue(all(r["method_version"] == method and note in r["limits"] for r in csv_rows))
            rates = [r["candidate_median"] for r in csv_rows if r["metric"] == "generation_tokens_per_second"]
            self.assertEqual(rates, [str(speed or "")] * 2)
            html = self.export(ids, "html", method=method)
            self.assertIn(method, html)
            self.assertIn(note, html)
            self.assertEqual("1e+06 tokens/s" in html, bool(speed))
        with self.assertRaisesRegex(ValueError, "Review"):
            self.app.execute("save_comparison", {"ids": ids, "title": "Invalid", "method": LEGACY_COMPARISON_VERSION})
        new = self.app.execute("save_comparison", {"ids": ids, "title": "Current", "method": COMPARISON_VERSION})
        self.assertNotEqual(new["id"], saved["id"])
        self.assertEqual(self.app.execute("open_comparison", {"id": saved["id"]}), old)
        self.assertEqual([self.store.get(key) for key in ids], original)
        mixed = self.app.compare(ids)
        mixed["pairs"][1] = old["comparison"]["pairs"][1]
        with self.assertRaisesRegex(ValueError, "one supported comparison method"):
            comparison_report(mixed, "json")

    def test_reference_order_and_median_of_paired_differences_in_every_format(self):
        # Paired differences 10, -5, 1 have median 1. The observed medians differ by 1
        # on this pair, so also check a second ordering where those estimates differ.
        reference = self.record()
        ids = [reference, self.record((14, 5, 8)), self.record((1, 2, 20)), self.record(), self.record()]
        for n in range(2, 6):
            with self.subTest(count=n):
                selected = ids[:n]
                compared = self.app.execute("compare", {"ids": selected})
                report = json.loads(self.export(selected))
                self.assertEqual(report["schema_version"], "meridian-comparison-v1")
                self.assertEqual(report["method_version"], COMPARISON_VERSION)
                self.assertEqual(report["direction"], "Candidate minus reference")
                self.assertEqual(len(report["runs"]), n)
                self.assertEqual(len(report["pairs"]), n - 1)
                for index, pair in enumerate(report["pairs"], start=2):
                    self.assertEqual(pair["reference"], "Reference")
                    self.assertEqual(pair["candidate"], f"Run {index}")
                    self.assertEqual(pair["prompts"], compared["pairs"][index-2]["prompts"])
                csv_rows = list(csv.DictReader(io.StringIO(self.export(selected, "csv"))))
                elapsed = [r for r in csv_rows if r["metric"] == "elapsed_ns"]
                self.assertEqual(len(elapsed), n - 1)
                self.assertEqual(elapsed[0]["eligible_pairs"], "3")
                self.assertEqual(elapsed[0]["median_paired_difference"], "1000000")
                self.assertEqual(elapsed[0]["unit"], "ns")
                if n >= 3:
                    self.assertEqual(elapsed[1]["median_paired_difference"], "-3000000")
                html = self.export(selected, "html")
                self.assertIn("Candidate minus reference", html)
                self.assertIn("1 ms", html)
                self.assertIn(f"Run {n} compared with Reference", html)
        self.assertFalse(self.store.saved_path.exists())

    def test_missing_and_excluded_pairs_keep_counts_and_reasons(self):
        ids = [self.record(), self.record(short=2), self.record(times=(7, 9))]
        report = json.loads(self.export(ids))
        first, second = [pair["prompts"][0] for pair in report["pairs"]]
        elapsed = first["metrics"]["elapsed_ns"]
        self.assertEqual(elapsed["paired_measurements"], 2)
        self.assertIsNone(elapsed["median_paired_delta_right_minus_left"])
        self.assertEqual(elapsed["excluded_pairs"], {"Normal stop missing or unverified": 1})
        self.assertEqual(second["unpaired_trials"], {"left": 1, "right": 0})
        for kind in ("csv", "html"):
            content = self.export(ids, kind)
            self.assertIn("Normal stop missing or unverified", content)
            self.assertIn("Fewer than three paired measurements", content)

    def test_no_matching_workload_and_no_measurements_preserve_every_slot(self):
        ids = [self.record(), self.record(prompt_sha256="secret-different"), self.record((), state="failed")]
        for kind in ("json", "csv", "html"):
            content = self.export(ids, kind)
            self.assertIn("Prompt fingerprints or counts do not match", content)
            self.assertIn("At least one run is incomplete", content)
            self.assertIn("Run 3", content)
            self.assertIn("descriptive medians", content)
            self.assertNotIn("secret", content)
        rows = list(csv.DictReader(io.StringIO(self.export(ids, "csv"))))
        self.assertEqual(rows[0]["candidate"], "Run 2")
        self.assertEqual(rows[0]["metric"], "")
        self.assertTrue(all(row["median_paired_difference"] == "" for row in rows))
        self.assertTrue(all(row["privacy"] and None not in row for row in rows))

    def test_never_echo_private_fields_even_in_condition_differences(self):
        secret = '=secret("ñ")<script>'
        first = self.record()
        second = self.record(
            preset=secret, model=secret, engine_version=secret, quantization=secret, load_policy=secret,
            generation_options={"temperature": secret}, runtime_observation={"context_length": secret},
        )
        self.app.execute("rename", {"id": first, "kind": "run", "revision": first, "title": secret})
        saved = self.app.execute("save_comparison", {
            "ids": [first, second], "title": secret, "method": COMPARISON_VERSION,
        })
        for kind in ("json", "html", "csv"):
            content = self.export(saved["ids"], kind)
            for value in ("secret", first, second, saved["id"], "<script", "run_id", "model_digest"):
                self.assertNotIn(value, content)
        html = self.export(saved["ids"], "html")
        self.assertIn("default-src 'none'", html)
        self.assertIn("@media print", html)
        self.assertIn("Meridian Inference Lab", html)
        self.assertIn('scope="row"', html)

    def test_verified_workload_label_without_source_fingerprint(self):
        preset = "quick-check-v1"
        _, digest = PRESETS[preset].workload()
        ids = [self.record(preset=preset, prompt_count=3, prompt_sha256=digest) for _ in range(2)]
        for kind in ("json", "html", "csv"):
            content = self.export(ids, kind)
            self.assertIn("Quick Check V1", content)
            self.assertNotIn(digest, content)
            self.assertNotIn(PRESETS[preset].prompts[0], content)

    def test_reject_incomplete_unknown_or_unreviewed_selections(self):
        ids = [self.record(), self.record()]
        active = self.record(state="running")
        invalid = [ids[:1], ids[:1] * 2, ids * 3, [ids[0], active], [ids[0], "f" * 32],
                   [ids[0], None], [ids[0], "../file"], "not-an-array"]
        for selection in invalid:
            with self.subTest(selection=selection), self.assertRaises(ValueError):
                self.export(selection)
        for changes in ({"format": "pdf"}, {"format": []}, {"method": None}, {"method": "earlier"},
                        {"export_privacy": False}, {"pairs": []}, {"path": "secret"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.export(ids, **changes)

    def test_offline_worker_recomputes_after_restart_and_rejects_unsolicited_evidence(self):
        args = {"ids": [self.record(), self.record()], "method": COMPARISON_VERSION, "format": "csv"}
        requests = [{"v": 1, "op": "export_comparison", "id": i, "args": item}
                    for i, item in enumerate(({**args, "runs": ["secret"]}, args), 1)]
        source = io.BytesIO("".join(json.dumps(request) + "\n" for request in requests).encode())
        destination = io.BytesIO()
        serve(source, destination, self.store.path)
        rejected, accepted = map(json.loads, destination.getvalue().splitlines())
        self.assertTrue(rejected["error"])
        self.assertIsNone(accepted["error"])
        self.assertEqual(accepted["result"], self.app.execute("export_comparison", args))
        self.assertNotIn(b"secret", destination.getvalue())
