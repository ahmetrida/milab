"""Transfer ownership and reconciliation. No registry or model server needed."""

from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest import TestCase
from unittest.mock import patch

from localinferencelab.catalogue import MODELS
from localinferencelab.desktop import Desktop
from localinferencelab.downloads import Downloads
from localinferencelab.history import History
from localinferencelab.ollama import RunCancelled, pull_model, request


class TransferTests(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.store = History(Path(root) / "history.sqlite3")
        self.model = MODELS["smollm2:135m"]
        self.match = {"name": self.model.tag, "digest": "sha256:" + self.model.manifest}
        self.disk = self.enterContext(patch("localinferencelab.downloads.model_disk_free", return_value=None))
        self.registry = self.enterContext(patch("localinferencelab.downloads.verify_manifest"))
        self.tags = self.enterContext(patch("localinferencelab.downloads.request", return_value={"models": []}))
        self.pull = self.enterContext(patch("localinferencelab.downloads.pull_model"))
        self.owner = Downloads(self.store.path)
        self.addCleanup(self.owner.close)

    def finish(self):
        key = self.owner.start(self.model)
        self.owner._thread.join(5)
        self.assertIsNone(self.owner.owned())
        return self.owner.state(key)

    def test_completed_elsewhere_skips_pull_and_does_not_invent_transferred_bytes(self):
        self.tags.return_value = {"models": [self.match]}
        result = self.finish()
        self.assertEqual((result["state"], result["stage"], result["completed"]),
                         ("complete", "Already Installed", 0))
        self.registry.assert_called_once_with(self.model)
        self.pull.assert_not_called()
        self.assertEqual(self.tags.call_count, 1)

    def test_ambiguous_remote_or_conflicting_entries_block_a_pull(self):
        for change in ({"digest": "0" * 64}, {"digest": None}, {"remote_model": "cloud"},
                       {"remote_host": "example.invalid"}, {"name": self.model.tag.upper()},
                       {"name": "library/" + self.model.tag}):
            with self.subTest(change=change):
                self.tags.return_value = {"models": [{**self.match, **change}]}
                self.assertEqual(self.finish()["state"], "failed")
        self.tags.return_value = {"models": [self.match, self.match]}
        self.assertEqual(self.finish()["state"], "failed")
        self.pull.assert_not_called()

    def test_service_loss_or_reduced_space_during_verification_blocks_the_pull(self):
        self.tags.side_effect = RuntimeError("Service unavailable")
        self.assertEqual(self.finish()["state"], "failed")
        self.tags.side_effect = None
        self.disk.side_effect = [None, 0]
        self.assertIn("space", self.finish()["error"])
        self.pull.assert_not_called()

    def test_fast_progress_is_flushed_and_a_full_bar_does_not_prove_installation(self):
        def all_layers(_tag, *, progress, maximum_bytes, **_kwargs):
            progress("Downloading Layers", 1)
            progress("Downloading Layers", maximum_bytes)

        self.pull.side_effect = all_layers
        for listed, status in (([], "failed"), ([{**self.match, "digest": None}], "failed"),
                               ([self.match], "complete")):
            with self.subTest(listed=listed):
                self.tags.side_effect = [{"models": []}, {"models": listed}]
                result = self.finish()
                self.assertEqual(result["state"], status)
                self.assertEqual(result["completed"], self.model.download_bytes)
                self.assertEqual(result["completed"], result["total"])
        self.assertEqual(self.pull.call_count, 3)
        self.assertEqual(self.tags.call_count, 6)

    def test_one_stream_aggregates_layer_progress_before_digest_verification(self):
        events = []
        model = self.model
        layers = [
            {"status": "pulling manifest"},
            {"status": "pulling", "digest": "sha256:" + "a" * 64, "total": 40, "completed": 12},
            {"status": "pulling", "digest": "sha256:" + "b" * 64, "total": 80, "completed": 80},
            {"status": "pulling", "digest": "sha256:" + "a" * 64, "total": 40, "completed": 40},
            {"status": "verifying sha256 digest"},
            {"status": "success"},
        ]

        class Peer(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def reply(self, body):
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                events.append(self.path)
                rows = [{"name": model.tag, "digest": model.manifest}] if len(events) == 3 else []
                self.reply(json.dumps({"models": rows}).encode())

            def do_POST(self):
                events.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.reply(b"".join(json.dumps(frame).encode() + b"\n" for frame in layers))

        with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
            worker = Thread(target=peer.serve_forever, kwargs={"poll_interval": .05}, daemon=True)
            worker.start()
            try:
                # Exercise the actual bounded HTTP client, pointed only at this test peer.
                self.tags.side_effect = request
                self.pull.side_effect = pull_model
                with patch("localinferencelab.ollama.OLLAMA_PORT", peer.server_port):
                    result = self.finish()
            finally:
                peer.shutdown()
                worker.join(5)
        self.assertEqual(events, ["/api/tags", ("/api/pull", {"model": model.tag, "stream": True}), "/api/tags"])
        self.assertEqual((result["state"], result["completed"]), ("complete", 120))
        self.assertNotEqual(result["completed"], result["total"])

    def test_observer_cannot_stop_duplicate_or_own_the_transfer(self):
        waiting = Event()

        def hold(_tag, *, progress, cancel, **_kwargs):
            progress("Downloading Layers", 123)
            waiting.set()
            cancel.wait(10)
            raise RunCancelled()

        self.pull.side_effect = hold
        observer = Desktop(History(self.store.path))
        self.addCleanup(observer.close)
        key = self.owner.start(self.model)
        try:
            self.assertTrue(waiting.wait(5))
            seen = observer.execute("hello", {})["activity"]["download"]
            self.assertEqual(seen["completed"], 123)
            self.assertFalse(seen["owned"])
            with self.assertRaisesRegex(ValueError, "different session"):
                observer.transfers.cancel(key)
            with self.assertRaisesRegex(ValueError, "different session"):
                observer.execute("cancel", {"id": key})
            with self.assertRaises((ValueError, RuntimeError)):
                observer.transfers.start(self.model)
            self.assertFalse(self.owner.state(key)["cancel_requested"])
        finally:
            self.owner.cancel(key)
            self.owner.close()
        ended = observer.execute("activity", {})["download"]
        self.assertEqual((ended["state"], ended["completed"]), ("stopped", 123))
        self.pull.assert_called_once()

    def test_cancel_during_final_preflight_stops_before_a_pull(self):
        entered, release = Event(), Event()

        def slow_check(*_args, **_kwargs):
            entered.set()
            release.wait(5)
            return {"models": []}

        self.tags.side_effect = slow_check
        key = self.owner.start(self.model)
        try:
            self.assertTrue(entered.wait(5))
            self.owner.cancel(key)
        finally:
            release.set()
            self.owner.close()
        self.assertEqual(self.owner.state(key)["state"], "stopped")
        self.pull.assert_not_called()

    def test_missing_finish_write_recovers_offline_without_another_pull(self):
        with closing(sqlite3.connect(self.owner.path)) as db, db:
            db.execute("CREATE TRIGGER reject_finish BEFORE UPDATE OF state ON downloads "
                       "WHEN NEW.state != 'running' BEGIN SELECT RAISE(ABORT, 'fixture'); END")
        self.tags.side_effect = [{"models": []}, {"models": [self.match]}]
        result = self.finish()
        self.assertEqual(result["state"], "running")
        with closing(sqlite3.connect(self.owner.path)) as db, db:
            db.execute("DROP TRIGGER reject_finish")
            db.execute("UPDATE downloads SET heartbeat=0 WHERE id=?", (result["id"],))
        reopened = Desktop(History(self.store.path))
        self.addCleanup(reopened.close)
        seen = reopened.execute("hello", {})["activity"]["download"]
        self.assertEqual(seen["state"], "interrupted")
        self.assertFalse(seen["owned"])
        self.pull.assert_called_once()
        self.assertEqual(self.tags.call_count, 2)
