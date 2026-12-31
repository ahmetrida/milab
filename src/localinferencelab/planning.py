"""Validate the entire request before the desktop asks for approval."""

from dataclasses import dataclass
import hashlib
import json
from time import monotonic
from typing import TypedDict
from uuid import uuid4

from .core import validate_settings
from .library import catalogue, inventory, model_digest
from .variants import observed_format
from .ollama import is_local_tag, local_capabilities, request, tag_problem
from .preflight import parse_prompt_input
from .workloads import builtins, request_counts


class Selection(TypedDict):
    model: str
    digest: str
    preset: str | None
    custom: list[str]
    repeats: int
    output_tokens: int
    context_length: int
    temperature: float
    seed: int
    think: bool | None
    observe_runtime: bool
    cold_start: bool
    request_timeout: int
    run_timeout: int


@dataclass(frozen=True)
class Review:
    key: str
    expires: float
    options: dict
    display: dict


def review(selection: Selection) -> Review:
    if selection.keys() != Selection.__required_keys__:
        raise ValueError("Choose a model, a workload and all required test settings.")
    model, digest, preset = selection["model"], selection["digest"], selection["preset"]
    if not isinstance(model, str) or not is_local_tag(model) or not isinstance(digest, str) or not digest:
        raise ValueError("Choose a verified installed local model.")
    if problem := tag_problem(model):
        raise ValueError(problem)
    for field in ("observe_runtime", "cold_start"):
        if type(selection[field]) is not bool:
            raise ValueError("Choose the runtime observation and load settings again.")
    think = selection["think"]
    if think is not None and type(think) is not bool:
        raise ValueError("Choose the runtime default or an available thinking control.")
    for field in ("request_timeout", "run_timeout", "context_length"):
        if type(selection[field]) is not int:
            raise ValueError("Use whole numbers for time limits and context.")
    context, cap = selection["context_length"], selection["output_tokens"]
    repeats = selection["repeats"]
    available = validate_settings(
        repeats, cap, selection["temperature"], selection["seed"], context,
        selection["request_timeout"], selection["run_timeout"],
    )
    if cap >= context:
        raise ValueError("The output limit fills the context. Increase context or reduce the output limit.")
    if preset is None:
        raw = json.dumps(selection["custom"], ensure_ascii=False, separators=(",", ":")).encode()
        prompts, fingerprint = parse_prompt_input(raw), hashlib.sha256(raw).hexdigest()
        label, keyed = "Custom prompts", False
    else:
        if not isinstance(preset, str) or preset not in builtins() or selection["custom"] != []:
            raise ValueError("Choose a built-in workload or a separate custom copy.")
        source = builtins()[preset]
        prompts, fingerprint = source.workload()
        label, keyed = source.label, bool(source.expected_answers)

    version, entries = inventory()
    entry = entries.get(model)
    if not entry or model_digest(entry) != digest:
        raise ValueError("This model is missing or has changed. Refresh the library and select it again.")
    details = request("/api/show", {"model": model}, timeout=5)
    capabilities = local_capabilities(model, details, context=context, think=think)
    quant = observed_format(entry, details)
    record = catalogue().get(model)
    if (record and digest.removeprefix("sha256:") == record["manifest"]
            and quant and quant != record["quant"]):
        raise ValueError("The installed format conflicts with the listed digest. Refresh and verify the model.")
    warnings = []
    if capabilities["max_context"] is None:
        warnings.append("The model's maximum context is unknown. Ollama may adjust the request.")
    if context > 4096:
        warnings.append("This context exceeds the 4,096-token default. The short-context fit estimate does not "
                        "cover this request. A larger context can need more memory.")
    if capabilities["thinking"] and think is not False:
        warnings.append("Thinking can consume the output budget before a visible answer arrives.")
    if cap < 128:
        warnings.append("The short output limit may cut answers off. Incomplete answers cannot be scored.")
    if max(len(item.encode()) for item in prompts) + cap > context:
        warnings.append("A prompt may exceed the available context. Token counts depend on the model and template.")
    if selection["seed"] == -1:
        warnings.append("Random seeds prevent a controlled comparison. Choose a fixed seed to compare timings.")
    if selection["cold_start"]:
        warnings.append("Ollama will unload this model before each prompt. Other applications may need to reload it.")
    if not selection["observe_runtime"]:
        warnings.append("Without a runtime snapshot, comparison differences will be unavailable.")
    if available is None:
        warnings.append("Available memory could not be checked. Close unnecessary applications before starting.")
    counts = request_counts(len(prompts), repeats, selection["cold_start"])
    if counts["total"] > 100:
        warnings.append("This long workload can reach the time limit. Each finished trial is saved as it completes.")
    key = uuid4().hex
    settings = {k: v for k, v in selection.items() if k not in ("custom", "digest")}
    return Review(
        key, monotonic() + 300,
        {**settings, "prompts": prompts, "prompt_hash": fingerprint, "expected_digest": digest,
         "expected_quant": quant},
        {"review_id": key, "label": label, "model": model, "digest": digest, "version": version,
         "quant": quant, "available_ram": available,
         "capabilities": capabilities, "warnings": warnings, "keyed": keyed, "prompts": prompts,
         **counts, "maximum_output": counts["total"] * cap, "settings": settings},
    )
