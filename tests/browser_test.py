"""Real browser click test via Chrome DevTools Protocol. Local UI only. Saves screenshots to proof/.
Run: python3 tests/browser_test.py   (uses a temp copy of the project so the real config/data are untouched)"""
import base64, json, os, shutil, subprocess, sys, tempfile, time, urllib.request
import websocket
SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROOF = os.path.join(SRC, "proof"); os.makedirs(PROOF, exist_ok=True)
tmp = tempfile.mkdtemp(); work = os.path.join(tmp, "proj")
shutil.copytree(SRC, work, ignore=shutil.ignore_patterns("output*", "proof", "__pycache__", "*.zip"))
seed = os.path.join(SRC, "tests", "seed_evidence.json")
if os.path.exists(seed): shutil.copy(seed, os.path.join(work, "data", "ingested_evidence.json"))
env = dict(os.environ, EDITORA_OUT=os.path.join(tmp, "out"), EDITORA_OFFLINE_TEST="1")
ui = subprocess.Popen([sys.executable, "-m", "editora.ui", "8791"], cwd=work, env=env, stdout=subprocess.DEVNULL)
ch = subprocess.Popen(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--remote-debugging-port=9333", "--remote-allow-origins=http://127.0.0.1:9333", "--window-size=1200,1400", f"--user-data-dir={tmp}/chrome", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(3)
with urllib.request.urlopen("http://127.0.0.1:9333/json") as response:
    tabs = json.load(response)
ws = websocket.create_connection([t for t in tabs if t["type"] == "page"][0]["webSocketDebuggerUrl"])
_id = [0]
def cdp(m, **p):
    _id[0] += 1; ws.send(json.dumps({"id": _id[0], "method": m, "params": p}))
    while True:
        r = json.loads(ws.recv())
        if r.get("id") == _id[0]: return r.get("result", {})
def js(e): return cdp("Runtime.evaluate", expression=e, returnByValue=True).get("result", {}).get("value")
def go(u): cdp("Page.navigate", url=u); time.sleep(1.5)
def shot(n):
    image = base64.b64decode(cdp("Page.captureScreenshot", format="png")["data"])
    with open(os.path.join(PROOF, n), "wb") as f: f.write(image)
def read_json(path):
    with open(path, encoding="utf-8") as f: return json.load(f)
def wait(c, t=60):
    for _ in range(t * 2):
        if js(c): return True
        time.sleep(.5)
    return False
results = []
import threading, http.server
E2E_MODEL = "mock-local"
class _M(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        system = req["messages"][0]["content"]
        if "strict word-list reviewer" in system:
            prompt = json.loads(req["messages"][-1]["content"])
            content = json.dumps({"words": [{"word": w, "verdict": "on_theme", "reason": "Fits this mock theme."} for w in prompt["words"]]})
        elif "plain-language edit" in system:
            content = json.dumps({"suggestion": "Enjoy these large-print puzzles, one theme at a time. Find the answers at the back."})
        else:
            pz = [{"title": "Sea Life Test", "words": ["whale", "shark", "crab", "squid", "otter", "seal", "eel", "coral"]}, {"title": "Kitchen Test", "words": ["spoon", "knife", "plate", "bowl", "whisk", "pan", "pot", "fork"]}]
            content = json.dumps({"puzzles": pz})
        o = json.dumps({"choices": [{"message": {"content": content}}]}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(o))); self.end_headers(); self.wfile.write(o)
    def log_message(self, *a): pass
_srv = http.server.HTTPServer(("127.0.0.1", 0), _M)
_server_thread = threading.Thread(target=_srv.serve_forever, daemon=True); _server_thread.start()
E2E_EP = f"http://127.0.0.1:{_srv.server_port}"
def check(name, ok): results.append((name, bool(ok))); print(("PASS " if ok else "FAIL ") + name)
try:
    cdp("Page.enable"); B = "http://127.0.0.1:8791"
    go(B); check("overview shows no-run state", js("!!document.getElementById('norun')"))
    check("banner says unavailable in this build", "unavailable in this build" in js("document.body.innerText"))
    js("document.getElementById('runbtn').click()"); time.sleep(1); check("run completes and shows stages table", wait("!!document.getElementById('stages')"))
    txt = js("document.body.innerText"); check("author shows needs input, not ready", "needs your input" in txt and "author name not set" in txt)
    check("no 'not permitted' wording", "not permitted" not in txt.lower())
    check("stage log expands", js("document.querySelectorAll('#stages details').length") >= 8)
    shot("ui_needs_input.png")
    js("document.getElementById('author').value='Test Author'; document.getElementById('savecfg').click()"); time.sleep(1.5)
    check("details saved message", "Saved" in js("document.body.innerText"))
    js("document.getElementById('runbtn').click()"); time.sleep(1); wait("!!document.getElementById('stages')"); time.sleep(1)
    txt = js("document.body.innerText"); check("after author set, check no longer needs input", "author name not set" not in txt)
    shot("ui_after_author.png")
    go(B + "/research"); t = js("document.body.innerText"); check("research page shows tiers and caveats", "Tier C" in t.replace("tier C", "Tier C") and "Caveats" in t)
    check("blog numbers labelled unverified", "As reported by the blog, unverified" in t and "Unverified leads" in t)
    shot("ui_research.png")
    js("document.getElementById('iurl').value='http://169.254.169.254/latest/'; document.getElementById('iclaim').value='c'; document.getElementById('iquote').value='q'; document.getElementById('addev').click()"); time.sleep(2)
    t = js("document.body.innerText"); check("private URL ingest refused with readable reason", "non-public" in t and "fetch_failed" in t)
    check("failed evidence row shown, not as found", js("document.querySelectorAll('#evtable tr').length") >= 2 and "fetch_failed" in js("document.getElementById('evtable').innerText"))
    check("evidence summary says not proof of sales", "does not raise the strength rating" in js("document.getElementById('evsum').innerText"))
    shot("ui_ingest_refused.png")
    js("document.getElementById('leadq').value='large print word search'; document.getElementById('leadbtn').click()"); time.sleep(5)
    t = js("document.body.innerText")
    check("catalog lookup shows leads labelled not sales (or a readable failure)", ("Not sales" in t and "catalog entries match" in t) or "Lookup failed" in t)
    check("lead table present when lookup worked", ("Lookup failed" in t) or js("!!document.getElementById('leadtable')"))
    js("window.scrollTo(0, document.getElementById('leadform').getBoundingClientRect().top + window.scrollY - 40)"); time.sleep(.5)
    shot("ui_catalog_leads.png")
    go(B + "/generate"); check("create page loads with model settings", js("!!document.getElementById('endpoint')"))
    js(f"document.getElementById('endpoint').value={json.dumps(E2E_EP)}; document.getElementById('model').value={json.dumps(E2E_MODEL)}; document.getElementById('savegen').click()"); time.sleep(1.5)
    check("model address saved, nothing sent yet", "Nothing was sent" in js("document.body.innerText"))
    js("document.getElementById('testgen').click()"); time.sleep(1.5); mt = js("document.getElementById('msg').innerText"); check("test connection reports a readable result", "No brief was sent" in mt or "Cannot reach" in mt)
    js("document.getElementById('genbtn').click()"); time.sleep(1); check("candidates appear from the model", wait("!!document.getElementById('candtable')", 110))
    t = js("document.body.innerText"); check("candidates labelled model-generated, unreviewed", "Model-generated, unreviewed" in t and "brief was sent only to" in t)
    check("dictionary/theme review is visible", "Word-review warnings" in t and "no word was removed" in t)
    shot("ui_create_candidates.png")
    go(B + "/edit")
    check("editing page explains human approval", "Apply this suggestion" in js("document.body.innerText"))
    original_intro = read_json(os.path.join(work, "metadata.json"))["intro"]
    js("document.getElementById('edittext').value='A very helpful book with all the puzzle answers at the back.'; document.getElementById('suggestedit').click()")
    check("rewrite appears as a suggestion", wait("!!document.getElementById('edit-suggestion')", 30) and "not applied" in js("document.body.innerText").lower())
    check("suggestion did not change saved book text", read_json(os.path.join(work, "metadata.json"))["intro"] == original_intro)
    js("document.getElementById('applyedit').click()"); time.sleep(1.5)
    check("explicit Apply changes the selected text", read_json(os.path.join(work, "metadata.json"))["intro"].startswith("Enjoy these large-print puzzles"))
    go(B + "/generate")
    js("document.querySelectorAll('input[name=pick]').forEach(function(c){c.checked=true})"); js("document.getElementById('acceptbtn').click()"); time.sleep(1.5); check("accept adds puzzles and keeps a backup", "Added" in js("document.body.innerText") and ".bak" in js("document.body.innerText"))
    go(B + "/puzzles"); check("accepted puzzles appear in the puzzle list", "origin" in js("document.getElementById('themes').value"))
    go(B); js("document.getElementById('runbtn').click()"); time.sleep(1); check("run after accepting completes", wait("!!document.getElementById('stages')", 90)); shot("ui_after_create_run.png")
    go(B + "/puzzles"); js("document.getElementById('themes').value='[{\"title\":\"X\",\"words\":[\"A\"]}]'; document.getElementById('savepz').click()"); time.sleep(1.5)
    m = js("document.getElementById('msg') && document.getElementById('msg').innerText"); check("invalid puzzle JSON is rejected with a readable message", m and m.startswith("Not saved"))
    print("   msg:", m)
    js("document.getElementById('themes').value='not json'; document.getElementById('savepz').click()"); time.sleep(1.5)
    m2 = js("document.getElementById('msg').innerText"); check("non-JSON rejected", m2.startswith("Not saved"))
    shot("ui_puzzle_error.png")
finally:
    ws.close()
    _srv.shutdown(); _server_thread.join(timeout=5); _srv.server_close()
    ch.terminate(); ui.terminate(); ch.wait(timeout=5); ui.wait(timeout=5)
    shutil.rmtree(tmp, ignore_errors=True)
bad = [n for n, ok in results if not ok]; print("RESULT:", "FAIL " + str(bad) if bad else "all passed"); sys.exit(1 if bad else 0)
