# Changelog

All notable changes to FarsiEval are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] - 2026-12-22

### Added

- 100-task Persian evaluation dataset across six categories
  (reasoning, coding, translation, instruction following, Persian
  language, safety), every task machine-checkable.
- Deterministic scoring: exact, contains, regex, numeric tolerance,
  and multiple choice, all after Persian-aware normalization
  (Arabic/Persian letter variants, digits, diacritics, ZWNJ).
- Providers: deterministic rule-based mock baseline (labeled DEMO),
  OpenAI-compatible HTTP adapter, and local Ollama adapter.
  Standard library only at runtime.
- Runner with timeout, retries, latency, token usage, and optional
  user-supplied cost estimation.
- Statistics: overall and per-category accuracy with Wilson 95%
  confidence intervals, mean and p95 latency.
- Reports: JSON, CSV, and a self-contained bilingual (Persian RTL +
  English) HTML report with inline SVG charts.
- CLI: `farsi-eval validate`, `farsi-eval run`, `farsi-eval report`.
- Bilingual documentation: English `README.md` and Persian
  `README.fa.md`, dataset card, and architecture notes.
