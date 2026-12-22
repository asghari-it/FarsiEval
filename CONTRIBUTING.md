# Contributing to FarsiEval

Thank you for helping make Persian LLM evaluation rigorous and open.

## Ground rules

- **No fabricated results.** Demo numbers must come from a real run and
  be labeled DEMO when they come from the mock baseline.
- **No secrets.** API keys are read from environment variables only.
  Never commit keys, tokens, or private data.
- **Machine-checkable tasks.** Every dataset task needs a scoring rule
  a human can re-derive by hand. If a task needs a judge, it does not
  belong in the default dataset.
- **Correct Persian.** Use proper ZWNJ (نیم‌فاصله), Persian digits in
  Persian text, and verify every expected answer independently.

## Adding a task

1. Add one JSON object per line to `data/tasks.jsonl` with a unique id
   (`<category>-NN`), a category, a Persian prompt, and a scoring rule.
   See [docs/dataset.md](docs/dataset.md) for the schema.
2. Run `farsi-eval validate` and the test suite.
3. In your pull request, explain how you verified the expected answer.

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest
ruff check .
farsi-eval validate
farsi-eval run --provider mock --out results
```

Keep runtime dependencies at zero: the package uses only the Python
standard library, and that is a feature.
