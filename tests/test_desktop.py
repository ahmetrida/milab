from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from localinferencelab.desktop import Desktop
from localinferencelab.history import History, utc_now
from localinferencelab.worker import MAX_REQUEST, serve


TAG = "fixture:local"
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
