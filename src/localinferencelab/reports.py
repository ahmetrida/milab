"""Safe publication of standalone experiment reports."""

import csv
import html
import json
import os
import re
import tempfile
from pathlib import Path
from typing import TextIO

from .catalogue import MODELS
from .evidence import INTERPRETATION_VERSION, OBSERVATION_VERSION, describe, verified_preset
from .metrics import guard_generation_rates
from .preflight import check_output_path
from .workloads import lookup

FORMATS = frozenset({"json", "csv", "html"})
CSV_FIELDS = (
    "prompt_index", "repeat", "warmup", "elapsed_ns", "prompt_tokens",
    "output_tokens", "load_ns", "prompt_eval_ns", "generation_ns", "done_reason",
    "status", "error", "first_output_ns", "first_output_kind", "first_answer_ns",
    "prompt_tokens_per_second", "generation_tokens_per_second",
)
SHARED_REPORT_FIELDS = (
    "schema_version", "application_version", "protocol_version", "engine", "engine_version",
    "model_identity", "quantization", "evaluation", "load_policy", "prompt_count", "repeats", "output_token_limit",
    "request_timeout_seconds", "run_timeout_seconds", "status", "error",
    "includes_output_text", "verified_unloaded_trials", "unloaded_median_elapsed_seconds",
    "median_elapsed_seconds", "elapsed_range_seconds", "elapsed_iqr_seconds",
    "successful_measured_trials", "timed_measured_trials", "failed_trials",
    "observation_version", "interpretation_version", "run_elapsed_seconds",
)
EVIDENCE_FIELDS = ("first_frame_ns", "has_answer", "has_thinking", "answer_state",
                   "grade_eligible", "grade", "grade_reason")
SHARED_TRIAL_FIELDS = (*CSV_FIELDS, "exact_result", "cold_start", *EVIDENCE_FIELDS)
ANSWER_FIELDS = ("visible", "complete", "truncated", "partial", "no_answer",
                 "thinking_only", "unknown", "unresolved")
GROUP_FIELDS = ("prompt_index", "unit", "attempted", "completed", "eligible",
                "correct", *ANSWER_FIELDS, "count", "median", "min", "max", "iqr")
SHARED_DETAILS = {
    "generation_options": ("temperature", "seed", "num_predict", "num_ctx", "think"),
    "runtime_observation": ("source", "context_length", "vram_reported"),
    "evaluation_summary": ("correct", "scored", "planned", "truncated", "no_answer", "status",
                           "incorrect", "accuracy", "coverage", "correct_over_plan"),
    "answers": ANSWER_FIELDS,
    "execution": ("planned", "attempted", "completed", "failed", "cancelled", "interrupted",
                  "not_attempted", "unrecorded", "completion"),
}
REDACTION_VERSION = "share-v3"
REPORT_LIMITS = (
    "Warm-ups and unloaded trials are separate from measured repeats. Repeated prompts can reuse cached work.",
    "First output can include thinking. First answer refers to visible text. Stream frames can contain several tokens.",
    "Token rates use the corresponding Ollama counts and durations. Generation can include non-visible output.",
    "A runtime snapshot cannot establish continuous device placement, utilisation or power use.",
)
# Free text in a local version string or model description can identify its owner.
# Keep only recognised values in fields that normally contain short protocol labels.
TEXT_VALUES = {
    "protocol_version": ("ollama-stream-v1",),
    "observation_version": (OBSERVATION_VERSION,),
    "interpretation_version": (INTERPRETATION_VERSION,),
    "engine": ("ollama",),
    "model_identity": ("matched_at_start_and_end", "changed", "unavailable"),
    "evaluation": ("exact-answer-v1", "strict-text-v1"),
    "load_policy": ("warmup_and_repeat", "unloaded_then_warmup"),
    "source": ("ollama_ps_after_trials",),
    "status": ("running", "complete", "failed", "cancelled", "interrupted", "scored", "inconclusive"),
    "first_output_kind": ("thinking", "answer", "thinking_and_answer"),
    "exact_result": ("correct", "incorrect", "truncated", "no_answer", "unverified"),
    "answer_state": ("complete", "partial", "no_answer", "thinking_only", "unknown", "unresolved"),
    "grade": ("correct", "incorrect"),
    "grade_reason": ("outside_measured_set", "identity_changed", "not_scored", "request_incomplete",
                     "output_limit", "unverified_stop", "no_answer", "unknown_answer", "missing_grade"),
    "unit": ("s",),
}
VERSION = re.compile(r"v?[0-9]+(?:\.[0-9]+){1,3}(?:-?rc\.?[0-9]+)?")
QUANTIZATION = re.compile(r"(?:BF16|F16|F32|[IT]?Q[1-8](?:_(?:0|1|K|S|M|L|XS|XXS|NL)){0,2})", re.ASCII | re.I)


