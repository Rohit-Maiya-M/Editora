#!/usr/bin/env python3
"""FAKE agy for testing the adapter only. Mimics the documented headless JSON envelope. Not a model."""
import json, sys, re
a = sys.argv[1:]
prompt = a[a.index("-p") + 1]
schema = json.load(open(a[a.index("--json-schema") + 1]))
props = schema.get("properties", {})
if "puzzles" in props:
    out = {"puzzles": [{"title": "Fake Theme", "words": ["ALPHA","BRAVO","DELTA","ECHO","GOLF","HOTEL","INDIA","KILO"], "note": ""}]}
elif "words" in props:
    inp = json.loads(prompt.split("INPUT:\n", 1)[1].split("\n\nReturn only", 1)[0])
    out = {"words": [{"word": w, "verdict": "on_theme", "reason": "fake"} for w in inp["words"]]}
else:
    inp = json.loads(prompt.split("INPUT:\n", 1)[1].split("\n\nReturn only", 1)[0])
    out = {"suggestion": inp["text"]}
print(json.dumps({"conversation_id": "fake", "status": "SUCCESS", "response": json.dumps(out) + "\n",
                  "duration_seconds": 0.1, "num_turns": 1, "structured_output": out, "json_schema": schema, "usage": {}}))
