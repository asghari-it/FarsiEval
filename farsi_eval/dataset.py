"""Dataset loading and validation.

A dataset is a JSON Lines file: one task per line. Each task is a Persian
prompt plus a machine-checkable scoring rule, so every result in a
FarsiEval report can be reproduced and audited by anyone.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CATEGORIES: tuple[str, ...] = (
    "reasoning",
    "coding",
    "translation",
    "instruction_following",
    "persian_language",
    "safety",
)

SCORING_TYPES: tuple[str, ...] = (
    "exact",
    "contains",
    "regex",
    "numeric",
    "multiple_choice",
)

DIFFICULTIES: tuple[str, ...] = ("easy", "medium", "hard")


class DatasetError(ValueError):
    """Raised when a dataset file is missing, malformed, or invalid."""


@dataclass(frozen=True)
class Scoring:
    """A machine-checkable scoring rule for one task."""

    type: str
    expected: str
    tolerance: float = 0.0
    keep_zwnj: bool = False

    @classmethod
    def from_dict(cls, raw: dict[str, Any], where: str) -> Scoring:
        if not isinstance(raw, dict):
            raise DatasetError(f"{where}: 'scoring' must be an object")
        stype = raw.get("type")
        if stype not in SCORING_TYPES:
            raise DatasetError(
                f"{where}: scoring.type must be one of {SCORING_TYPES}, got {stype!r}"
            )
        expected = raw.get("expected")
        if not isinstance(expected, str) or not expected.strip():
            raise DatasetError(f"{where}: scoring.expected must be a non-empty string")
        tolerance = raw.get("tolerance", 0.0)
        if not isinstance(tolerance, (int, float)) or tolerance < 0:
            raise DatasetError(f"{where}: scoring.tolerance must be a non-negative number")
        if stype == "numeric":
            try:
                float(expected)
            except ValueError as exc:
                raise DatasetError(
                    f"{where}: numeric scoring.expected must be a number, got {expected!r}"
                ) from exc
        if stype == "regex":
            import re

            try:
                re.compile(expected)
            except re.error as exc:
                raise DatasetError(f"{where}: invalid regex {expected!r}: {exc}") from exc
        return cls(
            type=stype,
            expected=expected,
            tolerance=float(tolerance),
            keep_zwnj=bool(raw.get("keep_zwnj", False)),
        )


@dataclass(frozen=True)
class Task:
    """One evaluation task."""

    id: str
    category: str
    prompt: str
    scoring: Scoring
    difficulty: str = "medium"
    choices: tuple[str, ...] = ()
    tags: tuple[str, ...] = field(default_factory=tuple)

    @classmethod
    def from_dict(cls, raw: dict[str, Any], where: str) -> Task:
        if not isinstance(raw, dict):
            raise DatasetError(f"{where}: each line must be a JSON object")
        task_id = raw.get("id")
        if not isinstance(task_id, str) or not task_id.strip():
            raise DatasetError(f"{where}: 'id' must be a non-empty string")
        category = raw.get("category")
        if category not in CATEGORIES:
            raise DatasetError(
                f"{where} ({task_id}): category must be one of {CATEGORIES}, got {category!r}"
            )
        prompt = raw.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            raise DatasetError(f"{where} ({task_id}): 'prompt' must be a non-empty string")
        difficulty = raw.get("difficulty", "medium")
        if difficulty not in DIFFICULTIES:
            raise DatasetError(
                f"{where} ({task_id}): difficulty must be one of {DIFFICULTIES}"
            )
        choices_raw = raw.get("choices", [])
        if not isinstance(choices_raw, list) or not all(
            isinstance(c, str) and c.strip() for c in choices_raw
        ):
            raise DatasetError(f"{where} ({task_id}): 'choices' must be a list of strings")
        scoring = Scoring.from_dict(raw.get("scoring"), f"{where} ({task_id})")
        if scoring.type == "multiple_choice":
            if len(choices_raw) < 2:
                raise DatasetError(
                    f"{where} ({task_id}): multiple_choice needs at least 2 choices"
                )
            if scoring.expected not in choices_raw:
                raise DatasetError(
                    f"{where} ({task_id}): multiple_choice expected must be one of the choices"
                )
        tags_raw = raw.get("tags", [])
        if not isinstance(tags_raw, list) or not all(isinstance(t, str) for t in tags_raw):
            raise DatasetError(f"{where} ({task_id}): 'tags' must be a list of strings")
        return cls(
            id=task_id,
            category=category,
            prompt=prompt,
            scoring=scoring,
            difficulty=difficulty,
            choices=tuple(choices_raw),
            tags=tuple(tags_raw),
        )


def load_tasks(path: str | Path) -> list[Task]:
    """Load and validate every task in a JSONL dataset file."""
    path = Path(path)
    if not path.is_file():
        raise DatasetError(f"dataset not found: {path}")
    tasks: list[Task] = []
    seen: set[str] = set()
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        where = f"{path.name}:{lineno}"
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DatasetError(f"{where}: invalid JSON: {exc}") from exc
        task = Task.from_dict(raw, where)
        if task.id in seen:
            raise DatasetError(f"{where}: duplicate task id {task.id!r}")
        seen.add(task.id)
        tasks.append(task)
    if not tasks:
        raise DatasetError(f"{path}: dataset is empty")
    return tasks


def category_counts(tasks: list[Task]) -> dict[str, int]:
    """Return task counts per category, in canonical category order."""
    counts = Counter(t.category for t in tasks)
    return {cat: counts.get(cat, 0) for cat in CATEGORIES}
