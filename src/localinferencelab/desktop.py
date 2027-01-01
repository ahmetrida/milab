"""Session operations owned by the private desktop process."""

import io
from dataclasses import dataclass
from time import monotonic
from uuid import uuid4

from .catalogue import MODELS
from .comparison import COMPARISON_VERSION, LEGACY_COMPARISON_VERSION, LEGACY_RATE_NOTE, SUPPORTED_METHODS, compare_runs
from .comparison_reports import comparison_report
from .downloads import Downloads
from .hardware import run_memory
from .load_readings import load_summary
from .history import History
from .jobs import Jobs
from .library import inventory, snapshot
from .metrics import summarize
from .planning import Review, review
from .preflight import check_history_space
from .progress import LayerProgress, Progress
from .reports import FORMATS, shareable_report, write_report
from .saved import identifier, label, name, recorded_output_limit, run_ids
from .workloads import LEVELS, TASKS, bank, builtins, request_counts


def fields(args: dict, *names: str) -> None:
    if args.keys() != set(names):
        raise ValueError("The request fields do not match this version of Meridian.")


def local_view(report: dict) -> dict:
    """Start from the export allowlist. Only the local window gets these extra fields."""
    public = shareable_report({**report, "includes_output_text": False})
    public["verified_workload"] = public["preset"] is not None
    for key in ("export_privacy", "redaction_version"):
        public.pop(key, None)
    for key in ("model", "model_digest", "quantization", "engine_version", "preset", "limits",
                "created_at", "error", "hardware", "title", "revision"):
        public[key] = report.get(key)
    public["label"] = label(report.get("preset"))
    public["output_token_limit"] = recorded_output_limit(report)
    public["observe_runtime"] = report.get("observe_runtime")
    return public


@dataclass(frozen=True)
class Deletion:
    token: str
    expires: float
    review: dict


