import unittest
from editora import backends


class SalvageTest(unittest.TestCase):
    def test_keeps_only_valid_puzzles_after_failed_tries(self):
        good = {"title": "Good", "words": ["APPLE", "PEAR", "PLUM", "FIG", "LIME", "MANGO", "GRAPE", "MELON"]}
        bad = {"title": "Bad", "words": ["BAKING SODA", "FLOUR", "SUGAR", "EGG", "MILK", "SALT", "YEAST", "BUTTER"]}
        b = backends.OpenAICompatBackend("http://127.0.0.1:9", "m")
        b._ask = lambda brief, hint: [dict(good), dict(bad)]
        out = b.generate_themes("x")
        self.assertEqual([t["title"] for t in out], ["Good"])
        self.assertEqual(out[0]["origin"], "model-generated, unreviewed")
        self.assertEqual(len(b.dropped), 1); self.assertIn("Bad", b.dropped[0])
        b._ask = lambda brief, hint: [dict(bad)]
        with self.assertRaises(backends.BackendUnavailable): b.generate_themes("x")


if __name__ == '__main__': unittest.main()
