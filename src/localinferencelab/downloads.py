"""Persistent download status for one locally managed Ollama pull."""

from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from threading import Event, Lock, Thread
import time
from uuid import uuid4

from .catalogue import Model, verify_manifest
from .hardware import MIB, model_disk_free
from .library import catalogue
from .variants import quantization
from .history import History, QUIET_SECONDS, expire_downloads
from .ollama import RunCancelled, installed_models, pull_model, request

STOPPED = ("Meridian stopped waiting for this download. Ollama may continue briefly or retain downloaded layers. "
           "Refresh installed models before retrying.")


def check_space(model: Model) -> None:
    available = model_disk_free()
    if available is not None and available < model.download_bytes + 256 * MIB:
        raise ValueError("The estimated model drive lacks space for this download and its working files.")


def installed_variant(model: Model, cancel: Event) -> bool:
    """Only absence permits a pull. A conflicting, ambiguous or unreadable tag must not be overwritten."""
    data = request("/api/tags", timeout=5, cancel=cancel)
    installed = installed_models(data)
    names = {prefix + model.tag for prefix in ("", "library/", "registry.ollama.ai/library/", "ollama.com/library/")}
    matches = [item["name"] for item in data["models"] if item["name"].lower() in names]
    if not matches:
        return False
    entry = installed.get(model.tag, {})
    digest = entry.get("digest")
    if (matches != [model.tag] or not isinstance(digest, str)
            or digest.removeprefix("sha256:") != model.manifest):
        raise RuntimeError("The installed tag could not be matched to the reviewed variant. "
                           "Refresh installed models and check the source before continuing.")
    actual = quantization(entry)
    if actual and actual != catalogue()[model.tag]["quant"]:
        raise RuntimeError("The reported weight format conflicts with the reviewed variant. Check the model source.")
    return True


