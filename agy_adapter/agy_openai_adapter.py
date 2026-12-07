"""Local OpenAI-style adapter that answers Editora's model calls through Google's Antigravity CLI (`agy`).

Listens on 127.0.0.1:8088 (loopback only). For each request it runs, in an empty temporary folder:
    agy -p "<prompt>" --output-format json --json-schema <schema file> --print-timeout 120s --disable-slash-commands
and returns the CLI's structured_output (or its response text) to Editora in the chat-completions shape.

IMPORTANT
- Each prompt (your brief, puzzle words, book text) is sent to Google through your Antigravity account. This is NOT
  an offline model. Check your account's credits and terms. Do not use it for text you cannot send to Google.
- The CLI is an agent, not a raw model. The prompt tells it not to use tools, no permission-skipping flag is passed,
  and it runs in an empty folder. Output is still checked by Editora's own validators.
- Written from the docs at https://antigravity.google/docs/cli/headless/ . It has been tested only against a fake `agy`
  that mimics the documented output, never against the real CLI.
Env: AGY_CMD (path to agy, default: found on PATH), AGY_MODEL (optional --model value), AGY_PORT (default 8088).
"""
import json, os, shutil, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("AGY_PORT", "8088"))
LOCK = threading.Lock()  # one CLI run at a time
TIMEOUT_S = 150


def agy_path():
    p = os.environ.get("AGY_CMD") or shutil.which("agy")
    if not p:
        raise RuntimeError("agy not found on PATH. Install Antigravity CLI, sign in once with `agy`, or set AGY_CMD.")
    return p


def run_agy(system, user, schema):
    prompt = (system + "\n\nDo not use any tools or read any files. Answer from the text below only.\n\nINPUT:\n" + user +
              "\n\nReturn only the JSON object that matches the required schema.")
    with tempfile.TemporaryDirectory() as d:
        sp = os.path.join(d, "schema.json")
        with open(sp, "w", encoding="utf-8") as f:
            json.dump(schema, f)
        cmd = [agy_path(), "-p", prompt, "--output-format", "json", "--json-schema", sp,
               "--print-timeout", "120s", "--disable-slash-commands"]
        if os.environ.get("AGY_MODEL"):
            cmd += ["--model", os.environ["AGY_MODEL"]]
        with LOCK:
            r = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=TIMEOUT_S, encoding="utf-8")
    out = (r.stdout or "").strip()
    try:
        env = json.loads(out.splitlines()[-1]) if out else {}
    except ValueError:
        raise RuntimeError("agy did not return JSON. stderr: " + (r.stderr or "")[:300])
    if r.returncode != 0 or env.get("status") != "SUCCESS":
        raise RuntimeError("agy failed: " + str(env.get("error") or r.stderr or env.get("status"))[:300])
    if isinstance(env.get("structured_output"), (dict, list)):
        return json.dumps(env["structured_output"], ensure_ascii=False)
    return env.get("response", "")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self._send(200, {"data": [{"id": "antigravity-cli"}]})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(n))
            msgs = req["messages"]
            schema = (req.get("response_format") or {}).get("schema") or {"type": "object"}
            content = run_agy(msgs[0]["content"], msgs[1]["content"], schema)
            self._send(200, {"choices": [{"message": {"role": "assistant", "content": content}}]})
        except Exception as e:
            sys.stderr.write("adapter error: %s\n" % e)
            self._send(502, {"error": str(e)[:300]})


if __name__ == "__main__":
    try:
        print("agy found at:", agy_path())
    except RuntimeError as e:
        print("WARNING:", e)
    print("Adapter on http://127.0.0.1:%d (model name to use in Editora: antigravity-cli). Ctrl+C to stop." % PORT)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
