"""Loopback server security: traversal, cross-origin POST, bad Host, HTML escaping."""
import json, os, shutil, subprocess, sys, tempfile, time, urllib.request, urllib.error, http.client
SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(); work = os.path.join(tmp, "p")
shutil.copytree(SRC, work, ignore=shutil.ignore_patterns("output*", "proof", "__pycache__", "*.zip"))
with open(os.path.join(tmp, "secret.txt"), "w") as f: f.write("S")
srv = subprocess.Popen([sys.executable, "-m", "editora.ui", "8792"], cwd=work, env=dict(os.environ, EDITORA_OUT=os.path.join(tmp, "out")), stdout=subprocess.DEVNULL)
time.sleep(1.5); res = []
def req(method, path, body=None, headers=None):
    h = {"Content-Type": "application/x-www-form-urlencoded"}; h.update(headers or {})
    c = http.client.HTTPConnection("127.0.0.1", 8792)
    try:
        c.request(method, path, body, h); r = c.getresponse(); return r.status, r.read().decode(errors="replace")
    finally:
        c.close()
def t(n, ok): res.append(ok); print(("PASS " if ok else "FAIL ") + n)
try:
    for p in ["/f/../../secret.txt", "/f/..%2f..%2fsecret.txt", "/f/%2e%2e/%2e%2e/secret.txt", "/f/state.json%00.pdf", "/f/config.json"]:
        t("traversal blocked " + p, req("GET", p)[0] == 404)
    t("cross-origin POST refused", req("POST", "/config", "author=x", {"Origin": "http://evil.example"})[0] == 403)
    t("POST without origin refused", req("POST", "/run", "")[0] == 403)
    t("bad Host refused", req("GET", "/", headers={"Host": "evil.example"})[0] == 403)
    o = {"Origin": "http://127.0.0.1:8792"}
    st, body = req("POST", "/config", "author=%3Cscript%3Ealert(1)%3C%2Fscript%3E", o)
    t("same-origin POST ok and author escaped", st == 200 and "<script>alert(1)" not in body and "&lt;script&gt;" in body)
    st, body = req("POST", "/puzzles", "themes=%3Cimg+src%3Dx+onerror%3Dalert(1)%3E", o)
    t("puzzle text escaped in error page", "<img src=x" not in body)
    with open(os.path.join(work, "config.json"), "w") as f: f.write('{"author":"","title":"","subtitle":""}')
finally:
    srv.terminate(); srv.wait(timeout=5); shutil.rmtree(tmp, ignore_errors=True)
print("RESULT:", "all passed" if all(res) else "FAIL"); sys.exit(0 if all(res) else 1)