class Downloads:
    def __init__(self, database: Path):
        self.history = History(database)
        self.path = self.history.download_path
        self._thread: Thread | None = None
        self._lock = Lock()
        self._active: tuple[str, Event] | None = None
        with self.history.initialise_downloads(), self._db(initialise=True) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS downloads (
                id TEXT PRIMARY KEY, model TEXT NOT NULL, state TEXT NOT NULL, stage TEXT NOT NULL,
                completed INTEGER NOT NULL, total INTEGER NOT NULL, heartbeat REAL NOT NULL,
                cancel_requested INTEGER NOT NULL DEFAULT 0, error TEXT
            )""")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS active_download ON downloads(state) WHERE state = 'running'")

    @contextmanager
    def _db(self, *, initialise=False):
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute("BEGIN IMMEDIATE")
            db.row_factory = sqlite3.Row
            if not initialise:
                expire_downloads(db)
            yield db

    def current(self) -> str | None:
        with self._db() as db:
            row = db.execute("SELECT id FROM downloads WHERE state = 'running'").fetchone()
        return row["id"] if row else None

    def recent(self) -> dict | None:
        with self._db() as db:
            row = db.execute("SELECT * FROM downloads ORDER BY rowid DESC LIMIT 1").fetchone()
        return dict(row) if row else None

    def state(self, key: str) -> dict | None:
        with self._db() as db:
            row = db.execute("SELECT * FROM downloads WHERE id = ?", (key,)).fetchone()
        if not row:
            return None
        quiet = row["state"] == "running" and time.time() - row["heartbeat"] >= QUIET_SECONDS
        return {**row, "awaiting_update": quiet}

    def start(self, model: Model) -> str:
        check_space(model)
        with self._lock:
            if self._active:
                raise ValueError("A download is already active.")
            key = uuid4().hex
            with self.history.reservation(), self._db() as db:
                if db.execute("SELECT 1 FROM downloads WHERE state = 'running'").fetchone():
                    raise ValueError("A download is already active.")
                db.execute(
                    """INSERT INTO downloads(id,model,state,stage,completed,total,heartbeat)
                       VALUES (?,?,'running','Checking Registry',0,?,?)""",
                    (key, model.tag, model.download_bytes, time.time()),
                )
            cancel = Event()
            self._active = key, cancel
            thread = Thread(target=self._run, args=(key, model, cancel), daemon=True)
            try:
                thread.start()
                self._thread = thread
            except RuntimeError:
                self._active = None
                self._finish(key, "failed", "The workspace could not start a download. Retry.")
            return key

    def cancel(self, key: str) -> None:
        with self._lock:
            if not self._active or self._active[0] != key:
                raise ValueError("This transfer has ended or belongs to a different session.")
            with self._db() as db:
                changed = db.execute("UPDATE downloads SET cancel_requested=1 WHERE id=? AND state='running'", (key,))
            if changed.rowcount != 1:
                raise ValueError("There is no active download with that ID.")
            self._active[1].set()

    def _finish(self, key: str, state: str, error: str | None, *, existing: bool = False) -> None:
        stages = {"complete": "Installed", "stopped": "Stopped Waiting", "failed": "Download Failed"}
        if existing:
            stages["complete"] = "Already Installed"
        with self._db() as db:
            row = db.execute("SELECT cancel_requested FROM downloads WHERE id=? AND state='running'",
                             (key,)).fetchone()
            if not row:
                return
            if row["cancel_requested"]:
                state, error = "stopped", STOPPED
            db.execute(
                "UPDATE downloads SET state=?,stage=?,error=? WHERE id=? AND state='running'",
                (state, stages[state], error, key),
            )

    def _run(self, key: str, model: Model, cancel: Event) -> None:
        done = Event()

        def lease() -> None:
            while not done.wait(4):
                try:
                    with self._db() as db:
                        updated = db.execute(
                            "UPDATE downloads SET heartbeat=? WHERE id=? AND state='running'", (time.time(), key),
                        )
                        row = db.execute("SELECT cancel_requested FROM downloads WHERE id=?", (key,)).fetchone()
                    if not row or not updated.rowcount or row["cancel_requested"]:
                        cancel.set()
                        return
                except sqlite3.Error:
                    cancel.set()
                    return

        last, last_stage, observed = 0.0, "", 0

        def progress(stage: str, completed: int):
            nonlocal last, last_stage, observed
            if cancel.is_set():
                raise RunCancelled()
            observed = completed
            now = time.monotonic()
            if stage == last_stage and now - last < .2:
                return
            last, last_stage = now, stage
            with self._db() as db:
                changed = db.execute(
                    "UPDATE downloads SET stage=?,completed=? WHERE id=? AND state='running' AND cancel_requested=0",
                    (stage, completed, key),
                )
            if not changed.rowcount:
                raise RunCancelled()

        def check_active():
            # The manifest check can outlast the owning session or a cancellation.
            state = self.state(key)
            if cancel.is_set() or not state or state["state"] != "running" or state["cancel_requested"]:
                raise RunCancelled()

        heartbeat = Thread(target=lease, daemon=True)
        existing = False
        state, error = "failed", "Download failed. Check Ollama and try again."
        try:
            heartbeat.start()
            verify_manifest(model)
            check_active()
            # A different client may have installed the tag during registry verification.
            progress("Checking Installed Models", 0)
            existing = installed_variant(model, cancel)
            check_active()
            if not existing:
                check_space(model)
                check_active()
                pull_model(model.tag, cancel=cancel, progress=progress, maximum_bytes=model.download_bytes)
                check_active()
                progress("Verifying Installed Model", observed)
                if not installed_variant(model, cancel):
                    raise RuntimeError("Ollama did not list the reviewed model after transfer. "
                                       "Refresh installed models before trying again.")
                check_active()
            state, error = "complete", None
        except RunCancelled:
            state, error = "stopped", STOPPED
        except (ValueError, RuntimeError) as exc:
            error = str(exc)
        except sqlite3.Error:
            error = "Transfer status could not be saved. Check history storage and refresh installed models."
        finally:
            done.set()
            if heartbeat.ident is not None:
                heartbeat.join()
            try:
                self._finish(key, state, error, existing=existing)
            except sqlite3.Error:
                # The last recorded heartbeat can expire after storage recovers.
                # Never repeat a pull to repair a missing status.
                pass
            finally:
                with self._lock:
                    self._active = None

    def owned(self) -> str | None:
        with self._lock:
            return self._active[0] if self._active else None

    def close(self, timeout: float = 3) -> None:
        """Signal only this instance's request. Never stop the external service."""
        with self._lock:
            if self._active:
                self._active[1].set()
            thread = self._thread
        if thread:
            thread.join(timeout)
