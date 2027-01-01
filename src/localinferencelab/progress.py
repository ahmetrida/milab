"""An incremental view of measured requests in the current desktop session."""

from collections import Counter

from .evidence import answer_counts, interpret, is_measured
from .history import History


class Progress:
    """Trials are append-only until a run ends. Only retain counters between polls."""

    def __init__(self) -> None:
        self.key: str | None = None
        self.saved = 0
        self.completed = 0
        self.answers = Counter(answer_counts([]))

    def observe(self, history: History, state: dict) -> dict:
        key, end = state["id"], state["saved"]
        if key != self.key or end < self.saved:
            self.key, self.saved, self.completed = key, 0, 0
            self.answers = Counter(answer_counts([]))
        if end > self.saved:
            rows = history.trial_window(key, self.saved, end)
            if len(rows) != end - self.saved:
                raise ValueError("This run changed. Refresh your saved results.")
            # Eligibility and timing conclusions need the final identity check.
            complete = [interpret(row, keyed=False, valid=True) for row in rows
                        if is_measured(row) and row.get("status", "complete") == "complete"]
            self.answers.update(answer_counts(complete))
            self.completed += len(complete)
            self.saved = end
        return {"completed": self.completed, "answers": dict(self.answers)}
