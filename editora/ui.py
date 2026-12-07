"""Local control panel (stdlib only), bound to 127.0.0.1. Works on local files only.
It has no Amazon/KDP access and no login field. Usage: python -m editora.ui [port]"""
import html, json, os, sys, threading, uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, unquote, urlsplit
from . import agent, build, backends, research, ingest, leads, generate, storage, textedit
from .joblog import Run

ROOT = build.ROOT
OUT = os.environ.get("EDITORA_OUT", os.path.join(ROOT, "output_ui"))
LOCK = threading.Lock()
E = html.escape

CSS = """body{font:15px system-ui;margin:0;color:#222}header{background:#1a4533;color:#fff;padding:12px 24px}header h1{margin:0;font-size:22px}
nav a{color:#f3d67a;margin-right:16px;text-decoration:none}main{padding:16px 24px;max-width:1000px}
.banner{background:#fff6dc;border:1px solid #e0c36a;padding:10px;margin:10px 0}.msg{padding:10px;margin:10px 0;border:1px solid}
.err{background:#fde8e8;border-color:#d66}.okmsg{background:#eef6ee;border-color:#8b8}
table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:5px 9px;text-align:left;vertical-align:top}th{background:#f1f1f1}
.v-failed{background:#fbdada}.v-needs{background:#ffe9c2}.v-weak{background:#fff3c4}.v-info{background:#ececec}
.review-warn{background:#fff3c4;border-left:4px solid #c98e12;padding:8px;margin:6px 0}.review-ok{background:#eef6ee;border-left:4px solid #6a9c70;padding:8px;margin:6px 0}
button{font-size:15px;padding:7px 14px}input[type=text]{font-size:15px;padding:5px;width:380px}textarea{width:100%;height:300px;font:12px monospace}
details{margin:2px 0}pre{background:#f4f4f4;padding:6px;overflow:auto;font-size:12px}"""

def cls(verdict, status):
    v = (verdict or "").lower()
    if status == "failed" or "failed" in v or "invalid" in v or "unsourced" in v: return "v-failed"
    if "needs" in v: return "v-needs"
    if "weak" in v or "lint only" in v or "no generator" in v or "not human" in v or "waiting" in v or "unavailable" in v: return "v-weak"
    return "v-info"

def shell(body, msg=None, err=False):
    m = f"<div class='msg {'err' if err else 'okmsg'}' id='msg'>{E(msg)}</div>" if msg else ""
    return f"""<!doctype html><meta charset=utf-8><title>Editora AI</title><style>{CSS}</style>
<header><h1>Editora AI</h1><nav><a href='/'>Overview</a><a href='/research'>Research</a><a href='/generate'>Create</a><a href='/edit'>Edit text</a><a href='/puzzles'>Puzzles</a></nav></header>
<main><div class=banner><b>Live publishing is unavailable in this build</b> (not implemented, not live-tested). This panel prepares files and a checklist for a manual upload. It has no Amazon or KDP access.</div>{m}{body}</main>"""

def state():
    p = os.path.join(OUT, "state.json")
    if not os.path.exists(p): return None
    with open(p, encoding="utf-8") as f: return json.load(f)

def overview(msg=None, err=False):
    st = state(); meta = build.load_meta(ROOT)
    cfg = _cfg()
    form = f"""<h3>Your details</h3><form method=post action=/config id=cfgform>
<p>Author name <input type=text name=author id=author value="{E(cfg.get('author',''))}"> <small>shown on cover, title page and copyright line</small></p>
<p>Title override <input type=text name=title value="{E(cfg.get('title',''))}"> <small>blank = default: {E(meta['title'])}</small></p>
<button id=savecfg>Save details</button></form>"""
    run = "<form method=post action=/run><button id=runbtn>Run pipeline</button> <label><input type=checkbox name=live value=1 id=livechk> also check fact quotes on the live web (needs internet)</label></form>"
    rows = ""
    if st:
        for k, v in st["stages"].items():
            lines = Run(OUT).stage_log(k)
            logtxt = E("\n".join(f"{l['t']} {l['event']}" + (f" - {l.get('error','')}" if l.get('error') else "") for l in lines))
            rows += (f"<tr class='{cls(v.get('verdict'), v.get('status'))}'><td><details><summary>{E(k)}</summary><pre>{logtxt}</pre></details></td>"
                     f"<td>{E(v.get('status',''))}</td><td>{E(v.get('verdict',''))}</td><td>{E(v.get('detail',''))}</td></tr>")
        opens = "".join(f"<li>{E(b)}</li>" for b in st["blocking"]) or "<li>none</li>"
        table = f"<h3>Stages</h3><table id=stages><tr><th>Stage (click for log)</th><th>Ran</th><th>What we can say</th><th>Detail</th></tr>{rows}</table><h3>Open items</h3><ul id=open>{opens}</ul>"
        files = "".join(f"<a href='/f/{n}'>{n}</a> " for n in sorted(os.listdir(OUT)) if n.endswith(('.pdf', '.md', '.json', '.jsonl')))
        table += f"<h3>Files</h3><p>{files}</p>"
    else:
        table = "<p id=norun>No run yet. Press Run pipeline.</p>"
    return shell(form + run + table, msg, err)

