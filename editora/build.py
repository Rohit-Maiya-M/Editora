"""Build interior PDF, full-wrap cover PDF, solutions, and a listing file. Needs: reportlab."""
import json, os, re, sys
from reportlab.lib.pagesizes import inch
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from . import wordsearch
from .rules import VERIFIED

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

class PlacementError(RuntimeError):
    def __init__(self, title): super().__init__(f"Puzzle '{title}': words could not be placed in the grid"); self.title = title

class ConfigError(Exception): pass

def _read_json(path, what):
    try:
        with open(path) as f: return json.load(f)
    except FileNotFoundError: raise ConfigError(f"{what} is missing ({os.path.basename(path)}).")
    except ValueError as e: raise ConfigError(f"{what} ({os.path.basename(path)}) is not valid JSON: {e}. Fix or delete it.")

def load_meta(root=None):
    root = root or ROOT
    meta = _read_json(os.path.join(root, "metadata.json"), "Book details file")
    if not isinstance(meta, dict): raise ConfigError("metadata.json must be a JSON object.")
    cfg_path = os.path.join(root, "config.json")
    cfg = _read_json(cfg_path, "Your details file") if os.path.exists(cfg_path) else {}
    if not isinstance(cfg, dict): raise ConfigError("config.json must be an object like {\"author\": \"...\"}.")
    for k in ("author", "title", "subtitle"):
        if cfg.get(k):
            if not isinstance(cfg[k], str): raise ConfigError(f"{k} in config.json must be plain text.")
            meta[k] = cfg[k]
    limits = {"title": 200, "subtitle": 200, "author": 80, "description": 2000,
              "intro": 1200, "how_to_play": 1200}
    defaults = {"intro": "Take your time and enjoy these large-print word searches. Each puzzle follows a simple theme, with answers at the back of the book.",
                "how_to_play": "Find every word in the list. Words run left to right, top to bottom, or diagonally down to the right. Circle each word when you find it. Letters can be shared between words.\n\nAnswers are at the back of the book."}
    for k, limit in limits.items():
        value = meta.get(k, defaults.get(k, ""))
        if not isinstance(value, str) or len(value) > limit or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", value):
            raise ConfigError(f"{k} in metadata.json must be plain text of at most {limit} characters.")
        meta[k] = value
    for k in ("title", "subtitle"):
        if not isinstance(meta.get(k), str) or not meta[k].strip(): raise ConfigError(f"{k} in metadata.json must be non-empty plain text.")
    if not isinstance(meta.get("author"), str): raise ConfigError("author in metadata.json must be plain text.")
    for k in ("cover_title_lines", "copyright_lines"):
        lines = meta.get(k)
        if not isinstance(lines, list) or not all(isinstance(x, str) and len(x) <= 120 and not re.search(r"[\x00-\x1f\x7f]", x) for x in lines):
            raise ConfigError(f"{k} in metadata.json must be a list of short plain-text lines.")
    meta["copyright_lines"] = [l.replace("{author}", meta["author"] or "[author name not set]") for l in meta["copyright_lines"]]
    return meta
W, H = 8.5 * inch, 11 * inch
SIZE = 13

def draw_text_page(c, heading, text):
    c.setFont("Bold", 22); c.drawString(1 * inch, H - 1.4 * inch, heading)
    c.setFont("Body", 15)
    y = H - 2.1 * inch
    for paragraph in text.splitlines():
        if not paragraph.strip():
            y -= 12
            continue
        for line in simpleSplit(paragraph, "Body", 15, W - 2 * inch):
            if y < 0.8 * inch: raise ConfigError(f"{heading} text does not fit on one page; shorten it.")
            c.drawString(1 * inch, y, line); y -= 22
    c.showPage()

def draw_note(c, text):
    if not text: return
    lines = simpleSplit(text, "Body", 12, W - 1.2 * inch)
    c.setFont("Body", 12)
    for i, line in enumerate(lines):
        c.drawCentredString(W / 2, 0.48 * inch + (len(lines) - i - 1) * 14, line)

