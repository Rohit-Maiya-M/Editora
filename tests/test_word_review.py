import unittest
from editora import review


class FakeModel:
    name = "loopback mock"

    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []

    def check_theme_words(self, title, words):
        self.calls.append((title, list(words)))
        if self.fail:
            raise RuntimeError("model is not running")
        return [
            {"word": w, "verdict": "off_theme" if w.upper() in {"SHEEP", "RABBIT"} else "on_theme",
             "reason": "Not a bird." if w.upper() in {"SHEEP", "RABBIT"} else "Fits the theme."}
            for w in words
        ]


class WordReviewTests(unittest.TestCase):
    def test_dictionary_exact_and_closed_compound(self):
        vocab = {"blue", "jay", "robin", "apple", "pear"}
        self.assertTrue(review.is_dictionary_word("ROBIN", vocab))
        self.assertTrue(review.is_dictionary_word("BLUEJAY", vocab))
        self.assertFalse(review.is_dictionary_word("FLATULCEW", vocab))
        self.assertFalse(review.is_dictionary_word("B1RD", vocab))

    def test_flags_nonword_and_off_theme_without_dropping_any_word(self):
        model = FakeModel()
        themes = [{"title": "Backyard Birds", "words": ["ROBIN", "SHEEP", "FLATULCEW"]}]
        result = review.review_puzzles(themes, model, word_check=lambda w, _v: w != "FLATULCEW")
        words = result["puzzles"][0]["words"]
        self.assertEqual([w["word"] for w in words], themes[0]["words"])
        self.assertEqual(result["warning_count"], 2)
        self.assertEqual(result["dictionary_unknown_count"], 1)
        self.assertEqual(result["off_theme_count"], 1)
        self.assertIn("not found in dictionary", words[2]["flags"])
        self.assertIn("model says off-theme", words[1]["flags"])
        self.assertEqual(model.calls, [("Backyard Birds", themes[0]["words"])])

    def test_model_failure_is_a_warning_and_words_remain(self):
        result = review.review_puzzles(
            [{"title": "Birds", "words": ["ROBIN", "SHEEP"]}],
            FakeModel(fail=True), word_check=lambda w, _v: True)
        self.assertEqual([w["word"] for w in result["puzzles"][0]["words"]], ["ROBIN", "SHEEP"])
        self.assertTrue(all("theme needs human review" in w["flags"] for w in result["warnings"]))
        self.assertEqual(result["model_unavailable_count"], 2)
        self.assertEqual(len(result["model_errors"]), 1)

    def test_dictionary_dependency_failure_is_explicit(self):
        original = review.dictionary_words
        try:
            review.dictionary_words = lambda: (_ for _ in ()).throw(RuntimeError("dictionary missing"))
            result = review.review_puzzles([{"title": "Birds", "words": ["ROBIN"]}], FakeModel(),
                                           word_check=lambda w, _v: True)
        finally:
            review.dictionary_words = original
        self.assertEqual(result["dictionary"], "unavailable")
        self.assertIn("dictionary missing", result["dictionary_error"])
        self.assertIn("dictionary check unavailable", result["warnings"][0]["flags"])

    def test_cmudict_has_common_english_words(self):
        vocab = review.dictionary_words()
        self.assertIn("robin", vocab)
        self.assertIn("sheep", vocab)
        self.assertFalse(review.is_dictionary_word("FLATULCEW", vocab))


if __name__ == "__main__":
    unittest.main()
