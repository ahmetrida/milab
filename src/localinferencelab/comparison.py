"""Pair saved trials and disclose the conditions behind descriptive deltas."""

from collections import Counter
from statistics import median

from .evidence import OBSERVATION_VERSION, is_measured
from .metrics import GENERATION_RATE_NOTE, GENERATION_RATE_REQUIREMENT, supports_generation_rate
from .workloads import matching_prompts

LEGACY_COMPARISON_VERSION = "paired-observed-v2"
COMPARISON_VERSION = "paired-observed-v3"
SUPPORTED_METHODS = (COMPARISON_VERSION, LEGACY_COMPARISON_VERSION)
LEGACY_RATE_NOTE = (
    "This earlier method can show misleading generation speeds for single-token responses. "
    "Compare the same runs with the current method to exclude those speeds."
)
MIN_PAIRS = 3

METRICS = {
    "elapsed_ns": "ns",
    "first_output_ns": "ns",
    "first_answer_ns": "ns",
    "prompt_tokens_per_second": "tokens/s",
    "generation_tokens_per_second": "tokens/s",
}
# Only these fields block every metric. Report the actual categories that changed
# without copying model, device or configuration values into a public reason.
CONDITIONS = {
    "engine": "The inference engines differ.",
    "engine_version": "The engine versions differ.",
    "protocol_version": "The request protocols differ.",
    "platform": "The recorded operating system details differ.",
    "hardware": "The recorded hardware details differ.",
    "generation_options": "The generation settings differ.",
}
PRESENTATION_FIELDS = (
    "run_id", "model", "model_digest", "model_identity", "quantization", "status",
    "preset", "prompt_sha256", "prompt_count", "repeats", "observation_version", "load_policy",
    "runtime_observation", *CONDITIONS,
)


def _successful(report: dict) -> dict[int, dict[int, dict]]:
    prompts: dict[int, dict[int, dict]] = {}
    identities = set()
    repeats = report.get("repeats", 20)
    if type(repeats) is not int or not 1 <= repeats <= 20:
        raise ValueError("Invalid repeat count in saved measurements")
    for sample in report["samples"]:
        if sample.get("warmup") or sample.get("cold_start"):
            continue
        index, repeat = sample.get("prompt_index"), sample.get("repeat")
        if (not is_measured(sample) or type(index) is not int or index < 0
                or index >= report["prompt_count"] or repeat > repeats):
            raise ValueError("Invalid prompt or repeat number in saved measurements")
        if (index, repeat) in identities:
            raise ValueError("Duplicate measured trial. Check the original run before comparing.")
        identities.add((index, repeat))
        if sample.get("status", "complete") == "complete":
            prompts.setdefault(index, {})[repeat] = sample
    return prompts


def _summary(values: list[float]) -> dict:
    return {"count": len(values), "median": median(values) if values else None,
            "range": [min(values), max(values)] if values else None}


def _value(row: dict, field: str) -> bool:
    value = row.get(field)
    if field.endswith("_ns"):
        return type(value) is int and 0 <= value < 2**63
    return type(value) in (int, float) and 0 < value < 2**63


def _same_count(left: dict, right: dict, key: str) -> bool:
    return all(type(row.get(key)) is int and row[key] > 0 for row in (left, right)) and left[key] == right[key]


def _exclude(field: str, left: dict, right: dict) -> str | None:
    if not _value(left, field) or not _value(right, field):
        return "Measurement missing or invalid"
    if field == "first_output_ns" and (
        left.get("first_output_kind") not in ("answer", "thinking", "thinking_and_answer")
        or left.get("first_output_kind") != right.get("first_output_kind")
    ):
        return "First output kinds differ or are unknown"
    if field == "prompt_tokens_per_second" and not _same_count(left, right, "prompt_tokens"):
        return "Prompt token counts differ or are unknown"
    if field in ("first_answer_ns", "elapsed_ns") and any(row.get("has_answer") is not True for row in (left, right)):
        return "Visible answer missing or unverified"
    if field in ("elapsed_ns", "generation_tokens_per_second"):
        if any(row.get("done_reason") != "stop" for row in (left, right)):
            return "Normal stop missing or unverified"
        if not _same_count(left, right, "output_tokens"):
            return "Output token counts differ or are unknown"
    return None


def _metric(field: str, unit: str, left: dict, right: dict, blockade: str | None, method: str) -> dict:
    # Apply the same rule to the two observed medians and the paired delta,
    # including raw CLI history which has not passed through summarize().
    def unsupported(sample: dict) -> bool:
        return (field == "generation_tokens_per_second" and method == COMPARISON_VERSION
                and not supports_generation_rate(sample.get("output_tokens")))

    left_values = [s[field] for s in left.values() if not unsupported(s) and _value(s, field)]
    right_values = [s[field] for s in right.values() if not unsupported(s) and _value(s, field)]
    pairs = []
    excluded = Counter()
    for key in sorted(left.keys() & right.keys()):
        first, second = left[key], right[key]
        if unsupported(first) or unsupported(second):
            why = GENERATION_RATE_REQUIREMENT
        else:
            why = _exclude(field, first, second)
        if why:
            excluded[why] += 1
        else:
            pairs.append((first, second))
    reason = blockade
    if reason is None and len(pairs) < MIN_PAIRS:
        reason = "Fewer than three paired measurements"
        if excluded:
            reason += ". " + excluded.most_common(1)[0][0]
    delta = None if reason else median(second[field] - first[field] for first, second in pairs)
    return {
        "unit": unit, "left": _summary(left_values), "right": _summary(right_values),
        "paired_left": _summary([first[field] for first, _ in pairs]),
        "paired_right": _summary([second[field] for _, second in pairs]),
        "paired_measurements": len(pairs), "excluded_pairs": dict(excluded),
        "median_paired_delta_right_minus_left": delta, "delta_unavailable_reason": reason,
    }


