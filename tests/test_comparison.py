import unittest
from copy import deepcopy

from localinferencelab.comparison import COMPARISON_VERSION, LEGACY_COMPARISON_VERSION, compare_runs
from localinferencelab.metrics import GENERATION_RATE_REQUIREMENT
from localinferencelab.workloads import custom_prompt_identity


def run_fixture(run_id: str) -> dict:
    return {
        "run_id": run_id,
        "model": "fixture-" + run_id,
        "model_digest": run_id,
        "model_identity": "matched_at_start_and_end",
        "status": "complete",
        "prompt_sha256": "fixture",
        "prompt_count": 1,
        "engine": "ollama",
        "engine_version": "fixture",
        "protocol_version": "ollama-stream-v1",
        "platform": "fixture",
        "hardware": {"logical_cpus": 3, "machine": "fixture", "processor": "cpu"},
        "generation_options": {"num_ctx": 2048, "temperature": 0, "seed": 0, "num_predict": 128},
        "load_policy": "warmup_and_repeat", "observation_version": "visible-text-v1",
        "runtime_observation": {"context_length": 2048, "vram_reported": False},
        "samples": [
            {
                "prompt_index": 0, "repeat": repeat, "warmup": repeat == 0,
                "elapsed_ns": 100 * (repeat + 1), "first_output_ns": 10,
                "first_output_kind": "answer", "first_answer_ns": 10, "has_answer": True,
                "prompt_tokens": 8, "output_tokens": 12, "done_reason": "stop",
                "generation_tokens_per_second": 25,
            }
            for repeat in range(4)
        ],
    }