def research_page(msg=None, err=False, lead=None):
    ev = ingest.load(os.path.join(ROOT, "data"))
    sl = research.shortlist(os.path.join(ROOT, "data", "research_evidence.json"), ev)
    rows = "".join(f"<tr><td>{E(n['niche'])}</td><td>{n['score_in_source']}</td><td>{n.get('median_bsr')}</td><td>${n.get('typical_price_usd')}</td><td>${n.get('royalty_usd')}</td><td>{E(n['tier'])}<br><a href='{safe_href(n['source'])}'>source</a> ({E(n['source_date'])})</td></tr>" for n in sl["ranked_tier_c_only"])
    ind = "".join(f"<tr><td>{E(i['claim'])}<br><small>Limits: {E(i['limits'])}</small></td><td>{E(i['tier'])}<br><a href='{safe_href(i['source'])}'>source</a> ({E(i['source_date'])})</td></tr>" for i in sl["industry_context"])
    leads = "".join(f"<li>{E(i['claim'])} <small>(<a href='{safe_href(i['source'])}'>link</a>; {E(i['limits'])})</small></li>" for i in sl["unverified_leads"]) or "<li>none</li>"
    cav = "".join(f"<li>{E(c)}</li>" for c in sl["caveats"])
    erows = "".join(f"<tr><td>{E(e['claim'])}<br><small>\"{E(e['quote'])}\"</small></td><td>{E(e['tier'])} / {E(e.get('purpose','fact_source'))}</td><td>{E(e['status'])}</td><td><a href='{safe_href(e['url'])}'>source</a><br><small>read {E(e['retrieved_at'])}</small></td></tr>" for e in ev)
    ingest_block = f"""<h3>Evidence you added</h3><p id=evsum><b>{E(sl["owner_added"]["read"])}</b></p><p>Adding a page records what it said and when. <b>quote_found</b> means the text is on the page; it does not mean the claim is true or that a book would sell.</p>
<form method=post action=/ingest id=ingform><p>Public page URL <input type=text name=url id=iurl> Tier <select name=tier id=itier><option>A</option><option>B</option><option selected>C</option><option>D</option></select></p>
<p>Purpose <select name=purpose id=ipurpose><option value=fact_source>fact source</option><option value=market_demand>market demand evidence</option><option value=ui_test_example>example only</option></select></p><p>Claim <input type=text name=claim id=iclaim> Quote copied from the page <input type=text name=quote id=iquote></p><button id=addev>Fetch and record</button></form>
<table id=evtable><tr><th>Claim and quote</th><th>Tier / purpose</th><th>Status</th><th>Source</th></tr>{erows}</table>"""
    lrows = ""
    if lead:
        lrows = "".join(f"<tr><td><a href='{safe_href(r['link'])}'>{E(str(r['title']))}</a></td><td>{E(', '.join(r['authors']))}</td><td>{E(str(r['first_year'] or '-'))}</td><td>{E(str(r['editions'] or '-'))}</td><td>{E(str(r['pages_median'] or '-'))}</td></tr>" for r in lead["results"])
        lrows = f"<p id=leadsum><b>{lead['num_found']} catalog entries match. {E(lead['meaning'])}</b> Read {E(lead['retrieved_at'])}{' (cached)' if lead['from_cache'] else ''}.</p><table id=leadtable><tr><th>Title</th><th>Author</th><th>First year</th><th>Editions</th><th>Pages (median)</th></tr>{lrows}</table>"
    leads_block = f"""<h3>Catalog leads (Open Library)</h3><p>One lookup per click, cached. Lists library catalog entries to look at. <b>Not sales or demand.</b> Open Library's terms ask for human-triggered, low-volume use.</p>
<form method=post action=/leads id=leadform><input type=text name=q id=leadq> <button id=leadbtn>Look up</button></form>{lrows}"""
    body = f"""<h2>Research view (stored evidence, not live)</h2><p><b>{E(sl['conclusion'])}</b></p>
<h3>Niche comparison (tier C, one blog study)</h3><table><tr><th>Niche</th><th>Score*</th><th>Median BSR*</th><th>Typical price*</th><th>Royalty*</th><th>Source quality</th></tr>{rows}</table>
<p><small>* As reported by the blog, unverified. We have not checked these numbers against Amazon.</small></p><h3>Industry context (page read, tier A)</h3><table><tr><th>Claim</th><th>Source quality</th></tr>{ind}</table><h3>Unverified leads (headline only, page not read)</h3><ul>{leads}</ul><h3>Caveats</h3><ul>{cav}</ul>
{ingest_block}{leads_block}<p>Strength: <b>weak</b>. {E(sl["strength_note"])}</p><p>Tier C: a third-party blog that read Amazon pages by hand. It ranks niches against each other and is not a sales forecast.</p>"""
    return shell(body, msg, err)

