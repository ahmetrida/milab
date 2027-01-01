from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

from localinferencelab.catalogue import MODELS
from localinferencelab.downloads import Downloads
from localinferencelab.history import History, utc_now
from localinferencelab.jobs import Jobs
from localinferencelab.ollama import RunCancelled


class JobCoordinationTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.database = Path(workspace.name) / "history.sqlite3"
        self.history = History(self.database)
        self.report = {"created_at": utc_now(), "model": "fixture", "prompt_count": 1, "repeats": 1}
        self.model = MODELS["smollm2:135m"]
        self.transfers = Downloads(self.database)

        def hold(*args, cancel, **kwargs):
            cancel.wait(4)
            raise RunCancelled("Stopped")

        for name, value in (("model_disk_free", {"return_value": None}),
                            ("request", {"return_value": {"models": []}}),
                            ("verify_manifest", {}), ("pull_model", {"side_effect": hold})):
            replacement = patch("localinferencelab.downloads." + name, **value)
            replacement.start()
            self.addCleanup(replacement.stop)
        self.addCleanup(self.transfers.close)

    def test_benchmark_excludes_downloads_and_duplicate_finish_is_harmless(self):
        key = self.history.start(self.report)
        with self.assertRaisesRegex(RuntimeError, "experiment is active"):
            self.transfers.start(self.model)
        self.assertIsNone(self.transfers.current())
        self.history.finish(key, "failed", "First error")
        self.assertEqual(self.history.finish(key, "failed", "Later"), ("failed", "First error"))
        with self.assertRaises(RuntimeError):
            self.history.finish(key, "complete", None)
        with self.assertRaises(ValueError):
            self.history.finish(key, "running", None)

    def test_download_excludes_an_independent_runner_until_stopped(self):
        key = self.transfers.start(self.model)
        with self.assertRaisesRegex(RuntimeError, "download"):
            History(self.database).start(self.report)
        Downloads(self.database).close()
        self.assertEqual(self.transfers.current(), key)
        self.transfers.close()
        self.assertEqual(self.transfers.state(key)["state"], "stopped")
        self.assertTrue(self.history.start(self.report))

    def test_concurrent_starts_have_exactly_one_owner(self):
        barrier = Barrier(2)

        def compete(start, value):
            barrier.wait(5)
            try:
                return start(value)
            except RuntimeError:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            run = pool.submit(compete, self.history.start, self.report)
            transfer = pool.submit(compete, self.transfers.start, self.model)
            won = [key for key in (run.result(), transfer.result()) if key]
        active = [key for key in (self.history.active_run_id(), self.transfers.current()) if key]
        self.assertEqual(len(won), 1)
        self.assertEqual(active, won)

    def test_closing_an_observer_leaves_another_session_alone(self):
        key = self.history.start(self.report)
        observer = Jobs(History(self.database))
        self.assertIsNone(observer.owned())
        observer.close()
        self.assertFalse(self.history.job_state(key)["cancel_requested"])
        self.history.cancel(key)
        self.history.finish(key, "complete", None)
        self.assertEqual(self.history.finish(key, "complete", None)[0], "cancelled")
