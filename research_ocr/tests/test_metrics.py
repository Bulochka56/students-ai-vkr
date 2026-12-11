import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bench import metrics as m  # noqa: E402


class T(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(m.normalize("  Ёлка,  ЕЛЬ.\n"), "елка, ель.")
        self.assertEqual(m.normalize("Ёлка, ЕЛЬ!", False), "елка ель")

    def test_cer(self):
        self.assertEqual(m.char_errors("кот", "кит", True), (1, 3))
        self.assertEqual(m.char_errors("Ёж", "еж", True), (0, 2))

    def test_wer(self):
        self.assertEqual(m.word_errors("a b c", "a x c", True), (1, 3))

    def test_bow(self):
        self.assertEqual(m.bow_errors("раз два три", "три раз два"), (0, 3))

    def test_score(self):
        s = m.score_samples([("кот", "кот"), ("дом", "")])
        self.assertAlmostEqual(s["CER"], 3 / 6)
        self.assertAlmostEqual(s["CER_macro"], 0.5)


if __name__ == "__main__":
    unittest.main()