def csv_cell(value: object) -> object:
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + value
    return value


def _observations(data: dict, fields: tuple[str, ...]) -> dict:
    """Project numeric observations and known labels without carrying arbitrary nested data."""
    result = {}
    for field in fields:
        if field not in data:
            continue
        value = data[field]
        if field in TEXT_VALUES:
            result[field] = value if value in TEXT_VALUES[field] else None
        elif value is None or type(value) in (bool, float, int):
            result[field] = value
        elif field in ("engine_version", "application_version"):
            result[field] = value if isinstance(value, str) and VERSION.fullmatch(value) else None
        elif field == "quantization":
            result[field] = value if isinstance(value, str) and QUANTIZATION.fullmatch(value) else None
        elif (field == "elapsed_range_seconds" and isinstance(value, list) and len(value) == 2
              and all(type(v) in (int, float) for v in value)):
            result[field] = list(value)
    return result


def shareable_report(report: dict, *, include_run_id: bool = True) -> dict:
    """Strip machine identifiers and custom workload fingerprints from export copies."""
    public = _observations(report, SHARED_REPORT_FIELDS)
    # Existing browser and command-line JSON contains the local run key.
    if include_run_id and "run_id" in report:
        public["run_id"] = report["run_id"]
    for key, fields in SHARED_DETAILS.items():
        if key in report:
            data = report[key]
            public[key] = _observations(data, fields) if isinstance(data, dict) else None
    if "findings" in report and public.get("execution") and public.get("answers"):
        public["findings"] = describe(public["execution"], public["answers"], public.get("evaluation_summary"),
                                      valid=public.get("model_identity") != "changed",
                                      strict=public.get("evaluation") == "strict-text-v1")
    if "prompt_metrics" in report:
        public["prompt_metrics"] = [
            {**_observations(group, GROUP_FIELDS), "label": f"Prompt {group['prompt_index'] + 1}"}
            for group in report["prompt_metrics"] if type(group.get("prompt_index")) is int
        ]
    public["redaction_version"] = REDACTION_VERSION
    if "limits" in report:
        public["limits"] = list(REPORT_LIMITS)
    platform = str(report.get("platform") or "").split("-", 1)[0].casefold()
    public["platform"] = {"linux": "Linux", "windows": "Windows", "macos": "macOS", "darwin": "macOS"}.get(platform)
    model = MODELS.get(report.get("model")) if isinstance(report.get("model"), str) else None
    digest = str(report.get("model_digest") or "").removeprefix("sha256:").lower()
    if model and digest == model.manifest and public.get("model_identity") != "changed":
        public["model"] = model.tag
        public["model_digest"] = report["model_digest"]
    else:
        public["model"] = "Custom local model"
    preset = verified_preset(report) if isinstance(report.get("preset"), str) else None
    public["preset"] = preset
    if preset:
        public["prompt_sha256"] = report["prompt_sha256"]
    if report.get("error"):
        public["error"] = "See local history for the failure details."
    include_answers = public.get("includes_output_text") is True
    public["samples"] = []
    for sample in report["samples"]:
        row = _observations(sample, SHARED_TRIAL_FIELDS)
        if include_answers and isinstance(sample.get("response"), str):
            row["response"] = sample["response"]
        if sample.get("error"):
            row["error"] = "See local history for the trial error."
        if "done_reason" in sample:
            reason = sample["done_reason"]
            row["done_reason"] = reason if reason in (None, "stop", "length", "load", "unload") else "other"
        public["samples"].append(row)
    public.update(guard_generation_rates(public["samples"]))
    public["export_privacy"] = "contains_opted_in_answer_text" if include_answers else "hardware_and_prompt_details_redacted"
    return public


