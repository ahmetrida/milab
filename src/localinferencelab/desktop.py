"""Session operations owned by the private desktop process."""

import io
import re
from time import monotonic

from .catalogue import MODELS
from .comparison import compare_runs
from .downloads import Downloads
from .history import History
from .jobs import Jobs
from .library import inventory, snapshot
from .metrics import summarize
from .planning import Review, review
from .reports import FORMATS, shareable_report, write_report
from .workloads import LEVELS, TASKS, builtins, lookup


def identifier(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{32}", value):
        raise ValueError("Select an existing item from local history.")
    return value


def fields(args: dict, *names: str) -> None:
    if args.keys() != set(names):
        raise ValueError("The request fields do not match this version of Meridian.")


def label(preset: str | None) -> str:
    source = lookup(preset)
    if source:
        return source.label
    return "Saved workload" if preset else "Custom prompts"


def local_view(report: dict) -> dict:
    """Start from the export allowlist. Only the local window gets these extra fields."""
    public = shareable_report(report)
    for key in ("export_privacy", "redaction_version"):
        public.pop(key, None)
    for key in ("model", "model_digest", "created_at", "error", "hardware"):
        public[key] = report.get(key)
    public["label"] = label(report.get("preset"))
    return public


class Desktop:
    def __init__(self, history: History):
        self.history = history
        self.jobs = Jobs(history)
        self.transfers = Downloads(history.path)
        self.connected = False
        self.pending: Review | None = None
        self.last_run: str | None = None
        self.last_download: str | None = None

    def close(self) -> None:
        self.pending = None
        self.jobs.close()
        self.transfers.close()

    def activity(self) -> dict:
        run = self.jobs.current() or self.last_run
        download = self.transfers.current() or self.last_download
        work = self.jobs.state(run) if run else None
        transfer = self.transfers.state(download) if download else None
        if work:
            work["owned"] = self.jobs.owned() == run
        if transfer:
            transfer["owned"] = self.transfers.owned() == download
        return {"run": work, "download": transfer}

    def require_idle(self) -> None:
        if self.jobs.current() or self.transfers.current():
            raise ValueError("Wait for the active benchmark or model transfer to finish.")

    def report(self, key: str) -> dict:
        record = self.history.get(identifier(key))
        if record["status"] == "running":
            raise ValueError("This benchmark is still running. Open its progress to follow it.")
        return summarize(record)

    def compare(self, ids: list[str]) -> dict:
        if not isinstance(ids, list) or not 2 <= len(ids) <= 5:
            raise ValueError("Select two to five runs to compare.")
        if len({identifier(key) for key in ids}) != len(ids):
            raise ValueError("Choose a different saved run in each slot.")
        reports = [self.report(key) for key in ids]
        summaries = []
        for report in reports:
            item = local_view(report)
            item.pop("samples")
            item.pop("prompt_metrics")
            summaries.append(item)
        return {"runs": summaries, "pairs": [compare_runs(reports[0], r) for r in reports[1:]]}

    def execute(self, op: str, args: dict) -> dict:
        if op == "hello":
            fields(args)
            workloads = [{"id": key, "label": p.label, "prompts": p.prompts, "repeats": p.repeats,
                          "output_tokens": p.output_tokens, "keyed": bool(p.expected_answers)}
                         for key, p in builtins().items()]
            return {"library": snapshot(None, {}), "activity": self.activity(), "workloads": workloads,
                    "tasks": TASKS, "levels": LEVELS}
        if op == "activity":
            fields(args)
            return self.activity()
        if op == "history":
            fields(args, "query", "offset")
            page = self.history.page(args["query"], args["offset"])
            for row in page["items"]:
                row["label"] = label(row["preset"])
            return page
        if op == "detail":
            fields(args, "id")
            return local_view(self.report(args["id"]))
        if op == "compare":
            fields(args, "ids")
            return self.compare(args["ids"])
        if op == "export":
            fields(args, "id", "format")
            kind = args["format"]
            if not isinstance(kind, str) or kind not in FORMATS:
                raise ValueError("Choose a supported report format.")
            stream = io.StringIO()
            write_report(shareable_report(self.report(args["id"])), stream, kind)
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
            return snapshot(*inventory()) if self.connected else snapshot(None, {})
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
            self.pending = review(args)
            return self.pending.display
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