class Desktop:
    def __init__(self, history: History):
        self.history = history
        self.jobs = Jobs(history)
        self.progress = Progress()
        self.layer_progress = LayerProgress()
        self.transfers = Downloads(history.path)
        self.connected = False
        self.pending: Review | None = None
        self.deletion: Deletion | None = None
        self.last_run: str | None = None
        self.last_download: str | None = None

    def close(self) -> None:
        self.pending = None
        self.deletion = None
        self.jobs.close()
        self.transfers.close()

    def activity(self) -> dict:
        run = self.jobs.current() or self.last_run
        download = self.transfers.current() or self.last_download
        work = self.jobs.state(run) if run else None
        transfer = self.transfers.state(download) if download else None
        if work:
            self.last_run = run
            work["owned"] = self.jobs.owned() == run and not work["finished"]
            work["label"] = label(work["preset"])
            work.update(self.progress.observe(self.history, work))
        if transfer:
            self.last_download = download
            transfer["pace"] = self.layer_progress.observe(transfer, monotonic())
            transfer["owned"] = self.transfers.owned() == download and transfer["state"] == "running"
        return {"run": work, "download": transfer}

    def require_idle(self) -> None:
        if self.jobs.current() or self.transfers.current():
            raise ValueError("Wait for the active benchmark or model transfer to finish.")

    def reports(self, ids: list[str], *, legacy_rates: bool = False) -> list[dict]:
        records = self.history.desktop_runs(ids)
        if any(record["status"] == "running" for record in records):
            raise ValueError("This benchmark is still running. Open its progress to follow it.")
        return [summarize(record, legacy_rates=legacy_rates) for record in records]

    def report(self, key: str) -> dict:
        return self.reports([identifier(key)])[0]

    def compare(self, ids: list[str], *, method: str = COMPARISON_VERSION) -> dict:
        legacy = method == LEGACY_COMPARISON_VERSION
        reports = self.reports(run_ids(ids), legacy_rates=legacy)
        summaries = []
        for report in reports:
            item = local_view(report)
            item.pop("samples")
            item.pop("prompt_metrics")
            summaries.append(item)
        return {"runs": summaries, "legacy_notice": LEGACY_RATE_NOTE if legacy else None,
                "pairs": [compare_runs(reports[0], r, method=method) for r in reports[1:]]}

    def execute(self, op: str, args: dict) -> dict:
        if op == "hello":
            fields(args)
            # Reopen saved evidence only. A new worker never inherits control of a
            # previous session, a pending approval or its connection to Ollama.
            self.pending = None
            self.deletion = None
            self.connected = False
            if self.last_run is None:
                self.last_run = self.history.latest_stopped_run()
            if self.last_download is None:
                recent = self.transfers.recent()
                if recent and recent["state"] in ("interrupted", "stopped", "failed"):
                    self.last_download = recent["id"]
            workloads = [{"id": key, "label": p.label, "prompts": p.prompts, "repeats": p.repeats,
                          "output_tokens": p.output_tokens, "keyed": bool(p.expected_answers)}
                         for key, p in builtins().items()]
            return {"library": snapshot(None, {}), "activity": self.activity(), "workloads": workloads,
                    "tasks": TASKS, "levels": LEVELS}
        if op == "activity":
            fields(args)
            return self.activity()
        if op == "estimate":
            fields(args, "prompts", "repeats", "cold_start")
            prompts, repeats = args["prompts"], args["repeats"]
            if (type(prompts) is not int or not 1 <= prompts <= max(len(bank()), 100)
                    or type(repeats) is not int or not 1 <= repeats <= 20 or type(args["cold_start"]) is not bool):
                raise ValueError("Check the number of prompts and repeats.")
            return request_counts(prompts, repeats, args["cold_start"])
        if op == "history":
            if "order" in args or "status" in args:
                fields(args, "query", "offset", "order", "status")
            else:
                fields(args, "query", "offset")
            return self.history.page(**args)
        if op in ("comparisons", "open_comparison", "save_comparison", "rename",
                  "review_delete", "discard_delete", "delete"):
            return self.saved_action(op, args)
        if op == "detail":
            fields(args, "id")
            report = self.report(args["id"])
            return {**local_view(report), "memory": run_memory(report), "host_load": load_summary(report)}
        if op == "compare":
            fields(args, "ids")
            return self.compare(args["ids"])
        if op == "export_comparison":
            fields(args, "ids", "method", "format")
            if args["method"] not in SUPPORTED_METHODS:
                raise ValueError("This comparison method is unavailable. Review a new comparison.")
            kind = args["format"]
            if not isinstance(kind, str) or kind not in FORMATS:
                raise ValueError("Choose a supported report format.")
            return {"content": comparison_report(self.compare(args["ids"], method=args["method"]), kind)}
        if op == "export":
            fields(args, "id", "format")
            kind = args["format"]
            if not isinstance(kind, str) or kind not in FORMATS:
                raise ValueError("Choose a supported report format.")
            stream = io.StringIO()
            report = {**self.report(args["id"]), "includes_output_text": False}
            write_report(shareable_report(report, include_run_id=False), stream, kind)
            return {"content": stream.getvalue()}
        if op == "disconnect":
            fields(args)
            if self.jobs.owned() or self.transfers.owned():
                raise ValueError("Finish or cancel the active operation before disconnecting.")
            self.pending = None
            self.connected = False
            return snapshot(None, {})
        if op == "connect":
            fields(args, "terms", "usage")
            if args["terms"] is not True or args["usage"] is not True:
                raise ValueError("Review both documents before connecting to Ollama.")
            self.pending = None
            self.connected = False
            result = snapshot(*inventory())
            self.connected = True
            return result
        if op == "refresh":
            fields(args)
            if not self.connected:
                return snapshot(None, {})
            # If contact is lost, require an explicit reconnect. An older
            # approval must never start work against a changed installation.
            self.pending = None
            self.connected = False
            result = snapshot(*inventory())
            self.connected = True
            return result
        if op == "cancel":
            fields(args, "id")
            key = identifier(args["id"])
            if key == self.jobs.owned():
                self.jobs.cancel(key)
            elif key == self.transfers.owned():
                self.transfers.cancel(key)
            else:
                raise ValueError("This operation has ended or belongs to a different session.")
            return self.activity()
        if op == "discard":
            fields(args, "review_id")
            if self.pending and self.pending.key == identifier(args["review_id"]):
                self.pending = None
            return {}

        if op not in ("review", "start", "download"):
            raise ValueError("Unsupported desktop operation.")
        if not self.connected:
            raise ValueError("Start Local AI before using an installed model.")
        self.require_idle()
        if op == "review":
            self.pending = None
            plan = review(args)
            check_history_space(self.history.path, plan.display["total"])
            readings = self.history.allocations(plan.display)
            self.pending = plan
            return {**plan.display, "allocations": readings}
        if op == "start":
            fields(args, "review_id")
            key = identifier(args["review_id"])
            plan, self.pending = self.pending, None
            if plan is None or key != plan.key or monotonic() >= plan.expires:
                raise ValueError("The review expired or changed. Review the settings again.")
            self.last_run = self.jobs.start(**plan.options)
            return {"id": self.last_run}

        fields(args, "tag", "manifest", "confirm")
        tag = args["tag"]
        model = MODELS.get(tag) if isinstance(tag, str) else None
        if not model or args["confirm"] is not True or args["manifest"] != model.manifest:
            raise ValueError("Confirm a supported variant and its exact download before continuing.")
        if tag in inventory()[1]:
            raise ValueError("This tag is already installed. Refresh the library to inspect it.")
        self.pending = None
        self.last_download = self.transfers.start(model)
        return {"id": self.last_download}

    def saved_action(self, op: str, args: dict) -> dict:
        if op == "comparisons":
            fields(args, "query", "offset", "order")
            with self.history.saved() as records:
                return records.comparisons(**args)
        if op == "open_comparison":
            fields(args, "id")
            with self.history.saved() as records:
                item = records.comparison(identifier(args["id"]))
            if item["problem"]:
                raise ValueError(item["problem"])
            return {"saved": item, "comparison": self.compare(item["ids"], method=item["method"])}
        if op == "save_comparison":
            fields(args, "title", "ids", "method")
            ids, title = run_ids(args["ids"]), name(args["title"])
            # Refuse damaged source trials just as we do for an unsaved comparison.
            self.compare(ids)
            with self.history.saved(create=True, edit=True) as records:
                return records.save(ids, title, args["method"])
        if op == "rename":
            fields(args, "kind", "id", "title", "revision")
            key, title = identifier(args["id"]), name(args["title"])
            with self.history.saved(create=args["kind"] == "run", edit=True) as records:
                return records.rename(args["kind"], key, title, args["revision"])
        if op == "review_delete":
            fields(args, "kind", "id")
            self.deletion = None
            with self.history.saved(edit=True) as records:
                review = records.deletion(args["kind"], identifier(args["id"]))
            self.deletion = Deletion(uuid4().hex, monotonic() + 300, review)
            return {**review, "token": self.deletion.token}
        if op == "discard_delete":
            fields(args, "token")
            if self.deletion and self.deletion.token == identifier(args["token"]):
                self.deletion = None
            return {}
        if op == "delete":
            fields(args, "token", "confirm", "include_linked")
            pending, self.deletion = self.deletion, None
            if (not pending or pending.token != identifier(args["token"])
                    or monotonic() >= pending.expires or args["confirm"] is not True):
                raise ValueError("Review this deletion again before confirming.")
            with self.history.saved(edit=True) as records:
                records.remove(pending.review, include_linked=args["include_linked"])
            return {}
        raise ValueError("Unsupported history action.")
