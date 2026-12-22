"""W1.206 step 2 (scratch, not product): storeys and a height per wall go into the BIM model.

The AI's stage 1 (prompt_stage1_v6.txt) names the building's parts (main block, wing, ...), each with its storeys
and their heights. Stage 2 (prompt_stage2_v2.txt) names each traced wall's part. Plain code here turns that into
`StoreyIn` and `WallIn` and reads the areas back from `bim/bimmodel/quantities.py`. No file, no network, no AI:
the outline's corners come in as numbers (from bim_add2.py, or made up in the test).

How a wall gets its height (design: architecture/design/bim-model.md, "Storeys and wall heights"):
- the BIM model's storeys are the storeys of the part with the most storeys (the main stack);
- every traced wall is on the ground storey, with its own height: the sum of its part's storey heights
  (ground floor level to the top of the outside wall); `spans` "storeys" when its part has more than one storey;
- a judged height is assumed, with a question; a wall whose part is not named has a missing height, with a question:
  its area is not counted, never guessed.
"""
from __future__ import annotations

from bim.bimmodel import quantities as q
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.elements import Basis, Source, StoreyIn, Value, WallIn

GROUND = "ground"
Q_HEIGHT = "wall height judged by the AI, not printed"
Q_PART = "wall's part of the building not named: its height is not read"
Q_STOREY = "storey height not read"
Q_FACE = "outside wall not measured by code: its face is the AI's grid point"
Q_THICK = "wall thickness not printed: judged"
SECTION = Source("section (section.pdf)", 1, "storey heights read by the AI from the section: printed dimension, "
                 "printed levels or scaled, as each height says")
PLAN_HOW = ("outer face traced by the AI on the grid, measured by code from the vector lines; inner face = outer "
            "face offset by the wall thickness; height = the sum of its part's storey heights from the section")


def _basis(h: dict) -> Basis:
    if h.get("judgement"):
        return Basis.ASSUMED
    return Basis.SCALED if "scaled" in str(h.get("source", "")).lower() else Basis.DIMENSIONED


def _heights(part: dict) -> list[dict]:
    return [h for h in part.get("heights", []) if isinstance(h.get("height_mm"), (int, float))]


def main_part(parts: list[dict]) -> dict | None:
    """The part with the most storeys read; the first of equals."""
    read = [p for p in parts if _heights(p)]
    return max(read, key=lambda p: len(_heights(p))) if read else None


def part_height(part: dict) -> tuple[float, Basis, bool] | None:
    """Ground floor level to the top of the part's outside wall, metres; its basis; more than one storey?"""
    hs = _heights(part)
    if not hs:
        return None
    bases = {_basis(h) for h in hs}
    basis = Basis.ASSUMED if Basis.ASSUMED in bases else (bases.pop() if len(hs) == 1 else Basis.CALCULATED)
    return sum(h["height_mm"] for h in hs) / 1000, basis, len(hs) > 1


def add_storeys(bm: BimModel, parts: list[dict]) -> list[tuple[str, str]]:
    """The main stack's storeys into the BIM model, ground first. A height the BIM model refuses (a top storey
    measured to the eaves may be under 2.0 m floor to floor) is added as missing, with a question, not forced.
    With no part read at all, the ground storey is added with a missing height. Returns (name, what happened)."""
    out, level = [], 0.0
    main = main_part(parts)
    hs = _heights(main) if main else []
    for i, h in enumerate(hs or [None]):
        name = GROUND if i == 0 else str(h.get("storey") or f"storey {i + 1}")
        if h is not None:
            b = _basis(h)
            ask = bm.ask(Q_HEIGHT, name, (name,)).id if b is Basis.ASSUMED else None
            lv = h.get("floor_level_mm")
            lv = lv / 1000 if isinstance(lv, (int, float)) else level
            r = bm.add_storey(StoreyIn(name, Value(lv, Basis.CALCULATED if i else b, None if i else ask),
                                       Value(h["height_mm"] / 1000, b, ask), SECTION))
            if r.accepted:
                out.append((name, "added")); level = lv + h["height_mm"] / 1000
                continue
            why = f"{r.rule}: {r.message}"
        else:
            why, lv = "no height read", 0.0
        ask = bm.ask(Q_STOREY, name, (name,)).id
        r = bm.add_storey(StoreyIn(name, Value(lv, Basis.ASSUMED, ask), Value(None, Basis.MISSING, ask), SECTION))
        out.append((name, f"height missing ({why})" if r.accepted else f"refused {r.rule}: {r.message}"))
        if h is not None:
            level = lv + h["height_mm"] / 1000
    return out


