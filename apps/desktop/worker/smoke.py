"""Exercise the packaged process in a throwaway profile. Local inference is opt-in."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

WORKER = Path(__file__).resolve().parents[1] / "src-tauri" / "resources" / "worker"
PROGRAM = WORKER / ("meridian-worker.exe" if sys.platform == "win32" else "meridian-worker")


class Session:
    def __init__(self, profile: str, *, program: Path = PROGRAM):
        env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "TEMP", "TMP", "WINDIR") if key in os.environ}
        env.update(HOME=profile, USERPROFILE=profile, LOCALAPPDATA=profile, XDG_DATA_HOME=profile)
        self.process = subprocess.Popen([str(program)], cwd=profile, env=env, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.key = 0

    def call(self, op: str, **args):
        self.key += 1
        msg = {"id": self.key, "v": 1, "op": op, "args": args}
        self.process.stdin.write((json.dumps(msg) + "\n").encode())
        self.process.stdin.flush()
        data = json.loads(self.process.stdout.readline(16 * 1024**2 + 1))
        assert data["id"] == self.key and data["v"] == 1
        assert not data["error"], data["error"]
        return data["result"]

    def close(self):
        self.process.stdin.close()
        try:
            assert self.process.wait(timeout=8) == 0
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
            raise
        finally:
            self.process.stdout.close()

    def wait_for(self, key: str, cancel: bool = False):
        deadline = monotonic() + 300
        requested = False
        while monotonic() < deadline:
            state = self.call("activity")["run"]
            assert state["id"] == key
            if state["finished"]:
                return state
            if cancel and not requested and state["saved"] > 0:
                self.call("cancel", id=key)
                requested = True
            sleep(.1)
        raise TimeoutError("Run did not finish within the smoke test budget.")


def check(profile: str, tag: str | None, bank: bool, limits: bool = False):
    app = Session(profile)
    try:
        hello = app.call("hello")
        assert len(hello["workloads"]) == 44 and len(hello["library"]["models"]) == 16
        assert hello["library"]["version"] is None
        assert app.call("history", query="", offset=0)["total"] == 0
        print("Packaged worker opened a clean offline profile.", flush=True)
        if not tag:
            return
        library = app.call("connect", terms=True, usage=True)
        entry = next(row for row in library["models"] if row["local"] and row["tag"] == tag)
        plan = dict(model=tag, digest=entry["digest"], preset="exact-check-v1", custom=[], repeats=3,
                    output_tokens=128, temperature=0, seed=0, context_length=4096, think=None,
                    cold_start=False, observe_runtime=True, request_timeout=90, run_timeout=270)

        def start(**changes):
            review = app.call("review", **{**plan, **changes})
            return app.call("start", review_id=review["review_id"])["id"]

        key = start()
        complete = app.wait_for(key)
        assert complete["saved"] == 12 and complete["status"] == "complete", complete
        result = app.call("detail", id=key)
        assert result["execution"]["completed"] == 9
        assert result["model_identity"] == "matched_at_start_and_end"
        for kind in ("json", "html", "csv"):
            content = app.call("export", id=key, format=kind)["content"]
            assert len(content) > 100 and "processor" not in content
        print("Exact Check wrote 12 real trials and three redacted reports.", flush=True)
        if limits:
            short = start(output_tokens=1)
            assert app.wait_for(short)["status"] == "complete"
            limited = app.call("detail", id=short)
            for item in (result, limited):
                rows = [s for s in item["samples"] if s["repeat"] > 0]
                assert len(rows) == 9 and len(item["samples"]) == 12
                assert all("response" not in s and "thinking" not in s for s in item["samples"])
                counts, scores = item["answers"], item["evaluation_summary"]
                assert counts["truncated"] == sum(s["done_reason"] == "length" for s in rows)
                assert counts["thinking_only"] == sum(s["has_thinking"] and not s["has_answer"] for s in rows)
                assert all(not s["grade_eligible"] for s in rows if s["done_reason"] != "stop" or not s["has_answer"])
                assert scores["scored"] == sum(s["grade_eligible"] for s in rows)
                assert (scores["accuracy"] is None) == (scores["scored"] == 0)
                print(f'Limit {item["output_token_limit"]}, measured 9, truncated {counts["truncated"]}, '
                      f'thinking only {counts["thinking_only"]}, eligible {scores["scored"]}, '
                      f'correct {scores["correct"]}.', flush=True)
            changed = app.call("compare", ids=[key, short])["pairs"][0]
            assert changed["delta_blockers"]
        interrupted = start(preset="complete-v1", repeats=1)
        stopped = app.wait_for(interrupted, cancel=True)
        assert stopped["status"] == "cancelled" and 0 < stopped["saved"] < 240, stopped
        print("Cancellation preserved committed trials.", flush=True)
        if bank:
            full = start(preset="complete-v1", repeats=1, output_tokens=2)
            status = app.wait_for(full)
            assert status["status"] == "complete" and status["saved"] == 240, status
            assert len(app.call("detail", id=full)["prompt_metrics"]) == 120
            print("All 120 stimuli ran with one warm-up and one short measurement.", flush=True)
        pair = app.call("compare", ids=[key, interrupted])["pairs"][0]
        saved = app.call("save_comparison", title="Restart check", ids=[key, interrupted],
                         method=pair["method_version"])
        app.call("disconnect")
    finally:
        app.close()

    reopened = Session(profile)
    try:
        page = reopened.call("history", query="exact check", offset=0)
        assert {item["run_id"] for item in page["items"]} == ({key, short} if limits else {key})
        assert reopened.call("detail", id=key) == result
        if limits:
            assert reopened.call("detail", id=short) == limited
        restored = reopened.call("open_comparison", id=saved["id"])
        assert [r["run_id"] for r in restored["comparison"]["runs"]] == [key, interrupted]
        assert restored["comparison"]["pairs"][0]["delta_blockers"]
        assert reopened.call("detail", id=interrupted)["status"] == "cancelled"
        print("Reopened the same profile and compared saved evidence while disconnected.", flush=True)
    finally:
        reopened.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Run real benchmarks on this installed local model.")
    parser.add_argument("--bank", action="store_true", help="Also execute all 120 prompts with a short output cap.")
    parser.add_argument("--limits", action="store_true", help="Repeat Exact Check with a one-token output limit.")
    args = parser.parse_args()
    if (args.limits or args.bank) and not args.model:
        parser.error("Choose an installed local model with --model.")
    with TemporaryDirectory(prefix="meridian-profile-") as folder:
        check(folder, args.model, args.bank, args.limits)