def puzzles_page(text=None, msg=None, err=False):
    if text is None:
        with open(os.path.join(ROOT, "data", "themes.json"), encoding="utf-8") as f: text = f.read()
    body = f"""<h2>Puzzle input</h2><p>One entry per puzzle: title, 8 to 14 words (3 to 11 letters), optional note. Fact lines starting 'Fun fact' need a source and evidence quote.</p>
<form method=post action=/puzzles id=pform><textarea name=themes id=themes>{E(text)}</textarea><p><button id=savepz>Validate and save</button></p></form>"""
    return shell(body, msg, err)

def _cfg():
    p = os.path.join(ROOT, "config.json")
    if not os.path.exists(p): return {}
    with open(p, encoding="utf-8") as f: cfg = json.load(f)
    if not isinstance(cfg, dict): raise ValueError("config.json must be a JSON object.")
    return cfg


def _pending_edit():
    path = os.path.join(ROOT, "data", "pending_edit.json")
    if not os.path.exists(path) or os.path.islink(path): return None
    try:
        with open(path, encoding="utf-8") as f: value = json.load(f)
        return value if isinstance(value, dict) and value.get("id") else None
    except (OSError, ValueError):
        return None


def _clear_pending_edit():
    storage.atomic_write_json(ROOT, os.path.join(ROOT, "data", "pending_edit.json"), {})

def generate_page(msg=None, err=False):
    cfg = _cfg(); cp = os.path.join(ROOT, "data", "generated_themes.json")
    cand = ""
    if os.path.exists(cp):
        with open(cp, encoding="utf-8") as f: g = json.load(f)
        rows = "".join(_candidate_row(t) for t in g.get("themes", []))
        iss = "".join(f"<li>{E(i)}</li>" for i in g.get("issues", []))
        cand = f"""<h3>Candidates ({len(g.get('themes', []))})</h3><p id=candsum><b>Model-generated, unreviewed.</b> Generated {E(g.get('generated_at',''))} by {E(g.get('backend',''))}; the brief was sent only to {E(str(g.get('sent_brief_to')))}. Dictionary and local-model flags below are warnings, not automatic removals or proof of quality. Read every word.</p>
<h4>Word-review warnings</h4><p>Dictionary lookup can flag valid names or compounds; the model can also be wrong. Every flagged word stays in the candidate until a person decides.</p><ul>{iss}</ul><form method=post action=/accept id=acceptform><table id=candtable><tr><th>Use</th><th>Title</th><th>Words</th><th>Review</th></tr>{rows}</table>
<p><button id=acceptbtn>Add selected to my puzzle list</button> <small>Tick only puzzles where every word fits the theme. Adds to the Puzzles page (a backup of the old list is kept). Then press Run pipeline on Overview.</small></p></form>"""
    body = f"""<h2>Create puzzles with a model</h2><p>Nothing runs until you press Generate. The brief is sent only to a model server on this computer. No external API, key, Amazon, or KDP connection is used. Output is checked for structure, dictionary matches, and per-word theme fit, but every candidate remains unreviewed until you read it.</p>
<h3>Model address</h3><form method=post action=/genconfig id=genconfig><p>Endpoint <input type=text name=endpoint id=endpoint value="{E(cfg.get('model_endpoint',''))}" placeholder="http://127.0.0.1:8088"> Model name <input type=text name=model id=model value="{E(cfg.get('model_name',''))}"></p>
<p><small>Use http://127.0.0.1:PORT or http://localhost:PORT for an OpenAI-compatible local server. Remote addresses and API keys are not supported.</small></p><button id=savegen>Save model address</button> <button id=testgen formaction=/gentest>Test connection (sends no brief)</button></form>
<h3>Generate</h3><form method=post action=/generate id=genform><p>Brief <input type=text name=brief id=brief value="exactly 3 large-print word search puzzles, 8 simple words of 4 to 8 letters each" style="width:90%"></p><button id=genbtn>Generate candidates</button></form>{cand}"""
    return shell(body, msg, err)


