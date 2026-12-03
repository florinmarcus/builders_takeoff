"""Step 1 of ADR 0028: the page list, and each page rendered as an overview plus tiles, with its text layer.

Code lists every page of every PDF in the job folder, so none can be missed. Each page gets a ref (P001..), in
file-name order then page order. For a drawing page we also write:

    pages/P007/overview.png      the whole sheet, long edge OVERVIEW_PX
    pages/P007/t_r0c0.png ..     tiles at TILE_DPI, TILE_PX square, OVERLAP_PX overlap; never zoomed out
    pages/P007/words.json        the text layer: every word with its box in mm from the top left

    python -m extract.pages JOB_DIR [--out DIR] [--render]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

MM_PER_PT = 25.4 / 72
OVERVIEW_PX = 1568          # Claude's standard long edge: the overview is for layout, not for reading figures
TILE_DPI = 150              # 2.5 mm text is about 15 px tall
TILE_PX = 2000              # under Claude's high-res long edge (2576)
OVERLAP_PX = 200
DRAWING_MIN_MM = 400        # long edge A3 or above, or any page with many vector lines: a drawing sheet
DRAWING_MIN_LINES = 300
LIST = "pages.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_drawing(w_mm: float, h_mm: float, lines: int) -> bool:
    return max(w_mm, h_mm) >= DRAWING_MIN_MM or lines >= DRAWING_MIN_LINES


def tile_grid(w_px: int, h_px: int, tile: int = TILE_PX, overlap: int = OVERLAP_PX) -> list[tuple[int, int, int, int]]:
    """(row, col, x0, y0) for tiles that cover the whole image; the last row and column are pulled back inside."""
    step = tile - overlap
    cols = max(1, math.ceil((w_px - overlap) / step)) if w_px > tile else 1
    rows = max(1, math.ceil((h_px - overlap) / step)) if h_px > tile else 1
    out = []
    for r in range(rows):
        for c in range(cols):
            x0 = min(c * step, max(0, w_px - tile))
            y0 = min(r * step, max(0, h_px - tile))
            out.append((r, c, x0, y0))
    return out


def list_pages(job: Path) -> list[dict]:
    """Every page of every PDF in the job folder (not in sub-folders), in name order."""
    import pdfplumber
    import pypdfium2 as pdfium
    out = []
    for pdf in sorted(job.glob("*.pdf"), key=lambda p: p.name.lower()):
        digest = sha256(pdf)
        try:
            doc = pdfium.PdfDocument(str(pdf))
        except Exception as e:                       # a broken PDF is listed, not skipped
            out.append({"ref": f"P{len(out) + 1:03d}", "file": pdf.name, "page": None, "sha256": digest,
                        "error": f"cannot open: {type(e).__name__}"})
            continue
        with pdfplumber.open(str(pdf)) as plumb:
            for i in range(len(doc)):
                w, h = doc[i].get_size()
                text = doc[i].get_textpage().get_text_range()
                lines = len(plumb.pages[i].lines) if i < len(plumb.pages) else 0
                w_mm, h_mm = round(w * MM_PER_PT), round(h * MM_PER_PT)
                out.append({"ref": f"P{len(out) + 1:03d}", "file": pdf.name, "page": i + 1, "sha256": digest,
                            "w_mm": w_mm, "h_mm": h_mm, "text_chars": len(text.strip()), "vector_lines": lines,
                            "drawing": is_drawing(w_mm, h_mm, lines)})
        doc.close()
    return out


def words_of(pdf: Path, page: int) -> list[dict]:
    """The text layer of one page: words with boxes in mm from the top left, and whether upright."""
    import pdfplumber
    with pdfplumber.open(str(pdf)) as plumb:
        p = plumb.pages[page - 1]
        ws = p.extract_words(keep_blank_chars=False, extra_attrs=["upright", "size"], return_chars=True)
    return [{"text": word_text(w), "x0": round(w["x0"] * MM_PER_PT, 1), "y0": round(w["top"] * MM_PER_PT, 1),
             "x1": round(w["x1"] * MM_PER_PT, 1), "y1": round(w["bottom"] * MM_PER_PT, 1),
             "upright": bool(w["upright"]), "size_pt": round(w["size"], 1)} for w in ws]


def word_text(w: dict) -> str:
    """A word as it reads. pdfplumber orders the characters of rotated text one way for the whole page, but
    drawings rotate text both ways: text turned to read bottom-to-top (matrix b > 0) is ordered by falling top,
    text turned to read top-to-bottom (b < 0) by rising top."""
    chars = w.get("chars") or []
    if w.get("upright", True) or not chars:
        return w["text"]
    b = chars[0].get("matrix", (1, 0, 0, 1))[1]
    return "".join(c["text"] for c in sorted(chars, key=lambda c: -c["top"] if b > 0 else c["top"]))


def refresh_words(out: Path, job: Path) -> int:
    """Rewrite words.json for every rendered page (after a change to how words are read). Returns pages done."""
    pages = json.loads((out / LIST).read_text())["pages"]
    n = 0
    for p in pages:
        folder = out / "pages" / p["ref"]
        if p.get("render") and folder.exists():
            (folder / "words.json").write_text(json.dumps(words_of(job / p["file"], p["page"])) + "\n")
            n += 1
    return n


def render(pdf: Path, page: int, folder: Path) -> dict:
    """Overview and tiles for one page. {'overview': name, 'tiles': [{name, row, col, x_mm, y_mm, w_mm, h_mm}]}"""
    import pypdfium2 as pdfium
    folder.mkdir(parents=True, exist_ok=True)
    doc = pdfium.PdfDocument(str(pdf))
    pg = doc[page - 1]
    w_pt, h_pt = pg.get_size()
    ov_scale = OVERVIEW_PX / max(w_pt, h_pt)
    pg.render(scale=ov_scale).to_pil().save(folder / "overview.png")
    scale = TILE_DPI / 72
    img = pg.render(scale=scale).to_pil()
    tiles = []
    for r, c, x0, y0 in tile_grid(img.width, img.height):
        name = f"t_r{r}c{c}.png"
        crop = img.crop((x0, y0, min(x0 + TILE_PX, img.width), min(y0 + TILE_PX, img.height)))
        crop.save(folder / name)
        px_mm = 25.4 / TILE_DPI
        tiles.append({"name": name, "row": r, "col": c, "x_mm": round(x0 * px_mm, 1), "y_mm": round(y0 * px_mm, 1),
                      "w_mm": round(crop.width * px_mm, 1), "h_mm": round(crop.height * px_mm, 1)})
    doc.close()
    return {"overview": "overview.png", "tile_dpi": TILE_DPI, "tiles": tiles}


def build(job: Path, out: Path, do_render: bool = False) -> list[dict]:
    pages = list_pages(job)
    out.mkdir(parents=True, exist_ok=True)
    for p in pages:
        if do_render and p.get("drawing") and p.get("page"):
            folder = out / "pages" / p["ref"]
            p["render"] = render(job / p["file"], p["page"], folder)
            (folder / "words.json").write_text(json.dumps(words_of(job / p["file"], p["page"])) + "\n")
    (out / LIST).write_text(json.dumps({"schema": "pages.v1", "job_dir": job.name, "pages": pages}, indent=1) + "\n")
    return pages


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.pages", description=__doc__.split("\n")[0])
    ap.add_argument("job", type=Path)
    ap.add_argument("--out", type=Path, help="default: JOB/extract")
    ap.add_argument("--render", action="store_true", help="render drawing pages and save their text layers")
    a = ap.parse_args(argv)
    pages = build(a.job, a.out or a.job / "extract", a.render)
    d = sum(1 for p in pages if p.get("drawing"))
    print(f"{len(pages)} pages, {d} drawing pages, {sum(1 for p in pages if p.get('error'))} unreadable")
    return 0


if __name__ == "__main__":
    sys.exit(main())
