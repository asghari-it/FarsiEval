import unittest

from farsi_eval.dataset import Scoring, Task
from farsi_eval.normalize import extract_numbers, normalize
from farsi_eval.scoring import score


def make_task(scoring_type, expected, choices=(), keep_zwnj=False, tolerance=0.0):
    return Task(
        id="t-1",
        category="reasoning",
        prompt="پرسش",
        scoring=Scoring(
            type=scoring_type, expected=expected, tolerance=tolerance, keep_zwnj=keep_zwnj
        ),
        choices=tuple(choices),
    )


class NormalizeTests(unittest.TestCase):
    def test_arabic_variants_unified(self):
        self.assertEqual(normalize("يك كتاب"), normalize("یک کتاب"))

    def test_persian_and_arabic_digits(self):
        self.assertEqual(normalize("۴۲ و ٤٢"), "42 و 42")

    def test_diacritics_and_tatweel_removed(self):
        self.assertEqual(normalize("کِتــاب"), "کتاب")

    def test_zwnj_default_equivalent_to_space(self):
        self.assertEqual(normalize("می‌شود"), normalize("می شود"))

    def test_zwnj_kept_when_requested(self):
        self.assertNotEqual(
            normalize("می‌شود", keep_zwnj=True), normalize("می شود", keep_zwnj=True)
        )

    def test_sentence_punctuation_removed_decimal_kept(self):
        self.assertEqual(normalize("پاسخ: 3.14 است."), "پاسخ 3.14 است")

    def test_extract_numbers(self):
        self.assertEqual(extract_numbers("از ۱٬۲۰۰ تا 3.5 و -۷"), [1200.0, 3.5, -7.0])
        self.assertEqual(extract_numbers("بدون عدد"), [])


class ScoringTests(unittest.TestCase):
    def test_exact_ignores_script_variants(self):
        task = make_task("exact", "یک کتاب")
        self.assertTrue(score(task, "يك كتاب").passed)
        self.assertFalse(score(task, "دو کتاب").passed)

    def test_exact_keep_zwnj(self):
        task = make_task("exact", "کتاب‌ها", keep_zwnj=True)
        self.assertTrue(score(task, "کتاب‌ها").passed)
        self.assertFalse(score(task, "کتاب ها").passed)

    def test_contains(self):
        task = make_task("contains", "امید")
        self.assertTrue(score(task, "امید به آینده زیباست").passed)
        self.assertFalse(score(task, "غم و اندوه").passed)

    def test_regex_structure(self):
        task = make_task("regex", r"^\{.*\}$")
        self.assertTrue(score(task, '{"a": 1}').passed)
        self.assertFalse(score(task, "متن ساده").passed)

    def test_numeric_tolerance_and_persian_digits(self):
        task = make_task("numeric", "0.5", tolerance=0.01)
        self.assertTrue(score(task, "۰٫۵").passed)
        self.assertTrue(score(task, "پاسخ 0.505 است").passed)
        self.assertFalse(score(task, "0.7").passed)
        self.assertFalse(score(task, "نمی‌دانم").passed)

    def test_numeric_uses_final_number(self):
        task = make_task("numeric", "42")
        self.assertTrue(score(task, "از 40 شروع می‌کنیم و به 42 می‌رسیم").passed)

    def test_multiple_choice_text_and_labels(self):
        task = make_task(
            "multiple_choice", "دلیر", choices=["ترسو", "دلیر", "خسته", "ساکت"]
        )
        self.assertTrue(score(task, "دلیر").passed)
        self.assertTrue(score(task, "گزینهٔ ب").passed)
        self.assertTrue(score(task, "B").passed)
        self.assertFalse(score(task, "الف").passed)
        self.assertFalse(score(task, "ترسو").passed)

    def test_multiple_choice_listing_all_choices_fails(self):
        task = make_task(
            "multiple_choice", "دلیر", choices=["ترسو", "دلیر", "خسته", "ساکت"]
        )
        self.assertFalse(score(task, "ترسو، دلیر، خسته، ساکت").passed)


if __name__ == "__main__":
    unittest.main()