def fonts():
    pdfmetrics.registerFont(TTFont("Body", os.path.join(ROOT, "fonts", "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("Bold", os.path.join(ROOT, "fonts", "DejaVuSans-Bold.ttf")))

def newcanvas(path, size):
    # initialFontName avoids reportlab's default non-embedded Helvetica reference.
    return canvas.Canvas(path, pagesize=size, initialFontName="Body", pageCompression=1)

def draw_grid(c, grid, x0, y0, cell, font, hl=None):
    n = len(grid)
    if hl:
        c.setStrokeColorRGB(0.78, 0.78, 0.78); c.setLineWidth(cell * 0.72); c.setLineCap(1)
        for w, (r, k, dr, dc) in hl.items():
            xs, ys = x0 + k * cell + cell / 2, y0 + (n - 1 - r) * cell + cell / 2
            c.line(xs, ys, xs + dc * (len(w) - 1) * cell, ys - dr * (len(w) - 1) * cell)
        c.setStrokeColorRGB(0, 0, 0); c.setLineCap(0)
    c.setLineWidth(0.6)
    c.rect(x0, y0, cell * n, cell * n)
    c.setFont("Bold", font)
    for r in range(n):
        for k in range(n):
            c.drawCentredString(x0 + k * cell + cell / 2, y0 + (n - 1 - r) * cell + cell * 0.5 - font * 0.35, grid[r][k])

def build_interior(themes, meta, out, seed_offset=0):
    fonts(); c = newcanvas(out, (W, H)); puzzles = []
    c.setTitle(meta["title"]); c.setAuthor(meta["author"])
    c.setFont("Bold", 34)
    for i, line in enumerate(meta["cover_title_lines"]):
        c.drawCentredString(W / 2, H - 3.2 * inch - i * 0.6 * inch, line)
    c.setFont("Body", 15); c.drawCentredString(W / 2, H - 4.7 * inch, meta["subtitle"])
    if meta["author"]: c.drawCentredString(W / 2, 2 * inch, meta["author"])
    c.showPage()
    c.setFont("Body", 11)
    for i, l in enumerate(meta["copyright_lines"]):
        c.drawString(1 * inch, H - 1.5 * inch - i * 18, l)
    c.showPage()
    draw_text_page(c, "Welcome", meta["intro"])
    draw_text_page(c, "How to play", meta["how_to_play"])
    for n, t in enumerate(themes, 1):
        try:
            grid, placed = wordsearch.generate([w.upper() for w in t["words"]], SIZE, seed=1000 + n + seed_offset)
        except RuntimeError:
            raise PlacementError(t["title"])
        for w in t["words"]:
            assert wordsearch.count_occurrences(grid, w) >= 1, (t["title"], w)
        puzzles.append((t["title"], grid, placed))
        c.setFont("Bold", 22); c.drawString(1 * inch, H - 1.1 * inch, f"Puzzle {n}: {t['title']}")
        cell = 0.5 * inch
        draw_grid(c, grid, (W - cell * SIZE) / 2, H - 1.5 * inch - cell * SIZE, cell, 24)
        c.setFont("Bold", 15)
        ws = t["words"]; y0 = 2.15 * inch
        for j, w in enumerate(ws):
            c.drawString(1.4 * inch + (j % 3) * 2.2 * inch, y0 - (j // 3) * 0.38 * inch, w)
        draw_note(c, t.get("note", ""))
        c.showPage()
    c.setFont("Bold", 26); c.drawCentredString(W / 2, H / 2, "Answers"); c.showPage()
    per, cell = 4, 0.23 * inch
    for s in range(0, len(puzzles), per):
        c.setFont("Bold", 12)
        for k, (title, grid, placed) in enumerate(puzzles[s:s + per]):
            col, row = k % 2, k // 2
            x0 = 1.0 * inch + col * 3.65 * inch
            y0 = H - 1.2 * inch - (row + 1) * 4.7 * inch + 0.9 * inch
            c.setFont("Bold", 12); c.drawString(x0, y0 + cell * SIZE + 8, f"Puzzle {s + k + 1}: {title}")
            draw_grid(c, grid, x0, y0, cell, 11, hl=placed)
        c.showPage()
    c.save()
    return len(puzzles)

def page_count(pdf):
    from pypdf import PdfReader
    return len(PdfReader(pdf).pages)

def build_cover(meta, pages, out, paper="white", grid_letters=None):
    if paper != "white":
        raise ValueError("only the white-paper spine formula is verified")
    from reportlab.lib.utils import simpleSplit
    fonts()
    bleed = VERIFIED["bleed_in"][0] * inch
    spine = pages * VERIFIED["spine_white_paper_per_page_in"][0] * inch
    cw, ch = bleed + W + spine + W + bleed, H + 2 * bleed
    c = newcanvas(out, (cw, ch)); c.setTitle(meta["title"] + " cover")
    green, cream, gold = (0.10, 0.27, 0.20), (0.96, 0.93, 0.84), (0.93, 0.76, 0.25)
    c.setFillColorRGB(*cream); c.rect(0, 0, cw, ch, fill=1, stroke=0)
    fx = bleed + W + spine                      # left edge of front cover
    c.setFillColorRGB(*green); c.rect(fx, 0, cw - fx, ch, fill=1, stroke=0)
    cx = fx + (W + bleed) / 2                   # centre of the front trim area
    c.setStrokeColorRGB(*gold); c.setLineWidth(3)
    c.rect(fx + 0.45 * inch, 0.6 * inch, W - 0.9 * inch, ch - 1.2 * inch, fill=0, stroke=1)
    c.setFillColorRGB(*gold); c.setFont("Bold", 22)
    c.drawCentredString(cx, ch - 1.35 * inch, "LARGE PRINT")
    c.setFillColorRGB(1, 1, 1); c.setFont("Bold", 54)
    for i, line in enumerate(meta["cover_title_lines"][1:] or meta["cover_title_lines"]):
        c.drawCentredString(cx, ch - 2.35 * inch - i * 0.95 * inch, line)
    c.setFont("Body", 20); c.drawCentredString(cx, ch - 3.55 * inch, "for seniors")
    # motif: 7x7 letter tiles with one highlighted word
    import random, string
    rng = random.Random(7)
    grid = grid_letters or [[rng.choice(string.ascii_uppercase) for _ in range(7)] for _ in range(7)]
    tile = 0.62 * inch; gx = cx - tile * 3.5; gy = ch - 4.3 * inch - tile * 7
    for r in range(7):
        for k in range(7):
            hot = (r == 3)
            c.setFillColorRGB(*(gold if hot else cream)); c.roundRect(gx + k * tile + 2, gy + (6 - r) * tile + 2, tile - 4, tile - 4, 5, fill=1, stroke=0)
            c.setFillColorRGB(*green); c.setFont("Bold", 26)
            ch_ = "PUZZLES"[k] if hot else grid[r][k]
            c.drawCentredString(gx + k * tile + tile / 2, gy + (6 - r) * tile + tile * 0.28, ch_)
    c.setFillColorRGB(1, 1, 1); c.setFont("Bold", 22)
    c.drawCentredString(cx, 1.55 * inch, "30 themed puzzles + answers")
    if meta["author"]:
        c.setFont("Body", 18); c.drawCentredString(cx, 1.05 * inch, meta["author"])
    # back cover
    bx, bw = bleed + 0.75 * inch, W - 1.5 * inch
    c.setFillColorRGB(*green); c.setFont("Bold", 26); c.drawString(bx, ch - 1.5 * inch, "Easy on the eyes")
    c.setFont("Body", 15)
    y = ch - 2.1 * inch
    for line in simpleSplit(meta["description"], "Body", 15, bw):
        c.drawString(bx, y, line); y -= 0.27 * inch
    y -= 0.2 * inch; c.setFont("Bold", 15)
    for l in ["Big, bold letters on 8.5 x 11 pages", "13 x 13 grids with 12 words each", "Answer key at the back of the book"]:
        c.setFillColorRGB(*gold); c.circle(bx + 0.08 * inch, y + 0.06 * inch, 0.06 * inch, fill=1, stroke=0)
        c.setFillColorRGB(*green); c.drawString(bx + 0.3 * inch, y, l); y -= 0.38 * inch
    c.save()
    return cw / inch, ch / inch, spine / inch

def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(ROOT, "data", "themes.json"), encoding="utf-8") as f: themes = json.load(f)
    meta = load_meta()
    interior = os.path.join(out_dir, "interior.pdf")
    n = build_interior(themes, meta, interior)
    pages = page_count(interior)
    cover = os.path.join(out_dir, "cover_fullwrap.pdf")
    cw, ch, sp = build_cover(meta, pages, cover)
    print(f"{n} puzzles, interior {pages} pages, cover {cw:.3f}x{ch:.3f} in, spine {sp:.3f} in")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "output"))
