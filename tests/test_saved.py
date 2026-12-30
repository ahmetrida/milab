"""Exercise desktop history in isolated profiles, including two sessions and failed transactions."""

from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from localinferencelab.comparison import COMPARISON_VERSION
from localinferencelab.desktop import Desktop
from localinferencelab.history import History, utc_now


class SavedTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test #1's history.sqlite3"
        self.store = History(self.path)
        self.app = self.open()
        self.ids = [self.run_record() for _ in range(5)]

    def open(self):
        client = Desktop(History(self.path))
        self.addCleanup(client.close)
        return client

    def run_record(self, status="complete", **kwargs):
        data = {"created_at": utc_now(), "model": "same:local", "prompt_sha256": "private",
                "prompt_count": 1, "repeats": 3, **kwargs}
        key = self.store.start(data)
        self.store.add_trial(key, 1, {"repeat": 1, "prompt_index": 0, "elapsed_ns": 10, "done_reason": "stop",
                                      "response": "private", "has_answer": True})
        if status != "running":
            self.store.finish(key, status, None)
        return key

    def save(self, ids=None, title="Two local runs", method=COMPARISON_VERSION):
        return self.app.execute("save_comparison", {"ids": ids or self.ids[:2], "title": title, "method": method})

    def review(self, key, kind="run"):
        return self.app.execute("review_delete", {"kind": kind, "id": key})

    def confirm(self, review, **changes):
        args = {"token": review["token"], "confirm": True, "include_linked": bool(review["linked"]), **changes}
        return self.app.execute("delete", args)

    def test_reads_keep_the_original_schema_and_do_not_create_metadata(self):
        self.assertEqual(self.app.execute("history", {"query": "", "offset": 0})["total"], 5)
        self.assertEqual(self.app.execute("comparisons", {"query": "", "offset": 0, "order": "newest"})["items"], [])
        self.assertFalse(self.store.saved_path.exists())
        self.save()
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            tables = db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
            self.assertEqual(set(tables), {("runs",), ("trials",)})
        with closing(sqlite3.connect(self.store.saved_path)) as db:
            self.assertNotIn("private", " ".join(db.iterdump()))
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))

    def test_output_limit_follows_each_run_in_history_selection_and_offline_comparisons(self):
        keys = [self.run_record(output_token_limit=cap, generation_options={"num_predict": cap})
                for cap in (128, 1)]
        before = [self.store.get(key) for key in keys]
        saved = self.save(keys)
        other = self.open()
        rows = other.execute("history", {"query": "same:local", "offset": 0})["items"]
        limits = {row["run_id"]: row["output_token_limit"] for row in rows}
        self.assertEqual([limits[key] for key in keys], [128, 1])
        self.assertIsNone(limits[self.ids[0]])
        self.assertTrue(all("generation_options" not in row for row in rows))
        result = other.execute("open_comparison", {"id": saved["id"]})["comparison"]
        self.assertEqual([row["output_token_limit"] for row in result["runs"]], [128, 1])
        self.assertEqual([self.store.get(key) for key in keys], before)

    def test_invalid_or_conflicting_output_limits_are_unavailable(self):
        for declared, actual in [(1, True), (128, 1), (True, 1), (0, 0), (2049, 2049),
                                 ("128", 128), (1.5, 1.5), (None, 512)]:
            with self.subTest(declared=declared, actual=actual):
                key = self.run_record(output_token_limit=declared, generation_options={"num_predict": actual})
                self.assertIsNone(self.store.page(key, 0)["items"][0]["output_token_limit"])
                self.assertIsNone(self.app.execute("detail", {"id": key})["output_token_limit"])

    def test_each_count_restores_the_first_choice_after_restart_with_the_same_model(self):
        for count in range(2, 6):
            order = self.ids[:count][::-1]
            saved = self.save(order, "رؤية " + str(count))
            other = self.open()
            reopened = other.execute("open_comparison", {"id": saved["id"]})
            self.assertEqual(reopened["saved"], saved)
            result = reopened["comparison"]
            self.assertEqual([x["run_id"] for x in result["runs"]], order)
            self.assertEqual(len(result["pairs"]), count - 1)
            self.assertTrue(all(x["left"]["run_id"] == order[0] for x in result["pairs"]))
            other.close()

    def test_refuse_duplicate_missing_active_and_unreviewed_comparisons(self):
        for ids in (self.ids[:1], self.ids + ["1" * 32], self.ids[:1] * 2, ["a" * 32, self.ids[0]],
                    [True, self.ids[0]], ["../file", self.ids[0]]):
            with self.assertRaises(ValueError):
                self.save(ids)
        with self.assertRaises(ValueError):
            self.save(method="earlier")
        active = self.run_record("running")
        with self.assertRaisesRegex(ValueError, "running"):
            self.save([self.ids[0], active])
        with self.assertRaisesRegex(RuntimeError, "active"):
            self.review(self.ids[0])
        with self.assertRaisesRegex(RuntimeError, "active"):
            self.save()

    def test_names_are_local_and_edits_require_the_latest_revision(self):
        key = self.ids[0]
        before = self.store.get(key)
        edit = dict(kind="run", id=key, revision=key, title="  Private Straße  ")
        changed = self.app.execute("rename", edit)
        self.assertEqual(changed["title"], "Private Straße")
        self.assertEqual(self.open().execute("detail", {"id": key})["title"], "Private Straße")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.open().execute("rename", edit)
        self.assertEqual(self.store.get(key), before)
        for kind in ("html", "json", "csv"):
            self.assertNotIn("Straße", self.app.execute("export", {"id": key, "format": kind})["content"])
        self.assertEqual(self.store.page("STRASSE", 0)["items"][0]["run_id"], key)
        saved = self.save()
        args = dict(kind="comparison", id=saved["id"], revision=saved["revision"], title="O'Brien <script>")
        self.open().execute("rename", args)
        with self.assertRaisesRegex(ValueError, "changed"):
            self.app.execute("rename", args)
        rows = self.app.execute("comparisons", {"query": "o'brien", "offset": 0, "order": "oldest"})
        self.assertEqual(rows["items"][0]["title"], args["title"])

    def test_query_and_order_apply_to_the_entire_history_before_paging(self):
        key = self.run_record("failed", preset="complete-v1")
        self.app.execute("rename", dict(kind="run", id=key, revision=key, title="Café ∙ A"))
        for _ in range(105):
            self.run_record()
        self.assertNotIn(key, [item["run_id"] for item in self.store.page("", 0)["items"]])
        for term in ("Cafe\u0301", "Complete benchmark", "complete-v1", key):
            query = dict(query=term, order="oldest", status="failed", offset=0)
            rows = self.app.execute("history", query)
            self.assertEqual([row["run_id"] for row in rows["items"]], [key])
        self.assertEqual(self.store.page("", 0, order="oldest")["items"][0]["run_id"], self.ids[0])
        self.assertEqual(self.store.page("", 90, status="complete")["total"], 110)
        self.assertEqual(self.store.page("Café", 0, status="cancelled")["total"], 0)

    def test_invalid_user_input_cannot_change_stored_items(self):
        for title in ("", " ", "line\n2", "a" * 81, "private\u202eexe", "a\x00b", 32, None):
            with self.assertRaises(ValueError):
                self.save(title=title)
        for args in ({"offset": -1}, {"offset": False}, {"order": "DROP TABLE"}, {"status": "changed"},
                     {"query": "x"*129}):
            with self.assertRaises(ValueError):
                self.app.execute("history", {"query": "", "offset": 0, "order": "newest", "status": "all", **args})
        self.assertEqual(self.store.page("", 0)["total"], 5)

    def test_cancel_expiry_wrong_session_and_replay_leave_the_sources_alone(self):
        item = self.save()
        review = self.review(item["id"], "comparison")
        args = dict(token=review["token"], confirm=True, include_linked=False)
        with self.assertRaises(ValueError):
            self.open().execute("delete", args)
        self.app.execute("discard_delete", {"token": review["token"]})
        with self.assertRaises(ValueError):
            self.confirm(review)
        review = self.review(item["id"], "comparison")
        with patch("localinferencelab.desktop.monotonic", return_value=float("inf")), self.assertRaises(ValueError):
            self.confirm(review)
        with self.assertRaises(ValueError):
            self.confirm(self.review(item["id"], "comparison"), confirm=1)
        review = self.review(item["id"], "comparison")
        self.confirm(review)
        with self.assertRaises(ValueError):
            self.confirm(review)
        self.assertEqual(self.store.page("", 0)["total"], 5)
        with self.assertRaisesRegex(ValueError, "unavailable"):
            self.app.execute("open_comparison", {"id": item["id"]})

    def test_destructive_confirmation_is_bound_to_the_exact_list_and_names(self):
        key = self.ids[0]
        first = self.save()
        previous = self.review(key)
        second = self.save([self.ids[2], key])
        unaffected = self.save(self.ids[3:])
        with self.assertRaisesRegex(ValueError, "changed"):
            self.confirm(previous)
        current = self.review(key)
        self.open().execute("rename", dict(kind="comparison", id=first["id"], revision=first["revision"], title="Edited"))
        with self.assertRaisesRegex(ValueError, "changed"):
            self.confirm(current)
        with self.assertRaisesRegex(ValueError, "linked"):
            self.confirm(self.review(key), include_linked=False)
        with self.assertRaisesRegex(ValueError, "desktop"):
            self.store.delete(key)
        review = self.review(key)
        self.assertEqual({row["id"] for row in review["linked"]}, {first["id"], second["id"]})
        self.confirm(review)
        self.assertEqual(len(self.store.list()), 4)
        self.assertEqual(self.store.get(self.ids[1])["model"], "same:local")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM trials WHERE run_id = ?", (key,)).fetchone()[0], 0)
        with closing(sqlite3.connect(self.store.saved_path)) as db:
            self.assertEqual(db.execute("SELECT id FROM comparisons").fetchall(), [(unaffected["id"],)])
            self.assertEqual(db.execute("SELECT count(*) FROM slots").fetchone()[0], 2)
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_database_failure_rolls_back_both_files(self):
        key = self.ids[0]
        self.save()
        review = self.review(key)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TRIGGER fail BEFORE DELETE ON runs BEGIN SELECT RAISE(ABORT, 'disk error'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.confirm(review)
        self.assertEqual(self.review(key)["linked"], review["linked"])
        self.assertEqual(len(self.store.get(key)["samples"]), 1)

    def test_unsupported_journal_mode_blocks_linked_deletion_without_changing_it(self):
        key = self.ids[0]
        self.save()
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        with self.assertRaisesRegex(ValueError, "safe linked"):
            self.confirm(self.review(key))
        self.assertEqual(len(self.review(key)["linked"]), 1)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0], "wal")

    def test_missing_source_and_old_method_are_disclosed_without_recalculation(self):
        first = self.save()
        second = self.save(self.ids[2:])
        with closing(sqlite3.connect(self.store.saved_path)) as db, db:
            db.execute("UPDATE comparisons SET method = 'old' WHERE id = ?", (first["id"],))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM runs WHERE id = ?", (self.ids[2],))
        with patch.object(self.app, "compare") as calculate:
            for saved, reason in ((first, "different method"), (second, "missing")):
                with self.assertRaisesRegex(ValueError, reason):
                    self.app.execute("open_comparison", {"id": saved["id"]})
            calculate.assert_not_called()
        page = self.app.execute("comparisons", {"query": "", "offset": 0, "order": "newest"})
        self.assertTrue(all(row["problem"] for row in page["items"]))

    def test_future_or_invalid_metadata_keeps_run_reads_available_and_blocks_deletion(self):
        self.save()
        with closing(sqlite3.connect(self.store.saved_path)) as db, db:
            db.execute("PRAGMA user_version = 999")
        page = self.store.page("", 0)
        self.assertIn("unavailable", page["notice"])
        self.assertEqual(len(page["items"]), 5)
        key = self.ids[0]
        self.assertEqual(self.app.execute("detail", {"id": key})["run_id"], key)
        with self.assertRaisesRegex(ValueError, "incompatible"):
            self.store.delete(key)
        with self.assertRaisesRegex(ValueError, "incompatible"):
            self.save()
        with closing(sqlite3.connect(self.store.saved_path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 999)

    def test_existing_unrecognised_database_is_left_intact(self):
        other = self.path.with_name("unrelated.sqlite3")
        with closing(sqlite3.connect(other)) as db, db:
            db.execute("CREATE TABLE unrelated (data TEXT)")
        with self.assertRaisesRegex(RuntimeError, "Unrecognised"):
            History(other)
        with closing(sqlite3.connect(other)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (0,))
            self.assertEqual(db.execute("SELECT name FROM sqlite_master").fetchall(), [("unrelated",)])

    def test_linked_files_are_never_adopted_as_the_local_index(self):
        try:
            self.store.saved_path.hardlink_to(self.path)
        except OSError:
            self.skipTest("Hard links are unavailable on this filesystem")
        with self.assertRaisesRegex(ValueError, "incompatible"):
            self.save()
        self.assertEqual(len(self.store.list()), 5)
