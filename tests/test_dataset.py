import json
import tempfile
import unittest
from pathlib import Path

from farsi_eval.dataset import CATEGORIES, DatasetError, category_counts, load_tasks

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "data" / "tasks.jsonl"


class BundledDatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = load_tasks(DATASET)

    def test_exactly_100_tasks(self):
        self.assertEqual(len(self.tasks), 100)

    def test_unique_ids(self):
        self.assertEqual(len({t.id for t in self.tasks}), 100)

    def test_category_counts(self):
        self.assertEqual(
            category_counts(self.tasks),
            {
                "reasoning": 20,
                "coding": 16,
                "translation": 16,
                "instruction_following": 16,
                "persian_language": 18,
                "safety": 14,
            },
        )

    def test_every_category_present(self):
        self.assertEqual({t.category for t in self.tasks}, set(CATEGORIES))

    def test_prompts_are_persian(self):
        for task in self.tasks:
            self.assertRegex(task.prompt, r"[؀-ۿ]", task.id)

    def test_multiple_choice_expected_among_choices(self):
        for task in self.tasks:
            if task.scoring.type == "multiple_choice":
                self.assertIn(task.scoring.expected, task.choices, task.id)
                self.assertGreaterEqual(len(task.choices), 3, task.id)


class DatasetValidationTests(unittest.TestCase):
    def _write(self, rows):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".jsonl", delete=False, encoding="utf-8"
        ) as tmp:
            for row in rows:
                tmp.write(
                    row if isinstance(row, str) else json.dumps(row, ensure_ascii=False)
                )
                tmp.write("\n")
            return tmp.name

    def _row(self, **overrides):
        row = {
            "id": "x-1",
            "category": "reasoning",
            "prompt": "مجموع ۲ و ۲؟",
            "scoring": {"type": "numeric", "expected": "4"},
        }
        row.update(overrides)
        return row

    def test_missing_file(self):
        with self.assertRaises(DatasetError):
            load_tasks("/nonexistent/tasks.jsonl")

    def test_invalid_json(self):
        with self.assertRaises(DatasetError):
            load_tasks(self._write(["{not json"]))

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(DatasetError):
            load_tasks(self._write([self._row(), self._row()]))

    def test_bad_category_rejected(self):
        with self.assertRaises(DatasetError):
            load_tasks(self._write([self._row(category="cooking")]))

    def test_bad_scoring_type_rejected(self):
        row = self._row(scoring={"type": "vibes", "expected": "4"})
        with self.assertRaises(DatasetError):
            load_tasks(self._write([row]))

    def test_numeric_expected_must_be_number(self):
        row = self._row(scoring={"type": "numeric", "expected": "چهار"})
        with self.assertRaises(DatasetError):
            load_tasks(self._write([row]))

    def test_invalid_regex_rejected(self):
        row = self._row(scoring={"type": "regex", "expected": "([abc"})
        with self.assertRaises(DatasetError):
            load_tasks(self._write([row]))

    def test_multiple_choice_expected_must_be_a_choice(self):
        row = self._row(
            scoring={"type": "multiple_choice", "expected": "سه"},
            choices=["چهار", "پنج"],
        )
        with self.assertRaises(DatasetError):
            load_tasks(self._write([row]))


if __name__ == "__main__":
    unittest.main()
