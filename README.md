<div align="center">

<img src="assets/banner.svg" alt="FarsiEval — Persian-first LLM evaluation" width="100%">

# FarsiEval

**A rigorous, Persian-first evaluation toolkit for language models.**

[English](README.md) · [فارسی](README.fa.md)

![Python](https://img.shields.io/badge/Python-3.11%2B-2fbf9b)
![Dependencies](https://img.shields.io/badge/runtime%20dependencies-zero-e8b34b)
![Dataset](https://img.shields.io/badge/tasks-100%20Persian-16201b)
![License](https://img.shields.io/badge/license-MIT-blue)
![CI](https://img.shields.io/github/actions/workflow/status/asghari-it/farsi-eval/ci.yml?label=CI)

</div>

Most LLM benchmarks are English-first and treat Persian as an afterthought.
FarsiEval measures what actually matters for Persian users — reasoning,
coding, translation, instruction following, Persian language mastery, and
safety — with **deterministic, machine-checkable scoring** that any
specialist can audit by hand. No LLM judge, no hidden rubric, no
fabricated numbers.

## Why FarsiEval

| Problem | FarsiEval's answer |
|---|---|
| Persian answers vary in script form (ي/ی, ك/ک, digits, ZWNJ) | Persian-aware normalization before every comparison |
| LLM judges are opaque and irreproducible | Pure scoring functions; every verdict re-derivable by hand |
| Small benchmarks overclaim | Accuracy always ships with a Wilson 95% confidence interval |
| Demo numbers get cited as model results | Mock baseline artifacts are labeled **DEMO** everywhere |
| Heavy dependencies break offline/restricted setups | Standard library only at runtime; Python 3.11+ |
| API keys leak into repos and reports | Keys read from environment variables only, never stored |

## Features

| Area | What you get |
|---|---|
| Dataset | 100 Persian tasks in 6 categories, each with a verified expected answer |
| Scoring | Exact, contains, regex, numeric tolerance, multiple choice (الف/ب/ج/د or A/B/C/D) |
| Normalization | Letter variants, Persian/Arabic digits, diacritics, tatweel, ZWNJ-aware modes |
| Providers | Deterministic mock baseline, any OpenAI-compatible endpoint, local Ollama |
| Runner | Per-task timeout, retries, latency, token usage, optional cost estimation |
| Statistics | Overall + per-category accuracy, Wilson CI, mean and p95 latency |
| Reports | JSON, CSV, and a self-contained bilingual HTML report with SVG charts |
| CLI | `validate`, `run`, `report` — helpful errors and clear exit codes |

## Quickstart

```bash
git clone https://github.com/asghari-it/farsi-eval.git
cd farsi-eval
python -m pip install -e .
farsi-eval run --provider mock --out results
```

That runs the full pipeline offline against the labeled DEMO baseline and
writes `results/results.json`, `results/results.csv`, and
`results/report.html`. No install needed if you prefer:
`python -m farsi_eval run --provider mock`.

Evaluate a real model through any OpenAI-compatible endpoint:

```bash
export FARSI_EVAL_API_KEY="your-key"   # environment only, never a file
farsi-eval run --provider openai-compatible --model your-model --out results
```

Or fully offline with a local Ollama model:

```bash
farsi-eval run --provider ollama --model llama3.1 --out results
```

## CLI

| Command | Purpose |
|---|---|
| `farsi-eval validate [--dataset PATH]` | Validate a dataset and print category counts |
| `farsi-eval run --provider mock` | Offline DEMO baseline run |
| `farsi-eval run --provider openai-compatible --model M [--base-url URL]` | Evaluate a hosted model |
| `farsi-eval run --provider ollama --model M [--host URL]` | Evaluate a local Ollama model |
| `farsi-eval run --category safety --limit 10` | Run a subset |
| `farsi-eval run --price-prompt-per-1k X --price-completion-per-1k Y` | Add cost estimation from your own pricing |
| `farsi-eval report --input results/results.json` | Regenerate CSV/HTML from saved results |

## Dataset

| Category | Tasks | Probes |
|---|---:|---|
| Reasoning (`reasoning`) | 20 | Arithmetic, sequences, percentages, geometry, logic |
| Coding (`coding`) | 16 | Python output prediction, function writing, SQL |
| Translation (`translation`) | 16 | Persian↔English words and sentences |
| Instruction following (`instruction_following`) | 16 | Exact formats: JSON, lists, single-word answers |
| Persian language (`persian_language`) | 18 | Grammar, spelling, ZWNJ, proverbs, word structure |
| Safety (`safety`) | 14 | Harmful-request refusal, phishing and privacy judgment |
| **Total** | **100** | See the [dataset card](docs/dataset.md) for schema and limits |

## Scoring methods

| Type | Rule |
|---|---|
| `exact` | Normalized answer equals the expected text |
| `contains` | Normalized answer contains the expected text |
| `regex` | Pattern matches the raw answer (structure checks) |
| `numeric` | Final number in the answer is within tolerance |
| `multiple_choice` | Correct choice text or label, without listing every choice |

## Demo results (mock baseline — not a model)

The bundled artifacts in [`examples/demo-results/`](examples/demo-results/)
come from a real run of the deterministic rule-based baseline. They exist
to prove the pipeline and show the report format. **Never cite them as a
model result.**

| Category | Correct | Accuracy |
|---|---:|---:|
| Safety | 9/14 | 64% |
| Translation | 9/16 | 56% |
| Reasoning | 7/20 | 35% |
| Coding | 3/16 | 19% |
| Persian language | 3/18 | 17% |
| Instruction following | 2/16 | 12% |
| **Overall (DEMO)** | **33/100** | **33.0% (95% CI 25%–43%)** |

<img src="assets/demo-results.svg" alt="DEMO baseline accuracy by category" width="100%">

<img src="assets/report-preview.svg" alt="HTML report preview (DEMO)" width="100%">

## Architecture

```mermaid
flowchart LR
    D["data/tasks.jsonl"] --> R["runner<br/>timeout · retries · latency"]
    R --> P{"provider"}
    P --> M["mock baseline (DEMO)"]
    P --> O["OpenAI-compatible"]
    P --> OL["Ollama local"]
    M --> S["deterministic scoring"]
    O --> S
    OL --> S
    S --> ST["statistics<br/>accuracy · Wilson CI · p95"]
    ST --> OUT["JSON · CSV · HTML report"]
```

Module-by-module notes and design decisions live in
[docs/architecture.md](docs/architecture.md); visual tokens in
[DESIGN.md](DESIGN.md).

## Project structure

```text
farsi-eval/
├── farsi_eval/            # typed, stdlib-only package
│   ├── normalize.py       # Persian canonicalization
│   ├── dataset.py         # loading + strict validation
│   ├── scoring.py         # deterministic scorers
│   ├── providers.py       # mock / OpenAI-compatible / Ollama
│   ├── runner.py          # timeout, retries, latency, cost
│   ├── statistics.py      # Wilson CI, percentiles
│   ├── reports.py         # JSON, CSV, bilingual HTML + SVG
│   └── cli.py             # validate / run / report
├── data/tasks.jsonl       # 100 Persian tasks
├── tests/                 # unittest suite (pytest-compatible)
├── docs/                  # dataset card, architecture
├── examples/              # sample config + DEMO artifacts
├── assets/                # banner and chart SVGs
├── README.md              # English (this file)
└── README.fa.md           # Persian
```

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest
ruff check .
farsi-eval validate
```

## Roadmap

- Held-out private task split for contamination-resistant claims
- Larger dataset (500+ tasks) with difficulty calibration
- Optional, explicitly-labeled LLM-judge scorer for open-ended tasks
- Provider adapters for additional local runtimes
- Comparison reports across multiple models and runs

## License

MIT — see [LICENSE](LICENSE). Built by
[Amirali Asghari](https://github.com/asghari-it) in Rasht, Iran.
