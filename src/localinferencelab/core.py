"""Shared experiment execution with optional durable history."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import nullcontext
import hashlib
from importlib.metadata import PackageNotFoundError, version as package_version
import math
import os
import platform
import time
from pathlib import Path
import sqlite3
from threading import Event

from .evidence import OBSERVATION_VERSION
from .history import History, HistoryUnavailable, utc_now
from .metrics import generation_rate, phase_rate, summarize
from .ollama import (
    DEFAULT_REQUEST_TIMEOUT, RunCancelled, generate, installed_models, is_resident,
    local_capabilities, request, runtime_observation, tag_problem,
)
from .presets import evaluation_answers, exact_result
from .preflight import (
    MAX_RESPONSE_TEXT_BYTES,
    MIN_AVAILABLE_RAM_BYTES,
    available_ram_bytes,
    processor_name,
    read_prompt_file,
    validate_prompts,
)
from .workloads import SCORERS, STRICT, custom_prompt_identity
from .variants import observed_format
from .load_readings import after_request, cpu_times

DEFAULT_RUN_TIMEOUT = 1800
MAX_ELAPSED_TIMEOUT = 7200


def validate_timeout(seconds: float, maximum: int = MAX_ELAPSED_TIMEOUT) -> None:
    if not math.isfinite(seconds) or not 1 <= seconds <= maximum:
        raise ValueError(f"Timeout must be between 1 and {maximum} seconds")


def models(*, timeout: float = DEFAULT_REQUEST_TIMEOUT) -> list[str]:
    entries = installed_models(request("/api/tags", timeout=timeout))
    return [tag for tag in entries if not tag_problem(tag)]


def load_prompts(path: Path) -> tuple[list[str], str]:
    items, content = read_prompt_file(path)
    return items, hashlib.sha256(content).hexdigest()


def _metadata_text(value: object, limit: int) -> str | None:
    if isinstance(value, str) and 0 < len(value) <= limit and value.isprintable():
        return value
    return None


def validate_settings(
    repeats: int, output_tokens: int, temperature: float, seed: int, context_length: int | None,
    request_timeout: float, run_timeout: float,
) -> int | None:
    validate_timeout(request_timeout, 600)
    validate_timeout(run_timeout)
    if type(repeats) is not int or not 1 <= repeats <= 20:
        raise ValueError("Repeats must be between 1 and 20")
    if type(output_tokens) is not int or not 1 <= output_tokens <= 2048:
        raise ValueError("Output token limit must be between 1 and 2048")
    if type(temperature) not in (float, int) or not 0 <= temperature <= 2:
        raise ValueError("Temperature must be between 0 and 2")
    if type(seed) is not int or not -1 <= seed <= 2_147_483_647:
        raise ValueError("Seed must be between -1 and 2147483647")
    if context_length is not None and (type(context_length) is not int or not 256 <= context_length <= 32768):
        raise ValueError("Context length must be between 256 and 32768")
    memory = available_ram_bytes()
    if memory is not None and memory < MIN_AVAILABLE_RAM_BYTES:
        raise ValueError("Available system RAM is below 256 MiB. Close other applications and retry.")
    return memory


def run(
    model: str,
    prompts: list[str],
    prompt_hash: str,
    repeats: int,
    output_tokens: int,
    *,
    request_timeout: float = DEFAULT_REQUEST_TIMEOUT,
    run_timeout: float = DEFAULT_RUN_TIMEOUT,
    include_output: bool = False,
    temperature: float = 0,
    seed: int = 0,
    context_length: int | None = None,
    preset: str | None = None,
    history: History | None = None,
    cancel: Event | None = None,
    on_started: Callable[[str], None] | None = None,
    reserved_run_id: str | None = None,
    observe_runtime: bool = False,
    cold_start: bool = False,
    expected_digest: str | None = None,
    expected_quant: str | None = None,
    think: bool | None = None,
) -> dict:
    validate_prompts(prompts, preset=preset, fingerprint=prompt_hash)
    if problem := tag_problem(model):
        raise ValueError(problem)
    if think is not None and (type(think) is not bool or expected_digest is None):
        raise ValueError("Changing thinking requires a reviewed local model.")
    memory = validate_settings(repeats, output_tokens, temperature, seed, context_length, request_timeout, run_timeout)
    preflight_checked_at = utc_now()

    expected = evaluation_answers(preset, prompts, prompt_hash)
    options = {"temperature": temperature, "seed": seed, "num_predict": output_tokens}
    if context_length is not None:
        options["num_ctx"] = context_length
    controls = {} if think is None else {"think": think}
    try:
        application_version = package_version("local-inference-lab")
    except PackageNotFoundError:
        application_version = None
    report = {
        "schema_version": 1,
        "application_version": application_version,
        "protocol_version": "ollama-stream-v1",
        "observation_version": OBSERVATION_VERSION,
        "created_at": utc_now(),
        "engine": "ollama",
        "engine_version": None,
        "model": model,
        "model_digest": None,
        "model_identity": "unavailable",
        "quantization": None,
        "platform": platform.platform(),
        "hardware": {
            "machine": platform.machine(),
            "processor": processor_name(),
            "logical_cpus": os.cpu_count(),
        },
        "preset": preset,
        "evaluation": SCORERS.get(preset) if expected else None,
        "runtime_observation": None,
        "observe_runtime": observe_runtime,
        "load_policy": "unloaded_then_warmup" if cold_start else "warmup_and_repeat",
        "prompt_sha256": prompt_hash,
        "prompt_count": len(prompts),
        "repeats": repeats,
        "output_token_limit": output_tokens,
        "generation_options": {**options, **controls},
        "preflight_available_ram_bytes": memory,
        "preflight_checked_at": preflight_checked_at,
        "request_timeout_seconds": request_timeout,
        "run_timeout_seconds": run_timeout,
        "limits": [
            "Warm-up trials are excluded from summaries. Later trials use the same prompts and may reuse cached work.",
            "Frame times are observed by the client. First output excludes whitespace and can include thinking.",
            "First answer requires visible response text. Stream frames do not establish token boundaries.",
            "Generation counters may include non-visible output.",
            "Phase rates use Ollama counters and durations. Prompt caching can affect the counters.",
            "The OS file cache is uncontrolled. A verified model unload does not establish a system cold start.",
            "Effective context and device placement are unverified unless separately observed. Hardware power is unavailable.",
            "Available RAM is a host snapshot. It does not establish model fit.",
        ],
    }
    if preset is None:
        report["custom_prompt_identity"] = custom_prompt_identity(prompts)
    run_id = reserved_run_id
    if history is not None:
        if run_id is None:
            run_id = history.start(report)
        else:
            history.update(run_id, report)
    elif run_id is not None:
        raise ValueError("A reserved run requires a history database")
    stop = cancel if cancel is not None else Event()
    lease = history.monitor(run_id, stop) if history is not None else nullcontext()
    started = time.monotonic()
    deadline = started + run_timeout

    def budget() -> float:
        if stop.is_set():
            raise RunCancelled("Experiment cancelled")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError("Experiment reached its time limit")
        return min(request_timeout, remaining)

    def model_entry() -> dict:
        entries = installed_models(request("/api/tags", timeout=budget(), cancel=stop))
        if model not in entries:
            raise ValueError("Model is not installed locally or is marked as remote")
        return entries[model]

    samples = []
    retained_bytes = 0
    status, error = "complete", None
    try:
        with lease:
            if run_id is not None and on_started is not None:
                on_started(run_id)
            metadata = model_entry()
            version = _metadata_text(request("/api/version", timeout=budget(), cancel=stop).get("version"), 128)
            if version is None:
                raise RuntimeError("Local Ollama returned an invalid version")
            digest = _metadata_text(metadata.get("digest"), 128)
            details = {}
            if expected_digest is not None:
                if not digest or digest != expected_digest:
                    raise ValueError("The selected model changed after review. Refresh the library and review it again.")
                details = request("/api/show", {"model": model}, timeout=budget(), cancel=stop)
                local_capabilities(model, details, context=context_length, think=think)
            quantization = observed_format(metadata, details)
            if expected_quant is not None and quantization != expected_quant:
                raise ValueError("The weight format changed after review. Refresh the library and review it again.")
            report.update(model_digest=digest, engine_version=version, quantization=quantization)
            if history is not None:
                history.update(run_id, report)

            for prompt_index, prompt in enumerate(prompts):
                for repeat in range(-1 if cold_start else 0, repeats + 1):
                    # A stop between requests must not create a trial for a request
                    # that was never dispatched.
                    remaining = budget()
                    trial = {"prompt_index": prompt_index, "repeat": repeat, "warmup": repeat == 0,
                             "cold_start": repeat == -1}
                    try:
                        if repeat == -1:
                            request("/api/generate", {"model": model, "prompt": "", "keep_alive": 0, "stream": False},
                                    timeout=remaining, cancel=stop)
                            resident = request("/api/ps", timeout=min(3, budget()), cancel=stop)
                            if is_resident(resident, model, digest):
                                raise RuntimeError("Ollama still lists the model as resident. Cold trial withheld.")
                            remaining = budget()
                        score = bool(expected) and repeat > 0
                        observe_host = observe_runtime and expected_digest is not None and history is not None and repeat > 0
                        start_cpu = cpu_times() if observe_host else None
                        sample = generate(
                            {"model": model, "prompt": prompt, "options": options, **controls},
                            timeout=remaining, cancel=stop, include_output=include_output or score,
                        )
                        if observe_host:
                            sample["host_reading"] = after_request(start_cpu)
                        if score:
                            sample["exact_result"] = exact_result(
                                sample.get("response", ""), expected[prompt_index], sample.get("done_reason"),
                                strict=preset == STRICT,
                            )
                        if not include_output:
                            sample.pop("response", None)
                        trial.update(
                            sample,
                            status="complete",
                            prompt_tokens_per_second=phase_rate(sample["prompt_tokens"], sample["prompt_eval_ns"]),
                            generation_tokens_per_second=generation_rate(sample["output_tokens"], sample["generation_ns"]),
                        )
                        if include_output:
                            retained_bytes += len(trial["response"].encode("utf-8"))
                            if retained_bytes > MAX_RESPONSE_TEXT_BYTES:
                                trial.pop("response")
                                raise RuntimeError("Retained output exceeds 8 MiB. Reduce the workload or omit --include-output.")
                    except (RuntimeError, KeyboardInterrupt) as exc:
                        trial.update(
                            status="cancelled" if isinstance(exc, (RunCancelled, KeyboardInterrupt)) else "failed",
                            error=str(exc) or "Experiment interrupted.",
                        )
                        samples.append(trial)
                        if history is not None:
                            history.add_trial(run_id, len(samples), trial)
                        raise
                    samples.append(trial)
                    if history is not None:
                        history.add_trial(run_id, len(samples), trial)

            if digest is not None:
                try:
                    final_digest = _metadata_text(model_entry().get("digest"), 128)
                except RunCancelled:
                    raise
                except RuntimeError:
                    final_digest = None
                except ValueError:
                    final_digest = ""
                if final_digest == digest:
                    report["model_identity"] = "matched_at_start_and_end"
                elif final_digest is not None:
                    report["model_identity"] = "changed"
                    raise RuntimeError("Model identity changed during the experiment. Summary withheld.")

            if observe_runtime:
                try:
                    snapshot = request("/api/ps", timeout=min(3, budget()), cancel=stop)
                    observed = runtime_observation(snapshot, model, digest)
                    if observed is None:
                        report["runtime_check"] = "unmatched"
                    else:
                        report["runtime_observation"] = {**observed, "observed_at": utc_now()}
                except RunCancelled:
                    raise
                except RuntimeError:
                    # An unsupported or unavailable snapshot does not discard measured trials.
                    report["runtime_check"] = "unavailable"
    except (RunCancelled, KeyboardInterrupt):
        if history is None:
            raise
        status, error = "cancelled", "Experiment cancelled. Ollama may still be completing a request."
    except (sqlite3.Error, OSError, HistoryUnavailable):
        if history is None:
            raise
        # A generated response may not have reached disk. Report only what the
        # profile can actually reopen. A persistent outage falls back to expiry.
        history.finish(run_id, "interrupted", "Meridian could not keep saving this run. "
                       "Check free space and folder access. Only saved trials are shown.")
        return summarize(history.get(run_id))
    except (ValueError, RuntimeError) as exc:
        if history is None:
            raise
        status, error = "failed", str(exc)
    report["run_elapsed_seconds"] = time.monotonic() - started
    if history is not None:
        if stop.is_set() and status == "complete":
            status, error = "cancelled", "Experiment cancelled. Check saved trials before starting a new run."
        status, error = history.finish(run_id, status, error, report=report)
    return summarize({
        **report, "run_id": run_id, "status": status, "error": error,
        "samples": samples, "includes_output_text": include_output,
    })
