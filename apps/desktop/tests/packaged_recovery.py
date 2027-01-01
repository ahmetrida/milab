"""Exercise the installed worker and SQLite with an isolated, synthetic HTTP peer.

Only for a disposable host with no Ollama service. Nothing here ships in the app.
"""

import argparse
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
import json
from pathlib import Path
import socket
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep

from localinferencelab.library import catalogue
from localinferencelab.ollama import OLLAMA_HOST, OLLAMA_PORT
from localinferencelab.presets import PRESETS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))
from smoke import Session

TAG = "fixture:demo"
DIGEST = "a" * 64
EXACT = PRESETS["exact-check-v1"]
ANSWERS = dict(zip(EXACT.prompts, EXACT.expected_answers, strict=True))
PLAN = dict(model=TAG, digest=DIGEST, preset="exact-check-v1", custom=[], repeats=3,
            output_tokens=128, temperature=0, seed=0, context_length=4096, think=None,
            cold_start=False, observe_runtime=True, request_timeout=30, run_timeout=90)


class IsolatedPeer(ThreadingHTTPServer):
    allow_reuse_address = False
    allow_reuse_port = False

    def server_bind(self):
        if sys.platform == "win32":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()
        self.calls = []
        self.models = [dict(name=TAG, digest=DIGEST)]
        self.hold = None
        self.waiting = Event()
        self.closed = Event()


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, **fields):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(fields).encode() + b"\n")

    def do_GET(self):
        self.server.calls.append(self.path)
        if self.path == "/api/version":
            self.reply(version="1.0.0")
        elif self.path == "/api/tags":
            self.reply(models=self.server.models)
        elif self.path == "/api/ps":
            self.reply(models=[])
        else:
            self.send_error(404)

    def do_POST(self):
        peer = self.server
        peer.calls.append(self.path)
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/show" and body in ({"model": TAG}, {"model": "qwen3:4b"}):
            self.reply(capabilities=["completion", "thinking"])
        elif (self.path != "/api/generate" or body.get("model") != TAG
              or not body.get("stream") or body.get("prompt") not in ANSWERS):
            self.send_error(400)
        elif peer.calls.count(self.path) == peer.hold:
            self.reply(done=False, response="private-uncommitted")
            peer.waiting.set()
            self.connection.settimeout(15)
            try:
                assert not self.connection.recv(1)
            except ConnectionResetError:
                pass
            peer.closed.set()
        elif body["options"]["num_predict"] == 1:
            self.reply(done=True, thinking="private-thinking", response="", done_reason="length",
                       eval_count=1, eval_duration=1000)
        else:
            self.reply(done=True, response=ANSWERS[body["prompt"]], done_reason="stop",
                       eval_count=2, eval_duration=100_000_000)


def start(app, cap=128):
    review = app.call("review", **{**PLAN, "output_tokens": cap})
    return app.call("start", review_id=review["review_id"])["id"]


