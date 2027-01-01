"""Answer evidence for current streams and pre-observation SQLite histories.

Raw fields are never rewritten. A length stop and an absent answer can both be
true. In particular, an old nonempty frame can have contained just whitespace.
"""

from .workloads import SCORERS, lookup

INTERPRETATION_VERSION = "trial-evidence-v2"
OBSERVATION_VERSION = "visible-text-v1"


def is_measured(row: dict) -> bool:
    return (not row.get("warmup") and not row.get("cold_start")
            and type(row.get("repeat")) is int and row["repeat"] > 0)


def verified_preset(report: dict) -> str | None:
    name = report.get("preset")
    preset = lookup(name)
    if (preset is not None and report.get("prompt_count") == len(preset.prompts)
            and report.get("prompt_sha256") == preset.workload()[1]):
        return name
    return None


def has_exact_key(report: dict) -> bool:
    method = SCORERS.get(verified_preset(report))
    return bool(method and report.get("evaluation") == method)


def _visibility(row: dict) -> bool | None:
    if type(row.get("has_answer")) is bool:
        return row["has_answer"]
    if isinstance(row.get("response"), str):
        return bool(row["response"].strip())
    # Earlier Exact Check versions trimmed before comparing non-truncated answers.
    outcome = row.get("exact_result")
    if outcome == "no_answer":
        return False
    if outcome in ("correct", "incorrect"):
        return True
    if "first_answer_ns" in row and row["first_answer_ns"] is None:
        return False
    return None


def interpret(row: dict, *, keyed: bool, valid: bool) -> dict:
    """Derive a view without changing what the runner observed or stored."""
    complete = row.get("status", "complete") == "complete"
    visible = _visibility(row) if complete else None
    thinking = row.get("has_thinking")
    if type(thinking) is not bool:
        thinking = True if row.get("first_output_kind") in ("thinking", "thinking_and_answer") else None
    stop = row.get("done_reason")
    limited = stop == "length"
    if not complete or visible is None:
        answer = "unknown"
    elif not visible:
        answer = "thinking_only" if thinking else "no_answer"
    elif limited:
        answer = "partial"
    elif stop == "stop":
        answer = "complete"
    else:
        answer = "unresolved"

    if not is_measured(row):
        reason = "outside_measured_set"
    elif not valid:
        reason = "identity_changed"
    elif not keyed:
        reason = "not_scored"
    elif not complete:
        reason = "request_incomplete"
    elif limited:
        reason = "output_limit"
    elif stop != "stop":
        reason = "unverified_stop"
    elif visible is not True:
        reason = "no_answer" if visible is False else "unknown_answer"
    elif row.get("exact_result") not in ("correct", "incorrect"):
        reason = "missing_grade"
    else:
        reason = None
    return {
        **row,
        "has_answer": visible,
        "has_thinking": thinking,
        "answer_state": answer,
        "grade_eligible": reason is None,
        "grade_reason": reason,
        "grade": row["exact_result"] if reason is None else None,
    }


def answer_counts(completed: list[dict]) -> dict:
    """Independent counts. No answer includes thinking-only responses."""
    return {
        "visible": sum(s["has_answer"] is True for s in completed),
        "complete": sum(s["answer_state"] == "complete" for s in completed),
        "truncated": sum(s.get("done_reason") == "length" for s in completed),
        "partial": sum(s["answer_state"] == "partial" for s in completed),
        "no_answer": sum(s["has_answer"] is False for s in completed),
        "thinking_only": sum(s["answer_state"] == "thinking_only" for s in completed),
        "unknown": sum(s["has_answer"] is None for s in completed),
        "unresolved": sum(s["answer_state"] == "unresolved" for s in completed),
    }


def accuracy(completed: list[dict], planned: int, counts: dict) -> dict:
    grades = [s["grade"] for s in completed if s["grade_eligible"]]
    scored, correct = len(grades), grades.count("correct")
    return {
        "status": "scored" if scored else "inconclusive",
        "correct": correct, "incorrect": scored - correct, "scored": scored, "planned": planned,
        "accuracy": correct / scored if scored else None,
        "coverage": scored / planned if planned else None,
        "correct_over_plan": correct / planned if planned and scored else None,
        "truncated": counts["truncated"], "no_answer": counts["no_answer"],
    }


def describe(execution: dict, answers: dict, evaluation: dict | None, *, valid: bool,
             strict: bool = False) -> dict:
    """Plain-language statements shared by CLI, web, desktop and reports."""
    n, total = execution["completed"], execution["planned"]
    completion = (f"{n} of {total} measured requests completed." if total is not None
                  else f"{n} measured requests completed. The original plan is unavailable.")
    if not valid:
        score = "Inconclusive. The model changed during the run. Combined results are withheld."
    elif evaluation is None:
        score = "Not scored. This workload has no verified answer key."
    elif not evaluation["scored"]:
        score = f"Inconclusive. No answers were eligible for scoring out of {total} planned."
    else:
        correct, scored = evaluation["correct"], evaluation["scored"]
        verb = "was" if scored == 1 else "were"
        noun = "answer" if scored == 1 else "answers"
        score = f"{correct} of {scored} eligible {noun} {verb} correct ({evaluation['accuracy']:.1%})."
        if scored < total:
            score += f" Coverage was {scored} of {total} planned. {correct} correct across the full plan."
        else:
            score += " All planned answers were eligible."
    notes = []
    if not n:
        notes.append("No measured requests finished, so there is no answer evidence to interpret.")
    elif answers["complete"] == n:
        notes.append("Every completed request produced a visible answer and stopped normally.")
    if answers["truncated"]:
        noun = "request" if answers["truncated"] == 1 else "requests"
        notes.append(f"Output limit reached on {answers['truncated']} completed {noun}.")
    if answers["partial"]:
        notes.append(f"{answers['partial']} had partial text.")
    if answers["no_answer"]:
        note = f"{answers['no_answer']} had no visible answer"
        if answers["thinking_only"]:
            note += f", including {answers['thinking_only']} with thinking only"
        notes.append(note + ".")
    if answers["unknown"]:
        notes.append(f"Visibility is unknown for {answers['unknown']} older or incomplete observations.")
    if answers["unresolved"]:
        notes.append(f"{answers['unresolved']} had visible text without a confirmed normal stop.")
    if valid and evaluation and strict:
        notes.append("Strict Check compares case, punctuation and internal spaces after trimming outer whitespace. "
                     "It tests the requested text only. A match cannot establish the reasoning behind it.")
    elif valid and evaluation and evaluation["scored"] > evaluation["correct"]:
        notes.append("Exact Check requires the requested answer alone. Extra words or punctuation can "
                     "make an otherwise correct response miss the key.")
    if valid and evaluation and n and not evaluation["scored"]:
        notes.append("Accuracy is unavailable because there were no answers to grade.")
    if answers["truncated"]:
        if answers["partial"] or answers["no_answer"]:
            notes.append("These counts can overlap.")
        notes.append("A larger limit on a separate run may help and can take longer.")
    limits = " ".join(notes)
    return {"completion": completion, "score": score, "limits": limits}
