# Architecture

FarsiEval is a small, typed, standard-library-only Python package. Each
module has one job, and data flows in one direction: dataset → provider →
scoring → statistics → reports.

```mermaid
flowchart LR
    D["data/tasks.jsonl<br/>100 Persian tasks"] --> L["dataset.py<br/>load + validate"]
    L --> R["runner.py<br/>timeout · retries · latency"]
    R --> P{"providers.py"}
    P --> M["MockProvider<br/>DEMO baseline"]
    P --> O["OpenAI-compatible<br/>HTTP adapter"]
    P --> OL["Ollama<br/>local adapter"]
    M --> S["scoring.py<br/>deterministic verdicts"]
    O --> S
    OL --> S
    N["normalize.py<br/>Persian canonicalization"] --> S
    S --> ST["statistics.py<br/>accuracy · Wilson CI · p95"]
    ST --> RP["reports.py<br/>JSON · CSV · HTML+SVG"]
    RP --> OUT["results/<br/>results.json · results.csv · report.html"]
```

## Modules

| Module | Responsibility |
|---|---|
| `farsi_eval/normalize.py` | Persian canonicalization: letter variants, digits, diacritics, ZWNJ, number extraction |
| `farsi_eval/dataset.py` | `Task`/`Scoring` dataclasses, JSONL loading, strict validation with line-numbered errors |
| `farsi_eval/scoring.py` | Pure scoring functions: exact, contains, regex, numeric, multiple choice |
| `farsi_eval/providers.py` | Provider protocol; mock baseline, OpenAI-compatible, and Ollama adapters over `urllib` |
| `farsi_eval/runner.py` | Execution with timeout/retry, latency, token usage, optional cost estimation |
| `farsi_eval/statistics.py` | Accuracy, Wilson confidence intervals, mean/p95 latency |
| `farsi_eval/reports.py` | JSON, CSV, and self-contained bilingual HTML with inline SVG charts |
| `farsi_eval/cli.py` | `validate` / `run` / `report` subcommands with clear exit codes |

## Design decisions

- **Deterministic scoring, no LLM judge by default.** Every verdict is
  reproducible from the dataset and the raw answer. An LLM judge can be
  added later as an explicit, separate scorer — never silently.
- **Zero runtime dependencies.** `urllib`, `json`, `csv`, `argparse`,
  `dataclasses`. The tool runs anywhere Python 3.11+ runs, including
  offline and restricted networks.
- **Secrets only from the environment.** API keys come from
  `FARSI_EVAL_API_KEY` (or `OPENAI_API_KEY`); they are never read from
  files, arguments, or the dataset, and never written to reports.
- **Honest baselines.** The mock provider is a transparent rule-based
  baseline. Its artifacts are labeled DEMO in the CLI, JSON
  (`"demo": true`), HTML banner, and README.
- **Failures are data.** A provider error after retries is recorded as a
  failed task with the error message, so denominators never shrink
  silently.
- **Uncertainty is reported, not hidden.** Accuracy always ships with a
  Wilson 95% interval; latency with mean and p95.
- **Bilingual by construction.** The HTML report is Persian RTL first
  with English labels, one stylesheet using CSS logical properties, and
  the locked tokens in [DESIGN.md](../DESIGN.md).
