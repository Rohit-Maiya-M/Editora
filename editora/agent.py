"""Editora AI: stage runner with job log, retries, honest verdicts and owner handoff.
Ran = the stage executed. Verdict = what can honestly be said about the result.
Implemented: stored-evidence research view, facts sheet, phrase lint, local candidate generation and word review,
human-approved local editing suggestions, build, check, pack, manual handoff.
NOT implemented: web research at run time, automatic research/quality assurance for books, live KDP submission.
Usage: python -m editora.agent run [out_dir] | doctor | generate [brief] | mark-submitted [out_dir] | status [out_dir]"""
import json, os, sys, traceback
from . import build, check, lint, research, rights, backends, verify, ingest
from .joblog import Run
from .publish import ManualHandoff, KdpLiveAdapter, NotPermitted

MAX_TRIES = 3

def write_json(path, value):
    with open(path, "w") as f:
        json.dump(value, f, indent=1)

class Recoverable(Exception):
    """A failure the runner may retry with a changed input (for example another random seed)."""

def human(e):
    if isinstance(e, build.PlacementError):
        return f"{e} after {MAX_TRIES} tries. Shorten a word or remove one from that puzzle."
    if isinstance(e, (backends.BackendUnavailable, build.ConfigError)):
        return str(e)
    return f"Unexpected error: {e}"

def run_stage(run, name, fn):
    for attempt in range(MAX_TRIES):
        run.log(name, "start", attempt=attempt)
        try:
            res = fn(attempt)
            run.log(name, "ok", attempt=attempt)
            run.set(name, "ran", attempts=attempt + 1)
            return res
        except Recoverable as e:
            run.log(name, "recoverable_error", attempt=attempt, error=human(e.__cause__ or e))
            last = e.__cause__ or e
        except Exception as e:  # unknown error: stop, do not loop
            run.log(name, "fatal_error", attempt=attempt, error=str(e), trace=traceback.format_exc(limit=3))
            run.set(name, "failed", verdict="failed", detail=human(e), error=str(e))
            run.block(f"Stage '{name}' stopped: {human(e)}")
            raise
    run.set(name, "failed", verdict="failed", detail=human(last), error=str(last))
    run.block(f"Stage '{name}' failed after {MAX_TRIES} tries: {human(last)}")
    raise RuntimeError(f"{name}: retries exhausted: {human(last)}")

