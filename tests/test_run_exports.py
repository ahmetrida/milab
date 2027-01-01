"""Check the exact run documents offered by the offline desktop worker."""

import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from localinferencelab.catalogue import MODELS
from localinferencelab.desktop import Desktop
from localinferencelab.history import History, utc_now
from localinferencelab.metrics import summarize
from localinferencelab.presets import PRESETS
from localinferencelab.reports import REDACTION_VERSION, shareable_report, write_report
from localinferencelab.worker import MAX_REPLY
from test_evidence import experiment


def rendered(report, kind):
    output = io.StringIO(newline="")
    write_report(report, output, kind)
    return output.getvalue()


class RunExportTests(unittest.TestCase):
    def test_desktop_redacts_free_text_and_ids_and_preserves_local_details(self):
        secret = '=secret("ñ")<script>'
        with TemporaryDirectory() as directory:
            history = History(Path(directory) / "history.sqlite3")
            key = history.start({
                "created_at": utc_now(), "model": secret, "model_digest": secret,
                "model_identity": "matched_at_start_and_end", "engine_version": secret,
                "platform": "Linux-" + secret, "quantization": secret, "hardware": {"machine": secret},
                "preset": secret, "prompt_count": 1, "prompt_sha256": secret, "repeats": 3,
                "generation_options": {"temperature": 0.2, "seed": 0, "num_ctx": {"path": secret}},
                "runtime_observation": {"source": secret, "context_length": 2048},
                "load_policy": secret, "includes_output_text": True, "limits": [secret],
            })
            history.add_trial(key, 1, {
                "repeat": 1, "prompt_index": 0, "status": "complete", "has_answer": True,
                "response": secret, "thinking": secret, "first_output_kind": secret,
                "error": secret, "done_reason": secret, "elapsed_ns": 10, "prompt_tokens": 0,
            })
            history.finish(key, "failed", secret)
            app = Desktop(history)
            try:
                app.execute("rename", {"id": key, "revision": key, "kind": "run", "title": secret})
                for kind in ("html", "csv", "json"):
                    args = {"id": key, "format": kind}
                    content = app.execute("export", args)["content"]
                    self.assertEqual(content, app.execute("export", args)["content"])
                    for marker in (secret, "secret", "<script", key):
                        self.assertNotIn(marker, content)
                    self.assertIn(REDACTION_VERSION, content)
                shared = json.loads(content)
                self.assertNotIn("run_id", shared)
                self.assertNotIn("model_digest", shared)
                self.assertNotIn("prompt_sha256", shared)
                self.assertFalse(shared["includes_output_text"])
                self.assertEqual(shared["samples"][0]["prompt_tokens"], 0)
                self.assertEqual(shared["samples"][0]["done_reason"], "other")
                self.assertEqual(shared["runtime_observation"]["context_length"], 2048)
                local = app.execute("detail", {"id": key})
                self.assertEqual(local["title"], secret)
                self.assertEqual(local["run_id"], key)
                self.assertEqual(local["engine_version"], secret)
            finally:
                app.close()

    def test_legacy_json_keeps_identity_and_opt_in_answers_stay_out_of_other_formats(self):
        record = experiment(["correct"])
        model = MODELS["qwen2.5:0.5b"]
        record.update(run_id="local-id", includes_output_text=True, model=model.tag,
                      model_digest=model.manifest, quantization="Q4_K_M", engine_version="0.15.3")
        record["samples"][0]["response"] = "retained answer"
        report = shareable_report(summarize(record))
        shared = json.loads(rendered(report, "json"))
        for field in ("run_id", "model", "model_digest", "quantization", "engine_version", "prompt_sha256"):
            self.assertEqual(shared[field], record[field])
        self.assertEqual(shared["samples"][0]["response"], "retained answer")
        for kind in ("html", "csv"):
            self.assertNotIn("retained answer", rendered(report, kind))
        record["prompt_count"] = 1
        shared = shareable_report(summarize(record), include_run_id=False)
        self.assertNotIn("prompt_sha256", shared)
        self.assertIsNone(shared["preset"])

    def test_printable_html_is_inert_and_uses_short_labelled_tables(self):
        record = experiment(["correct", "thinking_only"])
        record["samples"].insert(0, {"cold_start": True, "prompt_index": 0, "repeat": -1})
        record["samples"].insert(1, {"warmup": True, "prompt_index": 0, "repeat": 0})
        report = shareable_report(summarize(record), include_run_id=False)
        page = rendered(report, "html")
        for value in ("Exact Check V1", "Prompt 1 · Unloaded", "Prompt 1 · Warm-up", "Prompt 1 · Repeat 1",
                      "thinking only", "output limit", "Hidden for privacy", "Print", "@media print",
                      "default-src 'none'", "nanoseconds", "Generation tokens/s", "First answer"):
            self.assertIn(value, page)
        self.assertNotIn(PRESETS["exact-check-v1"].prompts[0], page)
        self.assertNotIn("<script", page)
        self.assertLessEqual(max(part.count('scope="col"') for part in page.split("</thead>")), 6)
        self.assertEqual(page.count("<table "), page.count('role="region" tabindex="0"'))
        empty = rendered(shareable_report(summarize(experiment([]))), "html")
        self.assertIn("No trials were recorded", empty)
        self.assertIn("Inconclusive", empty)

    def test_csv_quotes_multiline_text_and_keeps_distinct_missing_and_zero_values(self):
        record = summarize(experiment(["correct"]))
        record["samples"][0].update(prompt_tokens=0, output_tokens=None, error=' =SUM(2,3)\r\n"café"')
        row, = csv.DictReader(io.StringIO(rendered(record, "csv"), newline=""))
        self.assertEqual(row["error"], "' =SUM(2,3)\r\n\"café\"")
        self.assertEqual((row["prompt_tokens"], row["output_tokens"]), ("0", ""))
        self.assertEqual(row["correct_over_plan_fraction"], str(1 / 9))

    def test_largest_desktop_plan_fits_the_worker_reply_without_truncation(self):
        samples = [
            {"prompt_index": index, "repeat": repeat, "warmup": repeat == 0, "cold_start": repeat == -1,
             "status": "complete", "has_answer": True, "done_reason": "stop", "elapsed_ns": 1000000000,
             "first_output_kind": "thinking_and_answer", "first_output_ns": 123456789, "output_tokens": 128}
            for index in range(120) for repeat in range(-1, 21)
        ]
        report = shareable_report(summarize({"samples": samples, "prompt_count": 120, "repeats": 20}))
        for kind in ("json", "html", "csv"):
            content = rendered(report, kind)
            self.assertLess(len(json.dumps({"content": content}).encode()) + 128, MAX_REPLY)
            if kind == "html":
                self.assertIn("Prompt 120 · Repeat 20", content)
            elif kind == "csv":
                self.assertEqual(sum(1 for _ in csv.DictReader(io.StringIO(content))), 2640)
            else:
                self.assertEqual(len(json.loads(content)["samples"]), 2640)
