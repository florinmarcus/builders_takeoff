"""The full circle on the Duplex: each candidate's truth from the reference BIM model, a fake expert that answers
with it (code mode), and the exact score of a real drawing expert against it (AI mode). Design: architecture/design/
bim-reader.md, "The loop that stops us going in circles". Plain code, no AI, no firm files.

Paper mm on the sheet, metres in the model; the sheet's origin and scale (20 paper mm a metre at 1:50) join them.
"""
from __future__ import annotations

import math

Pt = tuple[float, float]
OUTSIDE, INSIDE, NOT_A_WALL = "outside wall", "inside wall", "not a wall"
TOL_M = 0.05               # a candidate's middle this near a reference wall counts as on it


def _inside(p: Pt, poly: list[Pt], tol: float) -> bool:
    """p inside the convex polygon, or within tol of one of its edges."""
    signs, near = set(), False
    for a, b in zip(poly, poly[1:] + poly[:1]):
        e = (b[0] - a[0], b[1] - a[1])
        n = math.hypot(*e) or 1e-12
        cr = (e[0] * (p[1] - a[1]) - e[1] * (p[0] - a[0])) / n
        t = ((p[0] - a[0]) * e[0] + (p[1] - a[1]) * e[1]) / (n * n)
        near = near or (-1e-9 <= t <= 1 + 1e-9 and abs(cr) <= tol)
        signs.add(cr > 0)
    return near or len(signs) == 1


def to_model(p: Pt, origin: Pt, mm_per_m: float) -> Pt:
    return ((p[0] - origin[0]) / mm_per_m, (origin[1] - p[1]) / mm_per_m)


def truth_of(cands: list[dict], origin: Pt, mm_per_m: float, external: list[list[Pt]], other: list[list[Pt]],
             tol: float = TOL_M) -> dict[str, str]:
    """Each candidate's true label: its axis middle on an external wall of the reference is outside, on another cut
    wall inside, else not a wall."""
    out = {}
    for c in cands:
        (ax, ay), (bx, by) = c["axis_mm"]
        m = to_model(((ax + bx) / 2, (ay + by) / 2), origin, mm_per_m)
        if any(_inside(m, list(w), tol) for w in external):
            out[c["id"]] = OUTSIDE
        elif any(_inside(m, list(w), tol) for w in other):
            out[c["id"]] = INSIDE
        else:
            out[c["id"]] = NOT_A_WALL
    return out


def fake_expert(truth: dict[str, str]) -> dict:
    """The stand-in for the drawing expert in code mode: it answers with the truth. Never the AI."""
    return {"labels": dict(truth), "missed_here": []}


def truly_missing(tiles: list[dict], truth: dict[str, str], origin: Pt, mm_per_m: float,
                  external: list[list[Pt]]) -> set[str]:
    """Tiles an external wall of the reference crosses where no candidate shown is truly outside: a true miss."""
    out = set()
    for t in tiles:
        x0, y0, x1, y1 = t["box_mm"]
        corners = [to_model(q, origin, mm_per_m) for q in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        box = [(min(q[0] for q in corners), min(q[1] for q in corners)),
               (max(q[0] for q in corners), max(q[1] for q in corners))]
        crossed = any(any(box[0][0] <= p[0] <= box[1][0] and box[0][1] <= p[1] <= box[1][1] for p in w)
                      for w in external)
        if crossed and not any(truth.get(i) == OUTSIDE for i in t["ids"]):
            out.add(t["id"])
    return out


def score_ai(truth: dict[str, str], expert: dict[str, str], checker: dict[str, str], missed: list[str],
             missing: set[str], paired_within_10: int, walls: int, closed: bool) -> dict:
    """The AI against the truth, numbers only: noise thrown out, real walls kept, wrong labels, false missed-here,
    expert-checker disagreements, and the end result."""
    noise = [i for i, v in truth.items() if v == NOT_A_WALL]
    real = [i for i, v in truth.items() if v == OUTSIDE]
    return {
        "noise_thrown_out": round(sum(expert.get(i) == NOT_A_WALL for i in noise) / len(noise), 3) if noise else 1.0,
        "real_walls_kept": round(sum(expert.get(i) == OUTSIDE for i in real) / len(real), 3) if real else 1.0,
        "wrong_labels": sum(expert.get(i) != v for i, v in truth.items()),
        "false_missed_here": len([t for t in missed if t not in missing]),
        "disagreements": sum(1 for i, v in checker.items() if i in expert and expert[i] != v),
        "paired_within_10": paired_within_10,
        "walls": walls,
        "closed": bool(closed),
    }


STOREY = "Level 1"


def prepare_flavour(model, style: str, flavours: tuple[str, ...], out, medium: str = "vector") -> dict:
    """Draw the flavoured Duplex, print it as `medium` (vector, or a picture with its text as vectors: `bim.printer`),
    write its tiles and candidates under `out`, and the truth of every candidate (`truth.json`, the reference's, never
    shown to the AI). Needs PyMuPDF and IfcOpenShell (group bim)."""
    import json
    from pathlib import Path

    from bim.firm_sheet import MM_PER_M, firm_sheet
    from bim.plans import CUT_M
    from bim.printer import print_pdf
    from bim.reader.expert import prepare_sheet
    from bim.reference import external_walls, storey_walls
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    sheet = firm_sheet(model, STOREY, style=style, flavours=flavours)
    (out / "page.pdf").write_bytes(print_pdf(sheet.svg, medium))
    from bim.reader.outline import BuildingOutline
    given = BuildingOutline(sheet.outline(), "given: the reference BIM model's outer hull")
    prep = prepare_sheet(out / "page.pdf", STOREY, out / "job", given)
    ext = external_walls(model, STOREY)
    ext_ids = {w.guid for w in ext}
    other = [list(w.outline) for w in storey_walls(model, STOREY)
             if w.guid not in ext_ids and w.bottom <= w.elevation + CUT_M <= w.top]
    cands = json.loads((out / "job" / "candidates.json").read_text())
    truth = truth_of(cands, sheet.origin, MM_PER_M, [list(w.outline) for w in ext], other)
    tiles = json.loads((out / "job" / "tiles.json").read_text())
    missing = truly_missing(tiles, truth, sheet.origin, MM_PER_M, [list(w.outline) for w in ext])
    (out / "truth.json").write_text(json.dumps({"origin": list(sheet.origin), "labels": truth,
                                                "truly_missing": sorted(missing)}, indent=1, sort_keys=True) + "\n")
    return {"candidates": len(prep.ids), "tiles": len(prep.tiles), "truth": truth, "origin": sheet.origin,
            "missing": missing}


def close_flavour(model, out, expert: dict, checker: dict, final_round: bool = True):
    """Measure what the expert labelled outside (after the checker), and score the walls against the reference with
    the frozen score: (ExpertResult, paired within 10%, walls in the BIM model)."""
    import json
    from pathlib import Path

    from bim.firm_sheet import MM_PER_M
    from bim.reader.expert import apply_answers
    from bim.reference import external_walls
    from bim.score import original_axes, our_axes, score
    out = Path(out)
    t = json.loads((out / "truth.json").read_text())
    r = apply_answers(out / "page.pdf", STOREY, out / "job", expert, checker, final_round=final_round)
    walls = list(r.model.walls.values()) if r.model else []
    orig = original_axes([(w.guid, list(w.outline)) for w in external_walls(model, STOREY)])
    shift = (-t["origin"][0] / MM_PER_M, t["origin"][1] / MM_PER_M)
    s = score(our_axes(walls, shift), orig)
    return r, s.headline["within_10"], len(walls)
