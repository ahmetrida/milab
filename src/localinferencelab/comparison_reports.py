"""One redacted comparison projection for the desktop's offline report formats."""

import csv
from html import escape
import io
import json

from . import reports
from .comparison import LEGACY_COMPARISON_VERSION, LEGACY_RATE_NOTE, MIN_PAIRS, SUPPORTED_METHODS
from .saved import label

SCHEMA = "meridian-comparison-v1"
REDACTION = "comparison-share-v1"
DIRECTION = "Candidate minus reference"
METHOD = (
    "Meridian pairs measured trials by prompt and repeat number. Each difference is the median of at least "
    f"{MIN_PAIRS} eligible paired differences. A negative time difference means a shorter wait for the candidate. "
    "A timing difference does not establish answer quality."
)
PRIVACY = (
    "Run and comparison names, model names, identifiers, fingerprints, device details, raw text and "
    "error messages are hidden for privacy."
)
MEASURES = {
    "elapsed_ns": "Elapsed time",
    "first_output_ns": "First output",
    "first_answer_ns": "First visible answer",
    "prompt_tokens_per_second": "Prompt speed",
    "generation_tokens_per_second": "Generation speed",
}


def _run(slot: str, side: dict, summary: dict) -> dict:
    # shareable_comparison already checks the preset against its stored
    # count and fingerprint and filters version strings and option values.
    preset = side.get("preset")
    settings = side.get("generation_options") or {}
    observation = side.get("runtime_observation") or {}
    conditions = {
        key: side[key] for key in ("engine", "engine_version", "prompt_count", "repeats", "load_policy")
        if side.get(key) is not None
    }
    conditions.update(settings)
    if type(observation.get("context_length")) is int:
        conditions["observed_context_length"] = observation["context_length"]
    if type(observation.get("vram_reported")) is bool:
        conditions["observed_vram_reported"] = observation["vram_reported"]

    # Desktop.compare resolves the status in SQLite and recomputes findings
    # from trials. No free-form fields from the report or title index belong here.
    return {
        "slot": slot, "status": side.get("status") or "unavailable",
        "workload": label(preset) if preset else "Custom or unverified workload",
        "conditions": conditions, "findings": summary["findings"],
    }


def _project(comparison: dict) -> dict:
    """Consume only a fresh Desktop.compare result, never a renderer-supplied report."""
    runs, pairs = [], []
    method = comparison["pairs"][0]["method_version"]
    if method not in SUPPORTED_METHODS or any(pair["method_version"] != method for pair in comparison["pairs"]):
        raise ValueError("The runs must use one supported comparison method.")
    for index, raw in enumerate(comparison["pairs"], start=2):
        pair = reports.shareable_comparison(raw, include_run_id=False)
        if not runs:
            runs.append(_run("Reference", pair["left"], comparison["runs"][0]))
        candidate = f"Run {index}"
        runs.append(_run(candidate, pair["right"], comparison["runs"][index - 1]))
        # compare_runs builds numeric aggregates, exclusion reasons and blockers.
        # Keep only condition names. Values can identify private models or hosts.
        prompts = pair["prompts"]
        available = sum(metric["median_paired_delta_right_minus_left"] is not None
                        for prompt in prompts for metric in prompt["metrics"].values())
        if pair["delta_blockers"]:
            conclusion = "Differences withheld because the run conditions do not support comparison."
        elif not prompts:
            conclusion = "No completed measurements are available to compare."
        elif not available:
            conclusion = "No measurement has enough compatible pairs for a difference."
        else:
            total = sum(len(prompt["metrics"]) for prompt in prompts)
            conclusion = f"Paired differences available for {available} of {total} prompt metrics."
        pairs.append({
            "reference": "Reference", "candidate": candidate, "summary": conclusion,
            "condition_differences": [item["field"] for item in pair["condition_differences"]],
            "delta_blockers": pair["delta_blockers"], "prompts": prompts,
        })
    return {
        "schema_version": SCHEMA, "redaction_version": REDACTION, "method_version": method,
        "direction": DIRECTION, "method": METHOD, "privacy": PRIVACY,
        "limits": comparison["pairs"][0]["limits"], "runs": runs, "pairs": pairs,
    }


def _items(pair: dict):
    for prompt in pair["prompts"]:
        for field, metric in prompt["metrics"].items():
            yield prompt, field, metric


def _exclusions(metric: dict) -> str:
    return " · ".join(f"{count} × {reason}" for reason, count in metric["excluded_pairs"].items())


def _conditions(run: dict) -> str:
    names = {
        "prompt_count": "Prompts", "repeats": "Measured repeats", "num_ctx": "Requested context (tokens)",
        "num_predict": "Output limit (tokens)", "observed_context_length": "Observed context (tokens)",
        "observed_vram_reported": "VRAM allocated", "think": "Thinking enabled", "engine_version": "Version",
    }

    def display(value: object) -> str:
        if value is None:
            return "Unavailable"
        if type(value) is bool:
            return "yes" if value else "no"
        return "Ollama" if value == "ollama" else str(value).replace("_", " ")

    return " · ".join(
        f"{names.get(key, key.replace('_', ' ').capitalize())} {display(value)}"
        for key, value in run["conditions"].items()
    ) or "Unavailable"


def _findings(run: dict) -> str:
    return " ".join(run["findings"].values())


