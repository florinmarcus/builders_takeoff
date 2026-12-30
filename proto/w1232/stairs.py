"""Scratch (W1.326): the stairs of one floor. Code finds the places and draws every line with an id; a fresh AI session names the lines; code measures.

    python proto/w1232/stairs.py CONFIG.json RUN_DIR find
    python proto/w1232/stairs.py CONFIG.json RUN_DIR ask [--model opus]      two blind looks at each place
    python proto/w1232/stairs.py CONFIG.json RUN_DIR measure                 also writes RUN_DIR/stairs.json and RUN_DIR/stair_runs.json, which the list reads (W1.372, W1.352)

CONFIG: {"pdf": ..., "page": 0, "scale": 100, "box": [left, top, right, bottom] of the plan as parts of the page}. It and the run stay outside git.
Design: architecture/design/bim-reader-job.md, "Stairs and their openings".
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).parent)]
from bim.bimmodel import geometry as g
from bim.reader.job import stair_lines
from bim.reader.job.door_sheet import read_door_sheet
from bim.reader.job.stair_cut import UpTo, up_to_cut
from bim.reader.job.stair_labels import CUT, LABELS, Found, once, settle
from bim.reader.job.stair_offer import opening
from bim.reader.job.stair_runs import levels, run_of
from bim.reader.job.stairs import Word
from trace_walls import PROMPTS, ask, wrong

PT = 72 / 25.4
WIDE_PX = 1500
QUARTER = 0.56                # a quarter's side to the whole's: they overlap, so no line is seen only at an edge
NOW, LOOKS = "v1", ("look_1", "look_2")
COLOURS = [(0.85, 0, 0), (0, 0.35, 0.9), (0, 0.55, 0.1), (0.75, 0, 0.75), (0.9, 0.45, 0), (0, 0.55, 0.6), (0.45, 0.25, 0.1)]


def read(config: dict) -> tuple[list, list, float, list]:
    """The plan's lines and words in metres, y up; metres to a millimetre of the page; and the lines without those drawn in dashes."""
    pdf, page, k = Path(config["pdf"]), config.get("page", 0), config["scale"] / 1000
    sheet = read_door_sheet(pdf, page)
    rect = pymupdf.open(pdf)[page].rect
    left, top, right, bottom = (f * d / PT * k for f, d in zip(config["box"], (rect.width, rect.height) * 2, strict=True))

    def here(p):
        return left <= p[0] <= right and top <= -p[1] <= bottom
    words = [Word(t, ((q[0] + q[2]) / 2 * k, -(q[1] + q[3]) / 2 * k)) for t, q in sheet.words]
    every, solid = ([s for s in some if here(s[0]) and here(s[1])] for some in (sheet.lines(config["scale"], areas=False), sheet.solid(config["scale"])))
    return every, [w for w in words if here(w.at)], k, solid


def draw(config: dict, place: stair_lines.Place, k: float, out: Path) -> None:
    """One place as printed (plan.png), then with every line offered in a colour and its id on it, whole (ids.png) and in four quarters (ids_1.png ...)."""
    page = pymupdf.open(config["pdf"])[config.get("page", 0)]
    x0, y0, x1, y1 = place.box
    m = stair_lines.NEAR_M + 0.1
    whole = pymupdf.Rect((x0 - m) / k * PT, -(y1 + m) / k * PT, (x1 + m) / k * PT, -(y0 - m) / k * PT)
    w, h = whole.width * QUARTER, whole.height * QUARTER
    quarters = [pymupdf.Rect(x, y, x + w, y + h) for y in (whole.y0, whole.y1 - h) for x in (whole.x0, whole.x1 - w)]
    for name, clip in [("ids", whole), *((f"ids_{i + 1}", q) for i, q in enumerate(quarters))]:
        zoom = WIDE_PX / max(clip.width, clip.height)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip)
        if name == "ids":
            pix.save(out / "plan.png")
        on = [[pymupdf.Point((q[0] / k * PT - clip.x0) * zoom, (-q[1] / k * PT - clip.y0) * zoom) for q in o.points] for o in place.lines]
        coloured(pix, on, [o.id for o in place.lines]).save(out / f"{name}.png")