def _candidate_row(theme):
    review_items = theme.get("word_review", []) if isinstance(theme, dict) else []
    flagged = [w for w in review_items if isinstance(w, dict) and w.get("flags")]
    if flagged:
        details = "<ul>" + "".join(f"<li><b>{E(w.get('word',''))}</b>: {E('; '.join(w.get('flags', [])))}" + (f" — {E(w.get('reason',''))}" if w.get("reason") else "") + "</li>" for w in flagged) + "</ul>"
        review_html = f"<div class=review-warn>{details}</div>"
    else:
        review_html = "<div class=review-ok>No word-review flags. This is not an approval.</div>"
    return (f"<tr><td><input type=checkbox name=pick value='{E(theme['title'])}'></td>"
            f"<td>{E(theme['title'])}</td><td>{E(', '.join(str(w).upper() for w in theme['words']))}</td>"
            f"<td>{review_html}</td></tr>")


def edit_page(kind="intro", text=None, msg=None, err=False, pending=None):
    choices = textedit.labels(ROOT)
    allowed = {key: label for key, label in choices}
    if kind not in allowed:
        kind = "intro"
    if text is None:
        text = textedit.get_text(ROOT, kind)
    options = "".join(f"<option value='{E(key)}'{' selected' if key == kind else ''}>{E(label)}</option>" for key, label in choices)
    selected_pending = pending if isinstance(pending, dict) and pending.get("key") == kind else None
    preview = ""
    if selected_pending and selected_pending.get("suggestion"):
        preview = f"""<section id=edit-suggestion><h3>Suggested rewrite — not applied</h3><p>Read it against the original and apply only if you agree. This does not determine AI authorship or change any disclosure duty.</p>
<pre id=suggested-text>{E(selected_pending['suggestion'])}</pre><form method=post action=/edit/apply id=applyform><input type=hidden name=proposal value='{E(selected_pending.get('id',''))}'><button id=applyedit>Apply this suggestion</button></form>
<form method=post action=/edit/dismiss><input type=hidden name=proposal value='{E(selected_pending.get('id',''))}'><button id=dismissedit>Keep the current text</button></form></section>"""
    body = f"""<h2>Edit book text</h2><p>Ask the local model for a plain-language rewrite of the introduction, instructions, back-cover description, or a puzzle note. Nothing changes until you review the proposal and choose “Apply this suggestion.” It is not an AI detector, does not hide AI origin, and does not replace KDP's AI-content disclosure.</p>
<form method=post action=/edit/suggest id=editform><p>Text field <select name=kind id=editkind onchange="location.href='/edit?kind='+encodeURIComponent(this.value)">{options}</select></p>
<textarea name=text id=edittext maxlength=3000>{E(text)}</textarea><p><button id=suggestedit>Suggest a plain-language edit</button></p></form>{preview}"""
    return shell(body, msg, err)

ALLOWED_EXT = (".pdf", ".md", ".json", ".jsonl")
def safe_href(u):
    return E(u) if str(u).startswith(("https://", "http://")) else "#"

