import json, os, tempfile, threading, unittest, http.server, functools
from editora import verify, agent, netguard
PF = lambda u: netguard.fetch(u, allow_private=True)

PAGE = "<html><script>x</script><body><p>Octopuses have <b>three hearts</b>, a biologist said.</p></body></html>"
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/ok": b = PAGE.encode(); self.send_response(200)
        else: b = b"no"; self.send_response(404)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass

class T(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.srv = http.server.HTTPServer(("127.0.0.1", 0), H); c.port = c.srv.server_port
        c.thread = threading.Thread(target=c.srv.serve_forever, daemon=True); c.thread.start()
    @classmethod
    def tearDownClass(c):
        c.srv.shutdown(); c.thread.join(timeout=5); c.srv.server_close()
    def u(self, p): return f"http://127.0.0.1:{self.port}{p}"
    def test_found_notfound_failed(self):
        self.assertEqual(verify.check_quote(self.u("/ok"), "octopuses have three hearts", PF)["status"], "found")
        self.assertEqual(verify.check_quote(self.u("/ok"), "octopuses have four hearts", PF)["status"], "not_found")
        self.assertEqual(verify.check_quote(self.u("/missing"), "x", PF)["status"], "fetch_failed")
    def test_agent_live_stage_flags_missing_quote(self):
        with open(os.path.join(agent.build.ROOT, "data", "themes.json")) as f:
            th = json.load(f)
        th = [dict(t) for t in th]
        # point the first fact at the fixture, with a quote that is not on it
        i = next(i for i, t in enumerate(th) if t.get("source"))
        th[i]["source"] = self.u("/ok"); th[i]["evidence"] = "this sentence is not on the page"
        r = verify.verify_all(th, PF)
        self.assertEqual(r[0]["status"], "not_found")
        class B:
            name = "fixture"
            def load_themes(s): return th
        d = tempfile.mkdtemp()
        def fetch(url):
            return PAGE if url.endswith("/ok") else "<p>" + " ".join(t["evidence"] for t in th if t.get("source") == url) + "</p>"
        run = agent.run_all(d, backend=B(), fetch=fetch, live_verify=True)
        self.assertEqual(run.state["stages"]["quote_check"]["verdict"], "quotes missing")
        self.assertTrue(any("quote(s) not found" in b for b in run.state["blocking"]))
    def test_default_run_skips_live(self):
        run = agent.run_all(tempfile.mkdtemp())
        self.assertEqual(run.state["stages"]["quote_check"]["verdict"], "not run")
if __name__ == "__main__": unittest.main()