def coloured(pix: pymupdf.Pixmap, lines: list[list[pymupdf.Point]], ids: list[str]) -> pymupdf.Pixmap:
    """The picture, paler, with the lines over it and an id on each that is seen in it."""
    p = pymupdf.open().new_page(width=pix.width, height=pix.height)
    p.insert_image(p.rect, pixmap=pix)
    p.draw_rect(p.rect, color=None, fill=(1, 1, 1), fill_opacity=0.6)
    tags: list[pymupdf.Rect] = []
    for i, pts in enumerate(lines):
        p.draw_polyline(pts, color=COLOURS[i % len(COLOURS)], width=2.2)
    for i, (pts, name) in enumerate(zip(lines, ids, strict=True)):
        if spot := tag_spot(pts, len(name), p.rect, tags):
            tags.append(spot)
            p.draw_rect(spot, color=COLOURS[i % len(COLOURS)], fill=(1, 1, 1), width=0.8)
            p.insert_text((spot.x0 + 2, spot.y1 - 4), name, fontsize=13, color=COLOURS[i % len(COLOURS)])
    return p.get_pixmap()


def tag_spot(pts: list[pymupdf.Point], letters: int, page: pymupdf.Rect, taken: list[pymupdf.Rect]) -> pymupdf.Rect | None:
    """On the line itself, near its middle, where the fewest other tags stand. None: no part of the line is in the picture."""
    w, h = 7.4 * letters + 4, 16
    seen = [q for f in range(101) if (q := along(pts, f / 100)) in page]
    best = None
    for f in (0.5, 0.35, 0.65, 0.2, 0.8, 0.08, 0.92, 0.28, 0.42, 0.58, 0.72, 0.0, 1.0) if seen else ():
        q = seen[round(f * (len(seen) - 1))]
        q = pymupdf.Point(min(max(q.x, w / 2), page.width - w / 2), min(max(q.y, h / 2), page.height - h / 2))
        r = pymupdf.Rect(q.x - w / 2, q.y - h / 2, q.x + w / 2, q.y + h / 2)
        hidden = sum(abs(r & t) for t in taken if r.intersects(t))
        if best is None or hidden < best[0]:
            best = hidden, r
        if not hidden:
            break
    return best[1] if best else None


def along(pts: list[pymupdf.Point], f: float) -> pymupdf.Point:
    n = [math.dist(a, b) for a, b in pairwise(pts)]
    left = f * sum(n)
    for (a, b), d in zip(pairwise(pts), n, strict=True):
        if left <= d and d:
            return a + (b - a) * (left / d)
        left -= d
    return pts[-1]


def find(config: dict, run: Path) -> None:
    """The places, a folder each: the lines offered and the pictures."""
    drawn, _, k, _ = read(config)
    found = stair_lines.places(drawn)
    for i, p in enumerate(found):
        out = run / f"P{i + 1}"
        out.mkdir(parents=True, exist_ok=True)
        (out / "place.json").write_text(json.dumps({"box": p.box, "lines": {o.id: o.points for o in p.lines}}))
        draw(config, p, k, out)
    print(f"{len(found)} places, lines offered {[len(p.lines) for p in found]}")


def places(run: Path) -> list[tuple[Path, stair_lines.Place]]:
    out = []
    for f in sorted(run.glob("P*/place.json")):
        got = json.loads(f.read_text())
        out.append((f.parent, stair_lines.Place(tuple(got["box"]), tuple(stair_lines.Offered(i, tuple(map(tuple, pts))) for i, pts in got["lines"].items()))))
    return out