def run_all(out_dir, backend=None, root=None, fetch=None, live_verify=False):
    run = Run(out_dir)
    root = root or build.ROOT
    backend = backend or backends.FileBackend(os.path.join(root, "data"))
    run.state["blocking"] = []; run.state["notes"] = []; run.state["stages"] = {}
    run.state["backend"] = backend.name; run.save()

    meta = run_stage(run, "load_config", lambda a: build.load_meta(root))
    run.verdict("load_config", "read", "config.json and metadata.json read.")
    themes = run_stage(run, "load_text", lambda a: backend.load_themes())
    errs, warns = backends.validate_themes(themes)
    if errs:
        run.set("load_text", "failed", verdict="invalid input", detail="; ".join(errs[:4]))
        run.block("Puzzle input has errors: " + "; ".join(errs[:4]))
        raise ValueError("invalid themes: " + "; ".join(errs))
    run.verdict("load_text", "no generator", "Text was written by an AI assistant earlier and stored in data/themes.json. No model is called by this tool. No human has reviewed it.")

    sl = run_stage(run, "research", lambda a: research.shortlist(os.path.join(root, "data", "research_evidence.json"), ingest.load(os.path.join(root, "data"))))
    write_json(os.path.join(out_dir, "research.json"), sl)
    run.verdict("research", "stored evidence, weak", "Shows evidence gathered earlier; does not search the web. Industry data covers children's activity books only. Theme is a hypothesis, not a proven seller.")
    run.block("Theme is a hypothesis: evidence for large-print word search for seniors is weak (third-party blogs).")

    rs = run_stage(run, "facts", lambda a: rights.sheet(themes))
    write_json(os.path.join(out_dir, "facts_sheet.json"), rs)
    bad = [r["puzzle"] for r in rs if r["status"] == "UNSOURCED"]; q = sum(r["status"] == "quoted" for r in rs)
    if bad:
        run.verdict("facts", "unsourced lines", f"{len(bad)} fact line(s) lack a source or quote: {', '.join(bad[:5])}")
        run.block(f"{len(bad)} fact line(s) are unsourced; add a source or remove them.")
    else:
        run.verdict("facts", "quoted, agent-verified", f"{q} fact lines each have a source URL and a quote the agent matched against the live page on 11 Nov (see data/source_manifest.json). No other person has checked them.")

    if live_verify:
        vr = run_stage(run, "quote_check", lambda a: verify.verify_all(themes, fetch or verify.default_fetch))
        write_json(os.path.join(out_dir, "quote_check.json"), vr)
        c = verify.summarize(vr)
        if c["not_found"]:
            run.verdict("quote_check", "quotes missing", f"{c['not_found']} quote(s) not found on their page: " + ", ".join(r['puzzle'] for r in vr if r['status']=='not_found'))
            run.block(f"{c['not_found']} fact quote(s) not found on the source page; fix or remove those facts.")
        elif c["fetch_failed"]:
            run.verdict("quote_check", "partly unverified", f"{c['found']} found, {c['fetch_failed']} page(s) could not be fetched (unverified, not a pass).")
        else:
            run.verdict("quote_check", "all quotes found", f"{c['found']} quote(s) found on live pages at run time.")
    else:
        run.set("quote_check", "skipped", verdict="not run", detail="Live quote check is off in this default run (needs internet); it was not run here. A separate live run is stored at evidence/live_quote_check_2026-11-12.json. Enable with: python -m editora.agent run OUT --live")

    def edit(a):
        texts = [meta["description"], meta["title"], meta["subtitle"], meta.get("intro", ""), meta.get("how_to_play", "")] + [str(t.get("note", "")) for t in themes]
        return [h for t in texts for h in lint.lint(t)]
    hits = run_stage(run, "edit_lint", edit)
    run.verdict("edit_lint", "phrase lint only", f"{len(hits)} stock-phrase hit(s). This run did not apply any model edit suggestion. The optional local editor shows suggestions for a human to apply; neither feature detects AI authorship.")
    run.block("A person still needs to read and approve the book text. AI-generated content must be disclosed truthfully where required.")

    interior = os.path.join(out_dir, "interior.pdf"); cover = os.path.join(out_dir, "cover_fullwrap.pdf")
    def do_build(a):
        try:
            build.build_interior(themes, meta, interior, seed_offset=a * 7919)
        except build.PlacementError as e:
            raise Recoverable(str(e)) from e
        pages = build.page_count(interior)
        build.build_cover(meta, pages, cover)
        return pages
    pages = run_stage(run, "build", do_build)
    run.verdict("build", "files generated", f"{pages}-page interior and a full-wrap cover. Looks checked on rendered pages by the agent. Not opened in KDP's previewer.")

    meta_path = os.path.join(root, "metadata.json")
    res = run_stage(run, "check", lambda a: check.run(interior, cover, meta_path))
    write_json(os.path.join(out_dir, "check_report.json"), res)
    fails = [m for s, m in res if s == "FAIL"]; needs = [m for s, m in res if s == "NEEDS_INPUT"]; warns_n = sum(s == "WARN" for s, _ in res)
    if fails:
        run.verdict("check", "failed", f"{len(fails)} failing check(s): " + "; ".join(fails[:3])); [run.block("Check failed: " + m) for m in fails]
    elif needs:
        run.verdict("check", "needs your input", "; ".join(needs) + f". {warns_n} item(s) could not be verified (see report).")
        for m in needs: run.block("Needs input: " + m)
    else:
        run.verdict("check", "no failures", f"Rules we could verify pass. {warns_n} item(s) could not be verified; this is not KDP acceptance.")

    def pack(a):
        ManualHandoff(run).prepare(meta, out_dir)
        listing = ["# Listing draft", "", f"Title: {meta['title']}", f"Subtitle: {meta['subtitle']}", f"Author: {meta['author'] or '[not set]'}", "", "Description:", meta["description"], "",
                   "Draft keywords (limits not verified): " + ", ".join(meta["keywords_draft"]), "",
                   "AI disclosure (owner answers KDP truthfully): " + json.dumps(meta["ai_disclosure_draft"]), "",
                   "Price: use KDP's own print-cost calculator. Nothing is priced here."]
        with open(os.path.join(out_dir, "listing.md"), "w") as f: f.write("\n".join(listing) + "\n")
    run_stage(run, "pack", pack)
    run.verdict("pack", "files written", "listing.md and OWNER_STEPS.md for a manual upload. The upload steps have not been tried by a person.")

    try:
        KdpLiveAdapter().submit()
    except NotPermitted as e:
        run.log("publish_live", "unavailable", reason=str(e))
        run.set("publish_live", "unavailable", verdict="unavailable in this build", detail="Not implemented and not live-tested. This does not claim KDP bans automation; the terms are unresolved.")
    run.set("handoff", "waiting", verdict="waiting for the owner", detail="Owner reviews the files and any blocking items.")
    write_report(run, out_dir, pages, res)
    return run

def write_report(run, out_dir, pages, res):
    L = ["# Editora AI run report", "", f"Interior pages: {pages}", "", "## Stages (ran / what we can say about the result)"]
    for k, v in run.state["stages"].items(): L.append(f"- {k}: {v['verdict']}. {v.get('detail','')}")
    L += ["", "## Open items"] + [f"- {b}" for b in run.state["blocking"]]
    L += ["", "## Checks"] + [f"- [{s}] {m}" for s, m in res]
    with open(os.path.join(out_dir, "REPORT.md"), "w") as f: f.write("\n".join(L) + "\n")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(build.ROOT, "output")
    if cmd == "run":
        run_all(out, live_verify="--live" in sys.argv)
        with open(os.path.join(out, "REPORT.md")) as f: print(f.read())
    elif cmd == "mark-submitted":
        r = Run(out); r.state["submitted"] = True; r.save(); print("recorded: one book submitted; no second book will be prepared")
    elif cmd == "generate":
        from . import generate
        brief = sys.argv[2] if len(sys.argv) > 2 else "large-print word search puzzles, 8 to 14 simple words each"
        try:
            o = generate.generate_candidates(build.ROOT, brief)
            print(f"{len(o['themes'])} candidate puzzle(s) written to data/generated_themes.json (model-generated, unreviewed; themes.json untouched).")
            for i in o["issues"]: print("note:", i)
        except (backends.BackendUnavailable, build.ConfigError) as e: print("Cannot generate:", e); sys.exit(1)
    elif cmd == "doctor":
        import platform
        print("Python", platform.python_version(), "(need 3.10 or newer)" if sys.version_info < (3, 10) else "ok")
        for m in ("reportlab", "pypdf", "cmudict", "llama_cpp"):
            try: __import__(m); print(m, "ok")
            except ImportError:
                if m == "llama_cpp": print(m, "MISSING: install the documented local-model dependencies; Create and text editing need a local model runtime.")
                else: print(m, "MISSING: run  python -m pip install -r requirements.txt")
        from . import generate
        ok, msg = generate.check_endpoint(build.ROOT); print("Model server (optional):", msg)
    elif cmd == "status":
        print(json.dumps(Run(out).state, indent=1))