def shareable_comparison(comparison: dict, *, include_run_id: bool = True) -> dict:
    sides = {}
    for side in ("left", "right"):
        public = shareable_report({**comparison[side], "samples": []}, include_run_id=include_run_id)
        sides[side] = {key: value for key, value in public.items() if key not in {"samples", "export_privacy"}}
    private_fields = {"hardware", "platform", "model", "model_digest", "prompt_sha256"}
    differences = []
    for item in comparison["condition_differences"]:
        field = item["field"]
        if field in private_fields:
            differences.append({"field": field, "left": sides["left"].get(field),
                                "right": sides["right"].get(field), "details_redacted": True})
        elif field in {"observed_context_length", "observed_vram_reported"}:
            key = field.removeprefix("observed_")
            differences.append({"field": field, **{
                side: (data.get("runtime_observation") or {}).get(key) for side, data in sides.items()
            }})
        elif field in ("generation_options", "preset") or field in SHARED_REPORT_FIELDS:
            values = {side: data.get(field) for side, data in sides.items()}
            if any(values[side] != item.get(side) for side in sides):
                values["details_redacted"] = True
            differences.append({"field": field, **values})
    public = {key: comparison[key] for key in ("method_version", "delta_blockers", "prompts", "limits") if key in comparison}
    return {**public, **sides, "condition_differences": differences}


def _write_csv(report: dict, file: TextIO) -> None:
    # The original columns stay in order. New fields also explain unscored rows.
    evaluation = report.get("evaluation_summary") or {}
    summary = {
        "interpretation_version": report.get("interpretation_version"),
        "planned_measured": (report.get("execution") or {}).get("planned"),
        "eligible_measured": evaluation.get("scored"),
        "correct_measured": evaluation.get("correct"),
        "accuracy_fraction": evaluation.get("accuracy"),
        "coverage_fraction": evaluation.get("coverage"),
        "evaluation_status": ("inconclusive" if report.get("model_identity") == "changed"
                              else evaluation.get("status", "not_scored")),
        "redaction_version": report.get("redaction_version"),
        "correct_over_plan_fraction": evaluation.get("correct_over_plan"),
    }
    if report.get("generation_rate_note"):
        summary["generation_rate_note"] = report["generation_rate_note"]
    fields = (*CSV_FIELDS, "exact_result", "cold_start", "model", "preset", "engine_version", "run_status",
              *EVIDENCE_FIELDS, *summary)
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()
    for sample in report["samples"]:
        row = {**sample, **summary, "model": report.get("model"), "preset": report.get("preset"),
               "engine_version": report.get("engine_version"), "run_status": report.get("status")}
        writer.writerow({field: csv_cell(row.get(field)) for field in fields})


def _display(value: object) -> str:
    if isinstance(value, float):
        return f"{value:.6g}"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return "Unavailable" if value is None else html.escape(str(value))


def _words(value: object) -> str | None:
    return value.replace("_", " ") if isinstance(value, str) else None


