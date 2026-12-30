"""Local display names and ordered references, kept separate from immutable run evidence.

History owns the transaction and acquires its writer first. The optional sibling
is attached to the same SQLite connection. Never commit either file separately.
"""

import json
from pathlib import Path
import re
import sqlite3
import unicodedata
from uuid import uuid4

from .comparison import COMPARISON_VERSION, SUPPORTED_METHODS
from .storage import ensure_database, utc_now
from .workloads import lookup

APPLICATION_ID = 0x4D534156
VERSION = 1
PAGE_SIZE = 30
TABLES = {
    "titles": """(run_id TEXT PRIMARY KEY, title TEXT NOT NULL, revision TEXT NOT NULL)""",
    "comparisons": """(id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL,
             method TEXT NOT NULL, revision TEXT NOT NULL)""",
    "slots": """(comparison_id TEXT REFERENCES comparisons(id) ON DELETE CASCADE,
             position INTEGER NOT NULL CHECK(position BETWEEN 0 AND 4), run_id TEXT NOT NULL,
             PRIMARY KEY (comparison_id, position), UNIQUE(comparison_id, run_id))""",
}
INVALID = "The saved comparison file is incompatible or damaged. Keep it intact and check your installation."
STALE = "This item changed. Refresh history and review it again."


def identifier(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{32}", value):
        raise ValueError("Select an existing item from local history.")
    return value


def run_ids(ids: object) -> list[str]:
    if not isinstance(ids, list) or not 2 <= len(ids) <= 5:
        raise ValueError("Select two to five runs to compare.")
    if len({identifier(key) for key in ids}) != len(ids):
        raise ValueError("Choose a different saved run in each slot.")
    return ids


def name(text: object) -> str:
    if not isinstance(text, str) or not text.isprintable() or not text.strip() or len(text) > 80:
        raise ValueError("Enter a name of 1 to 80 characters on one line.")
    return unicodedata.normalize("NFC", text.strip())


def fold(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold().replace(" ", "-")


def search(query: str, offset: int, limit: int, order: str) -> tuple[str, str]:
    if (not isinstance(query, str) or len(query) > 128 or not query.isprintable()
            or type(offset) is not int or not 0 <= offset < 2**31
            or type(limit) is not int or not 1 <= limit <= 100 or order not in ("newest", "oldest")):
        raise ValueError("Use a shorter history search or return to the first page.")
    return fold(query.strip()), "DESC" if order == "newest" else "ASC"


def label(preset: str | None) -> str:
    source = lookup(preset)
    if source:
        return source.label
    return "Saved workload" if preset else "Custom prompts"


def recorded_output_limit(report: dict) -> int | None:
    """Do not infer a cap from a preset, generated length or the current defaults."""
    limit = report.get("output_token_limit")
    if type(limit) is not int or not 1 <= limit <= 2048:
        return None
    options = report.get("generation_options")
    if options is not None:
        if not isinstance(options, dict):
            return None
        requested = options.get("num_predict", limit)
        if type(requested) is not int or requested != limit:
            return None
    return limit


class Saved:
    def __init__(self, db: sqlite3.Connection, path: Path | None, *, create=False, edit=False):
        self.db = db
        self.unnamed = path is None
        self.edit = edit
        self.attached = False
        db.create_function("fold", 1, fold)
        db.create_function("workload", 1, label)
        if path is None:
            return
        if not create:
            try:
                path.lstat()
            except FileNotFoundError:
                return
        ensure_database(path)
        if not create and path.stat().st_size == 0:
            # A rolled back first save can leave an empty, uninitialised file.
            return
        db.execute("ATTACH DATABASE ? AS saved", (str(path.absolute()),))
        app = db.execute("PRAGMA saved.application_id").fetchone()[0]
        version = db.execute("PRAGMA saved.user_version").fetchone()[0]
        objects = dict(db.execute("SELECT name, sql FROM saved.sqlite_master WHERE sql IS NOT NULL"))
        schema = {key: f"CREATE TABLE {key} {body}" for key, body in TABLES.items()}
        if create and edit and not objects and app == version == 0:
            for key, body in TABLES.items():
                db.execute(f"CREATE TABLE saved.{key} {body}")
            db.execute(f"PRAGMA saved.application_id = {APPLICATION_ID}")
            db.execute(f"PRAGMA saved.user_version = {VERSION}")
        elif (app, version) != (APPLICATION_ID, VERSION) or objects != schema:
            raise ValueError(INVALID)
        self.attached = True

    def runs(self, query: str, offset: int, limit: int, order: str, status: str) -> dict:
        """Filter across the full database before ordering and paging through metadata."""
        term, direction = search(query, offset, limit, order)
        if status not in ("all", "complete", "running", "cancelled", "failed", "interrupted"):
            raise ValueError("Choose an available run status.")
        join = "LEFT JOIN saved.titles t ON t.run_id = r.id" if self.attached else ""
        title, revision = ("t.title", "t.revision") if self.attached else ("NULL", "NULL")
        source = f"""FROM main.runs r {join}
            WHERE (? = 'all' OR r.status = ?) AND (? = '' OR instr(fold(
            r.id || ' ' || r.created_at || ' ' || r.status || ' ' || coalesce({title}, '') || ' ' ||
            coalesce(json_extract(r.report, '$.model'), '') || ' ' ||
            coalesce(json_extract(r.report, '$.preset'), '') || ' ' ||
            workload(json_extract(r.report, '$.preset'))), ?) > 0)"""
        args = (status, status, term, term)
        total = self.db.execute("SELECT COUNT(*) " + source, args).fetchone()[0]
        rows = self.db.execute(
            f"SELECT r.id, r.created_at, r.status, r.report, {title}, {revision} {source} "
            f"ORDER BY r.created_at {direction}, r.id {direction} LIMIT ? OFFSET ?", (*args, limit, offset),
        )
        items = []
        for key, created, state, data, title_text, rev in rows:
            report = json.loads(data)
            items.append({"run_id": key, "created_at": created, "status": state,
                          "title": title_text, "revision": rev or key,
                          "model": report.get("model"), "preset": report.get("preset"),
                          "label": label(report.get("preset")), "prompt_count": report.get("prompt_count"),
                          "repeats": report.get("repeats"), "output_token_limit": recorded_output_limit(report)})
        return {"items": items, "offset": offset, "limit": limit, "total": total}

    def run_name(self, key: str) -> dict:
        row = self.db.execute(
            "SELECT title, revision FROM saved.titles WHERE run_id = ?", (key,)
        ).fetchone() if self.attached else None
        return {"title": row[0], "revision": row[1]} if row else {"title": None, "revision": key}

    def _finished(self, key: str) -> dict:
        row = self.db.execute("SELECT status, report FROM main.runs WHERE id = ?", (identifier(key),)).fetchone()
        if not row or row[0] == "running":
            raise ValueError("Run does not exist or is still active")
        return json.loads(row[1])

    def comparison(self, key: str) -> dict:
        row = self.db.execute(
            "SELECT title, created_at, method, revision FROM saved.comparisons WHERE id = ?", (identifier(key),)
        ).fetchone() if self.attached else None
        if not row:
            raise ValueError("This saved comparison is unavailable. Refresh your list.")
        slots = self.db.execute(
            """SELECT s.position, s.run_id, r.status FROM saved.slots s
               LEFT JOIN main.runs r ON r.id = s.run_id WHERE s.comparison_id = ? ORDER BY s.position""", (key,)
        ).fetchall()
        ids = run_ids([slot[1] for slot in slots])
        if [slot[0] for slot in slots] != list(range(len(slots))):
            raise ValueError(INVALID)
        problem = None
        if row[2] not in SUPPORTED_METHODS:
            problem = "This comparison used a different method. Its original results cannot be recalculated here."
        elif any(not status or status == "running" for _, _, status in slots):
            problem = "A source run is missing or unfinished. The saved order is preserved."
        return {"id": key, "title": name(row[0]), "created_at": row[1], "method": row[2],
                "revision": identifier(row[3]), "ids": ids, "problem": problem}

    def comparisons(self, query: str, offset: int, order: str = "newest") -> dict:
        term, direction = search(query, offset, PAGE_SIZE, order)
        items, total = [], 0
        if self.attached:
            where = "FROM saved.comparisons WHERE instr(fold(title), ?) > 0"
            total = self.db.execute("SELECT COUNT(*) " + where, (term,)).fetchone()[0]
            rows = self.db.execute(
                f"SELECT id {where} ORDER BY created_at {direction}, id {direction} LIMIT ? OFFSET ?",
                (term, PAGE_SIZE, offset),
            )
            items = [self.comparison(row[0]) for row in rows]
        return {"items": items, "total": total, "offset": offset, "limit": PAGE_SIZE}

    def save(self, ids: list[str], title: str, method: str) -> dict:
        if not self.edit or not self.attached or method != COMPARISON_VERSION:
            raise ValueError("Review the selection using this version of Meridian before saving.")
        for run in run_ids(ids):
            self._finished(run)
        key = uuid4().hex
        self.db.execute("INSERT INTO saved.comparisons VALUES(?, ?, ?, ?, ?)",
                        (key, name(title), utc_now(), method, uuid4().hex))
        self.db.executemany("INSERT INTO saved.slots VALUES(?, ?, ?)",
                            ((key, index, run) for index, run in enumerate(ids)))
        return self.comparison(key)

    def rename(self, kind: str, key: str, title: str, revision: str) -> dict:
        if not self.edit or not self.attached:
            raise ValueError(STALE)
        title, new_revision = name(title), uuid4().hex
        if kind == "run":
            self._finished(key)
            if self.run_name(key)["revision"] != identifier(revision):
                raise ValueError(STALE)
            self.db.execute("INSERT OR REPLACE INTO saved.titles VALUES(?, ?, ?)", (key, title, new_revision))
        elif kind == "comparison":
            updated = self.db.execute(
                "UPDATE saved.comparisons SET title = ?, revision = ? WHERE id = ? AND revision = ?",
                (title, new_revision, identifier(key), identifier(revision)),
            )
            if updated.rowcount != 1:
                raise ValueError(STALE)
        else:
            raise ValueError("Choose a run or comparison to rename.")
        return {"title": title, "revision": new_revision}

    def deletion(self, kind: str, key: str) -> dict:
        if kind == "comparison":
            item = self.comparison(key)
            return {"kind": kind, "id": key, "title": item["title"], "revision": item["revision"],
                    "ids": item["ids"], "linked": []}
        if kind != "run":
            raise ValueError("Choose a run or comparison to delete.")
        report = self._finished(key)
        local = self.run_name(key)
        linked = []
        if self.attached:
            rows = self.db.execute(
                "SELECT comparison_id FROM saved.slots WHERE run_id = ? ORDER BY comparison_id", (key,)
            )
            for (item,) in rows:
                linked.append(self.comparison(item))
        return {"kind": kind, "id": key, "title": local["title"] or report.get("model") or "Saved run",
                "revision": local["revision"], "ids": [key], "linked": linked}

    def remove_unlinked(self, key: str) -> None:
        if self.deletion("run", key)["linked"]:
            raise ValueError("This run belongs to saved comparisons. Review and delete it in the desktop app.")
        self._delete_run(key)

    def remove(self, review: dict, *, include_linked: bool) -> None:
        if not self.edit or review != self.deletion(review["kind"], review["id"]):
            raise ValueError(STALE)
        if bool(review["linked"]) is not include_linked:
            raise ValueError("Confirm the linked comparisons shown in this review before deleting.")
        if review["kind"] == "comparison":
            self.db.execute("DELETE FROM saved.comparisons WHERE id = ?", (review["id"],))
            return
        if review["linked"]:
            self.db.executemany("DELETE FROM saved.comparisons WHERE id = ?",
                                ((item["id"],) for item in review["linked"]))
        self._delete_run(review["id"])

    def _delete_run(self, key: str) -> None:
        if self.attached:
            # SQLite's multi-file commit requires rollback journals. Never
            # change an existing profile's journal mode to make deletion work.
            for schema in ("main", "saved"):
                mode = self.db.execute(f"PRAGMA {schema}.journal_mode").fetchone()[0]
                sync = self.db.execute(f"PRAGMA {schema}.synchronous").fetchone()[0]
                if mode not in ("delete", "persist", "truncate") or sync == 0:
                    raise ValueError("The database settings prevent safe linked deletion. Your data is unchanged.")
            self.db.execute("DELETE FROM saved.titles WHERE run_id = ?", (key,))
        deleted = self.db.execute("DELETE FROM main.runs WHERE id = ? AND status != 'running'", (key,))
        if deleted.rowcount != 1:
            raise ValueError("Run does not exist or is still active")
