import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from localinferencelab.comparison import COMPARISON_VERSION
from localinferencelab.core import run
from localinferencelab.desktop import Desktop
from localinferencelab.history import History
from localinferencelab.load_readings import SOURCE, cpu_percent, linux_times, load_summary
from localinferencelab.reports import FORMATS


class HostLoadTests(TestCase):
    def test_cpu_counter_intervals_ignore_guest_ticks_and_reject_unusable_differences(self):
        self.assertEqual(linux_times("cpu 10 2 3 100 4 5 6 7 8 90"), (137, 104))
        for line in ("", "cpu1 1 2 3 4 5 6 7 8", "cpu bad 2 3 4 5 6 7 8", "cpu 1 2"):
            self.assertIsNone(linux_times(line))
        self.assertEqual(cpu_percent((100, 50), (150, 60)), 80)
        self.assertEqual(cpu_percent((100, 50), (150, 100)), 0)
        self.assertEqual(cpu_percent((100, 50), (150, 50)), 100)
        for invalid in (None, (100, 50), (70, 30), (130, 49), (110, 77)):
            self.assertIsNone(cpu_percent((100, 50), invalid))

    def test_ignores_non_measured_and_unusable_readings_without_losing_zeros(self):
        def sample(cpu, ram, **changes):
            reading = {"source": SOURCE, "busy_percent": cpu, "available_ram": ram}
            return {"host_reading": reading, "status": "complete", "repeat": 1, **changes}

        report = {"observe_runtime": True, "samples": [
            sample(30, 1000), sample(0, 0), sample(99, 100, warmup=True), sample(60, 110, cold_start=True),
            sample(100, 50, status="cancelled"), sample(-1, True), sample(float("nan"), -1), sample(True, 2**54),
        ]}
        self.assertEqual(load_summary(report), {"cpu_intervals": 2, "median_busy": 15,
                                                "ram_samples": 2, "lowest_available": 0})
        self.assertIsNone(load_summary({**report, "observe_runtime": False}))
        self.assertIsNone(load_summary({"observe_runtime": True, "samples": [{"repeat": 1}]}))

    @patch("localinferencelab.core.generate")
    @patch("localinferencelab.core.request")
    @patch("localinferencelab.core.cpu_times", return_value=(500, 100))
    @patch("localinferencelab.core.after_request")
    def test_desktop_only_samples_measured_calls_and_never_shares_load(self, after, before, request, generate):
        tag, digest = "test:1", "c" * 64
        tags = {"models": [{"name": tag, "digest": digest}]}
        after.return_value = dict(source=SOURCE, busy_percent=53.43719, available_ram=5897123441)
        generate.side_effect = lambda *args, **kwargs: dict(prompt_tokens=4, prompt_eval_ns=80, output_tokens=2,
                                                           generation_ns=40, has_answer=True, done_reason="stop")
        with TemporaryDirectory() as root:
            history = History(Path(root) / "history.sqlite3")
            ids = []
            for enabled in (False, True, True):
                request.side_effect = [tags, {"version": "1"}, {"capabilities": ["completion"]}, tags, tags]
                result = run(tag, ["a"], "hash", 3, 16, observe_runtime=enabled, expected_digest=digest,
                             history=history, context_length=1024)
                self.assertFalse("host_reading" in result["samples"][0])
                self.assertEqual(sum("host_reading" in item for item in result["samples"]), 3 if enabled else 0)
                ids.append(result["run_id"])
            self.assertEqual((before.call_count, after.call_count), (6, 6))
            app = Desktop(History(history.path))
            try:
                self.assertIsNone(app.execute("detail", {"id": ids[0]})["host_load"])
                local = app.execute("detail", {"id": ids[1]})
                self.assertEqual(local["host_load"]["median_busy"], 53.43719)
                self.assertNotIn("host_reading", json.dumps(local["samples"]))
                for fmt in FORMATS:
                    for output in [
                        app.execute("export", {"id": ids[1], "format": fmt}),
                        app.execute("export_comparison", {"ids": ids[1:], "method": COMPARISON_VERSION, "format": fmt}),
                    ]:
                        for private in ("53.43719", "5897123441", "host_reading", "busy_percent", "host_load"):
                            self.assertNotIn(private, output["content"])
            finally:
                app.close()
