"""A shared background runner with a persistent SQLite identity and run lease."""

import sqlite3
from threading import Event, Lock, Thread

from .core import run
from .history import History, utc_now
from .preflight import check_history_space
from .workloads import request_counts

STORAGE_INTERRUPTION = "Meridian could not save the final state. Check free space and access, then reopen history."
PENDING_NOTICE = ("The benchmark stopped before Meridian could save its final status. "
                  "Free space or restore folder access, then check progress again. "
                  "No model requests will be repeated.")


class Jobs:
    def __init__(self, history: History):
        self.history = history
        self._lock = Lock()
        self._active: tuple[str, Event] | None = None
        self._thread: Thread | None = None
        self._pending_interruption: str | None = None

    def start(self, *, prompts: list[str], repeats: int, **settings) -> str:
        with self._lock:
            if self._active is not None:
                raise ValueError("Another workspace run is active.")
            # Recheck at reservation even if the desktop review was recent.
            counts = request_counts(len(prompts), repeats, settings.get("cold_start", False))
            check_history_space(self.history.path, counts["total"])
            key = self.history.start({
                "schema_version": 1, "created_at": utc_now(), "engine": "ollama",
                "model": settings["model"], "model_identity": "unavailable", "platform": "Unavailable",
                "prompt_sha256": settings["prompt_hash"], "preset": settings["preset"],
                "prompt_count": len(prompts), "repeats": repeats,
                "load_policy": "unloaded_then_warmup" if settings.get("cold_start") else "warmup_and_repeat",
                "limits": ["Preflight did not complete. No performance measurements are available."],
            })
            self._pending_interruption = None
            stop = Event()
            self._active = key, stop
            worker = Thread(
                target=self._execute, args=(key, stop, {"prompts": prompts, "repeats": repeats, **settings}),
                name="lilab-run", daemon=True,
            )
            try:
                worker.start()
                self._thread = worker
            except RuntimeError:
                self._active = None
                self.history.finish(key, "failed", "The workspace could not start a worker. Retry the run.")
            return key

    def _execute(self, key: str, stop: Event, settings: dict) -> None:
        pending = False
        try:
            run(**settings, history=self.history, cancel=stop, reserved_run_id=key)
        except Exception as exc:
            # Core normally finalises the lease. This path handles preflight and storage errors.
            status, message = "failed", "The run stopped unexpectedly. Check local history before retrying."
            if isinstance(exc, (sqlite3.Error, OSError)):
                status = "interrupted"
                message = STORAGE_INTERRUPTION
            elif isinstance(exc, (ValueError, RuntimeError)):
                message = str(exc)
            try:
                self.history.finish(key, status, message)
            except (sqlite3.Error, OSError):
                # Keep only the reservation ID. Neither a request nor an
                # uncommitted response can be replayed on a status check.
                pending = True
            except RuntimeError:
                # Another session may have already recovered this lease.
                pass
        finally:
            with self._lock:
                if pending:
                    self._pending_interruption = key
                self._active = None

    def current(self) -> str | None:
        with self._lock:
            pending = self._pending_interruption
        if pending:
            row = self.history.job_state(pending, recover=False)
            if row and not row["finished"]:
                return pending
            self._forget(pending)
        return self.history.active_run_id()

    def _forget(self, key: str) -> None:
        with self._lock:
            if self._pending_interruption == key:
                self._pending_interruption = None

    def state(self, key: str) -> dict | None:
        with self._lock:
            pending = self._pending_interruption
        if pending == key:
            # finish checks the specific lease. Never change a terminal row
            # or claim an unrelated job if another session got here first.
            try:
                self.history.finish(key, "interrupted", STORAGE_INTERRUPTION)
            except (sqlite3.Error, OSError):
                row = self.history.job_state(key, recover=False)
                if row and not row["finished"]:
                    return {**row, "storage_pending": True, "error": PENDING_NOTICE}
            except RuntimeError:
                pass
            self._forget(key)
        return self.history.job_state(key)

    def cancel(self, key: str) -> None:
        self.history.cancel(key)
        with self._lock:
            if self._active is not None and self._active[0] == key:
                self._active[1].set()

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
