"""Offline discovery and a narrow projection of the local runtime inventory."""

from functools import lru_cache
from importlib.resources import files
import json
import re

from .catalogue import MODELS, hardware_fit
from .hardware import machine_snapshot, model_disk_free
from .history import utc_now
from .ollama import installed_models, request, tag_problem
from .workloads import TASKS
from .variants import quantization


@lru_cache(maxsize=1)
def catalogue() -> dict[str, dict]:
    rows = json.loads(files("localinferencelab").joinpath("models-v1.json").read_text(encoding="utf-8"))
    return {row["tag"]: row for row in rows}


def text(value: object, maximum: int = 128) -> str | None:
    if isinstance(value, str) and 0 < len(value) <= maximum and value.isprintable():
        return value
    return None


def model_digest(entry: dict) -> str | None:
    value = text(entry.get("digest"))
    return value if value and re.fullmatch(r"(?:sha256:)?[a-f0-9]{64}", value) else None


def inventory() -> tuple[str, dict]:
    version = text(request("/api/version", timeout=3).get("version"))
    if not version:
        raise RuntimeError("The local service did not report an Ollama version.")
    return version, installed_models(request("/api/tags", timeout=4))


def describe_models(installed: dict, machine: dict) -> list[dict]:
    known = catalogue()
    rows = []
    for tag in [*known, *sorted(installed.keys() - known.keys())]:
        local = installed.get(tag)
        record = known.get(tag)
        digest = model_digest(local) if local else None
        changed = bool(local and record and (digest or "").removeprefix("sha256:") != record["manifest"])
        matched = record if not changed else None
        quant = quantization(local) if local else None
        conflict = bool(matched and local and quant and quant != matched["quant"])
        if conflict:
            matched = None
        size = local.get("size") if local else None
        actual = size if type(size) is int and 0 < size < 2**53 else None
        caps = local.get("capabilities") if local else None
        problem = tag_problem(tag)
        if local and not digest:
            problem = "Ollama did not report a usable model digest. Refresh the model list."
        elif isinstance(caps, list) and "completion" not in caps:
            problem = "This model does not advertise text generation."
        if conflict:
            problem = "The reported weight format conflicts with the listed digest. Refresh and verify the source."
            note = problem
        elif changed:
            note = "The installed digest differs from the listed variant. Verify the source before use."
        elif not record:
            note = "Installed outside Meridian. Check its source, licence and intended use before testing."
        else:
            note = record["note"]
        identified = matched and (not local or quant)
        fit = hardware_fit(matched["weight_bytes"] if identified else None, machine)
        if matched and local and not quant:
            fit["reason"] = "The model digest matches, but Ollama did not confirm its weight format. Check the variant."
        if conflict:
            fit["reason"] = problem
        rows.append({
            "tag": tag, "name": matched["name"] if matched else tag,
            "local": local is not None, "external": not matched, "changed": changed,
            "digest": digest, "manifest": record["manifest"] if record else None,
            "quant": quant if local else record["quant"],
            "listed_quant": record["quant"] if record else None,
            "tasks": matched["tasks"] if identified else [], "note": note,
            "size": actual if local else record["download_bytes"],
            "downloadable": local is None and tag in MODELS,
            "problem": problem, "source": "https://ollama.com/library/" + tag if matched else None, **fit,
        })
    return rows


def snapshot(version: str | None, installed: dict) -> dict:
    machine = {**machine_snapshot(), "disk_free": model_disk_free(), "observed_at": utc_now()}
    rows = describe_models(installed, machine)
    # Rank starting points by usability, local availability, advisory fit and size.
    # A task match is a suggestion for testing, never an empirical quality score.
    suggestions = {}
    for task in TASKS:
        candidates = [r for r in rows if task in r["tasks"] and not r["problem"]
                      and r["fit"] != "Not Recommended" and (r["local"] or r["downloadable"])]
        candidates.sort(key=lambda r: (not r["local"], r["fit"] != "Recommended", r["size"] or 2**53))
        suggestions[task] = [r["tag"] for r in candidates]
    return {"version": version, "machine": machine, "models": rows, "suggestions": suggestions}
