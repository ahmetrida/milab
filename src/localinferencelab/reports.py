"""Safe publication of standalone experiment reports."""

import csv
import html
import json
import os
import tempfile
from pathlib import Path
from typing import TextIO

from .catalogue import MODELS
from .workloads import lookup
from .preflight import check_output_path

FORMATS = frozenset({"json", "csv", "html"})
CSV_FIELDS = (
    "prompt_index", "repeat", "warmup", "elapsed_ns", "prompt_tokens",
    "output_tokens", "load_ns", "prompt_eval_ns", "generation_ns", "done_reason",
    "status", "error", "first_output_ns", "first_output_kind", "first_answer_ns",
    "prompt_tokens_per_second", "generation_tokens_per_second",
)
SHARED_REPORT_FIELDS = (
    "schema_version", "application_version", "protocol_version", "engine", "engine_version",
    "model", "model_digest", "model_identity", "quantization", "platform", "preset",
    "evaluation", "load_policy", "prompt_sha256", "prompt_count", "repeats", "output_token_limit",
    "request_timeout_seconds", "run_timeout_seconds", "limits", "run_id", "status", "error",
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
GROUP_FIELDS = ("prompt_index", "label", "unit", "attempted", "completed", "eligible",
                "correct", *ANSWER_FIELDS, "count", "median", "min", "max", "iqr")
SHARED_DETAILS = {
    "generation_options": ("temperature", "seed", "num_predict", "num_ctx", "think"),
    "runtime_observation": ("source", "context_length", "vram_reported"),
    "evaluation_summary": ("correct", "scored", "planned", "truncated", "no_answer", "status",
                           "incorrect", "accuracy", "coverage", "correct_over_plan"),
    "answers": ANSWER_FIELDS,
    "execution": ("planned", "attempted", "completed", "failed", "cancelled", "interrupted",
                  "not_attempted", "unrecorded", "completion"),
    "findings": ("completion", "score", "limits"),
}
HTML_COLUMNS = (
    ("prompt_index", "Prompt"), ("repeat", "Repeat"), ("warmup", "Warm-Up"),
    ("elapsed_ns", "Elapsed (ns)"), ("prompt_tokens", "Input Tokens"),
    ("output_tokens", "Output Tokens"), ("load_ns", "Load (ns)"),
    ("prompt_eval_ns", "Prompt Processing (ns)"), ("generation_ns", "Generation (ns)"),
    ("first_output_ns", "First Output (ns)"), ("first_output_kind", "First Output Kind"),
    ("first_answer_ns", "First Answer (ns)"), ("prompt_tokens_per_second", "Prompt (Tokens/s)"),
    ("generation_tokens_per_second", "Generation (Tokens/s)"), ("done_reason", "Stop Reason"),
    ("answer_state", "Answer"), ("grade", "Grade"), ("grade_reason", "Exclusion"),
    ("first_frame_ns", "First frame (ns)"), ("status", "Status"), ("error", "Error"),
)


def _csv_cell(value: object) -> object:
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + value
    return value


def shareable_report(report: dict) -> dict:
    """Strip machine identifiers and custom workload fingerprints from export copies."""
    public = {key: report[key] for key in SHARED_REPORT_FIELDS if key in report}
    for key, fields in SHARED_DETAILS.items():
        if key in report:
            data = report[key]
            public[key] = None if data is None else {field: data[field] for field in fields if field in data}
    if "prompt_metrics" in report:
        public["prompt_metrics"] = [
            {key: group[key] for key in GROUP_FIELDS if key in group} for group in report["prompt_metrics"]
        ]
    public["redaction_version"] = "share-v2"
    platform = str(public.get("platform") or "").split("-", 1)[0].casefold()
    public["platform"] = {"linux": "Linux", "windows": "Windows", "macos": "macOS", "darwin": "macOS"}.get(platform)
    model = MODELS.get(public.get("model"))
    digest = str(public.get("model_digest") or "").removeprefix("sha256:").lower()
    if model is None or digest != model.manifest or public.get("model_identity") == "changed":
        public["model"] = "Custom local model"
        public.pop("model_digest", None)
    preset = lookup(public.get("preset"))
    if preset is None or public.get("prompt_sha256") != preset.workload()[1]:
        public.pop("prompt_sha256", None)
    if public.get("error"):
        public["error"] = "See local history for the failure details."
    include_answers = public.get("includes_output_text") is True
    fields = (*SHARED_TRIAL_FIELDS, "response") if include_answers else SHARED_TRIAL_FIELDS
    public["samples"] = []
    for sample in report["samples"]:
        row = {key: sample[key] for key in fields if key in sample}
        if row.get("error"):
            row["error"] = "See local history for the trial error."
        if row.get("done_reason") not in (None, "stop", "length", "load", "unload"):
            row["done_reason"] = "other"
        public["samples"].append(row)
    public["export_privacy"] = "contains_opted_in_answer_text" if include_answers else "hardware_and_prompt_details_redacted"
    return public


def shareable_comparison(comparison: dict) -> dict:
    sides = {}
    for side in ("left", "right"):
        public = shareable_report({**comparison[side], "samples": []})
        sides[side] = {key: value for key, value in public.items() if key not in {"samples", "export_privacy"}}
    private_fields = {"hardware", "platform", "model", "model_digest", "prompt_sha256"}
    differences = []
    for item in comparison["condition_differences"]:
        field = item["field"]
        if field in private_fields:
            differences.append({"field": field, "left": sides["left"].get(field),
                                "right": sides["right"].get(field), "details_redacted": True})
        elif field == "generation_options":
            differences.append({"field": field, "left": sides["left"].get(field),
                                "right": sides["right"].get(field)})
        elif field in SHARED_REPORT_FIELDS or field in {"observed_context_length", "observed_vram_reported"}:
            differences.append({key: item[key] for key in ("field", "left", "right")})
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
        "evaluation_status": evaluation.get("status", "not_scored"),
    }
    fields = (*CSV_FIELDS, "exact_result", "cold_start", "model", "preset", "engine_version", "run_status",
              *EVIDENCE_FIELDS, *summary)
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()
    for sample in report["samples"]:
        row = {**sample, **summary, "model": report.get("model"), "preset": report.get("preset"),
               "engine_version": report.get("engine_version"), "run_status": report.get("status")}
        writer.writerow({field: _csv_cell(row.get(field)) for field in fields})


