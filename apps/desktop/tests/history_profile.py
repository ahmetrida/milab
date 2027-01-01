"""Create offline history fixtures in an empty, test-owned directory only."""

import os
from pathlib import Path
import sys
import tempfile

from localinferencelab.comparison import COMPARISON_VERSION, LEGACY_COMPARISON_VERSION
from localinferencelab.evidence import OBSERVATION_VERSION
from localinferencelab.history import History, default_history_path, utc_now
from localinferencelab.presets import PRESETS


def exact_checks(store: History) -> list[str]:
    """Two unnamed runs of the same model with different output limits."""
    ids = []
    for cap in (128, 1):
        preset = "exact-check-v1"
        snapshot = {"context_length": 4096, "vram_reported": False}
        if cap == 128:
            snapshot.update(source="ollama_ps_after_trials", resident_bytes=422000000,
                            vram_bytes=0, observed_at=utc_now())
        key = store.start({
            "model": "fixture:local", "created_at": utc_now(), "prompt_count": 3, "repeats": 3,
            "preset": preset, "prompt_sha256": PRESETS[preset].workload()[1], "evaluation": "exact-answer-v1",
            "model_identity": "matched_at_start_and_end", "model_digest": "a" * 64,
            "platform": "fixture", "hardware": {"logical_cpus": 4, "machine": "fixture", "processor": "cpu"},
            "engine": "ollama", "engine_version": "0.1.0", "protocol_version": "ollama-stream-v1",
            "generation_options": {"temperature": 0, "seed": 0, "num_ctx": 4096, "num_predict": cap},
            "runtime_observation": snapshot,
            "output_token_limit": cap, "load_policy": "warmup_and_repeat", "observation_version": OBSERVATION_VERSION,
        })
        for prompt in range(3):
            for repeat in range(4):
                store.add_trial(key, 1 + 4 * prompt + repeat, {
                    "prompt_index": prompt, "repeat": repeat, "warmup": repeat == 0,
                    "status": "complete", "has_answer": True, "elapsed_ns": 10_000_000 * (repeat + 1),
                    "output_tokens": 8 if cap == 128 else 1,
                    "generation_ns": 8_000_000 if cap == 128 else 1000,
                    "generation_tokens_per_second": 1000 if cap == 128 else 1_000_000,
                    "done_reason": "stop" if cap == 128 else "length",
                    "exact_result": "incorrect" if cap == 128 else "truncated",
                })
        store.finish(key, "complete", None)
        ids.append(key)
    return ids


def legacy_comparison(store: History, ids: list[str]) -> str:
    """Recreate the earlier method marker in a test-owned sidecar only."""
    with store.saved(create=True, edit=True) as records:
        saved = records.save(ids, "Earlier limits", COMPARISON_VERSION)
        records.db.execute("UPDATE saved.comparisons SET method = ? WHERE id = ?",
                           (LEGACY_COMPARISON_VERSION, saved["id"]))
        return saved["id"]


def create(*, limits=False, legacy=False) -> None:
    root = Path.cwd().resolve()
    if (root.parent != Path(tempfile.gettempdir()).resolve() or not root.name.startswith("meridian-history-")
            or any(root.iterdir())):
        raise RuntimeError("The history fixture needs its own empty temporary profile.")
    for key in ("HOME", "USERPROFILE", "LOCALAPPDATA", "XDG_DATA_HOME"):
        os.environ[key] = str(root)
    path = default_history_path()
    if not path.resolve().is_relative_to(root):
        raise RuntimeError("Refusing to write outside the test profile.")
    store = History(path)
    if limits or legacy:
        ids = exact_checks(store)
        if legacy:
            legacy_comparison(store, ids)
        return
    for _ in range(5):
        key = store.start({"model": "unavailable:local", "created_at": utc_now(), "prompt_count": 1,
                           "repeats": 3, "engine": "ollama", "model_identity": "unavailable"})
        store.finish(key, "failed", "The test runtime was unavailable.")


if __name__ == "__main__":
    create(limits=sys.argv[1:] == ["--limits"], legacy=sys.argv[1:] == ["--legacy"])
