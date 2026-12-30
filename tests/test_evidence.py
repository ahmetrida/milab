"""Regression cases for the V1 measurement and answer contract."""

from contextlib import nullcontext
from copy import deepcopy
from io import BytesIO
import json
import unittest
from unittest.mock import patch

from localinferencelab.metrics import phase_rate, summarize
from localinferencelab.ollama import generate
from localinferencelab.presets import PRESETS, exact_result


def experiment(outcomes, *, exact=True):
    preset = "exact-check-v1" if exact else "quick-check-v1"
    samples = []
    for index, outcome in enumerate(outcomes):
        sample = {
            "warmup": False, "prompt_index": index // 3, "repeat": index % 3 + 1,
            "elapsed_ns": 100 + index, "status": "complete", "done_reason": "stop",
            "has_answer": outcome not in {"no_answer", "thinking_only"},
            "has_thinking": outcome == "thinking_only",
        }
        if outcome in {"truncated", "thinking_only"}:
            sample["done_reason"] = "length"
        if exact:
            sample["exact_result"] = "truncated" if outcome == "thinking_only" else outcome
        samples.append(sample)
    return {
        "samples": samples, "model": "fixture", "model_identity": "matched_at_start_and_end",
        "prompt_count": 3, "repeats": 3, "status": "complete",
        "preset": preset, "prompt_sha256": PRESETS[preset].workload()[1],
        "evaluation": "exact-answer-v1" if exact else None,
        "limits": [],
    }


class EvidenceTests(unittest.TestCase):
    def test_correctness_coverage_and_execution_have_separate_denominators(self):
        report = experiment(["correct"] * 3 + ["incorrect"] * 2 + ["truncated"] * 3 + ["no_answer"])
        original = deepcopy(report)
        result = summarize(report)
        self.assertEqual(original, report)
        e = result["evaluation_summary"]
        self.assertEqual(e["scored"], 5)
        self.assertEqual(e["correct"], 3)
        self.assertEqual(e["incorrect"], 2)
        self.assertEqual(e["accuracy"], 3 / 5)
        self.assertEqual(e["coverage"], 5 / 9)
        self.assertEqual(e["correct_over_plan"], 3 / 9)
        self.assertEqual(result["execution"]["completed"], 9)
        self.assertEqual(result["answers"]["partial"], 3)
        self.assertEqual(result["answers"]["no_answer"], 1)
        self.assertEqual(summarize(result), result)

    def test_summary_does_not_repeat_zero_limit_warnings_or_claim_answers_when_none_finished(self):
        full = summarize(experiment(["incorrect"] * 9))["findings"]
        self.assertIn("0 of 9 eligible answers", full["score"])
        self.assertIn("All planned answers were eligible", full["score"])
        self.assertNotIn("0 correct across", full["score"])
        self.assertNotIn("limit", full["limits"])
        self.assertIn("visible answer", full["limits"])
        self.assertIn("Exact Check requires", full["limits"])
        self.assertEqual(exact_result("17 + 26 = 43", "43", "stop"), "incorrect")
        self.assertNotIn("Exact Check requires", summarize(experiment(["correct"] * 9))["findings"]["limits"])
        empty = summarize(experiment([]))["findings"]
        self.assertIn("No measured requests finished", empty["limits"])
        self.assertIn("Inconclusive", empty["score"])

    def test_thinking_only_length_stops_overlap_and_have_no_score(self):
        result = summarize(experiment(["thinking_only"] * 9))
        stats = result["answers"]
        for key in ["truncated", "thinking_only", "no_answer"]:
            self.assertEqual(stats[key], 9)
        self.assertEqual(stats["partial"], 0)
        self.assertEqual(result["execution"]["completed"], 9)
        e = result["evaluation_summary"]
        self.assertEqual(e["scored"], 0)
        self.assertIsNone(e["accuracy"])
        self.assertEqual(e["status"], "inconclusive")
        self.assertIn("Accuracy is unavailable", result["findings"]["limits"])
        self.assertNotIn("Exact Check requires", result["findings"]["limits"])
        self.assertEqual(e["coverage"], 0)
        self.assertIsNotNone(result["median_elapsed_seconds"])

    def test_unknown_stop_cannot_be_graded(self):
        self.assertEqual(exact_result("43", "43", None), "unverified")
        r = experiment(["correct"] * 2)
        r["samples"][0].pop("done_reason")
        r["samples"][1]["done_reason"] = "cancelled"
        s = summarize(r)
        self.assertEqual(s["evaluation_summary"]["scored"], 0)
        self.assertTrue(all(not t["grade_eligible"] for t in s["samples"]))

    def test_old_truncated_row_does_not_invent_visibility(self):
        r = experiment(["truncated", "correct", "incorrect"])
        for row in r["samples"]:
            del row["has_answer"], row["has_thinking"]
        s = summarize(r)
        self.assertIsNone(s["samples"][0]["has_answer"])
        self.assertEqual(s["answers"]["unknown"], 1)
        self.assertEqual(s["answers"]["truncated"], 1)
        self.assertEqual(s["evaluation_summary"]["scored"], 2)
        self.assertEqual(s["evaluation_summary"]["accuracy"], .5)

    def test_quick_and_custom_are_ungraded_but_still_show_limits(self):
        r = experiment(["truncated", "thinking_only", "no_answer"], exact=False)
        for preset in ["quick-check-v1", None]:
            with self.subTest(preset=preset):
                s = summarize({**r, "preset": preset})
                self.assertIsNone(s["evaluation_summary"])
                self.assertEqual(s["answers"]["truncated"], 2)
                self.assertEqual(s["answers"]["no_answer"], 2)
                self.assertEqual(s["answers"]["thinking_only"], 1)
                self.assertFalse(any(x["grade_eligible"] for x in s["samples"]))

    def test_missing_time_does_not_remove_a_completed_answer_and_failed_rows_are_excluded(self):
        r = experiment(["correct"] * 5)
        rows = r["samples"]
        rows[0].pop("elapsed_ns")
        rows[1].update(warmup=True, repeat=0)
        rows[2].update(cold_start=True, repeat=-1)
        rows[3].update(status="failed")
        rows[4].update(status="cancelled")
        r["status"] = "cancelled"
        s = summarize(r)
        self.assertEqual(s["execution"]["attempted"], 3)
        self.assertEqual(s["execution"]["completed"], 1)
        self.assertEqual(s["execution"]["cancelled"], 1)
        self.assertEqual(s["execution"]["failed"], 1)
        self.assertEqual(s["execution"]["not_attempted"], 6)
        self.assertIsNone(s["median_elapsed_seconds"])
        self.assertEqual(s["evaluation_summary"]["scored"], 1)
        self.assertEqual(s["evaluation_summary"]["coverage"], 1 / 9)

    def test_changed_model_and_foreign_workload_do_not_claim_exact_scores(self):
        r = experiment(["correct"])
        for change in ({"model_identity": "changed"}, {"prompt_sha256": "different"}, {"preset": None}):
            with self.subTest(change=change):
                self.assertIsNone(summarize({**r, **change})["evaluation_summary"])

    def test_zero_or_invalid_counters_and_durations_do_not_define_rates(self):
        for n in (None, True, -1, 0, float("nan"), "10"):
            self.assertIsNone(phase_rate(n, 10))
            self.assertIsNone(phase_rate(10, n))
        self.assertEqual(phase_rate(10, 500_000_000), 20)

    def test_per_prompt_iqr_is_withheld_until_five_observations(self):
        r = experiment(["correct"] * 5)
        r["repeats"] = 5
        for i, t in enumerate(r["samples"]):
            t.update(prompt_index=0, repeat=i + 1, elapsed_ns=i * 10**9)
        p = summarize(r)["prompt_metrics"][0]
        self.assertEqual((p["count"], p["median"], p["iqr"]), (5, 2, 2))
        r["samples"].pop()
        self.assertIsNone(summarize(r)["prompt_metrics"][0]["iqr"])


