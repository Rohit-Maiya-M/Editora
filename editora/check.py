"""Pre-upload checks. Pure Python (pypdf). Local files only; no network, no writes.
Statuses: OK = verified rule met; FAIL = verified rule broken; WARN = could not verify (never a pass)."""
import json, os, sys
from pypdf import PdfReader
from .rules import VERIFIED, UNVERIFIED

def fonts_embedded(reader):
    bad, seen = set(), 0
    for page in reader.pages:
        res = page.get("/Resources") or {}
        fd = res.get("/Font")
        for name, ref in (fd.get_object().items() if fd else []):
            f = ref.get_object(); seen += 1
            desc = f.get("/FontDescriptor")
            if f.get("/Subtype") == "/Type0":
                d0 = f["/DescendantFonts"][0].get_object(); desc = d0.get("/FontDescriptor")
            ok = False
            if desc is not None:
                d = desc.get_object()
                ok = any(k in d for k in ("/FontFile", "/FontFile2", "/FontFile3"))
            if not ok:
                bad.add(str(f.get("/BaseFont", name)))
    return seen, sorted(bad)

def has_images(reader):
    for page in reader.pages:
        res = page.get("/Resources") or {}
        xo = res.get("/XObject")
        for _, ref in (xo.get_object().items() if xo else []):
            if ref.get_object().get("/Subtype") == "/Image":
                return True
    return False

def check_interior(path, trim_in=(8.5, 11.0)):
    r = PdfReader(path); out = []; n = len(r.pages)
    out.append(("FAIL" if not 24 <= n <= 828 else "OK", f"page count {n} within 24-828"))
    out.append(("WARN", "page-count range depends on ink/paper/trim: " + VERIFIED["pages_min_max"][0]))
    wrong = {(round(float(p.mediabox.width) / 72, 3), round(float(p.mediabox.height) / 72, 3)) for p in r.pages} - {trim_in}
    out.append(("FAIL" if wrong else "OK", f"all pages {trim_in[0]}x{trim_in[1]} in (no-bleed layout)" + (f"; found {sorted(wrong)}" if wrong else "")))
    seen, bad = fonts_embedded(r)
    out.append(("FAIL" if bad or not seen else "OK", f"{seen} font reference(s) checked; not embedded: {bad or 'none'}"))
    out.append(("WARN" if has_images(r) else "OK", "interior has raster images: DPI not measured by this checker" if has_images(r) else "no raster images in interior (vector only); DPI check not applicable"))
    return out

def check_cover(path, interior_pages):
    r = PdfReader(path); p = r.pages[0]
    w, h = float(p.mediabox.width) / 72, float(p.mediabox.height) / 72
    b = VERIFIED["bleed_in"][0]; sp = interior_pages * VERIFIED["spine_white_paper_per_page_in"][0]
    ew, eh = b + 8.5 + sp + 8.5 + b, 11 + 2 * b
    ok = abs(w - ew) < 0.01 and abs(h - eh) < 0.01
    seen, bad = fonts_embedded(r)
    return [("OK" if ok else "FAIL", f"cover {w:.3f}x{h:.3f} in vs formula {ew:.3f}x{eh:.3f} (white paper, {interior_pages} pages)"),
            ("FAIL" if bad or not seen else "OK", f"cover fonts embedded (not embedded: {bad or 'none'})"),
            ("OK" if len(r.pages) == 1 else "FAIL", "cover is one page")]

def check_meta(m):
    t = (m.get("title", "") + " " + m.get("subtitle", "")).strip()
    out = [("FAIL" if not m.get("title") or len(t) >= 200 else "OK", f"title+subtitle {len(t)} chars; rule: {VERIFIED['title_subtitle'][0]}"),
           ("FAIL" if not m.get("description") else "OK", "description present")]
    d = m.get("ai_disclosure_draft") or {}
    out.append(("FAIL" if not all(k in d for k in ("text", "images", "translation")) else "OK", "AI-disclosure draft covers text/images/translation (owner answers KDP truthfully)"))
    out.append(("NEEDS_INPUT" if not m.get("author") else "OK", "author name set" if m.get("author") else "author name not set (owner must provide it)"))
    return out

def run(interior, cover, meta_path):
    from .build import load_meta
    m = load_meta(os.path.dirname(os.path.abspath(meta_path)))
    res = check_interior(interior)
    n = len(PdfReader(interior).pages)
    res += check_cover(cover, n) + check_meta(m) + [("WARN", "not verified: " + u) for u in UNVERIFIED]
    return res

if __name__ == "__main__":
    res = run(*sys.argv[1:4])
    for s, msg in res: print(f"[{s}] {msg}")
    print("RESULT:", "FAIL" if any(s == "FAIL" for s, _ in res) else ("NEEDS_INPUT" if any(s == "NEEDS_INPUT" for s, _ in res) else "no verified-rule failures (WARNs remain; this is not KDP acceptance)"))
    sys.exit(1 if any(s == "FAIL" for s, _ in res) else 0)
