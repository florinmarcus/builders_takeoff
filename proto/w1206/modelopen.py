"""W1.217 (scratch, not product): the saved openings into the BIM model, and the net areas read back from it.
Plain code, no files, no AI.

Before, openings.check and openings.net took openings off wall areas beside the BIM model. Here every opening that
names a wall goes through the BIM model's `add_opening` (design: architecture/design/bim-model.md, "Openings in
walls") before the floor closes, and the BIM model validator accepts or refuses it. Gross, deducted and net areas
and the length round the openings then come from bim/bimmodel/quantities.py.

What each number of an opening is, and its basis:
- width and height: printed and found by code in the sheet's text (dimensioned), measured by code on the
  elevation's drawn lines (scaled), or the AI's reading (assumed, `size_judged`, with a question);
- offset along the wall and sill: worked out by plain code from the AI's place on the elevation (its box, the
  ground line, the wall it names and how far along). So both are assumed, with a question.
The saved reading holds no head shape, so an arched head goes in as a rectangle like any other; where its size is
the AI's it is assumed already.

An opening sits in ONE BIM model wall. A fixed ground-floor wall can be several BIM model walls in line (it was
split where two parts of the building meet): the opening goes to the one its middle lies on.
"""
from __future__ import annotations

import math

from bim.bimmodel import quantities as q
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.elements import Basis, OpeningIn, Source, Value

Q_SIZE = "opening size judged by the AI from the elevation, not printed and not measured by code"
Q_PLACE = "opening's place in its wall (how far along, sill level) worked out from the AI's box on the elevation"
Q_SILL = "opening's sill level worked out from the AI's box on the elevation"
Q_WIDTH = "opening's printed width and its width measured on the floor plan differ; the printed one is held"
SIZE_BASIS = {"printed": Basis.DIMENSIONED, "scaled": Basis.SCALED, "assumed": Basis.ASSUMED}


def _t(p, w) -> tuple[float, float]:
    """A plan point on wall `w`: (metres along its axis from its start, metres off its axis)."""
    ux, uy = (w.end[0] - w.start[0]) / w.length, (w.end[1] - w.start[1]) / w.length
    dx, dy = p[0] - w.start[0], p[1] - w.start[1]
    return dx * ux + dy * uy, abs(-dx * uy + dy * ux)


def pick(bm: BimModel, wall_ids: list[str], p) -> tuple[str, float] | None:
    """The BIM model wall, of those named, that the plan point `p` lies on: (wall id, metres along its axis from its
    start). A point past the end of every wall goes to the nearest wall's end, and that distance is kept (it can be
    below 0 or above the wall's length: the BIM model validator then judges it)."""
    best = None
    for wid in wall_ids:
        w = bm.walls[wid]
        t, _ = _t(p, w)
        out = max(-t, t - w.length, 0.0)
        if best is None or out < best[0]:
            best = (out, wid, t)
    return (best[1], best[2]) if best else None


def middle(a, b, along: float):
    """The plan point `along` metres from `a` towards `b`."""
    L = math.dist(a, b)
    return (a[0] + (b[0] - a[0]) * along / L, a[1] + (b[1] - a[1]) * along / L)