def _display(value: object) -> str:
    return "Unavailable" if value is None else html.escape(str(value))


def _write_html(report: dict, file: TextIO) -> None:
    columns = "".join(f"<th scope=\"col\">{label}</th>" for _, label in HTML_COLUMNS)
    rows = []
    for sample in report["samples"]:
        cells = "".join(f"<td>{_display(sample.get(field))}</td>" for field, _ in HTML_COLUMNS)
        rows.append(f"<tr>{cells}</tr>")
    notes = "".join(f"<li>{_display(note)}</li>" for note in report.get("limits", []))
    model = _display(report["model"])
    median = report.get("median_elapsed_seconds")
    median_label = "Unavailable" if median is None else f"{median:.3f} s"
    status = _display(report.get("status", "complete"))
    conditions = {
        "Run": report.get("run_id"),
        "Ollama Version": report.get("engine_version"),
        "Model Digest": report.get("model_digest"),
        "Quantisation": report.get("quantization"),
        "Model Identity": report.get("model_identity"),
        "Preset": report.get("preset"),
        "Prompt Fingerprint": report.get("prompt_sha256"),
        "Platform": report.get("platform"),
        "Requested Settings": report.get("generation_options"),
        "Completed measured requests": report.get("successful_measured_trials"),
        "Requests with elapsed time": report.get("timed_measured_trials"),
        "Run duration (s)": report.get("run_elapsed_seconds"),
        "Interpretation": report.get("interpretation_version"),
        "Failed Trials": report.get("failed_trials"),
        "Load Policy": report.get("load_policy"),
        "Verified Unloaded Trials": report.get("verified_unloaded_trials"),
        "Unloaded Median (s)": report.get("unloaded_median_elapsed_seconds"),
    }
    findings = report.get("findings") or {}
    overview = "".join(f"<p>{_display(findings[key])}</p>" for key in ("completion", "score", "limits")
                       if key in findings)
    prompt_rows = "".join(
        f"<tr><th scope=\"row\">{_display(group['label'])}</th>"
        + "".join(f"<td>{_display(group.get(key))}</td>"
                  for key in ("completed", "count", "median", "min", "max", "iqr", "truncated", "no_answer"))
        + "</tr>"
        for group in report.get("prompt_metrics", [])
    )
    prompts = ""
    if prompt_rows:
        prompts = f"""<h2>Elapsed time by prompt</h2>
        <p>Seconds per completed request. IQR needs at least five measurements.</p>
        <div class="scroll" role="region" tabindex="0" aria-label="Prompts"><table>
        <thead><tr><th>Prompt</th><th>Completed</th><th>Timed</th><th>Median</th><th>Min</th>
        <th>Max</th><th>IQR</th><th>Limit reached</th><th>No answer</th></tr></thead>
        <tbody>{prompt_rows}</tbody></table></div>"""
    observation = report.get("runtime_observation")
    if observation:
        conditions["Reported Context After Trials"] = observation.get("context_length")
    details = "".join(f"<dt>{key}</dt><dd>{_display(value)}</dd>" for key, value in conditions.items())
    error = f"<p>{_display(report['error'])}</p>" if report.get("error") else ""
    file.write(f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
  <title>Benchmark report · Meridian Inference Lab</title>
  <style>
    :root {{ color-scheme:light dark; --bg:#f8f8fa; --card:#fff; --text:#18181b; --line:#e8e8ec;
            --tint:#f0e7f7; --ink:#694382; }}
    body {{ font: 16px/1.5 system-ui,sans-serif; max-width: 1160px; margin: 2rem auto; padding: 0 1rem;
           color: var(--text); background:var(--bg); overflow-wrap:anywhere; }}
    main {{ background:var(--card); padding:clamp(1rem,4vw,3rem); border-radius:28px; border:1px solid var(--line); }}
    h1,h2 {{ letter-spacing:-.04em; line-height:1.2; }}
    h1 {{ margin:.6rem 0; font-size:clamp(2rem,5vw,3rem); }}
    h2 {{ margin-top:2rem; font-size:1.4rem; }}
    strong,summary {{ color:var(--ink); }} summary {{ cursor:pointer; padding-block:.6rem; }}
    .lead {{ padding:.5rem 1.25rem; margin:1.5rem 0; border-radius:18px; background:var(--tint); }}
    dt {{ font-weight:600; }} dd {{ margin:0 0 .7rem; }}
    table {{ border-collapse:collapse; width:100%; font-size:.9rem; font-variant-numeric:tabular-nums; }}
    td,th {{ padding:.75rem; border-bottom:1px solid var(--line); text-align:left; overflow-wrap:normal; }}
    th {{ background:var(--tint); }} .scroll {{ overflow:auto; border-radius:12px; border:1px solid var(--line); }}
    @media(prefers-color-scheme:dark) {{ :root {{ --bg:#0c0c0e; --card:#151518; --text:#f4f4f5;
      --ink:#d9b8f5; --tint:#232029; --line:#38383d; }} }}
    @media print {{ :root {{color-scheme:light}} body,main {{ margin:0; padding:0; border:none; }}
      body,main,th,.lead {{ color:#18181b; background:white; }} .scroll {{overflow:visible}}
      table {{table-layout:fixed; font-size:7pt}} td,th {{padding:2pt; overflow-wrap:anywhere;}}
      tr {{break-inside:avoid}} strong, summary {{color:#482957}} }}
  </style>
</head>
<body>
  <main>
    <strong>Meridian Inference Lab</strong>
    <h1>Benchmark report</h1>
    <p>Model: {model}</p>
    <p>Run Status: {status}</p>
    {error}
    <section class="lead" aria-label="Answer evidence">{overview}
    <p>Median elapsed time per request · {median_label}</p></section>
    <details><summary>Run Conditions</summary><dl>{details}</dl></details>
    {prompts}
    <h2>Measurement limits</h2>
    <ul>{notes}</ul>
    <h2>Individual trials</h2>
    <p>Prompt indices start at zero. Warm-ups and unloaded trials are separate from measured repeats.</p>
    <div class="scroll" role="region" tabindex="0" aria-label="Samples">
      <table><thead><tr>{columns}</tr></thead><tbody>{"".join(rows)}</tbody></table>
    </div>
  </main>
</body>
</html>
""")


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
