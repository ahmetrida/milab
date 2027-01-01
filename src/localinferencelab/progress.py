"""An incremental view of measured requests in the current desktop session."""

from collections import Counter, deque
from itertools import pairwise
from math import ceil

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


class LayerProgress:
    """In-session estimate from observed byte changes. Never infer network traffic."""

    def __init__(self) -> None:
        self.key = None
        self.samples = deque(maxlen=16)

    def observe(self, state: dict, now: float) -> dict | None:
        key = state["id"], state["total"]
        done, total = state["completed"], state["total"]
        if key != self.key:
            self.key = key
            self.samples.clear()
        if (state["stage"] != "Downloading Layers" or state["state"] != "running"
                or state["awaiting_update"] or state["cancel_requested"]
                or type(total) is not int or type(done) is not int or not 0 < done < total < 2**53):
            self.samples.clear()
            return None
        if self.samples:
            stamp, amount = self.samples[-1]
            if done < amount or not 0 < now - stamp <= 3:
                self.samples.clear()
            elif done == amount or now - stamp < .35:
                # Reuse the last complete interval briefly. Never count down in a stall.
                if now - stamp > 1.5:
                    return None
                now, done = stamp, amount
        if not self.samples or now > self.samples[-1][0]:
            self.samples.append((now, done))
        start, initial = self.samples[0]
        if len(self.samples) < 5 or now - start < 3:
            return None
        # A jump can be an existing layer. A stall can be a retry.
        rates = [(b - a) / (t2 - t1) for (t1, a), (t2, b) in pairwise(self.samples)]
        if max(rates) > 4 * min(rates):
            return None
        pace = (done - initial) / (now - start)
        remaining = (total - done) / pace
        if remaining > 1800 or pace < 1:
            return None
        return {"bytes_per_second": round(pace), "seconds_left": max(1, ceil(remaining))}
