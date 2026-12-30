"""Reopen the same profile without claiming jobs that belong to another session."""

from contextlib import closing, contextmanager
import multiprocessing
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from localinferencelab.catalogue import MODELS
from localinferencelab.core import run
from localinferencelab.desktop import Desktop
from localinferencelab.downloads import Downloads
from localinferencelab.history import History, STALE_SECONDS, utc_now
from localinferencelab.ollama import RunCancelled
from localinferencelab.presets import PRESETS

SAMPLE = dict(elapsed_ns=10, output_tokens=1, prompt_tokens=4, prompt_eval_ns=4, generation_ns=6,
              has_answer=True, done_reason="stop", response="private answer")
METADATA = [{"models": [{"name": "fixture:demo"}]}, {"version": "1.0.0"}]


def crash_during_request(path):
    """Run only in a disposable subprocess with no network or access to a user's profile."""
    def generate(*_args, **_kwargs):
        if send.call_count == 3:
            os._exit(79)
        return SAMPLE.copy()

    with (patch("localinferencelab.core.request", side_effect=METADATA),
          patch("localinferencelab.core.available_ram_bytes", return_value=None),
          patch("localinferencelab.core.generate", side_effect=generate) as send):
        run("fixture:demo", ["private prompt"], "hash", 3, 32, history=History(path))


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.store = History(Path(folder) / "history.sqlite3")
        self.base = dict(created_at=utc_now(), model="fixture:demo", prompt_count=1, repeats=3,
                         engine="ollama", model_identity="unavailable")
        self.transfer = Downloads(self.store.path)
        self.addCleanup(self.transfer.close)
        self.model = MODELS["smollm2:135m"]

    def app(self):
        app = Desktop(History(self.store.path))
        self.addCleanup(app.close)
        return app

    def test_older_reservation_without_counts_does_not_block_startup(self):
        key = self.store.start({"created_at": utc_now(), "model": "old:local"})
        self.store.finish(key, "interrupted", "Old session")
        app = self.app()
        self.assertIsNone(app.execute("hello", {})["activity"]["run"])
        self.assertEqual(app.execute("history", {"query": "", "offset": 0})["items"][0]["run_id"], key)

    def stale_run(self):
        with patch("time.time", return_value=100):
            key = self.store.start(self.base)
            for index in range(2):
                self.store.add_trial(key, index + 1, dict(prompt_index=0, repeat=index, warmup=index == 0,
                                                          has_answer=True, done_reason="stop", response="private"))
        return key

    def test_abrupt_exit_keeps_only_committed_trials_and_never_adopts_the_process(self):
        child = multiprocessing.get_context("spawn").Process(target=crash_during_request, args=(self.store.path,))
        child.start()
        try:
            child.join(20)
            self.assertEqual(child.exitcode, 79)
        finally:
            if child.is_alive():
                child.terminate()
                child.join(5)
            child.close()
        app = self.app()
        first = app.execute("hello", {})["activity"]["run"]
        self.assertEqual((first["saved"], first["completed"]), (2, 1))
        self.assertFalse(first["owned"])
        with patch("time.time", return_value=10**10):
            final = app.execute("activity", {})["run"]
        self.assertEqual(final["status"], "interrupted")
        stored = self.store.get(first["id"])
        self.assertEqual(len(stored["samples"]), 2)
        self.assertNotIn("private", str(stored))
        self.assertIsNone(self.store.active_run_id())
        with closing(sqlite3.connect(self.store.path)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))

    @patch("localinferencelab.core.available_ram_bytes", return_value=None)
    @patch("localinferencelab.core.request", side_effect=METADATA)
    def test_stop_between_trials_does_not_invent_an_attempt(self, _request, _ram):
        stop = Event()

        def finish_warmup(*_args, **_kw):
            stop.set()
            return SAMPLE.copy()

        with patch("localinferencelab.core.generate", side_effect=finish_warmup) as generate:
            row = run("fixture:demo", ["prompt"], "hash", 3, 32, history=self.store, cancel=stop)
        self.assertEqual(row["status"], "cancelled")
        self.assertEqual(len(row["samples"]), 1)
        self.assertEqual(row["execution"]["attempted"], 0)
        self.assertEqual(row["execution"]["not_attempted"], 3)
        generate.assert_called_once()

    @patch("localinferencelab.core.available_ram_bytes", return_value=None)
    @patch("localinferencelab.core.request", side_effect=METADATA)
    def test_failed_trial_write_withholds_unsaved_measurements(self, _request, _ram):
        with closing(sqlite3.connect(self.store.path)) as db:
            db.execute("CREATE TRIGGER reject_third BEFORE INSERT ON trials WHEN NEW.sequence=3 "
                       "BEGIN SELECT RAISE(ABORT, 'fixture private disk error'); END")
        with patch("localinferencelab.core.generate", side_effect=lambda *a, **k: SAMPLE.copy()) as generate:
            row = run("fixture:demo", ["prompt"], "hash", 3, 32, history=self.store, include_output=True)
        self.assertEqual(generate.call_count, 3)
        self.assertEqual(row["status"], "interrupted")
        self.assertEqual(row["execution"]["completed"], 1)
        self.assertIsNone(row["execution"]["not_attempted"])
        self.assertIn("free space", row["error"])
        self.assertNotIn("private", str(row))
        self.assertEqual(len(self.store.get(row["run_id"])["samples"]), 2)

    @patch("localinferencelab.core.available_ram_bytes", return_value=None)
    @patch("localinferencelab.core.request", side_effect=METADATA)
    def test_sqlite_full_then_progress_check_only_retries_the_interruption(self, request, ram):
        # Force SQLite's real SQLITE_FULL on both the third trial and the status
        # write. Constrain just this temporary database, never the host disk.
        app = self.app()
        with closing(sqlite3.connect(self.store.path)) as db:
            db.executescript("""
                CREATE TABLE space_probe (payload BLOB);
                CREATE TRIGGER trial_space BEFORE INSERT ON trials WHEN NEW.sequence = 3
                BEGIN INSERT INTO space_probe VALUES(zeroblob(131072)); END;
                CREATE TRIGGER status_space BEFORE UPDATE OF status ON runs WHEN NEW.status = 'interrupted'
                BEGIN INSERT INTO space_probe VALUES(zeroblob(131072)); END;
            """)
        original = app.history._connect
        errors = []

        @contextmanager
        def bounded(*, write=False):
            with original(write=write) as db:
                # Leave room for ordinary metadata and the first two trials.
                cap = db.execute("PRAGMA page_count").fetchone()[0] + 8
                db.execute(f"PRAGMA max_page_count = {cap}")
                try:
                    yield db
                except sqlite3.Error as exc:
                    errors.append(exc.sqlite_errorcode)
                    raise

        with patch("localinferencelab.core.generate", side_effect=lambda *a, **k: SAMPLE.copy()) as generate:
            with patch.object(app.history, "_connect", bounded):
                key = app.jobs.start(model="fixture:demo", prompts=["prompt"], prompt_hash="hash",
                                     repeats=3, output_tokens=32, preset=None)
                app.jobs._thread.join(10)
                self.assertIsNone(app.jobs.owned())
                state = app.execute("activity", {})["run"]
                self.assertTrue(state["storage_pending"])
                self.assertFalse(state["owned"])
                self.assertFalse(state["finished"])
                self.assertEqual((state["saved"], state["completed"]), (2, 1))
                self.assertIn("Free space", state["error"])
                self.assertNotIn("private", str(state))
                self.assertEqual(app.jobs.current(), key)
                self.assertGreaterEqual(len(errors), 2)
                self.assertEqual(set(errors), {sqlite3.SQLITE_FULL})
            with closing(sqlite3.connect(self.store.path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM space_probe").fetchone(), (0,))
                db.execute("DROP TRIGGER status_space")
                db.execute("DROP TRIGGER trial_space")
            restored = app.execute("activity", {})["run"]
            self.assertTrue(restored["finished"])
            self.assertEqual(restored["status"], "interrupted")
            self.assertNotIn("storage_pending", restored)
            self.assertEqual(restored["saved"], 2)
            self.assertEqual(app.execute("activity", {})["run"], restored)
            self.assertEqual(generate.call_count, 3)
            self.assertEqual(request.call_count, 2)
        self.assertEqual(self.app().execute("hello", {})["activity"]["run"]["id"], key)
        self.assertNotIn("private", str(self.store.get(key)))
        with closing(sqlite3.connect(self.store.path)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))

    def test_pending_storage_recovery_respects_a_different_sessions_terminal_state(self):
        app = self.app()
        with (patch("localinferencelab.jobs.run", side_effect=OSError("private")),
              patch.object(app.history, "finish", side_effect=sqlite3.OperationalError("private"))):
            key = app.jobs.start(model="fixture:demo", prompts=["prompt"], prompt_hash="hash",
                                 repeats=1, output_tokens=32, preset=None)
            app.jobs._thread.join(10)
            self.assertTrue(app.jobs.state(key)["storage_pending"])
        self.store.finish(key, "cancelled", "Cancelled by user")
        next_key = self.store.start(self.base)
        self.assertEqual(app.jobs.state(key)["status"], "cancelled")
        self.assertEqual(app.jobs.current(), next_key)
        self.assertEqual(self.store.get(key)["error"], "Cancelled by user")
        self.assertEqual(self.store.get(next_key)["status"], "running")

    def test_expired_owner_cannot_commit_again_even_if_no_reader_has_recovered_the_lease(self):
        for op in ("add", "update", "finish", "renew"):
            key = self.stale_run()
            with self.subTest(op=op), patch("time.time", return_value=101 + STALE_SECONDS):
                with self.assertRaises(RuntimeError):
                    if op == "add":
                        self.store.add_trial(key, 3, {"repeat": 2})
                    elif op == "update":
                        self.store.update(key, {**self.base, "model": "changed"})
                    elif op == "finish":
                        self.store.finish(key, "complete", None)
                    else:
                        stop = Event()
                        with patch("localinferencelab.history.HEARTBEAT_SECONDS", .01):
                            with self.store.monitor(key, stop):
                                self.assertTrue(stop.wait(1))
                row = self.store.get(key)
                self.assertEqual(row["status"], "interrupted")
                self.assertEqual(row["model"], self.base["model"])
                self.assertEqual(len(row["samples"]), 2)

    @patch("localinferencelab.library.request")
    def test_reopened_activity_preserves_evidence_without_replay(self, request):
        key = self.stale_run()
        a = self.app()
        with patch("time.time", return_value=111):
            observed = a.execute("hello", {})["activity"]["run"]
            self.assertTrue(observed["awaiting_update"])
            self.assertFalse(observed["owned"])
            self.assertFalse(observed["finished"])
            with self.assertRaises(ValueError):
                a.execute("cancel", {"id": key})
            with self.assertRaises(RuntimeError):
                self.store.start(self.base)
        for app in (a, self.app()):
            saved = app.execute("hello", {})["activity"]["run"]
            self.assertEqual((saved["id"], saved["status"]), (key, "interrupted"))
            self.assertFalse(saved["awaiting_update"])
            self.assertEqual((saved["saved"], saved["completed"]), (2, 1))
            detail = app.execute("detail", {"id": key})
            self.assertIsNone(detail["execution"]["not_attempted"])
            self.assertEqual(detail["execution"]["unrecorded"], 2)
            self.assertNotIn("private", str(detail))
        request.assert_not_called()
        self.assertEqual(len(self.store.list()), 1)
        next_key = self.store.start(self.base)
        self.assertNotEqual(key, next_key)
        self.assertEqual(a.execute("activity", {})["run"]["id"], next_key)

    def test_completed_and_cancelled_writes_are_atomic(self):
        key = self.store.start(self.base)
        with closing(sqlite3.connect(self.store.path)) as db:
            db.execute("CREATE TRIGGER reject_finish BEFORE UPDATE OF status ON runs "
                       "WHEN NEW.status='complete' BEGIN SELECT RAISE(ABORT, 'fixture'); END")
        final = {**self.base, "run_elapsed_seconds": 1.5}
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.finish(key, "complete", None, report=final)
        self.assertNotIn("run_elapsed_seconds", self.store.get(key))
        self.store.cancel(key)
        self.assertEqual(self.store.finish(key, "complete", None, report=final)[0], "cancelled")
        reopened = self.app().execute("hello", {})["activity"]["run"]
        self.assertEqual((reopened["id"], reopened["status"]), (key, "cancelled"))
        self.assertEqual(self.store.get(key)["run_elapsed_seconds"], 1.5)

    def test_benchmark_reservation_retires_stale_transfer_and_rejects_late_success(self):
        with closing(sqlite3.connect(self.transfer.path)) as db, db:
            db.execute("INSERT INTO downloads VALUES (?,?,'running','Downloading',12,20,0,0,NULL)",
                       ("a" * 32, self.model.tag))
        key = self.store.start(self.base)
        self.transfer._finish("a" * 32, "complete", None)
        ready = self.app().execute("hello", {})["activity"]
        self.assertEqual(ready["run"]["id"], key)
        self.assertEqual(ready["download"]["state"], "interrupted")
        self.assertEqual(ready["download"]["completed"], 12)
        self.assertFalse(ready["download"]["owned"])
        with self.assertRaises(ValueError):
            self.transfer.cancel("a" * 32)

    @patch("localinferencelab.downloads.model_disk_free", return_value=None)
    def test_stop_during_manifest_check_prevents_an_ollama_pull(self, _disk):
        entered, release = Event(), Event()

        def wait(_model):
            entered.set()
            release.wait(5)

        with (patch("localinferencelab.downloads.verify_manifest", side_effect=wait),
              patch("localinferencelab.downloads.pull_model", side_effect=RunCancelled()) as pull):
            key = self.transfer.start(self.model)
            try:
                self.assertTrue(entered.wait(2))
                self.transfer.cancel(key)
            finally:
                release.set()
                self.transfer.close()
            pull.assert_not_called()
        self.assertEqual(self.transfer.state(key)["state"], "stopped")

    @patch("localinferencelab.downloads.model_disk_free", return_value=None)
    def test_cancel_during_verification_wins_over_a_late_download_reply(self, _disk):
        entered, release = Event(), Event()

        def wait(*_args, **_kwargs):
            if not pull.called:
                return {"models": []}
            entered.set()
            release.wait(5)
            return {"models": [{"name": self.model.tag, "digest": self.model.manifest}]}

        with (patch("localinferencelab.downloads.verify_manifest"),
              patch("localinferencelab.downloads.pull_model") as pull,
              patch("localinferencelab.downloads.request", side_effect=wait)):
            key = self.transfer.start(self.model)
            try:
                self.assertTrue(entered.wait(2))
                self.transfer.cancel(key)
            finally:
                release.set()
                self.transfer.close()
        self.assertEqual(self.transfer.state(key)["state"], "stopped")
        self.assertIn("Ollama", self.transfer.state(key)["error"])
        self.assertIsNone(self.transfer.current())

    def test_retry_only_offers_verified_built_in_workloads(self):
        _, digest = PRESETS["exact-check-v1"].workload()
        app = self.app()
        for fingerprint in ("mismatch", digest):
            key = self.store.start({**self.base, "prompt_count": 3, "preset": "exact-check-v1",
                                    "prompt_sha256": fingerprint, "observe_runtime": False})
            self.store.finish(key, "cancelled", None)
            view = app.execute("detail", {"id": key})
            self.assertEqual(view["verified_workload"], fingerprint == digest)
            self.assertFalse(view["observe_runtime"])
            self.assertNotIn("verified_workload", app.execute("export", {"id": key, "format": "json"})["content"])
