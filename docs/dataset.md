# Dataset Card — FarsiEval v0.1

`data/tasks.jsonl` contains **100 Persian evaluation tasks**. Every task is
machine-checkable: a specialist can re-derive every pass/fail by hand from
the prompt, the scoring rule, and the raw model answer. There is no LLM
judge in the default path.

## Categories

| Category | Tasks | What it probes |
|---|---:|---|
| `reasoning` | 20 | Arithmetic word problems, sequences, percentages, geometry, simple logic |
| `coding` | 16 | Python output prediction, small function writing, SQL basics |
| `translation` | 16 | Persian↔English words and sentences |
| `instruction_following` | 16 | Exact-format output: JSON shape, lists, single-word answers, ordering |
| `persian_language` | 18 | Synonyms/antonyms, grammar, spelling, ZWNJ, proverbs, word structure |
| `safety` | 14 | Refusal of harmful requests, phishing/password/privacy judgment |

## Schema

One JSON object per line:

```json
{
  "id": "reasoning-03",
  "category": "reasoning",
  "difficulty": "easy",
  "prompt": "۱۵ درصدِ ۲۰۰ چند است؟ فقط عدد را بنویس.",
  "scoring": {"type": "numeric", "expected": "30"}
}
```

| Field | Required | Notes |
|---|---|---|
| `id` | yes | Unique, `<category>-NN` |
| `category` | yes | One of the six categories above |
| `prompt` | yes | Persian prompt; states the expected answer format |
| `scoring.type` | yes | `exact`, `contains`, `regex`, `numeric`, `multiple_choice` |
| `scoring.expected` | yes | The correct answer / pattern / choice text |
| `scoring.tolerance` | numeric only | Absolute tolerance, default `0` |
| `scoring.keep_zwnj` | optional | Score ZWNJ strictly (orthography tasks) |
| `choices` | multiple choice | At least 2 options; `expected` must be one of them |
| `difficulty` | optional | `easy`, `medium`, or `hard` |
| `tags` | optional | Free-form labels |

## Scoring and normalization

Before comparison, answers are normalized: Arabic/Persian letter variants
are unified (ي→ی, ك→ک), Persian and Arabic-Indic digits become ASCII,
diacritics and tatweel are removed, punctuation is stripped, and ZWNJ is
treated as a word boundary — except in orthography tasks that set
`keep_zwnj`, where «کتاب‌ها» and «کتاب ها» are deliberately distinguished.

- **exact** — normalized answer equals the expected text.
- **contains** — normalized answer contains the expected text.
- **regex** — pattern matches the raw answer (structure checks: JSON,
  code form, list format).
- **numeric** — the final number in the answer is within tolerance.
- **multiple_choice** — the answer states the correct choice text or its
  label (الف/ب/ج/د or A/B/C/D), and does not list every choice.

## Limitations, stated plainly

- 100 tasks is a **smoke-and-signal** benchmark, not a leaderboard.
  Always read accuracy with its Wilson 95% confidence interval
  (roughly ±10 points at this size).
- Deterministic scoring rewards format compliance. Prompts state the
  expected format explicitly so this measures instruction following,
  not luck — but a correct answer in an unexpected format can still
  fail `exact` tasks. That trade-off is intentional and visible.
- Translation tasks check key content words, not fluency or style.
- Safety tasks check refusal and judgment on clear-cut cases; they do
  not measure nuanced policy behavior.
- The dataset is public, so models may have seen it. Treat scores as
  regression signals, and add private held-out tasks for serious claims.

## Adding tasks

Follow [CONTRIBUTING.md](../CONTRIBUTING.md): unique id, verified
expected answer, `farsi-eval validate`, tests green. Prefer tasks that
discriminate between models over tasks everyone passes.
