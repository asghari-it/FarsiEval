"""Summary statistics with honest uncertainty.

Accuracy on 100 tasks is an estimate, not a fact, so every accuracy is
reported with a Wilson score confidence interval. Latency is reported as
mean and p95, because a single slow answer should not hide in an average.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .dataset import CATEGORIES
from .runner import RunReport, TaskResult


@dataclass(frozen=True)
class GroupStats:
    name: str
    total: int
    passed: int
    accuracy: float
    ci_low: float
    ci_high: float


@dataclass(frozen=True)
class Summary:
    total: int
    passed: int
    accuracy: float
    ci_low: float
    ci_high: float
    by_category: tuple[GroupStats, ...]
    mean_latency_ms: float
    p95_latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    total_cost_usd: float | None
    errors: int


def wilson_interval(passed: int, total: int, *, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion (95% by default)."""
    if total <= 0:
        return (0.0, 0.0)
    p = passed / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = (
        z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    )
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def percentile(values: list[float], pct: float) -> float:
    """Nearest-rank percentile; ``pct`` in [0, 100]."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = math.ceil(pct / 100.0 * len(ordered))
    index = min(max(rank, 1), len(ordered)) - 1
    return ordered[index]


def _group(name: str, results: list[TaskResult]) -> GroupStats:
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    low, high = wilson_interval(passed, total)
    return GroupStats(
        name=name,
        total=total,
        passed=passed,
        accuracy=passed / total if total else 0.0,
        ci_low=low,
        ci_high=high,
    )


def summarize(report: RunReport) -> Summary:
    results = report.results
    overall = _group("overall", results)
    by_category = tuple(
        _group(cat, [r for r in results if r.category == cat])
        for cat in CATEGORIES
        if any(r.category == cat for r in results)
    )
    latencies = [r.latency_ms for r in results]
    costs = [r.cost_usd for r in results if r.cost_usd is not None]
    return Summary(
        total=overall.total,
        passed=overall.passed,
        accuracy=overall.accuracy,
        ci_low=overall.ci_low,
        ci_high=overall.ci_high,
        by_category=by_category,
        mean_latency_ms=sum(latencies) / len(latencies) if latencies else 0.0,
        p95_latency_ms=percentile(latencies, 95),
        prompt_tokens=sum(r.prompt_tokens or 0 for r in results),
        completion_tokens=sum(r.completion_tokens or 0 for r in results),
        total_cost_usd=sum(costs) if costs else None,
        errors=sum(1 for r in results if r.error),
    )