class StreamTests(unittest.TestCase):
    def stream(self, frames, keep=False):
        content = b"".join(json.dumps(x).encode() + b"\n" for x in frames)
        with patch("localinferencelab.ollama._response", return_value=nullcontext(BytesIO(content))), \
                patch("localinferencelab.ollama.time.perf_counter_ns", side_effect=range(0, 100, 10)):
            return generate({}, timeout=10, include_output=keep)

    def test_first_frame_first_output_and_visible_answer_are_distinct(self):
        frames = [
            {"response": " \t", "done": False},
            {"thinking": "private reasoning", "response": "\n", "done": False},
            {"response": "visible answer", "done": False},
            {"done": True, "done_reason": "stop"},
        ]
        sample = self.stream(frames)
        self.assertEqual(sample["first_frame_ns"], 10)
        self.assertEqual(sample["first_output_ns"], 20)
        self.assertEqual(sample["first_output_kind"], "thinking")
        self.assertEqual(sample["first_answer_ns"], 30)
        self.assertTrue(sample["has_thinking"])
        self.assertTrue(sample["has_answer"])
        self.assertNotIn("private reasoning", str(sample))
        self.assertNotIn("response", sample)
        private = self.stream(frames, keep=True)
        self.assertEqual(private["response"], " \t\nvisible answer")
        self.assertNotIn("private reasoning", str(private))

    def test_thinking_without_visible_text_even_if_retention_is_off(self):
        entry = self.stream([{"thinking": "secret", "response": "\t", "done": True, "done_reason": "length"}])
        self.assertIsNone(entry["first_answer_ns"])
        self.assertEqual(entry["first_output_kind"], "thinking")
        self.assertTrue(entry["has_thinking"])
        self.assertFalse(entry["has_answer"])

    def test_whitespace_only_stream_has_no_first_visible_time(self):
        s = self.stream([{"response": "\n", "done": True}])
        self.assertIsNone(s["first_output_ns"])
        self.assertIsNone(s["first_answer_ns"])
        self.assertFalse(s["has_answer"])
        self.assertFalse(s["has_thinking"])
