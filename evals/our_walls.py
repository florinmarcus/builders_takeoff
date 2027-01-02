"""The walls of our own file, out of `list.json` and the answers of the second stop (W1.551, step 2; design: architecture/design/evals-by-house.md, "Walls, metre by metre").
Used by `net_gross.plain`; it measures nothing and reads no words."""
from __future__ import annotations

import json
import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

INSIDE_WALL, ROUND = "Inside wall, length along the middle", "Outside wall, length round the outside"
SHARED_ROUND = "Wall shared with a neighbour, length round the outside"                 # once it is parted off, the two together are the way round
LOST_WALLS = ("inside_wall_lost", "outside_wall_lost")
AT_ENDS = ("no_ring", "ring_bodies")      # the questions on a ring that is open: each stands at one of its loose ends


def walls_of(got: Mapping, st: str, asked: Sequence[Mapping], said: object = None) -> dict:
    """What our file holds of the walls of a floor. `asked`: its open questions; `said`: which of its sides a person said are shared (`bim.run.shared.taken`)."""
    on_line = {e for x in got["lines"] if (x["storey"], x["item"]) == (st, INSIDE_WALL) for e in x["elements"]}      # a wall that an answer took off is held still, and on no line
    held = {i: w for i, w in got.get("walls", {}).items() if w["storey"] == st and (w["external"] or i in on_line)}
    shared, parts = _sides(held, said and said.sides)
    away, some = _sides(held, said and said.not_home)         # not of this home: the draft has them on a sheet apart (W1.571)
    way, out, by_wall = got.get("around", {}).get(st), [], {}
    for i, w in held.items():
        x = {"id": i, "kind": "inside" if not w["external"] else "shared" if i in shared else "outside", "line": [w["start"], w["end"]],
             "asks": list(dict.fromkeys(d["kind"] for d in asked if i in d["names"]))}
        faces = [{}]
        if w["external"] and way:
            faces = _pieces(i, way) or [{"in_no_length": True}]           # it is no part of the way round
        elif w["external"] and w.get("faces"):                # an open ring: no way round, and each wall as it was read
            faces = [dict(zip(("near", "outer"), _faces(w["faces"], _edges(got, st)), strict=True))]
        # a wall that shows outside in two places is two pieces, each with its own line: the middle of it is the first one's
        mine = [{**x, **f, **({"id": f"{i}/{n}", "line": f["outer"]} if n > 1 else {})} for n, f in enumerate(faces, 1)]
        out, by_wall[i] = [*out, *mine], [y["id"] for y in mine]
    parts = [{**p, "walls": [y for i in p["walls"] for y in by_wall[i]]} for p in parts]
    out, less = _without(out, {y for i in away for y in by_wall[i]}, [([y for i in p["walls"] for y in by_wall[i]], p["m"]) for p in some])
    around = {"round": sum(x["quantity"] for x in lines) - less} if (lines := [x for x in got["lines"] if x["storey"] == st and x["item"] in (ROUND, SHARED_ROUND)]) else {}
    if any(w["external"] for w in held.values()) and not lines:
        around = {"ring_open": True}
    if any(w["external"] for w in held.values()) and "around" not in got:                  # made before W1.551
        around["no_way_round"] = True
    return {"walls": out, "lost_walls": [{"kind": d["kind"], "at": d["at"]} for d in asked if d["kind"] in LOST_WALLS],
            **({"ring_ends": ends} if (ends := [d["at"] for d in asked if d["kind"] in AT_ENDS and d["at"]]) else {}), **({"part_shared": parts} if parts else {}), **around}


def _without(walls: Sequence[Mapping], away: Collection[str], parts: Sequence[tuple[Sequence[str], float]]) -> tuple[list[dict], float]:
    """The walls with those that are not of this home in no length, and how many metres of the way round that is. Where a person gave only some metres of a
    side, and not which, they are taken where it begins: a guess that may count against us, never for us."""
    out, less = [dict(x) for x in walls], 0.0
    for x in (x for x in out if x["id"] in away and not x.get("in_no_length")):
        x["in_no_length"], less = True, less + math.dist(*x.get("outer", x["line"]))
    for ids, m in parts:
        for x in (x for x in out if x["id"] in ids and not x.get("in_no_length")):
            long = math.dist(*x.get("outer", x["line"]))
            take = min(m, long)
            m, less = m - take, less + take
            if long - take < 0.001:
                x["in_no_length"] = True
                continue
            for k in (k for k in ("line", "outer", "near") if k in x):
                (a, b), its = x[k], math.dist(*x[k])
                by = min(take / its, 1.0) if its else 0.0
                x[k] = [[p + (q - p) * by for p, q in zip(a, b, strict=True)], b]
    return out, less


def _edges(got: Mapping, st: str) -> list[tuple]:
    return [(a, b) for r in got["rooms"].values() if r["storey"] == st for loop in r["loops"] for a, b in zip(loop, [*loop[1:], loop[0]], strict=True)]