def wall_height(bm: BimModel, parts: dict[str, dict], part_id: str | None, cand: str) -> tuple[Value, str | None]:
    """The wall's own height as a `Value`, and its `spans`."""
    ph = part_height(parts[part_id]) if part_id in parts else None
    if ph is None:
        return Value(None, Basis.MISSING, bm.ask(Q_PART, GROUND, (cand,)).id), None
    metres, basis, many = ph
    ask = bm.ask(Q_HEIGHT, GROUND, (cand,)).id if basis is Basis.ASSUMED else None
    return Value(metres, basis, ask), ("storeys" if many else None)


def to_model(outer: list, inner: list, face_basis: list[str], wall_parts: list[str | None], parts: list[dict],
             t_judged: bool = False) -> dict:
    """Outline corners (metres; wall i runs corner i to i + 1) into a new BIM model with storeys and heights; the
    quantities read back. `face_basis[i]` is "measured" or "ai_point"; `wall_parts[i]` is the wall's part id."""
    import math
    bm = BimModel()
    storeys = add_storeys(bm, parts)
    by_id = {p.get("id"): p for p in parts}
    n, res, ids = len(outer), [], []
    for i in range(n):
        a, b = outer[i], outer[(i + 1) % n]
        if math.dist(a, b) < 0.01:
            res.append(("skip", "zero length (a step folded into a corner)")); ids.append(None)
            continue
        cand = f"cand{i}"
        basis, ask = Basis.SCALED, None
        if t_judged:
            basis, ask = Basis.ASSUMED, bm.ask(Q_THICK, GROUND, (cand,)).id
        if face_basis[i] == "ai_point":
            basis, ask = Basis.ASSUMED, bm.ask(Q_FACE, GROUND, (cand,)).id
        height, spans = wall_height(bm, by_id, wall_parts[i], cand)
        r = bm.add_wall(WallIn(GROUND, (a, b), (inner[i], inner[(i + 1) % n]), True,
                               Source("ground floor plan (plan.pdf)", 1, PLAN_HOW), basis, None, ask, height, spans))
        res.append(("accepted", r.id) if r.accepted else ("refused", f"{r.rule}: {r.message}"))
        ids.append(r.id if r.accepted else None)
    close = bm.close_storey(GROUND)
    # areas: the outer face (face a) of every accepted wall, by part; a missing height is counted apart, not guessed
    by_part, total, worst, no_area = {}, 0.0, Basis.CALCULATED, 0
    for i, wid in enumerate(ids):
        if wid is None:
            continue
        area = q.face_areas(bm, wid)[0]
        if area.number is None:
            no_area += 1
            continue
        total += area.number
        by_part[wall_parts[i]] = round(by_part.get(wall_parts[i], 0.0) + area.number, 2)
        if area.basis is Basis.ASSUMED:
            worst = Basis.ASSUMED
    centre = q.centre_line(bm, GROUND) if close.accepted else None
    girth = q.outer_girth(bm, GROUND) if close.accepted else None
    return dict(storeys=storeys, offered=sum(r[0] != "skip" for r in res), accepted=sum(r[0] == "accepted" for r in res),
                refused=[r[1] for r in res if r[0] == "refused"], skipped=sum(r[0] == "skip" for r in res),
                closed=close.accepted, close_reason=None if close.accepted else f"{close.rule}: {close.message}",
                gross_from_model=round(total, 2), gross_basis=worst.value, gross_by_part=by_part,
                walls_without_area=no_area,
                heights={wid: q.wall_height(bm, wid).number for wid in ids if wid},
                centre_from_model=centre and centre.number and round(centre.number, 2),
                girth_from_model=girth and girth.number and round(girth.number, 2),
                questions=[(x.id, x.cause, len(x.elements)) for x in bm.questions.values()])
