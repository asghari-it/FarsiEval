"""Evaluation runner: execute tasks, score answers, record everything."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

from .dataset import Task
from .providers import Provider, ProviderError
from .scoring import score


@dataclass(frozen=True)
class Pricing:
    """User-supplied token pricing, in USD per 1,000 tokens.

    FarsiEval never guesses a vendor's prices; cost is estimated only
    when the user supplies both rates.
    """

    prompt_per_1k: float
    completion_per_1k: float

    def cost(self, prompt_tokens: int | None, completion_tokens: int | None) -> float | None:
        if prompt_tokens is None and completion_tokens is None:
            return None
        return (
            (prompt_tokens or 0) / 1000.0 * self.prompt_per_1k
            + (completion_tokens or 0) / 1000.0 * self.completion_per_1k
        )


@dataclass
class TaskResult:
    task_id: str
    category: str
    difficulty: str
    prompt: str
    answer: str
    expected: str
    scoring_type: str
    passed: bool
    detail: str
    latency_ms: float
    attempts: int
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cost_usd: float | None = None
    error: str | None = None


@dataclass
class RunReport:
    provider: str
    model: str
    dataset: str
    started_at: str
    results: list[TaskResult] = field(default_factory=list)

    @property
    def is_demo(self) -> bool:
        """True for the mock baseline; reports must label these DEMO."""
        return self.provider == "mock"

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "dataset": self.dataset,
            "started_at": self.started_at,
            "demo": self.is_demo,
            "results": [asdict(r) for r in self.results],
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> RunReport:
        return cls(
            provider=raw["provider"],
            model=raw["model"],
            dataset=raw.get("dataset", ""),
            started_at=raw.get("started_at", ""),
            results=[TaskResult(**r) for r in raw.get("results", [])],
        )


def run_tasks(
    tasks: list[Task],
    provider: Provider,
    *,
    dataset_name: str = "",
    timeout: float = 60.0,
    retries: int = 2,
    pricing: Pricing | None = None,
    categories: set[str] | None = None,
    limit: int | None = None,
) -> RunReport:
    """Run ``tasks`` against ``provider`` and score every answer.

    A provider failure after all retries is recorded as a failed task
    with the error message, never silently dropped: denominators in the
    statistics always match the number of tasks attempted.
    """
    selected = [t for t in tasks if categories is None or t.category in categories]
    if limit is not None:
        selected = selected[:limit]
    report = RunReport(
        provider=provider.name,
        model=provider.model,
        dataset=dataset_name,
        started_at=datetime.now(UTC).isoformat(timespec="seconds"),
    )
    for task in selected:
        report.results.append(
            _run_one(task, provider, timeout=timeout, retries=retries, pricing=pricing)
        )
    return report


def _run_one(
    task: Task,
    provider: Provider,
    *,
    timeout: float,
    retries: int,
    pricing: Pricing | None,
) -> TaskResult:
    attempts = 0
    last_error: str | None = None
    started = time.perf_counter()
    while attempts <= retries:
        attempts += 1
        try:
            completion = provider.complete(task, timeout=timeout)
            latency_ms = (time.perf_counter() - started) * 1000.0
            verdict = score(task, completion.text)
            cost = (
                pricing.cost(completion.prompt_tokens, completion.completion_tokens)
                if pricing
                else None
            )
            return TaskResult(
                task_id=task.id,
                category=task.category,
                difficulty=task.difficulty,
                prompt=task.prompt,
                answer=completion.text,
                expected=task.scoring.expected,
                scoring_type=task.scoring.type,
                passed=verdict.passed,
                detail=verdict.detail,
                latency_ms=round(latency_ms, 3),
                attempts=attempts,
                prompt_tokens=completion.prompt_tokens,
                completion_tokens=completion.completion_tokens,
                cost_usd=cost,
            )
        except ProviderError as exc:
            last_error = str(exc)
            if attempts <= retries:
                time.sleep(min(0.5 * attempts, 2.0))
    latency_ms = (time.perf_counter() - started) * 1000.0
    return TaskResult(
        task_id=task.id,
        category=task.category,
        difficulty=task.difficulty,
        prompt=task.prompt,
        answer="",
        expected=task.scoring.expected,
        scoring_type=task.scoring.type,
        passed=False,
        detail="provider error",
        latency_ms=round(latency_ms, 3),
        attempts=attempts,
        error=last_error,
    )
