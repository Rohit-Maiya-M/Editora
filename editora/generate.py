"""Local candidate generation, structural screening, and non-destructive word review."""
import json
import os
import re
import time
import urllib.parse
import urllib.request
from . import backends, build, review, storage, wordsearch

KEYS = ("title", "words", "note", "source", "quote")
MAX_ITEMS, MAX_TITLE, MAX_NOTE, MAX_QUOTE, MAX_URL = 40, 60, 200, 300, 300
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


def _places(words):
    try:
        wordsearch.generate([w.upper() for w in words], size=13, seed=1)
        return True
    except Exception:
        return False


def _text(value, limit):
    return isinstance(value, str) and 0 < len(value) <= limit and not _CTRL.search(value)


def _url_ok(url):
    try:
        p = urllib.parse.urlsplit(url)
    except (TypeError, ValueError):
        return False
    return _text(url, MAX_URL) and p.scheme in ("http", "https") and bool(p.hostname) and not p.username and not p.password


def screen(themes):
    """Screen structure only. Word-quality concerns are warnings in review_puzzles."""
    if not isinstance(themes, list):
        return [], ["model output is not a list"]
    if len(themes) > MAX_ITEMS:
        return [], [f"model returned {len(themes)} puzzles (limit {MAX_ITEMS}); nothing kept"]
    kept, issues, seen = [], [], set()
    for i, raw in enumerate(themes, 1):
        if not isinstance(raw, dict):
            issues.append(f"item {i}: not an object, dropped")
            continue
        t = {k: raw[k] for k in KEYS if k in raw}
        name = t.get("title")
        if not _text(name, MAX_TITLE):
            issues.append(f"item {i}: title missing, too long or has control characters, dropped")
            continue
        folded = name.casefold()
        if folded in seen:
            issues.append(f"'{name}': duplicate title, dropped")
            continue
        errs, _ = backends.validate_themes([t])
        if errs:
            issues.append(f"'{name}': " + "; ".join(errs[:2]) + ", dropped")
            continue
        if not _places(t["words"]):
            issues.append(f"'{name}': words do not fit a 13x13 grid, dropped")
            continue
        note = t.get("note", "")
        if note != "" and not _text(note, MAX_NOTE):
            issues.append(f"'{name}': note invalid or too long, removed")
            t["note"] = note = ""
        if note.startswith("Fun fact"):
            quote, url = t.get("quote"), t.get("source")
            if not (_text(quote, MAX_QUOTE) and isinstance(url, str) and _url_ok(url)):
                issues.append(f"'{name}': fun fact lacks a valid source URL and quote, note removed")
                t["note"] = ""
                t.pop("source", None)
                t.pop("quote", None)
            else:
                t["fact_status"] = "unchecked: URL and quote exist but nothing is verified until the quote check runs"
        else:
            t.pop("source", None)
            t.pop("quote", None)
        t["origin"] = "model-generated, unreviewed"
        seen.add(folded)
        kept.append(t)
    return kept, issues


def make_backend(root, env=None):
    """Build the only supported model connector; its endpoint must be loopback."""
    cp = os.path.join(root, "config.json")
    cfg = build._read_json(cp, "Your details file") if os.path.exists(cp) else {}
    if not isinstance(cfg, dict):
        raise backends.BackendUnavailable("config.json must be an object with model_endpoint and model_name fields.")
    return backends.OpenAICompatBackend(cfg.get("model_endpoint"), cfg.get("model_name"))


def generate_candidates(root, brief, backend=None, now=None):
    if not isinstance(brief, str) or not brief.strip() or len(brief) > 2000 or _CTRL.search(brief):
        raise backends.BackendUnavailable("Brief must be plain text of 1 to 2000 characters.")
    backend = backend or make_backend(root)
    raw = backend.generate_themes(brief.strip())
    kept, issues = screen(raw)
    issues = list(getattr(backend, "dropped", []) or []) + issues
    word_review = review.review_puzzles(kept, backend)
    # Every word stays exactly as generated. The review creates warnings; it never filters candidates.
    for theme, checked in zip(kept, word_review["puzzles"]):
        theme["word_review"] = checked["words"]
    endpoint = getattr(backend, "endpoint", None)
    host = urllib.parse.urlsplit(endpoint).hostname if endpoint else None
    out = {
        "generated_at": now or time.strftime("%Y-%m-%d %H:%M:%S"),
        "backend": backend.name,
        "brief": brief.strip()[:300],
        "sent_brief_to": host,
        "status": "candidates, model-generated, unreviewed: not used by the pipeline until a person copies them into themes.json",
        "issues": issues,
        "themes": kept,
        "word_review": word_review,
    }
    data_dir = os.path.join(root, "data")
    os.makedirs(data_dir, exist_ok=True)
    final = os.path.join(data_dir, "generated_themes.json")
    try:
        storage.atomic_write_json(root, final, out)
    except storage.UnsafePath as e:
        raise backends.BackendUnavailable(str(e)) from e
    return out


def check_endpoint(root, env=None):
    """Ask the configured loopback server which models it has; send no brief."""
    try:
        backend = make_backend(root, env)
    except backends.BackendUnavailable as e:
        return False, str(e)
    try:
        with urllib.request.urlopen(backend.endpoint + "/v1/models", timeout=8) as response:
            data = json.loads(response.read(500_000))
        names = [m.get("id") for m in data.get("data", []) if isinstance(m, dict)][:6]
    except Exception as e:
        return False, (f"Cannot reach local model server at {backend.endpoint}: {type(e).__name__}. "
                       "Start it on 127.0.0.1 and check that its model file loaded.")
    note = "" if backend.model in names or not names else f" Note: model name '{backend.model}' is not in the list reported ({', '.join(map(str, names))}); some servers still accept it."
    return True, f"Local server at {backend.endpoint} answered. Models reported: {', '.join(map(str, names)) or 'none listed'}.{note} No brief was sent."
