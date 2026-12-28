import unittest

from localinferencelab.evidence import has_exact_key
from localinferencelab.preflight import validate_prompts
from localinferencelab.presets import PRESETS
from localinferencelab.workloads import FULL, LEVELS, TASKS, bank, builtins, task_key


class WorkloadTests(unittest.TestCase):
    def test_bank_has_distinct_prompts_in_each_task_and_level(self):
        all_prompts, fingerprint = builtins()[FULL].workload()
        self.assertEqual(fingerprint, "a49f32321c5bf1fa4b5ba0d62a6b1140bb93abcc5a17ba8fd94cf82de2209513")
        self.assertEqual(len(set(all_prompts)), 120)
        self.assertEqual(len(set(row["family"] for row in bank())), 40)
        for task in TASKS:
            prompts = builtins()[task_key(task, "All")].prompts
            self.assertEqual(len(prompts), 12)
            for level in LEVELS:
                subset = builtins()[task_key(task, level)].prompts
                self.assertEqual(len(subset), 4)
                self.assertTrue(set(subset) <= set(prompts) <= set(all_prompts))

    def test_only_verified_complete_bank_can_exceed_custom_limit(self):
        prompts, fingerprint = builtins()[FULL].workload()
        validate_prompts(prompts, preset=FULL, fingerprint=fingerprint)
        with self.assertRaises(ValueError):
            validate_prompts(prompts)
        with self.assertRaises(ValueError):
            validate_prompts(prompts, preset=FULL, fingerprint="altered")
        prompts[0] += " changed"
        with self.assertRaises(ValueError):
            validate_prompts(prompts, preset=FULL, fingerprint=fingerprint)

    def test_only_exact_check_supplies_grades(self):
        self.assertEqual(set(PRESETS), {"exact-check-v1", "quick-check-v1"})
        for name, preset in builtins().items():
            prompts, fingerprint = preset.workload()
            eligible = has_exact_key({"prompt_count": len(prompts), "prompt_sha256": fingerprint,
                                      "preset": name, "evaluation": "exact-answer-v1"})
            self.assertEqual(eligible, name == "exact-check-v1")