def check_write_failure(peer, app, path):
    """Block both the trial and the final status in this disposable database."""
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TRIGGER reject_third BEFORE INSERT ON trials WHEN NEW.sequence = 3
            BEGIN SELECT RAISE(ABORT, 'private-trial'); END;
            CREATE TRIGGER reject_status BEFORE UPDATE OF status ON runs WHEN NEW.status = 'interrupted'
            BEGIN SELECT RAISE(ABORT, 'private-status'); END;
        """)
    before = peer.calls.count("/api/generate")
    key = start(app)
    deadline = monotonic() + 15
    while monotonic() < deadline:
        state = app.call("activity")["run"]
        if state.get("storage_pending"):
            break
        sleep(.1)
    else:
        raise TimeoutError("The failed status write was not reported.")
    assert state["id"] == key and not state["owned"] and not state["finished"]
    assert state["saved"] == 2 and state["completed"] == 1
    assert "private-" not in state["error"]
    with closing(sqlite3.connect(path)) as db:
        db.executescript("DROP TRIGGER reject_third; DROP TRIGGER reject_status;")
    settled = app.call("activity")["run"]
    assert settled["finished"] and settled["status"] == "interrupted" and settled["saved"] == 2
    assert len(app.call("detail", id=key)["samples"]) == 2
    assert peer.calls.count("/api/generate") == before + 3
    print("A failed history write recovered its status without repeating a model request.", flush=True)


def check_inventory(peer, app):
    """Reconcile a changing, synthetic Ollama list without generating or pulling."""
    original = peer.models
    tag = "qwen3:4b"
    digest = catalogue()[tag]["manifest"]
    plan = {**PLAN, "model": tag, "digest": digest}

    def installed():
        return [r for r in app.call("refresh")["models"] if r["local"]]

    peer.models = [dict(name=tag, digest=digest), dict(name="remote:cloud"),
                   dict(name="alias:latest", remote_host="private-host")]
    model, = installed()
    assert model["tag"] == tag and model["digest"] == digest
    assert not model["downloadable"] and not model["problem"]
    review = app.call("review", **plan)
    assert review["model"] == tag and review["total"] == 12
    peer.models = [dict(name=tag, digest="b" * 64)]
    changed, = installed()
    assert changed["changed"] and not changed["downloadable"] and not changed["tasks"]
    for action, args, expected in (("start", {"review_id": review["review_id"]}, "expired or changed"),
                                   ("review", plan, "missing or has changed")):
        try:
            app.call(action, **args)
        except AssertionError as error:
            assert expected in str(error), error
        else:
            raise AssertionError("A stale model approval was accepted.")
    peer.models = [dict(name="renamed:demo", digest=digest)]
    renamed, = installed()
    assert renamed["tag"] == "renamed:demo" and renamed["external"]
    peer.models = [dict(name="fixture:local", digest=digest), dict(name="fixture:latest", digest=DIGEST)]
    aliases = {row["tag"]: row for row in installed()}
    assert ":latest" in aliases["fixture:local"]["problem"] and not aliases["fixture:latest"]["problem"]
    peer.models = []
    assert not installed()
    peer.models = original
    assert installed()[0]["tag"] == TAG
    assert set(peer.calls) == {"/api/version", "/api/tags", "/api/show"}
    print("External model changes invalidated stale approvals without pulling or generating.", flush=True)


def check(peer, profile):
    app = Session(profile)
    crash = False
    try:
        assert app.call("hello")["library"]["version"] is None and not peer.calls
        app.call("connect", terms=True, usage=True)
        check_inventory(peer, app)
        first = start(app)
        assert app.wait_for(first)["saved"] == 12
        normal = app.call("detail", id=first)
        assert normal["application_version"] == version("local-inference-lab")
        assert normal["evaluation_summary"]["correct"] == 9
        limited = start(app, cap=1)
        assert app.wait_for(limited)["status"] == "complete"
        short = app.call("detail", id=limited)
        assert short["answers"]["truncated"] == short["answers"]["thinking_only"] == 9
        assert short["evaluation_summary"]["accuracy"] is None
        assert short["evaluation_summary"]["scored"] == 0
        assert all(s["generation_ns"] == 1000 and s["generation_tokens_per_second"] is None
                   for s in short["samples"])
        pair = app.call("compare", ids=[first, limited])["pairs"][0]
        assert pair["delta_blockers"] and len(pair["prompts"]) == 3
        for prompt in pair["prompts"]:
            speed = prompt["metrics"]["generation_tokens_per_second"]
            assert speed["left"]["median"] == 20
            assert speed["right"]["count"] == 0 and speed["right"]["median"] is None
        print("Synthetic normal and thinking-only streams were distinguished.", flush=True)
        path, = Path(profile).rglob("history.sqlite3")
        check_write_failure(peer, app, path)

        for abrupt in (False, True):
            peer.hold = peer.calls.count("/api/generate") + 3
            peer.waiting.clear()
            peer.closed.clear()
            key = start(app)
            assert peer.waiting.wait(15)
            progress = app.call("activity")["run"]
            assert progress["owned"] and progress["saved"] == 2
            if not abrupt:
                app.call("cancel", id=key)
                assert app.wait_for(key)["status"] == "cancelled"
                assert peer.closed.wait(5)
                assert app.call("detail", id=key)["execution"]["completed"] == 1
                print("Cancellation closed only the active stream.", flush=True)
            else:
                crash = True
    finally:
        if not crash:
            app.close()
        else:
            # Only this test's child. Leave the loopback service running.
            app.process.kill()
            app.process.wait(timeout=10)
            app.process.stdin.close()
            app.process.stdout.close()

    assert peer.closed.wait(5)
    count = len(peer.calls)
    with closing(Session(profile)) as reopened:
        observed = reopened.call("hello")["activity"]["run"]
        assert observed["id"] == key and not observed["owned"] and not observed["finished"]
        print("Waiting for the real 45-second expiry without editing the database.", flush=True)
        state = reopened.wait_for(key)
        assert state["status"] == "interrupted" and state["saved"] == 2 and state["completed"] == 1
        raw = reopened.call("export", id=key, format="json")["content"]
        assert all(value not in raw for value in (TAG, key, "private-", *EXACT.prompts))
        report = json.loads(raw)
        assert len(report["samples"]) == 2 and report["execution"]["unrecorded"] == 8
        assert report["execution"]["not_attempted"] is None
        assert reopened.call("detail", id=first) == normal
        assert reopened.call("detail", id=limited) == short
        assert reopened.call("history", query="", offset=0)["total"] == 5
        assert len(peer.calls) == count and "/api/pull" not in peer.calls
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not db.execute("SELECT 1 FROM trials WHERE sample LIKE '%private-%'").fetchone()
    print("Interrupted profile reopened offline with two committed trials. No replay or raw text.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated-host", action="store_true", required=True)
    parser.parse_args()
    # Bind first. If the port is already occupied never send a request to its owner.
    with IsolatedPeer((OLLAMA_HOST, OLLAMA_PORT), Fixture) as peer:
        thread = Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            with TemporaryDirectory(prefix="meridian-recovery-") as profile:
                check(peer, profile)
        finally:
            peer.shutdown()
            thread.join(5)
