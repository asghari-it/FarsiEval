"""Report writers: JSON, CSV, and a self-contained bilingual HTML report.

The HTML report is a single file with inline CSS and inline SVG charts —
no JavaScript, no external assets — so it can be attached to an issue,
archived, or opened offline years later. Design tokens live in
DESIGN.md; the palette is deep green-black ink with a saffron accent.
"""

from __future__ import annotations

import csv
import html
import io
import json
from pathlib import Path

from .runner import RunReport
from .statistics import Summary, summarize

CATEGORY_FA: dict[str, str] = {
    "reasoning": "استدلال",
    "coding": "کدنویسی",
    "translation": "ترجمه",
    "instruction_following": "پیروی از دستور",
    "persian_language": "زبان فارسی",
    "safety": "ایمنی",
}


def write_json(report: RunReport, path: str | Path) -> Path:
    path = Path(path)
    payload = report.to_dict()
    payload["summary"] = _summary_dict(summarize(report))
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_json(path: str | Path) -> RunReport:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return RunReport.from_dict(raw)


def write_csv(report: RunReport, path: str | Path) -> Path:
    path = Path(path)
    path.write_text(to_csv(report), encoding="utf-8")
    return path


def to_csv(report: RunReport) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "task_id", "category", "difficulty", "scoring_type", "passed",
            "expected", "answer", "detail", "latency_ms", "attempts",
            "prompt_tokens", "completion_tokens", "cost_usd", "error",
        ]
    )
    for r in report.results:
        writer.writerow(
            [
                r.task_id, r.category, r.difficulty, r.scoring_type,
                str(r.passed).lower(), r.expected, r.answer, r.detail,
                f"{r.latency_ms:.3f}", r.attempts,
                r.prompt_tokens if r.prompt_tokens is not None else "",
                r.completion_tokens if r.completion_tokens is not None else "",
                f"{r.cost_usd:.6f}" if r.cost_usd is not None else "",
                r.error or "",
            ]
        )
    return buffer.getvalue()


def _summary_dict(summary: Summary) -> dict:
    return {
        "total": summary.total,
        "passed": summary.passed,
        "accuracy": round(summary.accuracy, 4),
        "ci95": [round(summary.ci_low, 4), round(summary.ci_high, 4)],
        "by_category": {
            g.name: {
                "total": g.total,
                "passed": g.passed,
                "accuracy": round(g.accuracy, 4),
                "ci95": [round(g.ci_low, 4), round(g.ci_high, 4)],
            }
            for g in summary.by_category
        },
        "mean_latency_ms": round(summary.mean_latency_ms, 3),
        "p95_latency_ms": round(summary.p95_latency_ms, 3),
        "prompt_tokens": summary.prompt_tokens,
        "completion_tokens": summary.completion_tokens,
        "total_cost_usd": summary.total_cost_usd,
        "errors": summary.errors,
    }


# --------------------------------------------------------------------------
# SVG chart (also used for the README demo-results visual)
# --------------------------------------------------------------------------


