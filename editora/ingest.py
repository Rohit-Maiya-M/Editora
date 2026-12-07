"""Research ingestion: record a public page as evidence with provenance.
A record says what the page contained when read. quote_found means the quote text is on the page.
It does NOT mean the claim is true, and no demand or sales claim may rest on it alone."""
import hashlib, json, os, time
from . import netguard, verify

STORE = "ingested_evidence.json"
MAX_CLAIM, MAX_QUOTE = 300, 500

PURPOSES = ("market_demand", "fact_source", "ui_test_example")

def ingest(url, claim, quote, tier, fetch=None, now=None, purpose="fact_source"):
    if purpose not in PURPOSES: raise ValueError("purpose must be one of " + ", ".join(PURPOSES))
    if tier not in ("A", "B", "C", "D"): raise ValueError("tier must be A, B, C or D")
    claim, quote = str(claim).strip()[:MAX_CLAIM], str(quote).strip()[:MAX_QUOTE]
    if not claim or not quote: raise ValueError("claim and quote are required")
    rec = {"url": url, "claim": claim, "quote": quote, "tier": tier, "purpose": purpose, "retrieved_at": now or time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "method": "fetched by Editora AI; quote text-matched against page"}
    try:
        page = (fetch or netguard.fetch)(url)
        rec["page_sha256"] = hashlib.sha256(page.encode()).hexdigest()
        rec["status"] = "quote_found" if verify.norm(quote) in verify.norm(page) else "quote_not_found"
    except Exception as e:
        rec["status"] = "fetch_failed"; rec["detail"] = f"{type(e).__name__}: {e}"[:200]
    rec["meaning"] = "The page contained this text when read. Not proof the claim is true or that it sells."
    return rec

def save(folder, rec):
    p = os.path.join(folder, STORE)
    items = load(folder); items.append(rec)
    with open(p, "w") as f: json.dump(items, f, indent=1)
    return len(items)

def load(folder):
    p = os.path.join(folder, STORE)
    if not os.path.exists(p): return []
    with open(p) as f: return json.load(f)
