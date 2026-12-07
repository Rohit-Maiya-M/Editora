"""Replay server for a model-free demo. NOT a live model.

It answers on 127.0.0.1:8088 with saved answers written by an AI assistant (not by Qwen) for ONE fixed brief:
  large-print word search puzzles for seniors, 8 to 14 simple words each, gentle everyday themes
and for the two default text edits (intro, how_to_play). Any other request gets HTTP 503, and
Editora shows its normal 'cannot reach model' message. Say in the talk that this is a replay.
Run:  python demo_replay/replay_server.py
"""
import json, hashlib, os
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ANS = os.path.join(HERE, "answers")


def kind(s):
    return "gen" if s.startswith("You generate") else "review" if s.startswith("You are a strict") else "edit"


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send(200, json.dumps({"data": [{"id": "replay-of-saved-answers"}]}).encode())

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(n))
        sysm, user = req["messages"][0]["content"], req["messages"][1]["content"]
        k = kind(sysm)
        f = os.path.join(ANS, f"{k}-{hashlib.sha1((k + user).encode()).hexdigest()[:10]}.json")
        if os.path.exists(f):
            with open(f, encoding="utf-8") as fh:
                content = fh.read()
            self._send(200, json.dumps({"choices": [{"message": {"role": "assistant", "content": content}}]}).encode())
        else:
            self._send(503, b"{}")


if __name__ == "__main__":
    print("Replay server on http://127.0.0.1:8088 (saved answers, not a live model). Ctrl+C to stop.")
    HTTPServer(("127.0.0.1", 8088), H).serve_forever()