def _conditions_known(report: dict) -> bool:
    settings = report.get("generation_options")
    hardware = report.get("hardware")

    def known(value: object) -> bool:
        return isinstance(value, str) and value.strip().lower() not in ("", "unknown", "unavailable")

    return (
        all(known(report.get(key))
            for key in ("engine", "engine_version", "protocol_version", "platform", "model_digest", "load_policy"))
        and isinstance(settings, dict)
        and type(settings.get("temperature")) in (float, int) and 0 <= settings["temperature"] <= 2
        and type(settings.get("seed")) is int and -1 <= settings["seed"] <= 2_147_483_647
        and type(settings.get("num_predict")) is int and 1 <= settings["num_predict"] <= 2048
        and isinstance(hardware, dict)
        and all(known(hardware.get(key)) for key in ("machine", "processor"))
        and type(hardware.get("logical_cpus")) is int and hardware["logical_cpus"] > 0
    )


def compare_runs(left: dict, right: dict, *, method: str = COMPARISON_VERSION) -> dict:
    """Return per-prompt observations, retaining blockers instead of producing a winner."""
    if method not in SUPPORTED_METHODS:
        raise ValueError("This comparison method is unavailable. Review a new comparison.")
    if left.get("run_id") is not None and left.get("run_id") == right.get("run_id"):
        raise ValueError("Select two different runs")

    matching = matching_prompts(left, right)
    differences = [
        {"field": field, "left": left.get(field), "right": right.get(field)}
        for field in (*CONDITIONS, "model", "model_digest", "quantization", "preset", "repeats",
                      "prompt_sha256", "prompt_count", "status")
        if left.get(field) != right.get(field)
        and not (field == "prompt_sha256" and matching)
    ]
    shared_workload = matching and _same_count(left, right, "prompt_count")
    blockers = []
    if not shared_workload:
        blockers.append("Prompt fingerprints or counts do not match")
    blockers.extend(CONDITIONS[row["field"]] for row in differences if row["field"] in CONDITIONS)
    if not all(_conditions_known(side) for side in (left, right)):
        blockers.append("Required run conditions are unavailable")
    elif any(side["generation_options"]["seed"] == -1 for side in (left, right)):
        blockers.append("A random seed was requested. Use the same fixed seed on both runs.")
    if left.get("preset") != right.get("preset") or left.get("evaluation") != right.get("evaluation"):
        blockers.append("Workload or evaluation versions differ")
    observations = [obs if isinstance(obs, dict) else {}
                    for obs in (left.get("runtime_observation"), right.get("runtime_observation"))]
    for field in ("context_length", "vram_reported"):
        first, second = (item.get(field) for item in observations)
        available = (all(type(v) is int and v > 0 for v in (first, second)) if field == "context_length"
                     else all(type(v) is bool for v in (first, second)))
        if not available:
            blockers.append("Reported runtime " + field.replace("_", " ") + " is unavailable")
        elif first != second:
            differences.append({"field": "observed_" + field, "left": first, "right": second})
            blockers.append("Reported runtime " + field.replace("_", " ") + " differs")
    first_policy = left.get("load_policy", "warmup_and_repeat")
    second_policy = right.get("load_policy", "warmup_and_repeat")
    if first_policy != second_policy:
        differences.append({"field": "load_policy", "left": first_policy, "right": second_policy})
        blockers.append("Model load policies differ")
    if any(side.get("model_identity") != "matched_at_start_and_end" for side in (left, right)):
        blockers.append("Model identity was not matched at both checks")
    if any(side.get("status") != "complete" for side in (left, right)):
        blockers.append("At least one run is incomplete")

    groups = []
    metric_reasons = dict.fromkeys(METRICS, blockers[0] if blockers else None)
    if not blockers and any(s.get("observation_version") != OBSERVATION_VERSION for s in (left, right)):
        for name in ("first_output_ns", "first_answer_ns"):
            metric_reasons[name] = "Stream timing methods differ or are unknown"
    if shared_workload:
        left_trials, right_trials = _successful(left), _successful(right)
        for prompt in sorted(left_trials.keys() | right_trials.keys()):
            first, second = left_trials.get(prompt, {}), right_trials.get(prompt, {})
            paired = first.keys() & second.keys()
            groups.append({
                "prompt_index": prompt, "paired_trials": len(paired),
                "unpaired_trials": {"left": len(first) - len(paired), "right": len(second) - len(paired)},
                "metrics": {
                    field: _metric(field, unit, first, second, metric_reasons[field], method)
                    for field, unit in METRICS.items()
                },
            })

    return {
        "method_version": method,
        "left": {field: left.get(field) for field in PRESENTATION_FIELDS},
        "right": {field: right.get(field) for field in PRESENTATION_FIELDS},
        "condition_differences": differences,
        "delta_blockers": blockers,
        "prompts": groups,
        "limits": [
            "Deltas are descriptive medians of paired differences. They are not significance estimates.",
            "Paired medians use the same usable repeats as the delta. All-trial medians may use different repeats.",
            "Recorded host fields do not establish identical GPU placement, cache, load, or thermal conditions.",
            "First-output observations are stream frames. They are not verified token boundaries.",
            LEGACY_RATE_NOTE if method == LEGACY_COMPARISON_VERSION else GENERATION_RATE_NOTE,
        ],
    }