class H(BaseHTTPRequestHandler):
    def _guard(self, post=False):
        """Loopback guard: only Host 127.0.0.1/localhost (blocks DNS rebinding); POST needs a same-origin Origin or Referer."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        if host not in ("127.0.0.1", "localhost"):
            self._send("bad host", code=403); return False
        if post:
            o = self.headers.get("Origin") or self.headers.get("Referer") or ""
            if not (o.startswith(f"http://127.0.0.1:{self.server.server_port}") or o.startswith(f"http://localhost:{self.server.server_port}")):
                self._send("cross-origin POST refused", code=403); return False
        return True
    def _send(self, body, ctype="text/html; charset=utf-8", code=200):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if not self._guard(): return
        parsed = urlsplit(self.path)
        if parsed.path.startswith("/f/"):
            n = os.path.basename(unquote(parsed.path[3:]))
            if not n or "\x00" in n: return self._send("not found", code=404)
            fp = os.path.realpath(os.path.join(OUT, n))
            ok = n.endswith(ALLOWED_EXT) and fp == os.path.join(os.path.realpath(OUT), n) and os.path.isfile(fp)
            if not ok: return self._send("not found", code=404)
            with open(fp, "rb") as f: return self._send(f.read(), "application/octet-stream")
        if parsed.path == "/research": return self._send(research_page())
        if parsed.path == "/puzzles": return self._send(puzzles_page())
        if parsed.path == "/generate": return self._send(generate_page())
        if parsed.path == "/edit":
            kind = parse_qs(parsed.query).get("kind", ["intro"])[0]
            return self._send(edit_page(kind, pending=_pending_edit()))
        self._send(overview())
    def do_POST(self):
        if not self._guard(True): return
        try: n = int(self.headers.get("Content-Length", 0))
        except ValueError: return self._send("invalid request length", code=400)
        if n < 0 or n > 1_000_000: return self._send("request is too large", code=413)
        try: form = parse_qs(self.rfile.read(n).decode("utf-8"), max_num_fields=200)
        except (UnicodeDecodeError, ValueError): return self._send("invalid form data", code=400)
        g = lambda k: form.get(k, [""])[0]
        if self.path == "/config":
            author, title = g("author").strip(), g("title").strip()
            if len(author) > 80 or len(title) > 150 or any(ord(c) < 32 or ord(c) == 127 for c in author + title):
                return self._send(overview("Not saved: author or title contains invalid text or is too long.", True))
            try:
                cfg = _cfg(); cfg.update({"author": author, "title": title, "subtitle": ""})
                storage.atomic_write_json(ROOT, os.path.join(ROOT, "config.json"), cfg)
            except Exception as e: return self._send(overview(f"Not saved: {e}", True))
            return self._send(overview("Saved. Press Run pipeline to rebuild the files with these details."))
        if self.path == "/puzzles":
            try: themes = json.loads(g("themes"))
            except Exception as e: return self._send(puzzles_page(g("themes"), f"Not saved: that is not valid JSON ({e}).", True))
            errs, warns = backends.validate_themes(themes)
            if errs: return self._send(puzzles_page(g("themes"), "Not saved: " + " | ".join(errs[:6]), True))
            try: storage.atomic_write_json(ROOT, os.path.join(ROOT, "data", "themes.json"), themes)
            except Exception as e: return self._send(puzzles_page(g("themes"), f"Not saved: {e}", True))
            return self._send(puzzles_page(json.dumps(themes, indent=1), f"Saved {len(themes)} puzzles." + (f" {len(warns)} warning(s): " + " | ".join(warns[:3]) if warns else "")))
        if self.path == "/genconfig":
            ep, mn = g("endpoint").strip(), g("model").strip()
            try:
                if len(ep) > 200 or not mn or len(mn) > 100: raise backends.BackendUnavailable("endpoint or model name is empty or too long")
                ep = backends._validate_local_endpoint(ep)
                cfg = _cfg(); cfg.update({"model_endpoint": ep, "model_name": mn})
                storage.atomic_write_json(ROOT, os.path.join(ROOT, "config.json"), cfg)
            except Exception as e: return self._send(generate_page(f"Not saved: {e}", True))
            return self._send(generate_page("Saved the model address. Nothing was sent to it yet."))
        if self.path == "/gentest":
            ok, m = generate.check_endpoint(ROOT); return self._send(generate_page(m, not ok))
        if self.path == "/generate":
            try:
                with LOCK: o = generate.generate_candidates(ROOT, g("brief")[:2000])
                return self._send(generate_page(f"{len(o['themes'])} candidate(s) kept. {o['word_review']['warning_count']} word warning(s) shown below; no word was removed by review. Read each candidate before adding.", not o["themes"]))
            except Exception as e: return self._send(generate_page("Could not generate: " + agent.human(e), True))
        if self.path == "/accept":
            cp = os.path.join(ROOT, "data", "generated_themes.json"); tp = os.path.join(ROOT, "data", "themes.json")
            picks = set(form.get("pick", []))
            if not os.path.exists(cp) or not picks: return self._send(generate_page("Nothing selected.", True))
            try:
                with open(cp, encoding="utf-8") as f: generated = json.load(f)
                with open(tp, encoding="utf-8") as f: cur = json.load(f)
                if not isinstance(generated, dict) or not isinstance(generated.get("themes"), list) or not isinstance(cur, list):
                    raise ValueError("candidate or puzzle file has the wrong format")
                cand = [{k: v for k, v in t.items() if k != "word_review"} for t in generated["themes"]
                        if isinstance(t, dict) and t.get("title") in picks]
                have = {t["title"].casefold() for t in cur if isinstance(t, dict) and isinstance(t.get("title"), str)}
                add = [t for t in cand if t["title"].casefold() not in have]
            except Exception as e: return self._send(generate_page(f"Not added: could not read the candidate or puzzle file ({e}).", True))
            errs, _w = backends.validate_themes(cur + add)
            if errs: return self._send(generate_page("Not added: " + " | ".join(errs[:4]), True))
            try:
                with open(tp, encoding="utf-8") as f: original = f.read()
                storage.atomic_write_text(ROOT, tp + ".bak", original)
                storage.atomic_write_json(ROOT, tp, cur + add)
            except Exception as e: return self._send(generate_page(f"Not added: {e}", True))
            return self._send(generate_page(f"Added {len(add)} puzzle(s) to the Puzzles list ({len(cand)-len(add)} skipped as duplicate titles). The old list is saved as themes.json.bak. Press Run pipeline on Overview to rebuild."))
        if self.path == "/edit/suggest":
            key, source = g("kind"), g("text")
            try:
                labels = dict(textedit.labels(ROOT))
                if key not in labels: raise textedit.EditError("Choose a valid text field.")
                textedit.validate_text(key, source)
                expected = textedit.get_text(ROOT, key)
                suggestion = generate.make_backend(ROOT).suggest_edit(labels[key], source)
                textedit.validate_text(key, suggestion)
                pending = {"id": uuid.uuid4().hex, "key": key, "expected_text": expected,
                           "source_text": source, "suggestion": suggestion}
                storage.atomic_write_json(ROOT, os.path.join(ROOT, "data", "pending_edit.json"), pending)
                return self._send(edit_page(key, source, "Suggestion ready. It has not been applied.", pending=pending))
            except Exception as e:
                return self._send(edit_page(key, source, f"Could not suggest an edit: {e}", True, _pending_edit()))
        if self.path == "/edit/apply":
            pending = _pending_edit()
            if not pending or g("proposal") != pending.get("id"):
                return self._send(edit_page(msg="No current suggestion matches this form. Make a fresh suggestion.", err=True))
            try:
                with LOCK:
                    textedit.apply_text(ROOT, pending["key"], pending["expected_text"], pending["suggestion"])
                    _clear_pending_edit()
                return self._send(edit_page(pending["key"], pending["suggestion"], "Applied the suggestion you selected. Please read the updated text.", pending=_pending_edit()))
            except Exception as e:
                return self._send(edit_page(pending.get("key", "intro"), pending.get("source_text", ""), f"Not applied: {e}", True, pending))
        if self.path == "/edit/dismiss":
            pending = _pending_edit()
            if not pending or g("proposal") != pending.get("id"):
                return self._send(edit_page(msg="No current suggestion matches this form.", err=True))
            _clear_pending_edit()
            return self._send(edit_page(pending["key"], textedit.get_text(ROOT, pending["key"]), "Kept the existing text; no suggestion was applied."))
        if self.path == "/ingest":
            rec = ingest.ingest(g("url").strip(), g("claim"), g("quote"), g("tier") or "C", purpose=g("purpose") or "fact_source") if g("claim").strip() and g("quote").strip() else None
            if rec is None: return self._send(research_page("Not saved: claim and quote are both required.", True))
            ingest.save(os.path.join(ROOT, "data"), rec)
            return self._send(research_page(f"Recorded with status {rec['status']}." + (f" {rec.get('detail','')}" if rec.get('detail') else ""), rec["status"] != "quote_found"))
        if self.path == "/leads":
            if os.environ.get("EDITORA_OFFLINE_TEST") == "1":
                return self._send(research_page("Lookup failed: external lookup disabled in this offline browser test.", True))
            try: return self._send(research_page(lead=leads.search(g("q"), os.path.join(ROOT, "data"))))
            except Exception as e: return self._send(research_page(f"Lookup failed: {e}", True))
        if self.path == "/run":
            try:
                with LOCK: agent.run_all(OUT, live_verify=bool(g('live')))
                return self._send(overview("Run finished. Read the 'what we can say' column; a finished run is not a passed review."))
            except Exception as e:
                return self._send(overview(f"Run stopped: {agent.human(e)}", True))
    def log_message(self, *a): pass

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://127.0.0.1:{port}"); HTTPServer(("127.0.0.1", port), H).serve_forever()