class ComparisonTests(unittest.TestCase):
    def test_one_token_with_normal_stop_only_withholds_generation_speed(self):
        first, second = run_fixture("a"), run_fixture("b")
        for side in (first, second):
            for sample in side["samples"]:
                sample.update(output_tokens=1, generation_ns=1000, generation_tokens_per_second=1_000_000,
                              prompt_tokens=1, prompt_tokens_per_second=75)
        before = deepcopy((first, second))
        current = compare_runs(first, second)
        self.assertEqual(current["method_version"], COMPARISON_VERSION)
        metrics = current["prompts"][0]["metrics"]
        rate = metrics["generation_tokens_per_second"]
        self.assertEqual(rate["excluded_pairs"], {GENERATION_RATE_REQUIREMENT: 3})
        for key in ("left", "right", "paired_left", "paired_right"):
            self.assertEqual(rate[key], {"count": 0, "median": None, "range": None})
        self.assertIsNone(rate["median_paired_delta_right_minus_left"])
        for field in ("elapsed_ns", "first_answer_ns", "first_output_ns", "prompt_tokens_per_second"):
            self.assertEqual(metrics[field]["median_paired_delta_right_minus_left"], 0)
        original = compare_runs(first, second, method=LEGACY_COMPARISON_VERSION)
        old = original["prompts"][0]["metrics"]["generation_tokens_per_second"]
        self.assertEqual(old["left"]["median"], 1_000_000)
        self.assertEqual(old["paired_measurements"], 3)
        self.assertEqual((first, second), before)
        with self.assertRaisesRegex(ValueError, "method"):
            compare_runs(first, second, method="unknown")

    def test_one_unusable_count_does_not_hide_unaffected_observations_or_pairs(self):
        for value in (1, 0, None, False, 2.0, "9", -1):
            with self.subTest(count=value):
                first, second = run_fixture("a"), run_fixture("b")
                for side in (first, second):
                    side["samples"].append({**side["samples"][1], "repeat": 4})
                first["samples"][2].update(output_tokens=value, generation_tokens_per_second=1_000_000)
                result = compare_runs(first, second)
                rate = result["prompts"][0]["metrics"]["generation_tokens_per_second"]
                self.assertEqual(rate["left"], {"count": 3, "median": 25, "range": [25, 25]})
                self.assertEqual(rate["right"]["count"], 4)
                self.assertEqual(rate["paired_measurements"], 3)
                self.assertEqual(rate["median_paired_delta_right_minus_left"], 0)
                self.assertEqual(rate["excluded_pairs"], {GENERATION_RATE_REQUIREMENT: 1})

    def test_pairs_repeats_excludes_warmups_and_reports_right_minus_left(self):
        first, second = run_fixture("a"), run_fixture("b")
        second["samples"].reverse()
        second["samples"][0]["elapsed_ns"] += 400
        second["samples"][1]["elapsed_ns"] += 20
        second["samples"][2]["elapsed_ns"] += 40
        second["samples"][3]["elapsed_ns"] = 1
        result = compare_runs(first, second)
        self.assertEqual(result["delta_blockers"], [])
        metric = result["prompts"][0]["metrics"]["elapsed_ns"]
        self.assertEqual(metric["paired_measurements"], 3)
        self.assertEqual(metric["median_paired_delta_right_minus_left"], 40)
        self.assertEqual(metric["left"], {"count": 3, "median": 300, "range": [200, 400]})

    def test_settings_difference_blocks_delta_but_keeps_observations(self):
        first, second = run_fixture("a"), run_fixture("b")
        second["generation_options"]["num_ctx"] = 4096
        result = compare_runs(first, second)
        self.assertIn("generation_options", [item["field"] for item in result["condition_differences"]])
        self.assertEqual(result["delta_blockers"], ["The generation settings differ."])
        metric = result["prompts"][0]["metrics"]["elapsed_ns"]
        self.assertIsNone(metric["median_paired_delta_right_minus_left"])
        self.assertEqual(metric["paired_measurements"], 3)
        self.assertEqual(metric["left"]["median"], 300)

    def test_only_the_recorded_mismatches_are_named_and_their_values_stay_private(self):
        first, second = run_fixture("a"), run_fixture("b")
        second["hardware"]["processor"] = "private device"
        second["engine_version"] = "private build"
        second["generation_options"]["num_predict"] = 1
        expected = ["The engine versions differ.", "The recorded hardware details differ.",
                    "The generation settings differ."]
        for left, right in ((first, second), (second, first)):
            result = compare_runs(left, right)
            self.assertEqual(result["delta_blockers"], expected)
            for metric in result["prompts"][0]["metrics"].values():
                self.assertIsNone(metric["median_paired_delta_right_minus_left"])
                self.assertEqual(metric["delta_unavailable_reason"], expected[0])

    def test_unmatched_workload_does_not_pair_by_index(self):
        first, second = run_fixture("a"), run_fixture("b")
        second["prompt_sha256"] = "different"
        result = compare_runs(first, second)
        self.assertEqual(result["prompts"], [])
        self.assertIn("Prompt fingerprints or counts do not match", result["delta_blockers"])

    def test_logical_identity_is_versioned_and_never_uses_an_invalid_value_as_a_match(self):
        identity = custom_prompt_identity(["one", "é", "a\tb"])
        self.assertEqual(
            identity, "ordered-utf8-v1:7adf6e5eb57defa1f5d7d8c03dc8d05b875e681b6fc18cc2a06d636c158bad29"
        )
        for invalid in (None, {}, "", "unknown:" + "a" * 64, identity[:-1], identity.upper()):
            with self.subTest(invalid=invalid):
                first, second = run_fixture("a"), run_fixture("b")
                first["custom_prompt_identity"] = invalid
                self.assertEqual(compare_runs(first, second)["prompts"], [])
                second["custom_prompt_identity"] = invalid
                self.assertEqual(compare_runs(first, second)["prompts"], [])

    def test_legacy_custom_runs_still_require_the_exact_source_fingerprint(self):
        first, second = run_fixture("a"), run_fixture("b")
        first["custom_prompt_identity"] = custom_prompt_identity(["one"])
        for left, right in ((first, second), (second, first)):
            self.assertFalse(compare_runs(left, right)["delta_blockers"])
            changed = {**left, "prompt_sha256": "different"}
            self.assertEqual(compare_runs(changed, right)["prompts"], [])
        second["custom_prompt_identity"] = custom_prompt_identity(["two"])
        self.assertEqual(compare_runs(first, second)["prompts"], [])
        second["custom_prompt_identity"] = first["custom_prompt_identity"]
        second["prompt_count"] = 2
        self.assertEqual(compare_runs(first, second)["prompts"], [])

    def test_metric_mismatch_withholds_only_affected_deltas(self):
        first, second = run_fixture("a"), run_fixture("b")
        second["samples"][1].update(output_tokens=42, first_output_kind="thinking")
        result = compare_runs(first, second)["prompts"][0]["metrics"]
        self.assertIsNone(result["elapsed_ns"]["median_paired_delta_right_minus_left"])
        self.assertIsNone(result["first_output_ns"]["median_paired_delta_right_minus_left"])
        self.assertEqual(result["first_answer_ns"]["median_paired_delta_right_minus_left"], 0)

    def test_failed_trial_not_paired(self):
        first, second = run_fixture("a"), run_fixture("b")
        second["samples"][2]["status"] = "failed"
        result = compare_runs(first, second)["prompts"][0]
        self.assertEqual(result["paired_trials"], 2)
        self.assertEqual(result["unpaired_trials"], {"left": 1, "right": 0})
        self.assertIsNone(result["metrics"]["elapsed_ns"]["median_paired_delta_right_minus_left"])

    def test_unverified_identity_blocks_deltas(self):
        first = run_fixture("a")
        second = deepcopy(first)
        second.update(run_id="b", model_identity="changed")
        result = compare_runs(first, second)
        self.assertIn("Model identity was not matched at both checks", result["delta_blockers"])

    def test_matching_gaps_in_conditions_do_not_establish_equality(self):
        for key, missing in (
            ("runtime_observation", None), ("runtime_observation", {"context_length": 2048}),
            ("runtime_observation", {"vram_reported": False}), ("hardware", {}),
            ("hardware", {"machine": "fixture", "processor": None, "logical_cpus": 4}),
            ("generation_options", {}), ("load_policy", None), ("model_digest", None),
        ):
            with self.subTest(key=key, missing=missing):
                first, second = run_fixture("a"), run_fixture("b")
                first[key] = second[key] = missing
                result = compare_runs(first, second)
                self.assertTrue(result["delta_blockers"])
                metric = result["prompts"][0]["metrics"]["elapsed_ns"]
                self.assertIsNone(metric["median_paired_delta_right_minus_left"])
                self.assertIsNotNone(metric["left"]["median"])

    def test_keep_valid_pairs_after_excluding_one_different_length(self):
        left, right = run_fixture("a"), run_fixture("b")
        for run in (left, right):
            run["samples"].append({**run["samples"][2], "repeat": 4, "output_tokens": 12})
        right["samples"][1].update(output_tokens=3, elapsed_ns=99999)
        metric = compare_runs(left, right)["prompts"][0]["metrics"]["elapsed_ns"]
        self.assertEqual(metric["paired_measurements"], 3)
        self.assertEqual(sum(metric["excluded_pairs"].values()), 1)
        self.assertEqual(metric["median_paired_delta_right_minus_left"], 0)

    def test_thinking_only_and_cut_off_are_not_complete_elapsed_pairs(self):
        for change in ({"has_answer": False}, {"done_reason": "length"}, {"done_reason": None}):
            left, right = run_fixture("a"), run_fixture("b")
            for run in (left, right):
                run["samples"][1].update(change)
            metrics = compare_runs(left, right)["prompts"][0]["metrics"]
            self.assertEqual(metrics["elapsed_ns"]["paired_measurements"], 2)
            self.assertIsNone(metrics["elapsed_ns"]["median_paired_delta_right_minus_left"])

    def test_unknown_stream_method_withholds_only_frame_comparisons(self):
        first, second = run_fixture("a"), run_fixture("b")
        first.pop("observation_version")
        metrics = compare_runs(first, second)["prompts"][0]["metrics"]
        self.assertIsNone(metrics["first_answer_ns"]["median_paired_delta_right_minus_left"])
        self.assertIsNone(metrics["first_output_ns"]["median_paired_delta_right_minus_left"])
        self.assertEqual(metrics["elapsed_ns"]["median_paired_delta_right_minus_left"], 0)

    def test_duplicate_repeats_cannot_overwrite_the_original_trial(self):
        first, second = run_fixture("a"), run_fixture("b")
        second["samples"].append({**second["samples"][1], "elapsed_ns": 9000})
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            compare_runs(first, second)

    def test_unknowns_and_invalid_rates_are_excluded_individually(self):
        left, right = run_fixture("a"), run_fixture("b")
        right["samples"][2].update(generation_tokens_per_second=float("inf"), first_answer_ns=-1)
        metrics = compare_runs(left, right)["prompts"][0]["metrics"]
        for key in ("generation_tokens_per_second", "first_answer_ns"):
            self.assertIsNone(metrics[key]["median_paired_delta_right_minus_left"])
            self.assertEqual(metrics[key]["paired_measurements"], 2)
        self.assertEqual(metrics["elapsed_ns"]["paired_measurements"], 3)

    def test_malformed_repeat_count_has_an_actionable_error(self):
        first, second = run_fixture("a"), run_fixture("b")
        second["repeats"] = None
        with self.assertRaisesRegex(ValueError, "repeat count"):
            compare_runs(first, second)

    def test_matching_random_seeds_do_not_establish_a_controlled_run(self):
        first, second = run_fixture("a"), run_fixture("b")
        for report in (first, second):
            report["generation_options"]["seed"] = -1
        self.assertTrue(compare_runs(first, second)["delta_blockers"])
