"""Versioned local SQLite history and a shared lease for experiment jobs."""

from __future__ import annotations

from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3
import sys
from threading import Event, Thread
import time
from uuid import uuid4

from .saved import INVALID, Saved
from .storage import ensure_database, utc_now
from .workloads import request_counts
from .variants import recent_allocations

SCHEMA_VERSION = 1
HEARTBEAT_SECONDS = 2
STALE_SECONDS = 45
QUIET_SECONDS = 8


class HistoryUnavailable(RuntimeError):
    """A running operation can no longer confirm ownership of its records."""


def expire_downloads(db: sqlite3.Connection) -> None:
    """Retire a stale transfer before a new operation takes the shared profile."""
    db.execute(
        """UPDATE downloads SET state = 'interrupted', stage = 'Tracking interrupted', error = ?
           WHERE state = 'running' AND heartbeat < ?""",
        ("Meridian lost track of this transfer. Ollama may still be downloading or have saved some layers. "
         "Refresh installed models before retrying.", time.time() - STALE_SECONDS),
    )


def default_history_path() -> Path:
    home = Path.home()
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    return base / "LocalInferenceLab" / "history.sqlite3"


class History:
    def __init__(self, path: Path):
        self.path = path
        ensure_database(path)
        with self._connect(write=True) as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                if db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                    raise RuntimeError("Unrecognised history database. Choose a new file to preserve its contents.")
                db.execute("""
                    CREATE TABLE runs (
                        id TEXT PRIMARY KEY, created_at TEXT NOT NULL, status TEXT NOT NULL,
                        heartbeat REAL NOT NULL, cancel_requested INTEGER NOT NULL DEFAULT 0,
                        report TEXT NOT NULL, error TEXT
                    )
                """)
                db.execute("CREATE UNIQUE INDEX one_active_run ON runs(status) WHERE status = 'running'")
                db.execute("""
                    CREATE TABLE trials (
                        run_id TEXT REFERENCES runs(id) ON DELETE CASCADE, sequence INTEGER NOT NULL,
                        sample TEXT NOT NULL, PRIMARY KEY (run_id, sequence)
                    )
                """)
                db.execute("PRAGMA user_version = 1")
            elif version != SCHEMA_VERSION:
                raise RuntimeError(f"Unsupported history schema version {version}")

    @contextmanager
    def _connect(self, *, write=False):
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db

    @staticmethod
    def _recover(db) -> None:
        db.execute(
            "UPDATE runs SET status = 'interrupted', error = ? WHERE status = 'running' AND heartbeat < ?",
            ("The workspace or runner stopped reporting progress. Saved trials remain available. "
             "Check Ollama before starting a new run. Nothing will restart automatically.", time.time() - STALE_SECONDS),
        )

    @property
    def download_path(self) -> Path:
        return self.path.with_name(self.path.name + ".downloads.sqlite3")

    @contextmanager
    def initialise_downloads(self):
        with self._connect(write=True):
            ensure_database(self.download_path)
            yield

    @contextmanager
    def reservation(self):
        """Serialise both job types on the existing per-profile SQLite writer.

        Always take history before the download database. Only the job's own
        database gains a row, so a crash cannot leave a second lock to clear.
        """
        with self._connect(write=True) as db:
            self._recover(db)
            self._require_idle(db)
            yield db

    def _require_idle(self, db: sqlite3.Connection) -> None:
        if db.execute("SELECT 1 FROM runs WHERE status = 'running'").fetchone():
            raise RuntimeError("Another experiment is active in this history database")
        if self.download_path.exists() or self.download_path.is_symlink():
            ensure_database(self.download_path)
            with closing(sqlite3.connect(self.download_path, timeout=5)) as transfers, transfers:
                # The history writer excludes competing starts. Retire a stale download
                # in its own transaction so that a late callback cannot revive it.
                transfers.execute("PRAGMA trusted_schema = OFF")
                transfers.execute("BEGIN IMMEDIATE")
                expire_downloads(transfers)
                active = transfers.execute("SELECT 1 FROM downloads WHERE state='running'").fetchone()
                if active:
                    raise RuntimeError("Wait for the model download to finish before continuing.")

    def start(self, report: dict) -> str:
        run_id = uuid4().hex
        with self.reservation() as db:
            db.execute(
                "INSERT INTO runs(id, created_at, status, heartbeat, report) VALUES (?, ?, 'running', ?, ?)",
                (run_id, report["created_at"], time.time(), json.dumps(report, allow_nan=False)),
            )
        return run_id

    def update(self, run_id: str, report: dict) -> None:
        with self._connect(write=True) as db:
            self._recover(db)
            updated = db.execute(
                "UPDATE runs SET report = ? WHERE id = ? AND status = 'running'",
                (json.dumps(report, allow_nan=False), run_id),
            )
        if updated.rowcount != 1:
            raise RuntimeError("Experiment no longer owns its history lease")

    def add_trial(self, run_id: str, sequence: int, sample: dict) -> None:
        # Explicit export permission never grants history retention.
        public = {field: value for field, value in sample.items() if field != "response"}
        with self._connect(write=True) as db:
            self._recover(db)
            result = db.execute(
                """INSERT INTO trials(run_id, sequence, sample)
                   SELECT id, ?, ? FROM runs WHERE id = ? AND status = 'running'""",
                (sequence, json.dumps(public, allow_nan=False), run_id),
            )
        if result.rowcount != 1:
            raise RuntimeError("Experiment no longer owns its history lease")

    def finish(self, run_id: str, status: str, error: str | None, *,
               report: dict | None = None) -> tuple[str, str | None]:
        """Publish the final metadata and outcome together or keep the last committed snapshot."""
        if status not in ("complete", "failed", "cancelled", "interrupted"):
            raise ValueError("Invalid final experiment status")
        with self._connect(write=True) as db:
            self._recover(db)
            row = db.execute("SELECT status, cancel_requested, error FROM runs WHERE id = ?", (run_id,)).fetchone()
            if row and row[0] == "running":
                if status == "complete" and row[1]:
                    status, error = "cancelled", "Experiment cancelled."
                db.execute(
                    """UPDATE runs SET status = ?, error = ?, heartbeat = ?, report = COALESCE(?, report)
                       WHERE id = ?""",
                    (status, error, time.time(), json.dumps(report, allow_nan=False) if report is not None else None,
                     run_id),
                )
                return status, error
            if row and (row[0] == status or (status == "complete" and row[0] == "cancelled" and row[1])):
                return row[0], row[2]
        raise RuntimeError("Experiment no longer owns its history lease")

    @contextmanager
    def monitor(self, run_id: str, cancel: Event):
        stopped = Event()
        failures = []

        def renew() -> None:
            while not stopped.wait(HEARTBEAT_SECONDS):
                try:
                    with self._connect(write=True) as db:
                        self._recover(db)
                        changed = db.execute(
                            "UPDATE runs SET heartbeat = ? WHERE id = ? AND status = 'running'",
                            (time.time(), run_id),
                        )
                        requested = db.execute("SELECT cancel_requested FROM runs WHERE id = ?", (run_id,)).fetchone()
                    if changed.rowcount != 1:
                        raise RuntimeError("Experiment no longer owns its history lease")
                    if requested[0]:
                        cancel.set()
                except (sqlite3.Error, RuntimeError) as exc:
                    failures.append(exc)
                    cancel.set()
                    return

        worker = Thread(target=renew, daemon=True)
        worker.start()
        try:
            yield
        finally:
            stopped.set()
            worker.join()
            if failures:
                raise HistoryUnavailable("Unable to maintain experiment history") from failures[0]

    def cancel(self, run_id: str) -> None:
        with self._connect(write=True) as db:
            self._recover(db)
            changed = db.execute(
                "UPDATE runs SET cancel_requested = 1 WHERE id = ? AND status = 'running'", (run_id,)
            )
            if changed.rowcount != 1:
                raise ValueError("No active experiment with that ID")

    def active_run_id(self) -> str | None:
        with self._connect(write=True) as db:
            self._recover(db)
            row = db.execute("SELECT id FROM runs WHERE status = 'running'").fetchone()
        return row[0] if row else None

    def latest_stopped_run(self) -> str | None:
        """Only offer recovery if the newest reservation ended before completion."""
        with self._connect(write=True) as db:
            self._recover(db)
            row = db.execute("SELECT id, status, report FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
        if not row or row[1] not in ("cancelled", "interrupted"):
            return None
        # Older reservations without a plan can still appear in Results. Do
        # not let an optional progress notice keep the whole desktop offline.
        report = json.loads(row[2])
        if any(type(report.get(k)) is not int or report[k] < 1 for k in ("prompt_count", "repeats")):
            return None
        return row[0]

    def job_state(self, run_id: str, *, recover: bool = True) -> dict | None:
        # If the final commit failed, count durable trials without another
        # attempted write on the exhausted volume.
        with self._connect(write=recover) as db:
            if recover:
                self._recover(db)
            row = db.execute(
                """SELECT status, error, cancel_requested, report, heartbeat,
                          (SELECT COUNT(*) FROM trials WHERE run_id = runs.id)
                   FROM runs WHERE id = ?""", (run_id,),
            ).fetchone()
        if row is None:
            return None
        status, error, cancel_requested, data, heartbeat, count = row
        report = json.loads(data)
        counts = request_counts(report["prompt_count"], report["repeats"],
                                report.get("load_policy") == "unloaded_then_warmup")
        return {
            "id": run_id, "run_id": run_id, "status": status, "finished": status != "running",
            "error": error, "cancel_requested": bool(cancel_requested),
            "awaiting_update": status == "running" and time.time() - heartbeat >= QUIET_SECONDS,
            "model": report.get("model"), "preset": report.get("preset"),
            "total": counts["total"], "planned": counts["measured"], "saved": count,
        }

    def trial_window(self, run_id: str, offset: int, end: int) -> list[dict]:
        """Read only trials committed at the time of the progress snapshot."""
        with self._connect() as db:
            rows = db.execute(
                "SELECT sample FROM trials WHERE run_id = ? ORDER BY sequence LIMIT ? OFFSET ?",
                (run_id, end - offset, offset),
            ).fetchall()
        return [json.loads(row[0]) for row in rows]

    def allocations(self, review: dict) -> list[dict]:
        with self._connect() as db:
            return recent_allocations(
                db, model=review["model"], digest=review["digest"], version=review["version"],
                quant=review["quant"], context=review["settings"]["context_length"],
            )

    def list(self, limit: int = 50) -> list[dict]:
        if not 1 <= limit <= 1000:
            raise ValueError("History limit must be between 1 and 1000")
        with self._connect(write=True) as db:
            self._recover(db)
            rows = db.execute(
                "SELECT id, created_at, status, report FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            {"run_id": run_id, "created_at": created_at, "status": status, "model": json.loads(report)["model"]}
            for run_id, created_at, status, report in rows
        ]

    @property
    def saved_path(self) -> Path:
        return self.path.with_name(self.path.name + ".saved.sqlite3")

    @contextmanager
    def saved(self, *, create=False, edit=False, allow_unnamed=False):
        """Take the same history writer as jobs before inspecting any related file."""
        with self._connect(write=True) as db:
            self._recover(db)
            if edit:
                self._require_idle(db)
            try:
                records = Saved(db, self.saved_path, create=create, edit=edit)
            except (OSError, sqlite3.Error, ValueError) as exc:
                if not allow_unnamed or create or edit:
                    raise ValueError(INVALID) from exc
                # A damaged optional index must not hide independent run evidence.
                records = Saved(db, None)
            yield records

    def page(self, query: str, offset: int, limit: int = 30, *, order="newest", status="all") -> dict:
        with self.saved(allow_unnamed=True) as records:
            page = records.runs(query, offset, limit, order, status)
            if records.unnamed:
                page["notice"] = "Local names are unavailable. " + INVALID
            return page

    def get(self, run_id: str) -> dict:
        with self._connect(write=True) as db:
            self._recover(db)
            return self._get(db, run_id)

    def desktop_runs(self, ids: list[str]) -> list[dict]:
        """Resolve local titles and all selected runs from one consistent snapshot."""
        with self.saved(allow_unnamed=True) as records:
            return [{**self._get(records.db, key), **records.run_name(key)} for key in ids]

    @staticmethod
    def _get(db: sqlite3.Connection, run_id: str) -> dict:
        row = db.execute("SELECT status, report, error FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise ValueError("No experiment with that ID")
        trials = db.execute("SELECT sample FROM trials WHERE run_id = ? ORDER BY sequence", (run_id,)).fetchall()
        status, data, error = row
        return {
            **json.loads(data), "run_id": run_id, "status": status, "error": error,
            "includes_output_text": False, "samples": [json.loads(trial[0]) for trial in trials],
        }

    def delete(self, run_id: str) -> None:
        # Legacy clients cannot approve deletion of other named records.
        with self.saved() as records:
            records.remove_unlinked(run_id)
