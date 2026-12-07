"""Research stage. Reads the stored evidence file the agent gathered. It does NOT search the web at run time.
Tier A = industry data in a trade publication; tier C = third-party blog. Nothing here proves sales."""
import json, os
from .build import ROOT

def shortlist(path=None, ingested=None):
    with open(path or os.path.join(ROOT, "data", "research_evidence.json")) as f:
        d = json.load(f)
    niches = d["niches"]
    ranked = sorted([n for n in niches if n.get("score_in_source") is not None], key=lambda n: -n["score_in_source"])
    return {"read_on": d["read_on"], "mode": "stored evidence, not live research", "ranked_tier_c_only": ranked,
            "crowded_note": [n for n in niches if n.get("score_in_source") is None],
            "industry_context": [i for i in d.get("industry_context", []) if i.get("page_read")],
            "unverified_leads": [i for i in d.get("industry_context", []) if not i.get("page_read")], "caveats": d["caveats"], "conclusion": d.get("conclusion", ""),
            "owner_added": summarize_ingested(ingested or []),
            "strength": "weak", "strength_note": "Fixed at weak. Source tier and number of sources never raise it automatically; a person must judge relevance, independence and method."}

def summarize_ingested(items):
    """Only records with purpose 'market_demand' count as market evidence; fact sources and UI examples are listed apart."""
    c = {"total": len(items), "market_records": 0, "market_quote_found": 0, "other_records": 0, "quote_found": 0, "quote_not_found": 0, "fetch_failed": 0}
    for e in items:
        c[e["status"]] = c.get(e["status"], 0) + 1
        if e.get("purpose") == "market_demand":
            c["market_records"] += 1; c["market_quote_found"] += e["status"] == "quote_found"
        else: c["other_records"] += 1
    c["read"] = ("No evidence added yet." if not items else
                 f"{c['market_records']} record(s) marked as market evidence ({c['market_quote_found']} with the quote found); {c['other_records']} other record(s) (fact sources or examples) do not count toward demand. "
                 "A found quote shows what a page said. It does not show the claim is true, relevant or independent, and it does not raise the strength rating.")
    return c
