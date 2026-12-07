import json, os, shutil, tempfile, unittest
from editora import agent, build

SRC = build.ROOT
def write_text(path, text):
    with open(path, "w") as f: f.write(text)

def read_json(path):
    with open(path) as f: return json.load(f)

def project():
    d = tempfile.mkdtemp(); p = os.path.join(d, "p")
    shutil.copytree(SRC, p, ignore=shutil.ignore_patterns("output*", "proof", "__pycache__", "*.zip", "tests")); return p

class T(unittest.TestCase):
    def test_corrupt_config_gives_readable_error_and_recovers(self):
        p = project(); write_text(os.path.join(p, "config.json"), "{bad json")
        out = tempfile.mkdtemp()
        with self.assertRaises(Exception): agent.run_all(out, root=p)
        st = read_json(os.path.join(out, "state.json"))
        msg = " ".join(st["blocking"]); self.assertIn("not valid JSON", msg); self.assertIn("Fix or delete", msg)
        self.assertEqual(st["stages"]["load_config"]["status"], "failed")
        write_text(os.path.join(p, "config.json"), '{"author":"","title":"","subtitle":""}')
        r = agent.run_all(out, root=p)  # same output folder: state is reset, run completes
        self.assertEqual(r.state["stages"]["check"]["verdict"], "needs your input"); self.assertNotIn("load_config", [k for k, v in r.state["stages"].items() if v["status"] == "failed"])
    def test_missing_and_corrupt_themes(self):
        p = project(); os.remove(os.path.join(p, "data", "themes.json"))
        with self.assertRaises(Exception): agent.run_all(tempfile.mkdtemp(), root=p)
        write_text(os.path.join(p, "data", "themes.json"), "[oops")
        out = tempfile.mkdtemp()
        with self.assertRaises(Exception): agent.run_all(out, root=p)
        self.assertIn("themes.json is not valid JSON", " ".join(read_json(os.path.join(out, "state.json"))["blocking"]))
    def test_invalid_puzzles_block_with_reason(self):
        p = project(); write_text(os.path.join(p, "data", "themes.json"), json.dumps([{"title": "X", "words": ["A"]}]))
        out = tempfile.mkdtemp()
        with self.assertRaises(ValueError): agent.run_all(out, root=p)
        self.assertIn("needs 8 to 14 words", " ".join(read_json(os.path.join(out, "state.json"))["blocking"]))
    def test_author_set_clears_needs_input(self):
        p = project(); write_text(os.path.join(p, "config.json"), '{"author":"A. Writer","title":"","subtitle":""}')
        r = agent.run_all(tempfile.mkdtemp(), root=p)
        self.assertNotEqual(r.state["stages"]["check"]["verdict"], "needs your input")
if __name__ == "__main__": unittest.main()
