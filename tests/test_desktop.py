from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from localinferencelab.desktop import Desktop
from localinferencelab.history import History, utc_now
from localinferencelab.worker import MAX_REQUEST, serve


TAG = "fixture:demo"
DIGEST = "a" * 64
INVENTORY = ("1", {TAG: {"digest": DIGEST}})
PLAN = dict(model=TAG, digest=DIGEST, preset="exact-check-v1", custom=[], repeats=3,
            output_tokens=128, temperature=0.2, seed=0, context_length=4096, think=None,
            cold_start=False, observe_runtime=True, request_timeout=90, run_timeout=270)


def message(number, op="history", fields=None, version=1):
    args = {"query": "", "offset": 0} if fields is None else fields
    return (json.dumps({"v": version, "id": number, "op": op, "args": args}) + "\n").encode()


class DesktopTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "history.sqlite3"
        self.history = History(self.path)
        self.app = Desktop(self.history)
        self.addCleanup(self.app.close)

    def exchange(self, data):
        destination = BytesIO()
        serve(BytesIO(data), destination, self.path)
        return [json.loads(line) for line in destination.getvalue().splitlines()]

    def test_bad_version_duplicate_keys_oversize_nonfinite_and_replay_stop_the_session(self):
        valid = message(2)
        for raw in (
            message(1, version=2), message(True), message(1, version=True),
            b'{"op":"start","op":"cancel"}' + b"\n", b"\xff\n", b"[" * 4000 + b"\n",
            b'{"field": NaN}' + b"\n", b" " * MAX_REQUEST + b"\n",
        ):
            replies = self.exchange(raw + valid)
            self.assertEqual(len(replies), 1)
            self.assertTrue(replies[0]["error"])
        first, second = self.exchange(valid + valid + message(3))
        self.assertFalse(first["error"])
        self.assertEqual(second["id"], 0)
        self.assertTrue(second["error"])

    def test_unknown_fields_commands_and_paths_are_rejected_without_echo(self):
        messages = [
            message(1, "shell", {"command": "private"}),
            message(2, "history", {"query": "", "offset": 0, "path": "private"}),
            message(3, "export", {"id": "f" * 32, "format": "private"}),
            message(4, "detail", {"id": "../private"}),
            message(5, "compare", {"ids": ["a" * 32] * 2}),
            message(6, "compare", {"ids": ["a" * 32] * 6}),
        ]
        replies = self.exchange(b"".join(messages + [message(7)]))
        self.assertEqual(len(replies), 7)
        self.assertTrue(all(r["error"] for r in replies[:-1]))
        self.assertNotIn("private", str(replies))
        self.assertEqual(replies[-1]["result"]["total"], 0)

    @patch("localinferencelab.planning.inventory")
    def test_review_blocks_a_literal_local_suffix_before_contacting_ollama(self, inventory):
        self.app.connected = True
        with self.assertRaisesRegex(ValueError, ":latest"):
            self.app.execute("review", {**PLAN, "model": "fixture:local"})
        inventory.assert_not_called()
        self.assertIsNone(self.app.pending)

    @patch("localinferencelab.library.request")
    def test_new_profile_does_not_contact_ollama_or_accept_one_agreement(self, request):
        initial = self.app.execute("hello", {})
        self.assertEqual(len(initial["tasks"]), 10)
        self.assertEqual(len(initial["workloads"]), 43)
        for terms, usage in ((False, True), (True, False), (1, True)):
            with self.assertRaises(ValueError):
                self.app.execute("connect", {"terms": terms, "usage": usage})
        with self.assertRaisesRegex(ValueError, "Start"):
            self.app.execute("review", PLAN)
        request.assert_not_called()

    @patch("localinferencelab.planning.inventory", return_value=INVENTORY)
    @patch("localinferencelab.planning.request", return_value={"capabilities": ["completion", "thinking"]})
    def test_new_handshake_clears_approval_and_connection_even_if_worker_survived(self, show, inventory):
        self.app.connected = True
        plan = self.app.execute("review", PLAN)
        approval = {"review_id": plan["review_id"]}
        self.assertIsNone(self.app.execute("hello", {})["library"]["version"])
        with self.assertRaisesRegex(ValueError, "Start Local AI"):
            self.app.execute("start", approval)
        self.app.connected = True
        with self.assertRaisesRegex(ValueError, "expired"):
            self.app.execute("start", approval)
        self.assertEqual(self.history.list(), [])

    @patch("localinferencelab.planning.inventory", return_value=INVENTORY)
    @patch("localinferencelab.planning.request", return_value={"capabilities": ["completion", "thinking"]})
    def test_long_context_warning_distinguishes_fit_from_an_actual_request(self, show, inventory):
        self.app.connected = True
        for context, warning in ((4096, False), (8192, True)):
            preview = self.app.execute("review", {**PLAN, "context_length": context})
            self.assertEqual(any("short-context fit" in s for s in preview["warnings"]), warning)
            self.assertEqual(preview["settings"]["context_length"], context)
        self.assertEqual(self.history.list(), [])

    @patch("localinferencelab.planning.inventory", return_value=INVENTORY)
    @patch("localinferencelab.planning.request", return_value={"capabilities": ["completion", "thinking"]})
    def test_review_is_single_use_and_cannot_be_modified_at_start(self, show, inventory):
        self.app.connected = True
        preview = self.app.execute("review", PLAN)
        self.assertEqual((preview["total"], preview["measured"]), (12, 9))
        self.assertTrue(preview["keyed"])
        self.assertTrue(any("Thinking" in s for s in preview["warnings"]))
        approval = {"review_id": preview["review_id"]}
        with patch.object(self.app.jobs, "start") as start:
            start.return_value = "1" * 32
            with self.assertRaises(ValueError):
                self.app.execute("start", {**approval, "model": "another"})
            self.app.execute("start", approval)
            with self.assertRaises(ValueError):
                self.app.execute("start", approval)
            start.assert_called_once()
            self.assertEqual(start.call_args.kwargs["expected_digest"], DIGEST)
            self.assertEqual(start.call_args.kwargs["temperature"], 0.2)

    @patch("localinferencelab.planning.inventory", return_value=INVENTORY)
    @patch("localinferencelab.planning.request", return_value={"capabilities": ["completion"]})
    def test_custom_draft_never_becomes_an_exact_check_and_can_expire_or_be_discarded(self, show, inventory):
        self.app.connected = True
        settings = {**PLAN, "preset": None, "custom": ["private"]}
        preview = self.app.execute("review", settings)
        self.assertFalse(preview["keyed"])
        self.assertEqual(preview["prompts"], ["private"])
        with patch("localinferencelab.desktop.monotonic", return_value=float("inf")):
            with self.assertRaisesRegex(ValueError, "expired"):
                self.app.execute("start", {"review_id": preview["review_id"]})
        next_plan = self.app.execute("review", settings)
        self.app.execute("discard", {"review_id": next_plan["review_id"]})
        self.assertIsNone(self.app.pending)
        self.assertEqual(self.history.list(), [])

    @patch("localinferencelab.planning.inventory")
    def test_inputs_are_bounded_before_contacting_ollama(self, inventory):
        self.app.connected = True
        for invalid in (
            {"temperature": True}, {"temperature": 2.1}, {"think": 1}, {"seed": 1.25}, {"output_tokens": 0},
            {"custom": ["override"]}, {"run_timeout": True}, {"model": "alias-cloud:latest"},
            {"preset": None, "custom": ["x"] * 101}, {"preset": None, "custom": ["x\x00"]},
            {"preset": None, "custom": ["x" * 16000] * 100}, {"extra": True}, {"context_length": None},
        ):
            with self.subTest(keys=list(invalid)), self.assertRaises(ValueError):
                self.app.execute("review", {**PLAN, **invalid})
        inventory.assert_not_called()

    def test_another_session_cannot_cancel_an_active_run(self):
        key = self.history.start({"created_at": utc_now(), "prompt_count": 1, "repeats": 1, "model": TAG})
        self.assertFalse(self.app.execute("activity", {})["run"]["owned"])
        with self.assertRaises(ValueError):
            self.app.execute("cancel", {"id": key})
        self.assertFalse(self.history.job_state(key)["cancel_requested"])

    def test_history_search_and_export_keep_local_details_out_of_shared_copy(self):
        key = self.history.start({"created_at": utc_now(), "prompt_count": 1, "repeats": 1,
                                  "model": "private-tag", "prompt_sha256": "private-fingerprint",
                                  "hardware": {"processor": "private-cpu"}})
        self.history.finish(key, "failed", "private-error")
        page = self.app.execute("history", {"query": "private", "offset": 0})
        self.assertEqual(page["total"], 1)
        self.assertEqual(self.app.execute("detail", {"id": key})["model"], "private-tag")
        self.assertEqual(self.app.execute("history", {"query": "' OR 1=1", "offset": 0})["total"], 0)
        for kind in ("csv", "json", "html"):
            content = self.app.execute("export", {"id": key, "format": kind})["content"]
            self.assertNotIn("private-", content)

    @patch("localinferencelab.planning.inventory", return_value=INVENTORY)
    @patch("localinferencelab.planning.request", return_value={"capabilities": ["completion"]})
    @patch("localinferencelab.preflight.shutil.disk_usage")
    def test_low_space_at_review_or_start_never_reserves_a_run(self, usage, show, inventory):
        self.app.connected = True
        # Enough for all nine repeats and three warm-ups, but not three unloaded trials.
        usage.return_value.free = 1024**2 + 12 * 2048
        plan = self.app.execute("review", PLAN)
        usage.assert_called_once_with(self.path.parent)
        with self.assertRaisesRegex(ValueError, "free space for benchmark history"):
            self.app.execute("review", {**PLAN, "cold_start": True})
        with self.assertRaisesRegex(ValueError, "expired"):
            self.app.execute("start", {"review_id": plan["review_id"]})
        plan = self.app.execute("review", PLAN)
        usage.return_value.free -= 1
        with patch("localinferencelab.jobs.run") as run:
            with self.assertRaisesRegex(ValueError, "free space for benchmark history"):
                self.app.execute("start", {"review_id": plan["review_id"]})
            usage.return_value.free += 1
            with self.assertRaisesRegex(ValueError, "expired"):
                self.app.execute("start", {"review_id": plan["review_id"]})
            run.assert_not_called()
        self.assertEqual(self.history.list(), [])
        self.assertIsNone(self.app.jobs.current())
        self.assertEqual(self.app.execute("review", PLAN)["total"], 12)
        usage.side_effect = PermissionError("private path")
        with self.assertRaisesRegex(ValueError, "Check folder access") as error:
            self.app.execute("review", PLAN)
        self.assertNotIn("private", str(error.exception))
        self.assertIsNone(self.app.pending)

    def test_planned_trials_are_available_offline_and_match_review(self):
        counts = {"prompts": 3, "repeats": 3, "cold_start": True}
        estimate = self.app.execute("estimate", counts)
        self.assertEqual(estimate, {"total": 15, "measured": 9, "unloaded": 3, "warmups": 3})
        self.assertEqual(self.app.execute("estimate", {**counts, "prompts": 120, "repeats": 20})["total"], 2640)
        for override in ({"prompts": 0}, {"prompts": 121}, {"repeats": True}, {"repeats": 21},
                         {"repeats": -1}, {"cold_start": 1}, {"extra": 0}):
            with self.assertRaises(ValueError):
                self.app.execute("estimate", {**counts, **override})
        self.app.connected = True
        with (patch("localinferencelab.planning.inventory", return_value=INVENTORY),
              patch("localinferencelab.planning.request", return_value={"capabilities": ["completion"]})):
            review = self.app.execute("review", {**PLAN, "cold_start": True})
        self.assertEqual(estimate, {k: review[k] for k in estimate})

    def test_progress_recovers_counters_and_observes_another_sessions_final_status(self):
        key = self.history.start({"created_at": utc_now(), "prompt_count": 1, "repeats": 4,
                                  "model": TAG, "preset": "exact-check-v1",
                                  "load_policy": "unloaded_then_warmup"})
        rows = [
            {"repeat": -1, "cold_start": True}, {"repeat": 0, "warmup": True},
            {"repeat": 1, "has_thinking": True, "has_answer": False, "done_reason": "length"},
            {"repeat": 2, "has_answer": True, "done_reason": "stop"},
            {"repeat": 3, "has_answer": True, "done_reason": "length"},
            {"repeat": 4, "status": "cancelled"},
        ]
        for sequence, row in enumerate(rows[:4], start=1):
            self.history.add_trial(key, sequence, row)
        observed = self.app.execute("activity", {})["run"]
        self.assertEqual((observed["saved"], observed["total"], observed["planned"]), (4, 6, 4))
        self.assertEqual((observed["completed"], observed["answers"]["complete"]), (2, 1))
        self.assertEqual((observed["model"], observed["label"]), (TAG, "Exact Check V1"))
        with patch.object(self.history, "trial_window", wraps=self.history.trial_window) as read:
            self.assertEqual(observed, self.app.execute("activity", {})["run"])
            read.assert_not_called()
            for sequence, row in enumerate(rows[4:], start=5):
                self.history.add_trial(key, sequence, row)
            resumed = Desktop(self.history)
            self.addCleanup(resumed.close)
            current = resumed.execute("activity", {})["run"]
            self.assertEqual(current, self.app.execute("activity", {})["run"])
            read.assert_called_with(key, 4, 6)
        self.history.finish(key, "cancelled", None)
        final = self.app.execute("activity", {})["run"]
        self.assertEqual(final["status"], "cancelled")
        self.assertFalse(final["owned"])
        self.assertEqual(final["completed"], 3)
        self.assertEqual(final["answers"]["truncated"], 2)
        self.assertEqual(final["answers"]["thinking_only"], 1)
        self.assertEqual(final["answers"], self.app.execute("detail", {"id": key})["answers"])
        next_id = self.history.start({"created_at": utc_now(), "prompt_count": 1, "repeats": 3, "model": TAG})
        active = self.app.execute("activity", {})["run"]
        self.assertEqual(active["id"], next_id)
        self.assertEqual(active["answers"]["truncated"], 0)

    @patch("localinferencelab.desktop.inventory", side_effect=RuntimeError("Lost connection"))
    def test_lost_connection_requires_a_fresh_review_and_explicit_reconnect(self, inventory):
        self.app.connected = True
        with (patch("localinferencelab.planning.inventory", return_value=INVENTORY),
              patch("localinferencelab.planning.request", return_value={"capabilities": ["completion"]})):
            preview = self.app.execute("review", PLAN)
        with self.assertRaisesRegex(RuntimeError, "Lost connection"):
            self.app.execute("refresh", {})
        self.assertFalse(self.app.connected)
        self.assertIsNone(self.app.pending)
        with self.assertRaisesRegex(ValueError, "Start Local AI"):
            self.app.execute("start", {"review_id": preview["review_id"]})
        self.assertIsNone(self.app.execute("refresh", {})["version"])
        inventory.assert_called_once_with()
