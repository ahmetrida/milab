"""A single result must have the same meaning on each output surface."""

import csv
import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from localinferencelab.history import History
from localinferencelab.metrics import GENERATION_RATE_NOTE, summarize
from localinferencelab.reports import shareable_report, write_report
from test_evidence import experiment


def rendered(report, kind):
    stream = StringIO(newline="")
    write_report(shareable_report(summarize(report)), stream, kind)
    return stream.getvalue()


class EvidenceReportTests(unittest.TestCase):
    def test_old_one_token_rates_are_withheld_without_regrading_or_mutating_history(self):
        report = experiment(["correct", "truncated", "incorrect"])
        report["generation_rate_note"] = "private device"
        for row in report["samples"][:2]:
            row.update(output_tokens=1, generation_ns=1000, generation_tokens_per_second=1_000_000,
                       first_answer_ns=99, prompt_tokens=1, prompt_tokens_per_second=50)
        report["samples"][2].update(output_tokens=2, generation_ns=100_000_000, generation_tokens_per_second=20)
        for projected in (summarize(report), shareable_report(report), json.loads(rendered(report, "json"))):
            self.assertEqual(projected["generation_rate_note"], GENERATION_RATE_NOTE)
            self.assertEqual([s["generation_tokens_per_second"] for s in projected["samples"]], [None, None, 20])
        rows = list(csv.DictReader(StringIO(rendered(report, "csv"))))
        self.assertEqual([r["generation_tokens_per_second"] for r in rows], ["", "", "20"])
        self.assertEqual([r["grade_eligible"] for r in rows], ["True", "False", "True"])
        self.assertEqual(rows[0]["generation_rate_note"], GENERATION_RATE_NOTE)
        self.assertEqual((rows[0]["generation_ns"], rows[0]["first_answer_ns"]), ("1000", "99"))
        self.assertEqual(rows[0]["prompt_tokens_per_second"], "50")
        html = rendered(report, "html")
        self.assertIn(GENERATION_RATE_NOTE, html)
        self.assertNotIn("private device", html)
        self.assertNotIn("1e+06", html)
        self.assertEqual(report["samples"][0]["generation_tokens_per_second"], 1_000_000)

    def test_mixed_outcomes_are_projected_in_each_format(self):
        r = experiment(["correct"] * 3 + ["incorrect"] * 2 + ["truncated"] * 3 + ["no_answer"])
        r["samples"][1].update(response="private answer", thinking="private thinking")
        r["hardware"] = {"device": "private hardware"}
        r["model"] = "private tag"
        json_text, csv_text, html = [rendered(r, ext) for ext in ("json", "csv", "html")]
        for text in (json_text, csv_text, html):
            self.assertNotIn("private", text)
        public = json.loads(json_text)
        self.assertEqual(public["interpretation_version"], "trial-evidence-v2")
        self.assertEqual(public["answers"]["truncated"], 3)
        self.assertEqual(public["execution"]["completed"], 9)
        self.assertEqual(public["evaluation_summary"]["coverage"], 5 / 9)
        self.assertEqual(sum(group["eligible"] for group in public["prompt_metrics"]), 5)
        records = list(csv.DictReader(StringIO(csv_text)))
        self.assertEqual([row["grade_eligible"] for row in records], ["True"] * 5 + ["False"] * 4)
        self.assertEqual(records[-1]["grade_reason"], "no_answer")
        self.assertEqual(records[-1]["accuracy_fraction"], "0.6")
        self.assertIn("3 of 5 eligible answers were correct (60.0%)", html)
        self.assertIn("Coverage was 5 of 9", html)
        self.assertIn("3 correct across the full plan", html)
        self.assertIn("partial", html)

    def test_zero_coverage_and_ungraded_are_different(self):
        r = experiment(["thinking_only"] * 9)
        self.assertIn("Inconclusive", rendered(r, "html"))
        self.assertNotIn("0.0%", rendered(r, "html"))
        self.assertIsNone(json.loads(rendered(r, "json"))["evaluation_summary"]["accuracy"])
        row = next(csv.DictReader(StringIO(rendered(r, "csv"))))
        self.assertEqual((row["eligible_measured"], row["accuracy_fraction"]), ("0", ""))
        quick = experiment(["truncated"] * 9, exact=False)
        html = rendered(quick, "html")
        self.assertIn("Not scored", html)
        self.assertIn("Output limit reached on 9", html)

    def test_database_round_trip_preserves_evidence_without_response_text(self):
        r = experiment(["thinking_only", "no_answer", "truncated", "incorrect"])
        samples = r.pop("samples")
        r.update(created_at="2026-12-28T00:00:00Z", platform="Linux")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.sqlite3"
            store = History(path)
            key = store.start(r)
            for index, sample in enumerate(samples):
                store.add_trial(key, index, {**sample, "response": "private answer"})
            store.finish(key, "complete", None)
            first = summarize({**r, "samples": samples})
            reloaded = summarize(History(path).get(key))
            for group in ("execution", "answers", "evaluation_summary", "findings", "prompt_metrics"):
                self.assertEqual(first[group], reloaded[group])
            self.assertNotIn(b"private answer", path.read_bytes())

    def test_redacted_groups_are_allowlisted(self):
        s = summarize(experiment(["correct"]))
        for group in (s["answers"], s["execution"], s["prompt_metrics"][0], s["findings"]):
            group["local_path"] = "private device"
        self.assertNotIn("private device", str(shareable_report(s)))