def _pieces(i: str, way: Mapping) -> list[dict]:
    """The pieces of the way round that are this wall's, those that go on in one line put together; and beside each where the wall shows in the rooms, as far as
    that lies along it. An end that shows, with no room along it, has its own line for both."""
    from bim.bimmodel import geometry as g
    outer: list[list] = []
    for w, a, b in way["outside"]:
        if w == i:
            on = bool(outer) and math.dist(outer[-1][1], a) < 0.001 and g.distance_to_line(tuple(a), (tuple(outer[-1][0]), tuple(b))) < 0.001
            outer = [*outer[:-1], [outer[-1][0], b]] if on else [*outer, [a, b]]
    out = []
    for a, b in outer:
        long = math.dist(a, b)
        u = (b[0] - a[0]) / long, (b[1] - a[1]) / long
        spans = []
        for w, p, q in way["inside"]:
            (t, d), (t_, d_) = (((x[0] - a[0]) * u[0] + (x[1] - a[1]) * u[1], (x[0] - a[0]) * u[1] - (x[1] - a[1]) * u[0]) for x in (p, q))
            lo, hi = sorted((t, t_))
            if len(outer) > 1:                                # of several pieces each has what lies along it; alone it may be longer in the room, at a corner that turns in
                lo, hi = max(0.0, lo), min(long, hi)
            if w == i and hi - lo > 0.001 and abs(d - d_) <= 0.1 * abs(t - t_):                  # it runs the same way, and not across
                spans.append((lo, hi, (d + d_) / 2))
        if not spans:
            out.append({"outer": [a, b], "near": [a, b]})
            continue
        lo, hi, off = min(s[0] for s in spans), max(s[1] for s in spans), max(spans, key=lambda s: s[1] - s[0])[2]
        out.append({"outer": [a, b], "near": [[a[0] + u[0] * t + u[1] * off, a[1] + u[1] * t - u[0] * off] for t in (lo, hi)]})
    return out


def _faces(faces: Sequence, edges: Sequence) -> list:
    """The two faces of an outside wall: the one in the room first. It is the nearer to the rooms; with no room the shorter, as it is the inner one at a corner."""
    from bim.bimmodel import geometry as g

    def off(face: Sequence) -> float:
        return min((g.distance_to_segment(g.midpoint(*map(tuple, face)), (tuple(a), tuple(b))) for a, b in edges), default=0.0)
    return sorted(faces, key=lambda f: (round(off(f), 6), math.dist(*f)))


@dataclass(frozen=True)
class _Wall:
    """What `bim.joblist.runs` needs of a wall to find the sides and their names."""
    id: str
    start: tuple[float, float]
    end: tuple[float, float]
    length: float
    thickness: float


def _sides(held: Mapping[str, Mapping], given: Sequence[tuple[str, int, float | None]] | None) -> tuple[set[str], list[dict]]:
    """The walls of each side that a person gave whole, by the product's own names of sides; and of a side given in part, its walls and the metres. A side that
    is not held now counts for nothing, as in the draft (`bim.joblist.sides.parted`)."""
    if not given:
        return set(), []
    from bim.bimmodel import geometry as g
    from bim.joblist.runs import named, straight
    walls = [_Wall(id=i, start=tuple(w["start"]), end=tuple(w["end"]), length=math.dist(w["start"], w["end"]),
                             thickness=g.distance_to_line(g.midpoint(*map(tuple, w["faces"][0])), tuple(map(tuple, w["faces"][1])))) for i, w in held.items() if w["external"]]
    runs, whole, parts = {named(run)[0]: [w.id for w in run] for run in straight(walls)}, set(), []
    for place, _, part in given:
        ids = runs.get(place, [])
        if part is None:
            whole |= set(ids)
        elif ids:
            parts.append({"walls": ids, "m": part})
    return whole, parts


def said_of(run: Path) -> dict[str, object]:
    """By floor, what a person said of its shared sides, in the answer of the second stop that stands: that of the reading the run's status file names last."""
    from bim.run import gates
    from bim.run.run import READING, STATUS
    from bim.run.shared import taken
    last = {}
    for line in (run / STATUS).read_text(encoding="utf-8").splitlines() if (run / STATUS).exists() else ():
        try:
            x = json.loads(line)
        except ValueError:                                    # cut short when a run was stopped
            continue
        if x["step"] == READING and x.get("at"):
            last[x["floor"]] = run / "gate2" / f"{gates.slug(x['floor'])}-{Path(x['at']).name}"
    out = {}
    for st, at in last.items():
        answer = gates.answered(at)
        if answer and (at / gates.QUESTION).exists():
            out[st] = taken(answer, st, {k: v for k, v in json.loads((at / gates.QUESTION).read_text(encoding="utf-8")).items() if k in ("sides", "rooms")})
    return out


__all__ = ["INSIDE_WALL", "ROUND", "said_of", "walls_of"]
