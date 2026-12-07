from editora import backends
import gc, json, os, sys, tempfile, unittest, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from editora import wordsearch, build, check

class T(unittest.TestCase):
    def test_every_word_findable_and_deterministic(self):
        with open(os.path.join(build.ROOT, "data", "themes.json")) as f:
            themes = json.load(f)
        for i, t in enumerate(themes, 1):
            g, _ = wordsearch.generate(t["words"], 13, seed=1000 + i)
            g2, _ = wordsearch.generate(t["words"], 13, seed=1000 + i)
            self.assertEqual(g, g2)
            for w in t["words"]:
                self.assertGreaterEqual(wordsearch.count_occurrences(g, w), 1, (t["title"], w))
    def test_build_and_check(self):
        d = tempfile.mkdtemp(); build.main(d)
        res = check.run(os.path.join(d, "interior.pdf"), os.path.join(d, "cover_fullwrap.pdf"), os.path.join(build.ROOT, "metadata.json"))
        fails = [m for s, m in res if s == "FAIL"]
        self.assertEqual(fails, [])
        self.assertTrue(any(s == "NEEDS_INPUT" and "author" in m for s, m in res))
    def test_checker_catches_bad_pdf(self):
        from reportlab.pdfgen import canvas
        p = os.path.join(tempfile.mkdtemp(), "bad.pdf"); c = canvas.Canvas(p, pagesize=(432, 648))
        for _ in range(5): c.drawString(50, 50, "x"); c.showPage()
        c.save()
        msgs = [(s, m) for s, m in check.check_interior(p)]
        self.assertTrue(any(s == "FAIL" and "page count" in m for s, m in msgs))
        self.assertTrue(any(s == "FAIL" and "8.5x11" in m for s, m in msgs))
        self.assertTrue(any(s == "FAIL" and "font" in m for s, m in msgs))
    def test_meta_catches_long_title(self):
        r = check.check_meta({"title": "T" * 200, "description": "d"})
        self.assertEqual(r[0][0], "FAIL")

class TAgent(unittest.TestCase):
    def test_full_run_and_live_refused(self):
        from editora import agent
        d = tempfile.mkdtemp(); r = agent.run_all(d)
        self.assertEqual(r.state["stages"]["publish_live"]["verdict"], "unavailable in this build")
        self.assertEqual(r.state["stages"]["check"]["verdict"], "needs your input")
        self.assertEqual(r.state["stages"]["research"]["verdict"], "stored evidence, weak")
        self.assertTrue(os.path.exists(os.path.join(d, "interior.pdf")))
        self.assertTrue(any("hypothesis" in b for b in r.state["blocking"]))
    def test_runtime_json_paths_close_files_without_warnings(self):
        from editora import agent, leads, research, rights
        from editora.joblog import Run
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out")
            cache = os.path.join(d, "cache")
            with warnings.catch_warnings(record=True) as seen:
                warnings.simplefilter("always", ResourceWarning)
                agent.run_all(out, live_verify=True, fetch=lambda _url: "")
                self.assertTrue(os.path.exists(os.path.join(out, "quote_check.json")))
                reloaded = Run(out)
                self.assertTrue(reloaded.stage_log("research"))
                research.shortlist()
                rights.sheet()
                fetch = lambda _url: '{"numFound": 0, "docs": []}'
                leads.search("resource warning", cache, fetch=fetch, now=lambda: 1.0)
                leads.search("resource warning", cache, fetch=fetch, now=lambda: 1.0)
                gc.collect()
            leaks = [str(w.message) for w in seen if issubclass(w.category, ResourceWarning)]
            self.assertEqual(leaks, [])
    def test_retry_then_ok_and_exhaust(self):
        from editora import agent
        from editora.joblog import Run
        run = Run(tempfile.mkdtemp()); n = {"c": 0}
        def flaky(a):
            n["c"] += 1
            if a < 2: raise agent.Recoverable("seed bad")
            return "fine"
        self.assertEqual(agent.run_stage(run, "s", flaky), "fine"); self.assertEqual(n["c"], 3)
        def always(a): raise agent.Recoverable("x")
        with self.assertRaises(RuntimeError): agent.run_stage(run, "t", always)
        self.assertEqual(run.state["stages"]["t"]["status"], "failed")
    def test_unknown_error_not_retried(self):
        from editora import agent
        from editora.joblog import Run
        run = Run(tempfile.mkdtemp()); n = {"c": 0}
        def bad(a): n["c"] += 1; raise ValueError("boom")
        with self.assertRaises(ValueError): agent.run_stage(run, "u", bad)
        self.assertEqual(n["c"], 1)
    def test_no_second_book_after_submitted(self):
        from editora.joblog import Run
        from editora.publish import ManualHandoff, NotPermitted
        r = Run(tempfile.mkdtemp()); r.state["submitted"] = True
        with self.assertRaises(NotPermitted): ManualHandoff(r).prepare({}, r.dir)
    def test_lint_finds_stock_phrases(self):
        from editora import lint
        names = {h[0] for h in lint.lint("Let's delve in. It's not just a book, but a journey \u2014 enjoy")}
        self.assertTrue({"stock word", "contrast staging", "emdash"} <= names)

class TBackend(unittest.TestCase):
    def test_validate_rejects_bad(self):
        errs, _ = backends.validate_themes([{"title": "X", "words": ["A"]}])
        self.assertTrue(errs)
if __name__ == "__main__": unittest.main()