def add(bm: BimModel, o: dict, wall_ids: list[str], a, b) -> dict:
    """One opening into the BIM model. `o`: id, kind, width, height (m), basis (printed, scaled, assumed), how,
    along (m, its middle from `a` along the wall a to b that the reading names) and base (m, its foot above that
    wall's foot). `wall_ids`: the BIM model walls on that wall. Returns dict(id, accepted, wall, model_id) or
    dict(id, accepted False, wall, rule, reason, numbers).

    W1.220, optional keys of `o`: `width_basis` (the width's own basis when it differs from the height's: a width
    code measured on the floor plan beside a height the AI read), `place_measured` True (its place along the wall
    was measured by code on the floor plan: the offset is scaled and carries no question; the sill is still worked
    out from the elevation and assumed), `width_differs` True (a question is asked: printed and plan width differ),
    `source` (the sheet named as its source)."""
    hit = pick(bm, wall_ids, middle(a, b, o["along"]))
    if hit is None:
        return dict(id=o["id"], accepted=False, wall=None, rule="wall-unknown",
                    reason="the wall the opening names is not in the BIM model (refused or not measured)", numbers={})
    wid, t = hit
    storey = bm.walls[wid].storey
    measured = bool(o.get("place_measured"))
    place = bm.ask(Q_SILL if measured else Q_PLACE, storey, (o["id"],)).id
    hb, wb = SIZE_BASIS[o["basis"]], SIZE_BASIS[o.get("width_basis", o["basis"])]
    size_q = bm.ask(Q_SIZE, storey, (o["id"],)).id if Basis.ASSUMED in (hb, wb) else None
    if o.get("width_differs"):
        bm.ask(Q_WIDTH, storey, (o["id"],))
    offset = Value(round(t - o["width"] / 2, 4), Basis.SCALED if measured else Basis.ASSUMED, None if measured else place)
    r = bm.add_opening(OpeningIn(
        wid, o["kind"], offset, Value(o["base"], Basis.ASSUMED, place),
        Value(o["width"], wb, size_q if wb is Basis.ASSUMED else None), Value(o["height"], hb, size_q if hb is Basis.ASSUMED else None),
        Source(o.get("source") or f"elevation {o.get('sheet') or ''}".strip(), 1, o.get("how") or "size and place read on the elevation"),
        size_judged=hb is Basis.ASSUMED and wb is Basis.ASSUMED))
    if r.accepted:
        return dict(id=o["id"], accepted=True, wall=wid, model_id=r.id)
    return dict(id=o["id"], accepted=False, wall=wid, rule=r.rule, reason=r.message,
                numbers={k: round(v, 3) for k, v in r.numbers.items()},
                miss=miss(bm, wid, round(t - o["width"] / 2, 4), o["width"], o["base"], o["height"]))


def miss(bm: BimModel, wid: str, offset: float, width: float, sill: float, height: float) -> dict:
    """By how much a refused opening misses its wall, metres (0 where it fits): along the wall's axis (what the BIM
    model checks), along the wall's outer face (face a, which runs on past the axis at an outside corner), and up
    the wall. Only to describe a refusal; it decides nothing."""
    w = bm.walls[wid]
    lo, hi = sorted(_t(p, w)[0] for p in w.face_a) if w.face_a else (0.0, w.length)
    h = q.wall_height(bm, wid).number
    return dict(along_axis=round(max(-offset, offset + width - w.length, 0.0), 3),
                along_outer_face=round(max(lo - offset, offset + width - hi, 0.0), 3),
                below_foot=round(max(-sill, 0.0), 3), above_head=None if h is None else round(max(sill + height - h, 0.0), 3))


def read_back(bm: BimModel, wall_ids: list[str] | None = None) -> dict:
    """Areas and openings of the walls named (all when none), read from the BIM model. A wall with no height has no
    area and is left out of the sums, counted in `walls_without_area`. `outer_*` sum each wall's face a, the face
    given first to `add_wall` (here always the traced outer face); `mean_*` are the BIM model's own totals, each
    wall on the mean of its two faces. `basis` is the worst basis of the outer-face net."""
    ids = list(bm.walls) if wall_ids is None else list(wall_ids)
    per, have = {}, []
    for wid in ids:
        wa = q.wall_areas(bm, wid)
        if wa.gross[0].number is None:
            continue
        have.append(wid)
        per[wid] = dict(gross=wa.gross[0].number, openings=wa.openings.number, deducted=wa.deducted[0].number,
                        net=wa.net[0].number, count=wa.count, basis=wa.net[0].basis.value)
    tot = q.total_wall_areas(bm, have) if have else None
    ot = q.opening_totals(bm, ids)
    r2 = lambda v: None if v is None else round(v, 2)
    return dict(
        per_wall=per, walls_without_area=len(ids) - len(have),
        outer_gross=r2(sum(p["gross"] for p in per.values())), outer_deducted=r2(sum(p["deducted"] for p in per.values())),
        outer_net=r2(sum(p["net"] for p in per.values())),
        basis="assumed" if any(p["basis"] == "assumed" for p in per.values()) else "measured",
        mean_gross=tot and r2(tot.gross.number), mean_deducted=tot and r2(tot.deducted.number), mean_net=tot and r2(tot.net.number),
        openings_area=r2(sum(p["openings"] for p in per.values())),
        count=dict(ot.count), area_by_kind={k: r2(v.number) for k, v in ot.area.items()}, perimeter=r2(ot.perimeter.number))