def report_page(title: str, body: str) -> str:
    """Wrap trusted, escaped report markup in a script-free, printable document."""
    heading = html.escape(title)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
  <title>{heading} · Meridian Inference Lab</title>
  <style>
    :root {{ color-scheme:light dark; --bg:#f8f8fa; --card:#fff; --text:#18181b;
      --line:#e8e8ec; --tint:#f0e7f7; --ink:#684382; }}
    @media(prefers-color-scheme:dark) {{
      :root {{ --bg:#0c0c0e; --card:#151518; --text:#f4f4f5; --ink:#d9b8f5;
        --tint:#292132; --line:#38383d; }}
    }}
    body {{ font:16px/1.5 system-ui,sans-serif; margin:auto; max-width:72rem;
      background:var(--bg); color:var(--text); overflow-wrap:anywhere; }}
    main {{ background:var(--card); padding:clamp(1rem,4vw,3rem); margin:clamp(0px,2vw,2rem);
      border-radius:1.75rem; border:1px solid var(--line); }}
    h1,h2,h3 {{ line-height:1.2; letter-spacing:-.02em; }}
    h1 {{ margin:.45rem 0; font-size:clamp(2rem,5vw,3rem); }}
    h2 {{ margin:2rem 0 .5rem; font-size:1.4rem; }}
    h3 {{ margin:1.5rem 0 .5rem; font-size:1.15rem; }}
    strong,summary {{ color:var(--ink); }}
    summary {{ cursor:pointer; padding-block:.7rem; font-weight:600; }}
    :focus-visible {{ outline:3px solid var(--ink); outline-offset:3px; }}
    .lead {{ background:var(--tint); padding:.25rem 1rem; margin-block:1.25rem; border-radius:1rem; }}
    .print-tip {{ border-top:1px solid var(--line); margin-top:2rem; padding-top:1rem; }}
    dt {{ font-weight:600; }} dd {{ margin:0 0 .7rem; }}
    @media(min-width:42rem) {{ dl {{ display:grid; grid-template-columns:1fr 2fr; gap:0 1.5rem; }} }}
    .scroll {{ overflow:auto; border-radius:.85rem; border:1px solid var(--line); }}
    table {{ border-collapse:collapse; width:100%; font-size:.9rem; font-variant-numeric:tabular-nums; }}
    td,th {{ padding:.7rem; border-bottom:1px solid var(--line); vertical-align:top;
      text-align:left; overflow-wrap:normal; }}
    thead th {{ background:var(--tint); }} tbody th {{ font-weight:600; }}
    @media print {{
      :root {{ color-scheme:light; --bg:white; --card:white; --text:black; --ink:#482957;
        --tint:white; --line:#999; }}
      body,main {{ margin:0; max-width:none; padding:0; border:none; font-size:10pt; }}
      h1,h2,h3,summary,dt {{ break-after:avoid; }}
      .lead {{ border-left:2pt solid var(--ink); }}
      tr,.lead {{ break-inside:avoid; }}
      .print-tip {{ display:none; }}
      .scroll {{ overflow:visible; border:0; }}
      table {{ table-layout:fixed; font-size:9pt; }}
      td,th {{ padding:3pt; overflow-wrap:anywhere; }}
    }}
  </style>
</head>
<body>
  <main>
    <strong>Meridian Inference Lab</strong>
    <h1>{heading}</h1>
    {body}
    <p class="print-tip">To print or save as PDF, open this file in a browser. Expand any sections
    you want to include. Choose Print and turn off browser headers and footers to hide the file path.</p>
  </main>
</body>
</html>
"""


def _table(title: str, headers: tuple[str, ...], rows: list[tuple]) -> str:
    """Render a labelled, keyboard-scrollable table. All inputs are plain text or numbers."""
    heading = html.escape(title)
    columns = "".join(f'<th scope="col">{html.escape(label)}</th>' for label in headers)
    body = []
    for first, *values in rows:
        cells = "".join(f"<td>{_display(value)}</td>" for value in values)
        body.append(f'<tr><th scope="row">{_display(first)}</th>{cells}</tr>')
    return f"""<h3>{heading}</h3>
    <div class="scroll" role="region" tabindex="0" aria-label="{heading}">
      <table aria-label="{heading}"><thead><tr>{columns}</tr></thead><tbody>{"".join(body)}</tbody></table>
    </div>"""


def _trial_label(sample: dict) -> str:
    index = sample.get("prompt_index")
    prompt = f"Prompt {index + 1}" if type(index) is int else "Unknown prompt"
    if sample.get("cold_start"):
        phase = "Unloaded"
    elif sample.get("warmup"):
        phase = "Warm-up"
    else:
        phase = f"Repeat {sample.get('repeat', 'unknown')}"
    return f"{prompt} · {phase}"


def _trials(samples: list[dict]) -> str:
    if not samples:
        return "<p>No trials were recorded.</p>"
    outcomes, timings, phases, tokens = [], [], [], []
    for row in samples:
        trial = _trial_label(row)
        grade = _words(row.get("grade") or row.get("grade_reason"))
        outcomes.append((trial, row.get("status"), _words(row.get("answer_state")), row.get("done_reason"),
                         grade, row.get("error") or "—"))
        timings.append((trial, row.get("elapsed_ns"), row.get("first_frame_ns"), row.get("first_output_ns"),
                        _words(row.get("first_output_kind")), row.get("first_answer_ns")))
        phases.append((trial, row.get("load_ns"), row.get("prompt_eval_ns"), row.get("generation_ns")))
        tokens.append((trial, row.get("prompt_tokens"), row.get("output_tokens"),
                       row.get("prompt_tokens_per_second"), row.get("generation_tokens_per_second")))
    return "".join((
        _table("Requests and answers", ("Trial", "Request", "Answer", "Stop", "Grade or reason", "Error"), outcomes),
        _table("Client timings in nanoseconds", ("Trial", "Elapsed", "First frame", "First output",
                                                  "Output type", "First answer"), timings),
        _table("Runtime timings in nanoseconds", ("Trial", "Model load", "Prompt processing", "Generation"), phases),
        _table("Token counts and rates", ("Trial", "Input tokens", "Generated tokens",
                                          "Prompt tokens/s", "Generation tokens/s"), tokens),
    ))


def _prompts(groups: list[dict]) -> str:
    if not groups:
        return ""
    return "".join((
        "<h2>Measured requests by prompt</h2>"
        "<p>Elapsed time uses completed requests with a recorded duration. "
        "The interquartile range (IQR) needs at least five timings.</p>",
        _table("Elapsed time in seconds", ("Prompt", "Timed", "Median", "Min", "Max", "IQR"),
               [(g["label"], g["count"], g["median"], g["min"], g["max"], g["iqr"]) for g in groups]),
        _table("Answer coverage", ("Prompt", "Attempted", "Completed", "Limit reached", "No answer"),
               [(g["label"], g["attempted"], g["completed"], g["truncated"], g["no_answer"]) for g in groups]),
    ))


def _conditions(report: dict) -> str:
    options = report.get("generation_options") or {}
    observation = report.get("runtime_observation") or {}
    conditions = {
        "Prompts": report.get("prompt_count"),
        "Measured repeats per prompt": report.get("repeats"),
        "Completed measured requests": report.get("successful_measured_trials"),
        "Requests with elapsed time": report.get("timed_measured_trials"),
        "Run duration (s)": report.get("run_elapsed_seconds"),
        "Failed trials": report.get("failed_trials"),
        "Load policy": _words(report.get("load_policy")),
        "Verified unloaded trials": report.get("verified_unloaded_trials"),
        "Unloaded median (s)": report.get("unloaded_median_elapsed_seconds"),
        "Output limit (tokens)": options.get("num_predict", report.get("output_token_limit")),
        "Requested context (tokens)": options.get("num_ctx"),
        "Reported context after trials (tokens)": observation.get("context_length"),
        "VRAM allocation reported": observation.get("vram_reported"),
        "Temperature": options.get("temperature"),
        "Seed": options.get("seed"),
        "Thinking requested": options.get("think", "Model default" if options else None),
        "Ollama version": report.get("engine_version"),
        "Platform": report.get("platform"),
        "Quantisation": report.get("quantization"),
        "Model identity": _words(report.get("model_identity")),
        "Model digest": report.get("model_digest", "Hidden for privacy"),
        "Preset": report.get("preset") or "Not applicable",
        "Prompt fingerprint": report.get("prompt_sha256", "Hidden for privacy"),
        "Interpretation": report.get("interpretation_version"),
        "Scoring method": report.get("evaluation") or "Ungraded",
    }
    return "".join(f"<dt>{key}</dt><dd>{_display(value)}</dd>" for key, value in conditions.items())


def _write_html(report: dict, file: TextIO) -> None:
    preset = lookup(report.get("preset"))
    workload = _display(preset.label) if preset else "Custom or unverified workload"
    notes = "".join(f"<li>{_display(note)}</li>" for note in report.get("limits", REPORT_LIMITS))
    if report.get("generation_rate_note"):
        notes += f'<li>{_display(report["generation_rate_note"])}</li>'
    median = report.get("median_elapsed_seconds")
    median_label = "Unavailable" if median is None else f"{median:.6g} s"
    findings = report.get("findings") or {}
    overview = "".join(f"<p>{_display(findings[key])}</p>" for key in ("completion", "score", "limits")
                       if findings.get(key))
    error = f"<p>{_display(report['error'])}</p>" if report.get("error") else ""
    privacy = ""
    if report.get("redaction_version"):
        privacy = f"""<p>Hidden for privacy · Run names and IDs, unreviewed model names, device details,
        custom prompt fingerprints, prompts, answers and reasoning. Only reviewed models with a matching
        digest can be named. Redaction policy · {_display(report['redaction_version'])}.</p>"""
    file.write(report_page("Benchmark report", f"""
    <p>{_display(report.get("model"))} · {workload} · Run {_display(report.get("status"))}</p>
    {error}
    <section class="lead" aria-label="Answer evidence">{overview}
    <p><strong>Median elapsed time per measured request</strong> · {median_label}</p></section>
    {privacy}
    {_prompts(report.get("prompt_metrics", []))}
    <details open><summary>Run conditions</summary><dl>{_conditions(report)}</dl></details>
    <h2>Measurement limits</h2>
    <ul>{notes}</ul>
    <h2>Individual trials</h2>
    <p>Prompt numbers start at one. Prompt indices in CSV and JSON start at zero.
    A dash means no error was recorded. Unavailable measurements are excluded from timing summaries.</p>
    {_trials(report["samples"])}
    """))


def write_report(report: dict, file: TextIO, kind: str) -> None:
    if kind == "json":
        json.dump(report, file, indent=2, ensure_ascii=True, allow_nan=False)
        file.write("\n")
    elif kind == "csv":
        _write_csv(report, file)
    elif kind == "html":
        _write_html(report, file)
    else:
        raise ValueError("Unsupported report format")


def save_report(
    report: dict, path: Path, kind: str, *, overwrite: bool = False, input_path: Path | None = None
) -> None:
    if kind not in FORMATS:
        raise ValueError("Unsupported report format. Use .json, .csv, or .html.")
    check_output_path(path, overwrite=overwrite, input_path=input_path)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", newline="", encoding="utf-8", dir=path.parent, prefix=".lilab-", delete=False
        ) as file:
            temporary_path = Path(file.name)
            write_report(report, file, kind)
        check_output_path(path, overwrite=overwrite, input_path=input_path)
        if overwrite:
            os.replace(temporary_path, path)
        elif os.name == "nt":
            # Windows rename fails when the destination already exists.
            os.rename(temporary_path, path)
        else:
            # Link publishes the finished file and fails if another process created the destination.
            os.link(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
