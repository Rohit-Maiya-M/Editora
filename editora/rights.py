"""Facts sheet. Each 'Fun fact' line needs a source URL and a quote copied from that page by the agent.
status: quoted = source and quote present (not human-verified); UNSOURCED = missing either."""
import json, os
from .build import ROOT

def sheet(themes=None):
    if themes is None:
        with open(os.path.join(ROOT, "data", "themes.json")) as f:
            themes = json.load(f)
    rows = []
    for t in themes:
        is_fact = str(t.get("note", "")).startswith("Fun fact")
        ok = (not is_fact) or (t.get("source") and t.get("evidence"))
        rows.append({"puzzle": t["title"], "kind": "fact" if is_fact else "prompt", "text": t.get("note", ""), "source": t.get("source"),
                     "quote": t.get("evidence"), "status": ("quoted" if is_fact else "prompt") if ok else "UNSOURCED"})
    return rows
