"""Resolve reviewed prompt sets by version. Only the original Exact Check has a key."""

from functools import lru_cache
import hashlib
from importlib.resources import files
import json
import re

from .presets import PRESETS, Preset

FULL = "complete-v1"
TASKS = ("Everyday", "Writing", "Coding", "Research", "Reasoning",
         "Study", "Planning", "Mathematics", "Analysis", "Instruction following")
LEVELS = ("Easy", "Intermediate", "Advanced")
CUSTOM_VERSION = "ordered-utf8-v1"


def custom_prompt_identity(prompts: list[str]) -> str:
    """Fingerprint the validated strings exactly as ordered, independent of JSON file formatting."""
    data = json.dumps(prompts, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return f"{CUSTOM_VERSION}:{hashlib.sha256(data).hexdigest()}"


def matching_prompts(left: dict, right: dict) -> bool:
    """Use decoded custom lists when available and preserve exact source matching for older history."""
    pair = (left, right)
    if any(not isinstance(run.get("prompt_sha256"), str) or not run["prompt_sha256"] for run in pair):
        return False
    identities = [run["custom_prompt_identity"] for run in pair if "custom_prompt_identity" in run]
    if identities:
        if any(run.get("preset") is not None for run in pair):
            return False
        for identity in identities:
            if not isinstance(identity, str) or not re.fullmatch(CUSTOM_VERSION + r":[0-9a-f]{64}", identity):
                return False
        if len(identities) == 2:
            return identities[0] == identities[1]
    # Older records do not retain the text needed to reconstruct a logical identity.
    # Preserve the old alignment rule. Preset and evaluation mismatches still block deltas.
    return left["prompt_sha256"] == right["prompt_sha256"]


@lru_cache(maxsize=1)
def bank() -> tuple[dict, ...]:
    rows = json.loads(files("localinferencelab").joinpath("tasks-v1.json").read_text(encoding="utf-8"))
    return tuple(rows)


def task_key(task: str, level: str) -> str:
    return f"task-{task.lower().replace(' ', '-')}-{level.lower()}-v1"


@lru_cache(maxsize=1)
def builtins() -> dict[str, Preset]:
    workloads = dict(PRESETS)
    workloads[FULL] = Preset("Complete benchmark", tuple(row["text"] for row in bank()), 3, 1024)
    for task in TASKS:
        for level, cap in zip((*LEVELS, "All"), (256, 512, 1024, 1024), strict=True):
            texts = tuple(row["text"] for row in bank()
                          if row["task"] == task and (row["level"] == level or level == "All"))
            label = f"{task} · {level if level != 'All' else 'All levels'}"
            workloads[task_key(task, level)] = Preset(label, texts, 3, cap)
    return workloads


def lookup(key: str | None) -> Preset | None:
    if key == FULL or (isinstance(key, str) and key.startswith("task-")):
        return builtins().get(key)
    return PRESETS.get(key)


def request_counts(prompts: int, repeats: int, cold_start: bool) -> dict[str, int]:
    """Every prompt gets one warm-up and, if requested, a separate unloaded trial."""
    measured = prompts * repeats
    unloaded = prompts if cold_start else 0
    return {"total": prompts + measured + unloaded, "measured": measured,
            "warmups": prompts, "unloaded": unloaded}
