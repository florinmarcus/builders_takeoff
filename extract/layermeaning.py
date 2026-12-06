"""P121 step 5: what each CAD layer of a sheet means, read once by a model and cached.

Code lists the sheet's layers with plain facts (lines, length on paper, share drawn as close pairs, typical line
length) and draws each layer alone in a small numbered picture, all in the same frame (`layers.png`). One headless
claude -p with the Read tool reads the list and the picture and gives each layer a kind (KINDS). Code keeps the
scale, the pairs and the sums; the model only says what a layer is.

The answer is cached by the page's file hash and the prompt version: `layers.<sha12>.json` in OUT.

    python -m extract.layermeaning PDF [--page 1] --out DIR [--model opus]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

from extract.llm import first_json
from extract.transcribe import command
from extract.vectors import PAIR_GAP_MM, clip, length, paired, scale_of, segments_by_layer

PROMPT = Path(__file__).with_name("prompts") / "layermeaning.v1.md"
KINDS = ("board", "wall_external", "wall_internal", "wall_existing", "stud_frame", "hatch", "insulation", "opening",
         "fixture", "annotation", "structure", "roof", "site", "services", "other")
MIN_LINES = 3
MAX_TILES = 36
TILE_PX = 400
PAIR_SAMPLE = 3000          # pairing is slow on hatches; share of close pairs from the first lines only


def facts(segs: dict[str, list], scale: int | None) -> list[dict]:
    """One row per layer with at least MIN_LINES lines, longest first."""
    rows = []
    for lay, ss in segs.items():
        if len(ss) < MIN_LINES:
            continue
        ls = [length(s) for s in ss]
        tot = sum(ls)
        row = {"layer": lay, "lines": len(ss), "paper_m": round(tot / 1000, 3),
               "median_line_mm": round(statistics.median(ls), 2)}
        if scale:
            sample = ss[:PAIR_SAMPLE]
            pr = paired(sample, (PAIR_GAP_MM[0] / scale, PAIR_GAP_MM[1] / scale))
            st = sum(length(s) for s in sample) or 1
            row["paired_share"] = round(sum(length(s) for s, p in zip(sample, pr) if p) / st, 2)
        rows.append(row)
    rows.sort(key=lambda r: -r["paper_m"])
    for i, r in enumerate(rows, 1):
        r["n"] = i
    return rows


def contact_sheet(segs: dict[str, list], rows: list[dict], png: Path) -> int:
    """Each listed layer alone, black on white, in a numbered tile; all tiles share one frame: where 98% of the lines
    are, so the title block and a far legend fall outside. Returns tiles drawn."""
    import pymupdf
    shown = rows[:MAX_TILES]
    pts = [v for r in shown for s in segs[r["layer"]] for v in ((s[0], s[1]), (s[2], s[3]))]
    if not pts:
        return 0
    xs, ys = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
    lo, hi = len(pts) // 100, len(pts) - 1 - len(pts) // 100      # where most lines are: the plan, not the title block
    x0, x1, y0, y1 = xs[lo], xs[hi], ys[lo], ys[hi]
    w, h = max(x1 - x0, 1), max(y1 - y0, 1)
    cols = min(6, len(shown))
    rws = math.ceil(len(shown) / cols)
    th = TILE_PX * min(1.5, max(0.5, h / w))
    doc = pymupdf.open()
    pg = doc.new_page(width=cols * TILE_PX, height=rws * th)
    k = min((TILE_PX - 20) / w, (th - 40) / h)
    for i, r in enumerate(shown):
        ox, oy = (i % cols) * TILE_PX, (i // cols) * th
        pg.draw_rect(pymupdf.Rect(ox + 2, oy + 2, ox + TILE_PX - 2, oy + th - 2), color=(0.7, 0.7, 0.7), width=0.5)
        pg.insert_text((ox + 8, oy + 22), f"{r['n']}", fontsize=18, color=(0.85, 0, 0))
        sh = pg.new_shape()
        clip_box = (x0, y0, x1, y1)
        for s in (c for c in (clip(s, clip_box) for s in segs[r["layer"]]) if c):
            sh.draw_line((ox + 10 + (s[0] - x0) * k, oy + 30 + (s[1] - y0) * k),
                         (ox + 10 + (s[2] - x0) * k, oy + 30 + (s[3] - y0) * k))
        sh.finish(color=(0, 0, 0), width=0.4)
        sh.commit()
    png.parent.mkdir(parents=True, exist_ok=True)
    pg.get_pixmap(matrix=pymupdf.Matrix(1.0, 1.0)).save(str(png))
    doc.close()
    return len(shown)


def page_key(pdf: Path, page: int) -> str:
    h = hashlib.sha256(pdf.read_bytes())
    h.update(f"|{page}|{PROMPT.name}".encode())
    return h.hexdigest()[:12]


def prepare(pdf: Path, page: int, out: Path) -> dict:
    """The list and the picture the model reads; also written as layers_in.json."""
    segs, texts = segments_by_layer(pdf, page)
    scale, how = scale_of(texts)
    rows = facts(segs, scale)
    tiles = contact_sheet(segs, rows, out / "layers.png")
    data = {"file": pdf.name, "page": page, "scale": scale, "scale_from": how, "tiles": tiles, "layers": rows}
    (out / "layers_in.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return data


def prompt_for(data: dict) -> str:
    lines = [f"{r['n']}. {r['layer']!r}: {r['lines']} lines, {r['paper_m']} m on paper, typical line "
             f"{r['median_line_mm']} mm" + (f", {int(100 * r['paired_share'])}% in close pairs" if 'paired_share' in r
                                            else "") + ("" if r["n"] <= data["tiles"] else " (no picture)")
             for r in data["layers"]]
    return PROMPT.read_text(encoding="utf-8").replace("{layers}", "\n".join(lines))


def read(answer_obj: dict, data: dict) -> dict[str, dict]:
    """The model's answer as {layer: {kind, why}}; a kind not in KINDS, or a missing layer, is 'other' and said."""
    by_n = {r["n"]: r["layer"] for r in data["layers"]}
    out = {lay: {"kind": "other", "why": "not answered"} for lay in by_n.values()}
    for a in answer_obj.get("layers") or []:
        if not isinstance(a, dict) or a.get("n") not in by_n:
            continue
        kind = a.get("kind") if a.get("kind") in KINDS else "other"
        out[by_n[a["n"]]] = {"kind": kind, "why": str(a.get("why") or "")[:200]}
    return out


def meaning(pdf: Path, page: int, out: Path, model: str = "opus", budget: float = 1.0, timeout: float = 600) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    cache = out / f"layers.{page_key(pdf, page)}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    data = prepare(pdf, page, out)
    res = {"file": pdf.name, "page": page, "prompt": PROMPT.name, "scale": data["scale"]}
    try:
        p = subprocess.run(command(shutil.which("claude"), model, budget), cwd=out, input=prompt_for(data),
                           capture_output=True, text=True, encoding="utf-8", timeout=timeout)
        o = json.loads(p.stdout)
        answer = "" if o.get("is_error") else str(o.get("result") or "")
        if o.get("is_error"):
            res["error"] = str(o.get("result") or o.get("api_error") or "error")
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as e:
        answer, res["error"] = "", type(e).__name__
    res["layers"] = read(first_json(answer) or {}, data)
    if "error" not in res:                       # only a real answer is cached
        cache.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.layermeaning", description=__doc__.split("\n")[0])
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", default="opus")
    a = ap.parse_args(argv)
    r = meaning(a.pdf, a.page, a.out, a.model)
    print(json.dumps(r, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