def _csv(report: dict) -> str:
    # Include one evidence row for a pair even if no prompt could be aligned.
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    metric_fields = (
        "prompt_number", "metric", "unit", "reference_median", "candidate_median",
        "reference_paired_median", "candidate_paired_median", "eligible_pairs",
        "median_paired_difference", "withheld_reason", "excluded_pairs", "unpaired_reference",
        "unpaired_candidate",
    )
    writer.writerow((
        "schema_version", "redaction_version", "method_version", "direction", "reference", "candidate",
        *metric_fields, "summary", "delta_blockers", "condition_differences",
        "reference_status", "reference_workload", "reference_conditions", "reference_findings",
        "candidate_status", "candidate_workload", "candidate_conditions", "candidate_findings",
        "method", "limits", "privacy",
    ))
    for pair, candidate in zip(report["pairs"], report["runs"][1:], strict=True):
        prefix = (SCHEMA, REDACTION, report["method_version"], DIRECTION, pair["reference"], pair["candidate"])
        context = [pair["summary"], " | ".join(pair["delta_blockers"]), " | ".join(pair["condition_differences"])]
        for run in (report["runs"][0], candidate):
            context.extend((run["status"], run["workload"], _conditions(run), _findings(run)))
        context.extend((METHOD, " | ".join(report["limits"]), PRIVACY))
        safe_context = [reports.csv_cell(cell) for cell in context]
        if not pair["prompts"]:
            writer.writerow((*prefix, *([None] * len(metric_fields)), *safe_context))
        for prompt, field, metric in _items(pair):
            writer.writerow((
                *prefix, prompt["prompt_index"] + 1, field, metric["unit"],
                metric["left"]["median"], metric["right"]["median"],
                metric["paired_left"]["median"], metric["paired_right"]["median"],
                metric["paired_measurements"], metric["median_paired_delta_right_minus_left"],
                reports.csv_cell(metric["delta_unavailable_reason"]), reports.csv_cell(_exclusions(metric)),
                prompt["unpaired_trials"]["left"], prompt["unpaired_trials"]["right"], *safe_context,
            ))
    return stream.getvalue()


def _measurement(value: int | float | None, unit: str) -> str:
    if value is None:
        return "Unavailable"
    if unit == "ns":
        return f"{value / 1e6:,.6g} ms"
    return f"{value:,.6g} {escape(unit)}"


def _table(pair: dict) -> str:
    slot = escape(pair["candidate"])
    rows = []
    for prompt, field, metric in _items(pair):
        unit = metric["unit"]
        delta = metric["median_paired_delta_right_minus_left"]
        reason = metric["delta_unavailable_reason"]
        result = escape(reason) if reason else _measurement(delta, unit)
        excluded = _exclusions(metric)
        if excluded:
            result += f"<br>Excluded · {escape(excluded)}"
        unpaired = prompt["unpaired_trials"]
        if unpaired["left"] or unpaired["right"]:
            result += f"<br>Unpaired · Reference {unpaired['left']} · {slot} {unpaired['right']}"
        rows.append(
            f'<tr><th scope="row">{prompt["prompt_index"] + 1} · {MEASURES[field]}</th>'
            f'<td>{_measurement(metric["left"]["median"], unit)}</td>'
            f'<td>{_measurement(metric["right"]["median"], unit)}</td>'
            f'<td>{metric["paired_measurements"]}</td><td>{result}</td></tr>'
        )
    return f"""<div class="scroll" role="region" aria-label="{slot} measured results" tabindex="0">
<table><thead><tr><th scope="col">Prompt · metric</th><th scope="col">Reference median</th>
<th scope="col">{slot} median</th><th scope="col">Eligible pairs</th>
<th scope="col">Paired difference</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>"""


def _html(report: dict) -> str:
    warning = ""
    if report["method_version"] == LEGACY_COMPARISON_VERSION:
        warning = f"<p><strong>{LEGACY_RATE_NOTE}</strong></p>"
    body = [f'<div class="lead"><p><strong>{len(report["runs"])} runs · {DIRECTION}</strong></p>'
            f'<p>{METHOD}</p>{warning}</div><p>{PRIVACY}</p><h2>Run conditions and answer evidence</h2>']
    for run in report["runs"]:
        body.append(
            f'<h3>{escape(run["slot"])} · {escape(run["workload"])} · {escape(run["status"])}</h3>'
            f'<p>{escape(_findings(run))}</p><p>{escape(_conditions(run))}</p>'
        )
    body.append("<h2>Paired measurements</h2><p>The medians include all usable observations. Only eligible "
                "pairs contribute to differences. Prompt numbers start at one.</p>")
    for pair in report["pairs"]:
        body.append(f'<h3>{escape(pair["candidate"])} compared with Reference</h3><p>{escape(pair["summary"])}</p>')
        if pair["delta_blockers"]:
            body.append("<ul>" + "".join(f"<li>{escape(text)}</li>" for text in pair["delta_blockers"]) + "</ul>")
        if pair["condition_differences"]:
            changes = ", ".join(field.replace("_", " ") for field in pair["condition_differences"])
            body.append(f"<p>Recorded differences include {escape(changes)}.</p>")
        if pair["prompts"]:
            body.append(_table(pair))
    body.append("<h2>Measurement limits</h2><ul>")
    body.extend(f"<li>{escape(text)}</li>" for text in report["limits"])
    body.append(f'</ul><p>{report["method_version"]} · {SCHEMA} · {REDACTION}</p>')
    return reports.report_page("Comparison report", "".join(body))


def comparison_report(comparison: dict, kind: str) -> str:
    report = _project(comparison)
    if kind == "html":
        return _html(report)
    if kind == "csv":
        return _csv(report)
    if kind == "json":
        return json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    raise ValueError("Unsupported report format.")
