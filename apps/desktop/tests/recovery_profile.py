"""Simulate an absent writer using only the ephemeral profile from a renderer test."""

from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

from localinferencelab.catalogue import MODELS
from localinferencelab.downloads import Downloads
from localinferencelab.history import History, utc_now
from localinferencelab.presets import PRESETS


def seed(store: History) -> str:
    preset = "exact-check-v1"
    key = store.start({
        "engine": "ollama", "created_at": utc_now(), "model": "fixture:local",
        "model_identity": "unavailable", "model_digest": "a" * 64, "prompt_count": 3,
        "preset": preset, "prompt_sha256": PRESETS[preset].workload()[1], "repeats": 3,
        "generation_options": {"temperature": 0.3, "seed": 7, "num_ctx": 4096, "num_predict": 128},
        "load_policy": "warmup_and_repeat", "request_timeout_seconds": 90, "run_timeout_seconds": 600,
        "evaluation": "exact-answer-v1", "output_token_limit": 128, "observe_runtime": True,
    })
    for repeat in range(2):
        store.add_trial(key, repeat + 1, {
            "prompt_index": 0, "repeat": repeat, "warmup": repeat == 0, "status": "complete",
            "has_answer": False, "has_thinking": True, "done_reason": "length",
        })
    return key


def run(action: str):
    root = Path.cwd().resolve()
    if root.parent != Path(tempfile.gettempdir()).resolve() or not root.name.startswith("meridian-history-"):
        raise RuntimeError("A disposable test directory is required.")
    path = (root / ("Library/Application Support" if sys.platform == "darwin" else "")
            / "LocalInferenceLab" / "history.sqlite3")
    if not path.resolve().is_relative_to(root):
        raise RuntimeError("Expected an isolated profile.")
    if action == "transfer" and not any(root.iterdir()):
        model = MODELS["smollm2:135m"]
        downloads = Downloads(path)
        with closing(sqlite3.connect(downloads.path)) as db, db:
            db.execute("INSERT INTO downloads VALUES (?,?,'running','Downloading Layers',?,?,?,0,NULL)",
                       ("d" * 32, model.tag, 12000000, model.download_bytes, time.time() - 10))
        return
    if action == "expire-transfer" and path.is_file():
        with closing(sqlite3.connect(History(path).download_path)) as db, db:
            changed = db.execute("UPDATE downloads SET heartbeat=0 WHERE id=? AND state='running'", ("d" * 32,))
            assert changed.rowcount == 1
        return
    if action == "seed" and not any(root.iterdir()):
        key = seed(History(path))
        timestamp = time.time() - 10
    elif action == "expire" and path.is_file():
        store = History(path)
        key = store.active_run_id()
        if not key or store.get(key)["model"] != "fixture:local":
            raise RuntimeError("The expected fixture was not active.")
        timestamp = 0
    else:
        raise RuntimeError("Unknown action or unexpected profile state.")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE runs SET heartbeat=? WHERE id=?", (timestamp, key))


if __name__ == "__main__":
    run(sys.argv[1])
