"""Evidence about the exact variant under review. Never infer a memory range from a file size."""

import json
import re

from .hardware import run_memory


def quantization(metadata: dict) -> str | None:
    details = metadata.get("details")
    value = details.get("quantization_level") if isinstance(details, dict) else None
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
        return value.upper()
    return None


def observed_format(entry: dict, details: dict) -> str | None:
    listing, shown = quantization(entry), quantization(details)
    if listing and shown and listing != shown:
        raise ValueError("Ollama reported two formats for this model. Refresh the library and check its source.")
    return listing or shown


def recent_allocations(db, *, model: str, digest: str, version: str, quant: str | None,
                       context: int) -> list[dict]:
    """One recent completed snapshot per context. No new store, identifiers or projected timings."""
    if not quant:
        return []
    # Limit both the window and decoded bytes. Never load the trial bodies.
    rows = db.execute(
        """SELECT CASE WHEN length(CAST(report AS BLOB)) <= 65536 THEN report END
           FROM runs WHERE status = 'complete' ORDER BY created_at DESC, id DESC LIMIT 100"""
    )
    found = {}
    for raw, in rows:
        if not isinstance(raw, str):
            continue
        try:
            report = json.loads(raw)
        except (ValueError, RecursionError):
            continue
        if (not isinstance(report, dict) or report.get("engine") != "ollama"
                or report.get("engine_version") != version or report.get("model") != model
                or report.get("model_digest") != digest or report.get("observe_runtime") is not True):
            continue
        fmt = report.get("quantization")
        if not isinstance(fmt, str) or fmt.upper() != quant:
            continue
        memory = run_memory(report)
        if memory["state"] != "recorded" or not memory["runtime_at"] or not memory["resident_bytes"]:
            continue
        length = report["runtime_observation"].get("context_length")
        options = report.get("generation_options")
        requested = options.get("num_ctx") if isinstance(options, dict) else None
        if (type(length) is not int or type(requested) is not int or length != requested
                or not 256 <= length <= 32768 or length in found):
            continue
        found[length] = {
            "context": length, "resident": memory["resident_bytes"], "graphics": memory["vram_bytes"],
            "observed_at": memory["runtime_at"],
        }
    nearest = sorted(found, key=lambda n: (abs(context - n), n))[:3]
    return [found[key] for key in sorted(nearest)]