def label(run: Path, model: str) -> None:
    """Two blind looks at each place, each by a fresh session that sees the pictures and nothing else."""
    prompt = (PROMPTS / f"stairs.{NOW}.md").read_text()
    for folder, p in places(run):
        ids = [o.id for o in p.lines]
        for look in LOOKS:
            own = folder / look                  # a folder with the pictures alone: a look sees neither the other one nor the numbers
            own.mkdir(exist_ok=True)
            for f in folder.glob("*.png"):
                shutil.copy(f, own)
            ask(own, prompt + ", ".join(ids), model, "said", lambda x, ids=ids: wrong(x["L"], ids, set(LABELS)))


def measure(config: dict, run: Path) -> list[Found]:
    """What the two looks give at each place; the doubts say why an outline is not sure."""
    drawn, words, _, solid = read(config)
    got, cuts = [], []
    for folder, p in places(run):
        said = [json.loads((folder / look / "said.json").read_text())["L"] for look in LOOKS]
        got.append((p, settle(p, said, drawn, words)))
        cuts += [c for o in p.lines if any(x.get(o.id) == CUT for x in said) for c in pairwise(o.points)]
        print(f"{folder.name}: {len(got[-1][1]) or 'no'} stairs")
    out = once(got)
    for i, f in enumerate(out):
        size = f"{f.stair.area:.2f} m2, {len(f.stair.flights)} flights, {len(f.stair.treads)} treads" if f.stair else "nothing measured"
        print(f"stair {i + 1}: {size}; a stair: {'sure' if f.is_stair else 'a question'}; its outline: {'sure' if f.outline_sure else 'a question'}; {'; '.join(f.doubts)}")
    (run / "stairs.json").write_text(json.dumps(saved(out, cuts, solid, words), indent=1))
    (run / "stair_runs.json").write_text(json.dumps([run_of(f, words, printed(config)) for f in out], indent=1))
    return out


def _on(cut: tuple, ring: Sequence) -> bool:
    """In the outline, or over one of its sides."""
    return any(g.point_in(p, [list(ring)]) for p in cut) or any(g.crossing_point(cut, s) for s in pairwise((*ring, ring[0])))


def saved(found: list[Found], cuts: Sequence[tuple] = (), solid: Sequence[tuple] = (), words: Sequence[Word] = ()) -> list[dict]:
    """What the list reads (`bim/joblist/stairs.py`), metres, y up: each stair with the well between its flights as one outline, none where it could not be measured; and the break lines
    on it, which either look names; and the stair up to that line (`up_to`, empty where the drawing does not tell), with whether it says that it starts here (`climbs`)."""
    out = []
    for f in found:
        ring = opening(f.stair) if f.stair else None
        doubts = [*f.doubts, *(["the space between its flights could not be measured"] if f.stair and ring is None else [])]
        mine = [c for c in cuts if _on(c, ring or [(f.box[i], f.box[j]) for i, j in ((0, 1), (2, 1), (2, 3), (0, 3))])]
        part = up_to_cut(f.stair, mine, solid, words) if ring else UpTo()
        out.append({"outline": ring or [], "box": f.box, "is_stair": f.is_stair, "outline_sure": f.outline_sure, "doubts": doubts, "cuts": mine, "up_to": part.outline, "climbs": part.climbs})
    return out


def printed(config: dict) -> tuple[float, ...]:
    """The floor levels printed in the plan's box. A level's word and its number may stand on two lines of one block."""
    page = pymupdf.open(config["pdf"])[config.get("page", 0)]
    left, top, right, bottom = (f * d for f, d in zip(config["box"], (page.rect.width, page.rect.height) * 2, strict=True))
    turned = [(pymupdf.Rect(b[:4]) * page.rotation_matrix, b[4]) for b in page.get_text("blocks")]
    return levels(" ".join(t.split()) for r, t in turned if left <= (r.x0 + r.x1) / 2 <= right and top <= (r.y0 + r.y1) / 2 <= bottom)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("step", choices=["find", "ask", "measure"])
    ap.add_argument("--model", default="opus")
    a = ap.parse_args()
    what = json.loads(a.config.read_text())
    if a.step == "ask":
        label(a.run, a.model)
    else:
        {"find": find, "measure": measure}[a.step](what, a.run)