def category_chart_svg(summary: Summary, *, demo: bool, width: int = 760) -> str:
    """Horizontal accuracy bars per category as a standalone SVG string."""
    row_h, top, label_w = 44, 64, 210
    height = top + row_h * len(summary.by_category) + 36
    bar_max = width - label_w - 110
    title = "FarsiEval — accuracy by category" + (" (DEMO baseline)" if demo else "")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Vazirmatn, Tahoma, sans-serif">',
        f'<rect width="{width}" height="{height}" rx="16" fill="#0e1512"/>',
        f'<text x="28" y="38" fill="#f2ead8" font-size="19" font-weight="700">'
        f"{html.escape(title)}</text>",
    ]
    for i, group in enumerate(summary.by_category):
        y = top + i * row_h
        bar_w = max(2.0, bar_max * group.accuracy)
        label = f"{CATEGORY_FA.get(group.name, group.name)} · {group.name}"
        parts.append(
            f'<text x="{label_w - 14}" y="{y + 20}" fill="#b9c4ba" font-size="13.5" '
            f'text-anchor="end">{html.escape(label)}</text>'
        )
        parts.append(
            f'<rect x="{label_w}" y="{y + 4}" width="{bar_max}" height="18" rx="9" fill="#1d2a23"/>'
        )
        parts.append(
            f'<rect x="{label_w}" y="{y + 4}" width="{bar_w:.1f}" '
            'height="18" rx="9" fill="#e8b34b"/>'
        )
        parts.append(
            f'<text x="{label_w + bar_max + 12}" y="{y + 19}" fill="#f2ead8" '
            f'font-size="13.5">{group.passed}/{group.total} · {group.accuracy:.0%}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


# --------------------------------------------------------------------------
# HTML report
# --------------------------------------------------------------------------

_CSS = """
:root{--ink:#0e1512;--surface:#16201b;--surface2:#1d2a23;--line:#2c3d34;
--text:#f2ead8;--muted:#b9c4ba;--saffron:#e8b34b;--teal:#2fbf9b;--clay:#e0654a}
*{box-sizing:border-box}
body{margin:0;background:var(--ink);color:var(--text);
font-family:Vazirmatn,Tahoma,system-ui,sans-serif;font-size:16px;line-height:1.9}
main{max-width:980px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:32px;line-height:1.4;margin:0 0 4px}
h2{font-size:21px;margin:40px 0 12px;color:var(--saffron)}
.sub{color:var(--muted);margin:0 0 20px}
.demo{border:1px solid var(--saffron);border-radius:14px;padding:12px 18px;
margin:0 0 24px;background:var(--surface)}
.stats{display:flex;flex-wrap:wrap;gap:16px}
.stat{background:var(--surface);border:1px solid var(--line);border-radius:14px;
padding:16px 20px;min-width:170px;flex:1}
.stat b{display:block;font-size:28px;line-height:1.3;font-variant-numeric:tabular-nums}
.stat span{color:var(--muted);font-size:14px}
table{width:100%;border-collapse:collapse;background:var(--surface);
border:1px solid var(--line);border-radius:14px;overflow:hidden}
th,td{padding:10px 14px;text-align:start;border-bottom:1px solid var(--line);
vertical-align:top;font-size:14.5px}
th{color:var(--saffron);font-weight:700}
tr:last-child td{border-bottom:none}
.pass{color:var(--teal);font-weight:700}
.fail{color:var(--clay);font-weight:700}
code{font-family:ui-monospace,Consolas,monospace;font-size:13px;direction:ltr;
unicode-bidi:embed}
.chart{background:var(--surface);border:1px solid var(--line);border-radius:14px;
padding:16px;overflow-x:auto}
footer{color:var(--muted);font-size:13.5px;margin-top:48px}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
"""


def render_html(report: RunReport) -> str:
    summary = summarize(report)
    esc = html.escape
    demo_banner = ""
    if report.is_demo:
        demo_banner = (
            '<p class="demo"><strong>DEMO — نتایج نمایشی:</strong> '
            "این گزارش با خط مبنای قانون‌محور (mock) ساخته شده است و نتیجه هیچ "
            "مدل واقعی نیست. / This report was produced by the rule-based mock "
            "baseline; it is not a real model result.</p>"
        )
    cost = (
        f"${summary.total_cost_usd:.4f}" if summary.total_cost_usd is not None else "—"
    )
    rows = "\n".join(
        "<tr>"
        f"<td><code>{esc(r.task_id)}</code></td>"
        f"<td>{esc(CATEGORY_FA.get(r.category, r.category))}</td>"
        f'<td class="{"pass" if r.passed else "fail"}">'
        f"{'درست' if r.passed else 'نادرست'}</td>"
        f"<td>{esc(r.expected)}</td>"
        f"<td>{esc(r.answer) if r.answer else esc(r.error or '')}</td>"
        f"<td>{r.latency_ms:.1f}</td>"
        "</tr>"
        for r in report.results
    )
    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FarsiEval — گزارش ارزیابی / Evaluation report</title>
<style>{_CSS}</style>
</head>
<body>
<main>
<h1>گزارش ارزیابی FarsiEval</h1>
<p class="sub">ارائه‌دهنده: <code>{esc(report.provider)}</code> ·
مدل: <code>{esc(report.model)}</code> ·
مجموعه داده: <code>{esc(report.dataset)}</code> ·
<span dir="ltr">{esc(report.started_at)}</span></p>
{demo_banner}
<section class="stats">
<div class="stat"><b>{summary.accuracy:.1%}</b>
<span>دقت کلی ({summary.passed} از {summary.total}) · Overall accuracy</span></div>
<div class="stat"><b>{summary.ci_low:.0%}–{summary.ci_high:.0%}</b>
<span>بازه اطمینان ۹۵٪ ویلسون · Wilson 95% CI</span></div>
<div class="stat"><b>{summary.mean_latency_ms:.1f} ms</b>
<span>میانگین تأخیر · p95: {summary.p95_latency_ms:.1f} ms</span></div>
<div class="stat"><b>{cost}</b>
<span>هزینه برآوردی · Estimated cost</span></div>
</section>
<h2>دقت به تفکیک دسته · Accuracy by category</h2>
<div class="chart">{category_chart_svg(summary, demo=report.is_demo)}</div>
<h2>جزئیات وظیفه‌ها · Task details</h2>
<table>
<thead><tr><th>شناسه</th><th>دسته</th><th>نتیجه</th>
<th>پاسخ مورد انتظار</th><th>پاسخ مدل</th><th>تأخیر (ms)</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
<footer>FarsiEval — ارزیابی فارسی‌محور مدل‌های زبانی. هر نتیجه از روی مجموعه
داده و پاسخ خام مدل قابل بازتولید است. / Every result is reproducible from
the dataset and the raw model answers.</footer>
</main>
</body>
</html>
"""


def write_html(report: RunReport, path: str | Path) -> Path:
    path = Path(path)
    path.write_text(render_html(report), encoding="utf-8")
    return path
