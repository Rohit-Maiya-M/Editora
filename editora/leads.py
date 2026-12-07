"""Catalog leads from Open Library's public search API (https://openlibrary.org/developers/api).
Terms read 12 Nov 2026: free, no key; meant for human-triggered lookups, not as a bulk data backend; default 1 request/second;
no HTML scraping; cache responses. So: one request per button press, cached on disk, never looped or scheduled.
These are catalog entries (titles, years, editions). They say nothing about sales or demand and Open Library covers
self-published KDP books only partly. Treat results as leads to look at, never as market evidence."""
import json, os, time, urllib.parse
from . import netguard

HOST = "openlibrary.org"
FIELDS = "key,title,author_name,first_publish_year,edition_count,number_of_pages_median,language"
_last = [0.0]

def search(query, cache_dir, fetch=None, limit=10, now=time.time):
    q = " ".join(str(query).split())[:120]
    if len(q) < 3: raise ValueError("Search text needs at least 3 characters.")
    limit = max(1, min(int(limit), 10))
    os.makedirs(cache_dir, exist_ok=True)
    cp = os.path.join(cache_dir, "leads_cache.json")
    if os.path.exists(cp):
        with open(cp) as f: cache = json.load(f)
    else:
        cache = {}
    key = f"{q}|{limit}"
    if key in cache: return {**cache[key], "from_cache": True}
    wait = 1.1 - (now() - _last[0])
    if wait > 0 and fetch is None: time.sleep(wait)
    url = f"https://{HOST}/search.json?" + urllib.parse.urlencode({"q": q, "fields": FIELDS, "limit": limit})
    raw = (fetch or (lambda u: netguard.fetch(u, ua="EditoraAI-local-lookup (human-triggered, cached)")))(url)
    _last[0] = now()
    d = json.loads(raw)
    res = {"query": q, "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "source": url, "num_found": d.get("numFound"),
           "results": [{"title": x.get("title"), "authors": x.get("author_name", [])[:2], "first_year": x.get("first_publish_year"),
                        "editions": x.get("edition_count"), "pages_median": x.get("number_of_pages_median"),
                        "link": "https://openlibrary.org" + x["key"]} for x in d.get("docs", [])[:limit] if x.get("key")],
           "meaning": "Catalog entries only. Not sales, not demand, and self-published books are only partly covered."}
    cache[key] = res
    with open(cp, "w") as f: json.dump(cache, f, indent=1)
    return {**res, "from_cache": False}
