"""One interpretation of the saved evidence for all user interfaces."""

from collections import Counter, defaultdict
import statistics

from .evidence import INTERPRETATION_VERSION, accuracy, answer_counts, describe, has_exact_key, interpret, is_measured

NANOSECONDS = 1_000_000_000


def phase_rate(tokens: int | None, duration_ns: int | None) -> float | None:
    if type(tokens) is not int or type(duration_ns) is not int or tokens <= 0 or duration_ns <= 0:
        return None
    return tokens * NANOSECONDS / duration_ns


def _times(samples: list[dict]) -> list[float]:
    return [s["elapsed_ns"] / NANOSECONDS for s in samples
            if type(s.get("elapsed_ns")) is int and s["elapsed_ns"] >= 0]


def distribution(values: list[float]) -> dict:
    iqr = None
    if len(values) >= 5:
        quartiles = statistics.quantiles(values, n=4, method="inclusive")
        iqr = quartiles[2] - quartiles[0]
    return {
        "count": len(values), "median": statistics.median(values) if values else None,
        "min": min(values, default=None), "max": max(values, default=None), "iqr": iqr,
    }


def _by_prompt(measured: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for s in measured:
        if type(s.get("prompt_index")) is int:
            groups[s["prompt_index"]].append(s)
    results = []
    for index, rows in sorted(groups.items()):
        completed = [row for row in rows if row.get("status", "complete") == "complete"]
        results.append({
            "prompt_index": index, "label": f"Prompt {index + 1}", "unit": "s",
            "attempted": len(rows), "completed": len(completed),
            "eligible": sum(s["grade_eligible"] for s in completed),
            "correct": sum(s["grade"] == "correct" for s in completed),
            **answer_counts(completed), **distribution(_times(completed)),
        })
    return results


def _plan(report: dict) -> int | None:
    prompts, repeats = report.get("prompt_count"), report.get("repeats")
    if type(prompts) is int and type(repeats) is int and prompts > 0 and repeats > 0:
        return prompts * repeats
    return None


def summarize(report: dict) -> dict:
    """A missing clock never changes whether a request completed or was gradeable."""
    valid = report.get("model_identity") != "changed"
    planned = _plan(report)
    keyed = has_exact_key(report) and planned is not None
    samples = [interpret(s, keyed=keyed, valid=valid) for s in report["samples"]]
    measured = [s for s in samples if is_measured(s)]
    completed = [s for s in measured if s.get("status", "complete") == "complete"]
    counts = Counter(s.get("status", "complete") for s in measured)
    flags = answer_counts(completed)
    elapsed = distribution(_times(completed) if valid else [])
    cold = _times([s for s in samples if s.get("cold_start") and s.get("status") == "complete"]) if valid else []
    outstanding = planned - len(measured) if planned is not None and planned >= len(measured) else None
    # After a crash a request can have begun without a committed row.
    certain = report.get("status") not in ("running", "interrupted")
    execution = {
        "planned": planned, "attempted": len(measured), "completed": len(completed),
        "failed": counts["failed"], "cancelled": counts["cancelled"], "interrupted": counts["interrupted"],
        "not_attempted": outstanding if certain else None, "unrecorded": outstanding,
        "completion": len(completed) / planned if planned and outstanding is not None else None,
    }
    evaluation = accuracy(completed, planned, flags) if keyed and valid else None
    return {
        **report, "samples": samples, "interpretation_version": INTERPRETATION_VERSION,
        "execution": execution, "answers": flags,
        "verified_unloaded_trials": len(cold),
        "unloaded_median_elapsed_seconds": statistics.median(cold) if cold else None,
        "evaluation_summary": evaluation,
        "findings": describe(execution, flags, evaluation, valid=valid),
        "prompt_metrics": _by_prompt(measured) if valid else [],
        "median_elapsed_seconds": elapsed["median"],
        "elapsed_range_seconds": [elapsed["min"], elapsed["max"]] if elapsed["count"] else None,
        "elapsed_iqr_seconds": elapsed["iqr"],
        "timed_measured_trials": elapsed["count"],
        "successful_measured_trials": len(completed),
        "failed_trials": sum(sample.get("status") == "failed" for sample in samples),
    }
