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
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

MM_PER_PT = 25.4 / 72
OVERVIEW_PX = 1568          # Claude's standard long edge: the overview is for layout, not for reading figures
TILE_DPI = 150              # 2.5 mm text is about 15 px tall
TILE_PX = 2000              # under Claude's high-res long edge (2576)
OVERLAP_PX = 200
DRAWING_MIN_MM = 400        # long edge A3 or above, or any page with many vector lines: a drawing sheet
DRAWING_MIN_LINES = 300
LIST = "pages.json"
RENDER_WORKERS = 4          # pages rendered at once, in processes (threads gain nothing: PyMuPDF holds the GIL)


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


def lines_of(page) -> int:
    """Straight vector line segments on a page (a drawing sheet has thousands)."""
    return sum(1 for d in page.get_drawings() for it in d["items"] if it[0] == "l")


def list_pages(job: Path) -> list[dict]:
    """Every page of every PDF in the job folder (not in sub-folders), in name order."""
    import pymupdf
    out = []
    for pdf in sorted(job.glob("*.pdf"), key=lambda p: p.name.lower()):
        digest = sha256(pdf)
        try:
            doc = pymupdf.open(str(pdf))
        except Exception as e:                       # a broken PDF is listed, not skipped
            out.append({"ref": f"P{len(out) + 1:03d}", "file": pdf.name, "page": None, "sha256": digest,
                        "error": f"cannot open: {type(e).__name__}"})
            continue
        for i, pg in enumerate(doc):
            w_mm, h_mm = round(pg.rect.width * MM_PER_PT), round(pg.rect.height * MM_PER_PT)
            lines = lines_of(pg)
            out.append({"ref": f"P{len(out) + 1:03d}", "file": pdf.name, "page": i + 1, "sha256": digest,
                        "w_mm": w_mm, "h_mm": h_mm, "text_chars": len(pg.get_text().strip()),
                        "vector_lines": lines, "drawing": is_drawing(w_mm, h_mm, lines)})
        doc.close()
    return out


def words_of(pdf: Path, page: int) -> list[dict]:
    """The text layer of one page: words with boxes in mm from the top left, whether upright, and font size.
    MuPDF reads each line along its own direction, so text turned either way comes out in reading order."""
    import pymupdf
    with pymupdf.open(str(pdf)) as doc:
        pg = doc[page - 1]
        line_info = {}
        for b in pg.get_text("dict")["blocks"]:
            for li, ln in enumerate(b.get("lines", [])):
                size = ln["spans"][0]["size"] if ln.get("spans") else 0
                line_info[(b["number"], li)] = (abs(ln["dir"][1]) < 0.5, size)
        ws = pg.get_text("words")
    out = []
    for x0, y0, x1, y1, text, bno, lno, _ in ws:
        upright, size = line_info.get((bno, lno), (True, 0))
        out.append({"text": text, "x0": round(x0 * MM_PER_PT, 1), "y0": round(y0 * MM_PER_PT, 1),
                    "x1": round(x1 * MM_PER_PT, 1), "y1": round(y1 * MM_PER_PT, 1),
                    "upright": upright, "size_pt": round(size, 1)})
    return out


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
    import pymupdf
    folder.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(str(pdf)) as doc:
        pg = doc[page - 1]
        w_pt, h_pt = pg.rect.width, pg.rect.height
        ov = OVERVIEW_PX / max(w_pt, h_pt)
        pg.get_pixmap(matrix=pymupdf.Matrix(ov, ov)).save(str(folder / "overview.png"))
        full = pg.get_pixmap(dpi=TILE_DPI)
        w_px, h_px = full.width, full.height
        tiles = []
        px_mm = 25.4 / TILE_DPI
        for r, c, x0, y0 in tile_grid(w_px, h_px):
            name = f"t_r{r}c{c}.png"
            x1, y1 = min(x0 + TILE_PX, w_px), min(y0 + TILE_PX, h_px)
            clip = pymupdf.Rect(x0 * 72 / TILE_DPI, y0 * 72 / TILE_DPI, x1 * 72 / TILE_DPI, y1 * 72 / TILE_DPI)
            pg.get_pixmap(dpi=TILE_DPI, clip=clip).save(str(folder / name))
            tiles.append({"name": name, "row": r, "col": c, "x_mm": round(x0 * px_mm, 1), "y_mm": round(y0 * px_mm, 1),
                          "w_mm": round((x1 - x0) * px_mm, 1), "h_mm": round((y1 - y0) * px_mm, 1)})
    return {"overview": "overview.png", "tile_dpi": TILE_DPI, "tiles": tiles}


def _render_one(job: Path, out: Path, p: dict) -> dict:
    """Renders one page and writes its text layer. Returns the render info (run in a worker process, so the caller stores it)."""
    folder = out / "pages" / p["ref"]
    info = render(job / p["file"], p["page"], folder)
    (folder / "words.json").write_text(json.dumps(words_of(job / p["file"], p["page"])) + "\n")
    return info


def build(job: Path, out: Path, do_render: bool = False, workers: int = RENDER_WORKERS) -> list[dict]:
    pages = list_pages(job)
    out.mkdir(parents=True, exist_ok=True)
    todo = [p for p in pages if do_render and p.get("drawing") and p.get("page")]
    # Each page is independent (its own PDF handle and folder). Processes, not threads: PyMuPDF does not run in parallel
    # under threads (measured 1.01x on 40 pages); in processes it did 2.8x with byte-identical output.
    with ProcessPoolExecutor(max_workers=max(1, workers)) as ex:
        renders = ex.map(_render_one, [job] * len(todo), [out] * len(todo), todo)
        for p, info in zip(todo, renders):
            p["render"] = info
    (out / LIST).write_text(json.dumps({"schema": "pages.v1", "job_dir": str(job.resolve()), "pages": pages}, indent=1) + "\n")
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
