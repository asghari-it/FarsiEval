"""Command-line interface.

    farsi-eval validate [--dataset data/tasks.jsonl]
    farsi-eval run --provider mock [--out results] [--category reasoning]
    farsi-eval report --input results/results.json [--out results]

Exit codes: 0 success, 1 evaluation/dataset/provider failure, 2 usage error
(argparse). The mock provider is a labeled DEMO baseline, never a model.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .dataset import CATEGORIES, DatasetError, category_counts, load_tasks
from .providers import ProviderError, make_provider
from .reports import load_json, write_csv, write_html, write_json
from .runner import Pricing, run_tasks
from .statistics import summarize

DEFAULT_DATASET = "data/tasks.jsonl"


def _add_dataset_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--dataset",
        default=DEFAULT_DATASET,
        help=f"path to the JSONL dataset (default: {DEFAULT_DATASET})",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="farsi-eval",
        description="Persian-first evaluation toolkit for language models.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", help="validate a dataset and print category counts")
    _add_dataset_arg(validate)

    run = sub.add_parser("run", help="run an evaluation and write JSON/CSV/HTML reports")
    _add_dataset_arg(run)
    run.add_argument(
        "--provider",
        default="mock",
        choices=["mock", "openai-compatible", "ollama"],
        help="mock is a labeled DEMO baseline; others call a real model",
    )
    run.add_argument("--model", help="model name (required for real providers)")
    run.add_argument("--base-url", help="OpenAI-compatible base URL")
    run.add_argument("--host", help="Ollama host (default http://localhost:11434)")
    run.add_argument("--out", default="results", help="output directory (default: results)")
    run.add_argument(
        "--category",
        action="append",
        choices=list(CATEGORIES),
        help="only run this category (repeatable)",
    )
    run.add_argument("--limit", type=int, help="only run the first N tasks")
    run.add_argument("--timeout", type=float, default=60.0, help="per-task timeout seconds")
    run.add_argument("--retries", type=int, default=2, help="retries per task on provider error")
    run.add_argument("--price-prompt-per-1k", type=float, help="USD per 1k prompt tokens")
    run.add_argument("--price-completion-per-1k", type=float, help="USD per 1k completion tokens")

    report = sub.add_parser("report", help="regenerate CSV/HTML from a results.json file")
    report.add_argument("--input", required=True, help="path to results.json from a previous run")
    report.add_argument("--out", default="results", help="output directory (default: results)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "validate":
            return _cmd_validate(args)
        if args.command == "run":
            return _cmd_run(args)
        if args.command == "report":
            return _cmd_report(args)
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ProviderError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 2


def _cmd_validate(args: argparse.Namespace) -> int:
    tasks = load_tasks(args.dataset)
    counts = category_counts(tasks)
    print(f"OK: {len(tasks)} tasks in {args.dataset}")
    for category, count in counts.items():
        print(f"  {category:<24} {count}")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    tasks = load_tasks(args.dataset)
    provider = make_provider(
        args.provider, model=args.model, base_url=args.base_url, host=args.host
    )
    pricing = None
    if args.price_prompt_per_1k is not None or args.price_completion_per_1k is not None:
        if args.price_prompt_per_1k is None or args.price_completion_per_1k is None:
            print(
                "error: supply both --price-prompt-per-1k and --price-completion-per-1k",
                file=sys.stderr,
            )
            return 1
        pricing = Pricing(args.price_prompt_per_1k, args.price_completion_per_1k)
    report = run_tasks(
        tasks,
        provider,
        dataset_name=args.dataset,
        timeout=args.timeout,
        retries=args.retries,
        pricing=pricing,
        categories=set(args.category) if args.category else None,
        limit=args.limit,
    )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write_json(report, out / "results.json")
    write_csv(report, out / "results.csv")
    write_html(report, out / "report.html")
    summary = summarize(report)
    label = "DEMO baseline" if report.is_demo else f"{report.provider}/{report.model}"
    print(
        f"{label}: {summary.passed}/{summary.total} correct "
        f"({summary.accuracy:.1%}, 95% CI {summary.ci_low:.0%}-{summary.ci_high:.0%})"
    )
    for group in summary.by_category:
        print(f"  {group.name:<24} {group.passed}/{group.total}  {group.accuracy:.0%}")
    print(f"reports written to {out}/ (results.json, results.csv, report.html)")
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    if not Path(args.input).is_file():
        print(f"error: input not found: {args.input}", file=sys.stderr)
        return 1
    report = load_json(args.input)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(report, out / "results.csv")
    write_html(report, out / "report.html")
    summary = summarize(report)
    print(
        f"regenerated reports for {summary.total} tasks "
        f"({summary.accuracy:.1%} accuracy) in {out}/"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
