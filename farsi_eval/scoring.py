"""Deterministic scoring of model answers.

Every scorer is a pure function of (task, answer). There is no LLM judge
in the default path: a specialist reading a report can re-derive every
pass/fail by hand from the dataset and the raw answers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .dataset import Task
from .normalize import extract_numbers, normalize

# Choice labels in Persian and Latin, in order.
_LABELS_FA = ("الف", "ب", "ج", "د", "ه", "و")
_LABELS_EN = ("a", "b", "c", "d", "e", "f")


@dataclass(frozen=True)
class ScoreResult:
    passed: bool
    detail: str


def score(task: Task, answer: str) -> ScoreResult:
    """Score ``answer`` against ``task``'s rule."""
    if answer is None:
        return ScoreResult(False, "empty answer")
    handler = _HANDLERS[task.scoring.type]
    return handler(task, answer)


def _score_exact(task: Task, answer: str) -> ScoreResult:
    keep = task.scoring.keep_zwnj
    got = normalize(answer, keep_zwnj=keep)
    want = normalize(task.scoring.expected, keep_zwnj=keep)
    if got == want:
        return ScoreResult(True, "exact match after normalization")
    return ScoreResult(False, f"expected {want!r}, got {got!r}")


def _score_contains(task: Task, answer: str) -> ScoreResult:
    keep = task.scoring.keep_zwnj
    got = normalize(answer, keep_zwnj=keep)
    want = normalize(task.scoring.expected, keep_zwnj=keep)
    if want and want in got:
        return ScoreResult(True, f"answer contains {want!r}")
    return ScoreResult(False, f"answer does not contain {want!r}")


def _score_regex(task: Task, answer: str) -> ScoreResult:
    # Regex tasks check structure (JSON shape, code form, list format), so
    # they run against the raw answer with DOTALL + MULTILINE.
    if re.search(task.scoring.expected, answer, flags=re.DOTALL | re.MULTILINE):
        return ScoreResult(True, "regex matched")
    return ScoreResult(False, f"regex {task.scoring.expected!r} did not match")


def _score_numeric(task: Task, answer: str) -> ScoreResult:
    want = float(task.scoring.expected)
    tolerance = task.scoring.tolerance
    numbers = extract_numbers(answer)
    if not numbers:
        return ScoreResult(False, "no number found in answer")
    # The final number is treated as the model's stated result; prompts in
    # the dataset ask for the number only, so this is unambiguous there.
    got = numbers[-1]
    if abs(got - want) <= tolerance:
        return ScoreResult(True, f"numeric match: {got:g} within {tolerance:g} of {want:g}")
    return ScoreResult(False, f"expected {want:g} (±{tolerance:g}), got {got:g}")


def _score_multiple_choice(task: Task, answer: str) -> ScoreResult:
    want = normalize(task.scoring.expected)
    got_norm = normalize(answer)
    # 1) The answer states the full correct choice text.
    if want and want in got_norm:
        # Guard against an answer that lists every choice.
        others = [normalize(c) for c in task.choices if normalize(c) != want]
        if not any(other and other in got_norm for other in others):
            return ScoreResult(True, "correct choice text")
    # 2) The answer gives a choice label: الف/ب/ج/د or A/B/C/D.
    index = _choice_index(task)
    labels = {_LABELS_FA[index], _LABELS_EN[index]}
    tokens = set(re.split(r"[\s:：.)\]]+", got_norm))
    # A bare label answer ("ب" or "گزینه ب") passes; a label buried in a
    # long explanation must be the only label mentioned.
    mentioned = {
        i
        for i in range(len(task.choices))
        if _LABELS_FA[i] in tokens or _LABELS_EN[i] in tokens
    }
    if tokens & labels and mentioned == {index}:
        return ScoreResult(True, f"correct choice label {_LABELS_FA[index]}")
    return ScoreResult(False, f"expected choice {task.scoring.expected!r}")


def _choice_index(task: Task) -> int:
    for i, choice in enumerate(task.choices):
        if choice == task.scoring.expected:
            return i
    raise ValueError(f"task {task.id}: expected is not among choices")


_HANDLERS = {
    "exact": _score_exact,
    "contains": _score_contains,
    "regex": _score_regex,
    "numeric": _score_numeric,
    "multiple_choice": _score_multiple_choice,
}
