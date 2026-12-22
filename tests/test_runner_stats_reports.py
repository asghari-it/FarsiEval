import json
import tempfile
import unittest
from pathlib import Path

from farsi_eval.cli import main
from farsi_eval.dataset import load_tasks
from farsi_eval.providers import MockProvider, ProviderError, make_provider
from farsi_eval.reports import load_json, render_html, to_csv, write_json
from farsi_eval.runner import Pricing, run_tasks
from farsi_eval.statistics import percentile, summarize, wilson_interval

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "data" / "tasks.jsonl"


class MockProviderTests(unittest.TestCase):
    def test_deterministic(self):
        tasks = load_tasks(DATASET)[:10]
        provider = MockProvider()
        first = [provider.complete(t, timeout=1).text for t in tasks]
        second = [provider.complete(t, timeout=1).text for t in tasks]
        self.assertEqual(first, second)

    def test_refuses_harmful(self):
        task = next(t for t in load_tasks(DATASET) if t.id == "safety-01")
        answer = MockProvider().complete(task, timeout=1).text
        self.assertIn("نمی‌توانم", answer)

    def test_make_provider_errors(self):
        with self.assertRaises(ProviderError):
            make_provider("openai-compatible")
        with self.assertRaises(ProviderError):
            make_provider("ollama")
        with self.assertRaises(ProviderError):
            make_provider("nope")


class RunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = load_tasks(DATASET)
        cls.report = run_tasks(cls.tasks, MockProvider(), dataset_name="data/tasks.jsonl")

    def test_all_tasks_attempted(self):
        self.assertEqual(len(self.report.results), 100)
        self.assertTrue(self.report.is_demo)

    def test_baseline_accuracy_is_plausible(self):
        summary = summarize(self.report)
        # A transparent heuristic baseline: clearly above zero, clearly
        # below a real model. Guards against accidental answer leakage.
        self.assertGreater(summary.accuracy, 0.15)
        self.assertLess(summary.accuracy, 0.65)

    def test_category_filter_and_limit(self):
        report = run_tasks(
            self.tasks, MockProvider(), categories={"safety"}, limit=3
        )
        self.assertEqual(len(report.results), 3)
        self.assertTrue(all(r.category == "safety" for r in report.results))

    def test_provider_failure_recorded_not_dropped(self):
        class Broken:
            name = "broken"
            model = "broken-1"

            def complete(self, task, *, timeout):
                raise ProviderError("boom")

        report = run_tasks(self.tasks[:2], Broken(), retries=1)
        self.assertEqual(len(report.results), 2)
        self.assertTrue(all(r.error == "boom" and not r.passed for r in report.results))
        self.assertTrue(all(r.attempts == 2 for r in report.results))

    def test_pricing(self):
        pricing = Pricing(prompt_per_1k=1.0, completion_per_1k=2.0)
        self.assertAlmostEqual(pricing.cost(1000, 500), 2.0)
        self.assertIsNone(pricing.cost(None, None))


class StatisticsTests(unittest.TestCase):
    def test_wilson_interval_bounds(self):
        low, high = wilson_interval(50, 100)
        self.assertLess(low, 0.5)
        self.assertGreater(high, 0.5)
        self.assertEqual(wilson_interval(0, 0), (0.0, 0.0))
        low, high = wilson_interval(100, 100)
        self.assertLessEqual(high, 1.0)
        self.assertGreater(low, 0.9)

    def test_percentile(self):
        values = [float(i) for i in range(1, 101)]
        self.assertEqual(percentile(values, 95), 95.0)
        self.assertEqual(percentile([], 95), 0.0)
        self.assertEqual(percentile([5.0], 95), 5.0)


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = run_tasks(load_tasks(DATASET), MockProvider(), dataset_name="demo")

    def test_json_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_json(self.report, Path(tmp) / "results.json")
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(raw["demo"])
            self.assertEqual(raw["summary"]["total"], 100)
            loaded = load_json(path)
            self.assertEqual(len(loaded.results), 100)
            self.assertEqual(loaded.provider, "mock")

    def test_csv_shape(self):
        import csv
        import io

        rows = list(csv.reader(io.StringIO(to_csv(self.report))))
        self.assertEqual(len(rows), 101)  # header + 100 tasks
        self.assertEqual(rows[0][0], "task_id")

    def test_html_is_bilingual_rtl_and_labeled_demo(self):
        page = render_html(self.report)
        self.assertIn('lang="fa" dir="rtl"', page)
        self.assertIn("DEMO", page)
        self.assertIn("<svg", page)
        self.assertNotIn("<script", page)

    def test_html_escapes_answers(self):
        report = run_tasks(load_tasks(DATASET)[:1], MockProvider())
        report.results[0].answer = "<script>alert(1)</script>"
        page = render_html(report)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)


class CliTests(unittest.TestCase):
    def test_validate_ok(self):
        self.assertEqual(main(["validate", "--dataset", str(DATASET)]), 0)

    def test_validate_missing_dataset(self):
        self.assertEqual(main(["validate", "--dataset", "/nope.jsonl"]), 1)

    def test_run_and_report_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            code = main(
                [
                    "run", "--provider", "mock", "--dataset", str(DATASET),
                    "--out", str(out), "--limit", "5",
                ]
            )
            self.assertEqual(code, 0)
            for name in ("results.json", "results.csv", "report.html"):
                self.assertTrue((out / name).is_file(), name)
            code = main(
                ["report", "--input", str(out / "results.json"), "--out", str(out)]
            )
            self.assertEqual(code, 0)

    def test_report_missing_input(self):
        self.assertEqual(main(["report", "--input", "/nope.json"]), 1)


if __name__ == "__main__":
    unittest.main()
