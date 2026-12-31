"""Independent, deterministic checks of the optional bank subset and its output contract."""

import json
import re
from io import StringIO
from unittest import TestCase
from unittest.mock import patch

from localinferencelab.core import run
from localinferencelab.evidence import has_exact_key
from localinferencelab.metrics import summarize
from localinferencelab.presets import evaluation_answers, exact_result
from localinferencelab.reports import shareable_report, write_report
from localinferencelab.workloads import FULL, LEVELS, STRICT, STRICT_KEYS, bank, builtins, lookup


class StrictCheckTests(TestCase):
    def test_independent_key_derivations_and_coverage(self):
        seq = 2
        for _ in range(5):
            seq = 3 * seq - 1
        answers = [
            49 + 38, 17 * 24 - 53, (83 * 47 - 101) // 25, 250 // 10, 320 * 115 // 100,
            19 - 7, (25 + 5) // 3, 28 + 2, 3 + 9 * 4, seq,
            "amber".upper(), ",".join("red,blue,green".split(",")[::-1]),
            "/".join(sorted("ada,jo,mei,li".split(","), key=lambda s: (len(s), s))),
            "City Pune, day Monday".split(",")[0].split()[1],
            ",".join(v for v in "X4 red J7 lime".split() if v[-1].isdigit()),
            json.dumps(sorted({int(v[1:]) for v in "A3 B7 C3 D2 E7".split()}), separators=(",", ":")),
            "MAP"[::-1], "".join(c for c in "MERIDIAN" if c not in "AEIOU"),
        ]
        strict = lookup(STRICT)
        self.assertEqual(strict.expected_answers, tuple(map(str, answers)))
        self.assertEqual(strict.workload()[1], "8512353f178e51e58a9458dcc7e318bd4adc2877a3ffd0f46850d9810309504e")
        self.assertEqual(len(set(strict.prompts)), 18)
        # The price is unchanged. Either order yields PP. Neither is a useful discriminator.
        self.assertEqual((27 + 9) // 4, 9)
        self.assertEqual(480 * 100 * 100 // (125 * 80), 480)
        self.assertEqual({s[0].upper() for s in "apple,pear,plum,mango".split(",") if len(s) == 4}, {"P"})
        for index in (90, 92, 120):
            self.assertNotIn(bank()[index - 1]["text"], strict.prompts)
        families = {}
        for row in bank():
            family = row["task"], row["family"]
            families.setdefault(family, []).append(row["level"])
        self.assertEqual(len(families), 40)
        self.assertTrue(all(tuple(levels) == LEVELS for levels in families.values()))
        for n, answer in STRICT_KEYS:
            if n < 100:
                self.assertNotIn(answer, re.findall(r"[0-9]+", bank()[n - 1]["text"]))

    def test_workload_method_and_exact_order_are_bound(self):
        prompts, fingerprint = lookup(STRICT).workload()
        for key in builtins():
            self.assertEqual(has_exact_key(dict(preset=key, prompt_count=18, prompt_sha256=fingerprint,
                                                evaluation="strict-text-v1")), key == STRICT)
        for key, texts, digest in ((None, prompts, fingerprint), (FULL, prompts, fingerprint),
                                   (STRICT, prompts[::-1], fingerprint), (STRICT, prompts, "other")):
            self.assertEqual(evaluation_answers(key, texts, digest), ())
        self.assertEqual(len(evaluation_answers(STRICT, prompts, fingerprint)), 18)
        self.assertFalse(has_exact_key(dict(preset=STRICT, prompt_count=18, prompt_sha256=fingerprint,
                                            evaluation="exact-answer-v1")))

    def test_strict_preserves_case_and_internal_spacing_and_requires_stop(self):
        for wrong, correct in (("amber", "AMBER"), ("X4, J7", "X4,J7"), ("[2,3, 7]", "[2,3,7]"),
                               ("87.", "87"), ("087", "87"), ("87 because…", "87")):
            self.assertEqual(exact_result(wrong, correct, "stop", strict=True), "incorrect")
            self.assertEqual(exact_result(" " + correct + "\n", correct, "stop", strict=True), "correct")
            self.assertEqual(exact_result(correct, correct, "length", strict=True), "truncated")
            self.assertEqual(exact_result(correct, correct, None, strict=True), "unverified")

    @patch("localinferencelab.core.generate")
    @patch("localinferencelab.core.request")
    def test_runner_never_sends_a_key_or_retains_answers_and_limits_scoring(self, request, generate):
        model_list = {"models": [{"name": "fixture", "digest": "a" * 64}]}
        request.side_effect = [model_list, {"version": "1.0"}, model_list]
        prompts, fingerprint = lookup(STRICT).workload()
        samples = []
        for i, expected in enumerate(lookup(STRICT).expected_answers):
            for repeat in range(2):
                samples.append(dict(prompt_tokens=12, prompt_eval_ns=15, output_tokens=3, generation_ns=5,
                                    elapsed_ns=25, done_reason="length" if i == 0 else "stop",
                                    has_answer=True, response=expected.lower() if i == 10 else expected))
        generate.side_effect = samples
        result = run("fixture", prompts, fingerprint, 1, 128, preset=STRICT)
        self.assertEqual(result["evaluation"], "strict-text-v1")
        self.assertEqual(len(result["samples"]), 36)
        for j, call in enumerate(generate.call_args_list):
            self.assertEqual(set(call.args[0]), {"model", "prompt", "options"})
            self.assertEqual(call.args[0]["prompt"], prompts[j // 2])
            self.assertEqual(call.kwargs["include_output"], j % 2 == 1)
        self.assertTrue(all("response" not in sample for sample in result["samples"]))
        for report in (result, shareable_report(result, include_run_id=False)):
            summary = report["evaluation_summary"]
            self.assertEqual((summary["correct"], summary["scored"], summary["planned"]), (16, 17, 18))
            self.assertAlmostEqual(summary["coverage"], 17 / 18)
            self.assertIn("Strict Check", report["findings"]["limits"])
        for fmt in ("html", "csv", "json"):
            file = StringIO()
            write_report(shareable_report(result, include_run_id=False), file, fmt)
            self.assertNotIn("X4,J7", file.getvalue())
            self.assertNotIn("Strict Check requires", file.getvalue())
        self.assertIsNone(summarize({**result, "model_identity": "changed"})["evaluation_summary"])
