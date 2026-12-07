"""Quote verification: fetch each fact's source page and check the quote is on it.
Result per fact: found | not_found | fetch_failed (page blocked or unreachable: unverified, not a pass).
Only stdlib. The fetcher is injectable so tests run on a local fixture server with no internet."""
import html, json, re, urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) Chrome/120"

def default_fetch(url, timeout=25):
    from . import netguard
    return netguard.fetch(url, timeout=timeout, ua=UA, max_bytes=6_000_000)

def norm(s):
    s = html.unescape(re.sub(r"(?s)<(script|style).*?</\1>", " ", s))
    s = re.sub(r"<[^>]+>", " ", s).replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]", " ", s.lower())).strip()

def check_quote(url, quote, fetch=default_fetch):
    try:
        page = fetch(url)
    except Exception as e:
        return {"status": "fetch_failed", "detail": f"{type(e).__name__}: {e}"[:160]}
    q = norm(quote)
    if not q: return {"status": "not_found", "detail": "empty quote"}
    return {"status": "found" if q in norm(page) else "not_found", "detail": ""}

def verify_all(themes, fetch=default_fetch):
    out = []
    for t in themes:
        if t.get("source") and t.get("evidence"):
            r = check_quote(t["source"], t["evidence"], fetch)
            out.append({"puzzle": t["title"], "url": t["source"], **r})
    return out

def summarize(rows):
    c = {k: sum(r["status"] == k for r in rows) for k in ("found", "not_found", "fetch_failed")}
    return c
