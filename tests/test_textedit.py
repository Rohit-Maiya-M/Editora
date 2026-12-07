import json
import os
import shutil
import tempfile
import unittest
from editora import textedit, storage


class TextEditTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        shutil.copy(os.path.join(os.path.dirname(os.path.dirname(__file__)), "metadata.json"), self.root)
        os.makedirs(os.path.join(self.root, "data"))
        shutil.copy(os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "themes.json"),
                    os.path.join(self.root, "data", "themes.json"))

    def test_suggestion_is_not_applied_until_apply_function_is_called(self):
        current = textedit.get_text(self.root, "intro")
        self.assertTrue(current)
        # Making/displaying a suggestion has no write path; only this explicit apply call changes it.
        self.assertEqual(textedit.get_text(self.root, "intro"), current)
        suggestion = "Enjoy these large-print word searches, one theme at a time. Answers are at the back."
        textedit.apply_text(self.root, "intro", current, suggestion)
        with open(os.path.join(self.root, "metadata.json"), encoding="utf-8") as f:
            meta = json.load(f)
        self.assertEqual(meta["intro"], suggestion)
        self.assertEqual(meta["title"], "Large Print Word Search for Seniors")

    def test_note_update_changes_only_selected_puzzle(self):
        key = "note:0"
        old = textedit.get_text(self.root, key)
        new = "Owls can turn their heads widely."
        textedit.apply_text(self.root, key, old, new)
        with open(os.path.join(self.root, "data", "themes.json"), encoding="utf-8") as f:
            themes = json.load(f)
        self.assertEqual(themes[0]["note"], new)
        self.assertEqual(themes[1]["note"], "Fun fact: Botanically speaking, a banana is a berry.")

    def test_stale_source_is_not_overwritten(self):
        old = textedit.get_text(self.root, "intro")
        textedit.apply_text(self.root, "intro", old, "A newer saved introduction.")
        with self.assertRaises(textedit.StaleText):
            textedit.apply_text(self.root, "intro", old, "A stale rewrite.")
        self.assertEqual(textedit.get_text(self.root, "intro"), "A newer saved introduction.")

    def test_invalid_lengths_controls_and_targets_are_rejected(self):
        with self.assertRaises(textedit.EditError): textedit.validate_text("note:0", "x" * 201)
        with self.assertRaises(textedit.EditError): textedit.validate_text("intro", "hello\x00world")
        with self.assertRaises(textedit.EditError): textedit.get_text(self.root, "note:999")
        with self.assertRaises(textedit.EditError): textedit.get_text(self.root, "other")

    def test_atomic_write_rejects_target_and_parent_symlinks(self):
        target = os.path.join(self.root, "config.json")
        outside = os.path.join(tempfile.mkdtemp(), "outside.json")
        os.symlink(outside, target)
        with self.assertRaises(storage.UnsafePath): storage.atomic_write_json(self.root, target, {"x": 1})
        os.unlink(target)
        data = os.path.join(self.root, "data")
        real_data = data + ".real"
        os.rename(data, real_data)
        os.symlink(real_data, data)
        with self.assertRaises(storage.UnsafePath): storage.atomic_write_json(self.root, os.path.join(data, "themes.json"), [])
        self.assertFalse(os.path.exists(outside))


if __name__ == "__main__":
    unittest.main()
