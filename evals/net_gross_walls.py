"""The table by house for the length of inside walls: metre by metre, by place alone (W1.551, step 2; design: architecture/design/evals.md, "Inside walls, metre by metre").
Our file, a blind set in two parts and the verdict are those of `net_gross.py`.

    uv run python -m evals.net_gross_walls MEASURE.json --new OURS.json [OURS_2.json] [--old OURS.json [OURS_2.json]] [--saved]

MEASURE.json: {"form": "w1551-walls-1", "houses": {"P-999": {"floors": [{"floor": "Ground floor", "walls": [{"id": "T1", "kind": "inside", "line": [[2.0, -3.0],
[6.0, -3.0]]}]}]}}}, in metres of the page with y up. `kind`: inside, outside, boxing or either way; `walls` is null where nobody measured them."""
from __future__ import annotations

import math
import sys
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field

from evals.net_gross import (
    EPS,
    INSIDE_WALL,
    Floor,
    Stopped,
    Sums,
    compared,
    floors,
    share,
    warns,
)

TRUTH = "w1551-walls-1"
KINDS = ("inside", "outside", "boxing", "either way")
NEITHER = KINDS[2:]                       # no true wall and no mistake of ours: ours there come out of the count
BESIDE_M, TURNED = 0.30, 5.0              # a metre is held where ours runs this near and turned this little (degrees): the scorer's rules, ticket 482
OFF_LINE_M = 0.10                         # held, and told beside: further off than this
NEAR_M = 0.50                             # a question on a wall speaks of what is missed this near to it
CRUMB_M, LONG_M = 0.15, 1.0               # pieces shorter than the one are added up beside the table; silent ones longer than the other are named one by one

Pt = tuple[float, float]
Part = tuple[float, float]                # from where to where along a wall, in metres from its start


@dataclass
class Metres(Sums):
    off_line: float = 0.0                 # held, but over 100 mm off
    as_other: float = 0.0                 # missed here, and held as a wall of the other kind
    crumbs: float = 0.0                   # of the gross, what is in pieces under 0.15 m
    stretches: list[tuple[str, str, float]] = field(default_factory=list)          # each silent one over 1 m: missed or over, whose, how long

    def sums(self) -> type[Sums]:
        return Metres

    def add(self, what: str, wall: str, parts: Sequence[Part], told: Sequence[Part], vague: bool) -> None:
        """The stretches of one wall that are off, and those of them that the draft warned of."""
        silent = parts
        for p in told:
            silent = _less(silent, p)
        self.warned, self.silent = self.warned + _sum(told), self.silent + _sum(silent)
        self.vague += _sum(told) if vague else 0.0
        self.crumbs += sum(b - a for a, b in parts if b - a < CRUMB_M)
        self.stretches = [*self.stretches, *((what, wall, b - a) for a, b in silent if b - a > LONG_M)]


@dataclass
class Walls(Floor, Metres):
    pass


@dataclass(frozen=True)
class _Wall:
    id: str
    kind: str
    a: Pt
    b: Pt
    asks: tuple[str, ...] = ()

    @property
    def long(self) -> float:
        return math.dist(self.a, self.b)

    def at(self, t: float) -> Pt:
        return tuple(p + (q - p) * t / self.long for p, q in zip(self.a, self.b, strict=True))

    def along(self, p: Pt) -> tuple[float, float]:
        """A place as this wall has it: how far along, and how far off its line, with a sign for the side."""
        (ux, uy), (dx, dy) = ((q - o) / self.long for q, o in zip(self.b, self.a, strict=True)), (x - o for x, o in zip(p, self.a, strict=True))
        return dx * ux + dy * uy, dy * ux - dx * uy


def _walls(of: Sequence[Mapping], where: str) -> list[_Wall]:
    out = [_Wall(x["id"], x["kind"], *(tuple(p) for p in x["line"]), tuple(x.get("asks", ()))) for x in of]
    if len({w.id for w in out}) < len(out):
        raise Stopped(f"{where}: a wall stands twice")
    if bad := next((w for w in out if w.kind not in KINDS or w.long < EPS), None):
        raise Stopped(f"{where}: the wall {bad.id} has no length, or is of the kind {bad.kind!r}, which is not known here")
    return out


# ---- what holds what ---------------------------------------------------------------------------------------------------------------------------------

def _less(parts: Sequence[Part], cut: Part) -> list[Part]:
    """The parts of a wall without one of them."""
    return [(a, b) for lo, hi in parts for a, b in ((lo, min(hi, cut[0])), (max(lo, cut[1]), hi)) if b - a > EPS]


def _sum(parts: Sequence[Part]) -> float:
    return sum(b - a for a, b in parts)


def _runs_beside(t: _Wall, o: _Wall) -> tuple[Part, float, float] | None:
    """From where to where along `t` the wall `o` runs beside it, near enough and turned little enough; how far off it is at the start of `t`, and how much further with
    each metre."""
    (t0, d0), (t1, d1) = sorted((t.along(o.a), t.along(o.b)))
    if t1 - t0 < EPS or abs(d1 - d0) > math.tan(math.radians(TURNED)) * (t1 - t0) + EPS:
        return None
    turn = (d1 - d0) / (t1 - t0)
    lo, hi, off = max(t0, 0.0), min(t1, t.long), d0 - turn * t0
    if abs(turn) > 1e-12:
        near = sorted((s * (BESIDE_M + EPS) - off) / turn for s in (-1, 1))
        lo, hi = max(lo, near[0]), min(hi, near[1])
    elif abs(off) > BESIDE_M + EPS:
        return None
    return ((lo, hi), off, turn) if hi - lo > EPS else None


def _held(true: Sequence[_Wall], ours: Sequence[_Wall]) -> Iterator[tuple[_Wall, _Wall, Part, Part, float]]:
    """Each stretch where one of ours holds a true wall: both, from where to where on each, and how far off. The nearer pair goes first, and each metre counts once."""
    pairs = []
    for t in true:
        for o in ours:
            if got := _runs_beside(t, o):
                (lo, hi), off, turn = got
                pairs.append((round(abs(off + turn * (lo + hi) / 2), 6), t, o, (lo, hi), off, turn))
    free_t, free_o = ({w.id: [(0.0, w.long)] for w in of} for of in (true, ours))
    for _, t, o, (lo, hi), off, turn in sorted(pairs, key=lambda x: (x[0], x[1].id, x[2].id)):
        def on_ours(x: float, t: _Wall = t, o: _Wall = o) -> float:
            """The place on ours that is straight across from a place on the true wall."""
            (t0, _), (t1, _) = t.along(o.a), t.along(o.b)
            return (x - t0) / (t1 - t0) * o.long
        for a, b in [(max(a, lo), min(b, hi)) for a, b in free_t[t.id]]:
            if b - a <= EPS:
                continue
            p, q = sorted((on_ours(a), on_ours(b)))
            back = (b - a) / (q - p)
            for c, d in [(max(c, p), min(d, q)) for c, d in free_o[o.id]]:
                if d - c <= EPS:
                    continue
                x = sorted((a + (c - p) * back, a + (d - p) * back) if on_ours(a) <= on_ours(b) else (b - (c - p) * back, b - (d - p) * back))
                free_t[t.id], free_o[o.id] = _less(free_t[t.id], tuple(x)), _less(free_o[o.id], (c, d))
                yield t, o, tuple(x), (c, d), abs(off + turn * (x[0] + x[1]) / 2)


# ---- one floor ---------------------------------------------------------------------------------------------------------------------------------------

def _floor(house: str, f: Mapping, got: Mapping) -> Walls | None:
    if f["walls"] is None:
        return None
    if "walls" not in got and got["ran"]:
        raise Stopped(f"{house}, {f['floor']}: our file has no walls: make it again with `net_gross plain`")
    true, ours = _walls(f["walls"], f"{house}, {f['floor']}, measure"), _walls(got.get("walls", ()), f"{house}, {f['floor']}, ours")
    out = Walls(house=house, name=f["floor"])
    inside, mine = [w for w in true if w.kind == "inside"], [w for w in ours if w.kind == "inside"]
    warned = {w.id: {k for k in w.asks if warns(k, False, INSIDE_WALL)} for w in mine}
    missed, over = ({w.id: [(0.0, w.long)] for w in of} for of in (inside, mine))
    held = 0.0
    for t, o, on_true, on_ours, off in _held([*inside, *(w for w in true if w.kind in NEITHER)], mine):
        over[o.id], long = _less(over[o.id], on_ours), _sum([on_true])
        if t.kind in NEITHER:
            out.aside += _sum([on_ours])
            continue
        missed[t.id], held = _less(missed[t.id], on_true), held + long
        out.off_line += long if off > OFF_LINE_M + EPS else 0.0
        out.asked_though_right += long if warned[o.id] else 0.0
    out.true, out.ours = sum(w.long for w in inside), sum(w.long for w in mine) - out.aside
    out.missed, out.over = (max(x - held, 0.0) for x in (out.true, out.ours))             # what is held has one length, that of the true metres: a slant is longer, and that little is over
    told = _told(inside, missed, ours, got)
    for i, parts in over.items():
        out.add("over", i, parts, parts if warned[i] else [], warned[i] == {"reader"})
    for i, parts in missed.items():
        out.add("missed", i, parts, told[i], False)
    out.silent += max(out.gross - out.warned - out.silent, 0.0)         # the little that slants are longer than what they hold: no stretch shows it
    out.as_other = _sum([p for _, _, p, _, _ in _held(_pieces(inside, missed), [w for w in ours if w.kind == "outside"])])
    if abs(out.net - (out.ours - out.true)) > 1e-4 or abs(out.warned + out.silent - out.gross) > 1e-4 or abs(sum(map(_sum, missed.values())) - out.missed) > 1e-4:
        raise Stopped(f"{house}, {f['floor']}: the metres do not add up")
    return out


def _told(inside: Sequence[_Wall], missed: Mapping[str, Sequence[Part]], ours: Sequence[_Wall], got: Mapping) -> dict[str, list[Part]]:
    """Of each true wall, which of its missed parts the draft speaks of: all where it says that the floor was not measured; what is near a wall of ours, inside or outside, that
    a question names; and for each wall that it read and could not hold one missed wall: the one at its place, or with no place the one with the least missed."""
    if got.get("told") and not got["ran"]:                    # one that ran and holds no room is told so of its rooms alone
        return {i: list(parts) for i, parts in missed.items()}
    named = [o for o in ours if any(warns(k, lacks, INSIDE_WALL) for k in o.asks for lacks in (False, True))]
    out = {t.id: _joined([x for p in missed[t.id] for o in named if (x := _near(t, p, o))]) for t in inside}
    lost = [x["at"] for x in got.get("lost_walls", ()) if warns(x["kind"], True, INSIDE_WALL)]
    left = {t.id: t for t in inside if missed[t.id]}
    for at in sorted(lost, key=lambda at: at is None):        # those with a place first
        def far(t: _Wall, at: Sequence[float] | None = at) -> float:
            return _sum(missed[t.id]) if at is None else min(_off(tuple(at), t.at(a), t.at(b)) for a, b in missed[t.id])
        if left and (at is None or far(min(left.values(), key=far)) <= NEAR_M + EPS):
            t = min(left.values(), key=far)
            out[t.id] = list(missed[t.id])
            del left[t.id]
    return out


def _off(p: Pt, a: Pt, b: Pt) -> float:
    """How far a place is from a line between two others."""
    from bim.bimmodel import geometry
    return geometry.distance_to_segment(p, (a, b))


def _near(t: _Wall, part: Part, o: _Wall) -> Part | None:
    """What of a part of a wall is near another wall. How far off it is falls and then rises along a straight line, so it is one stretch: its nearest place, and from there
    to where it is too far on either side."""
    def far(x: float) -> float:
        return _off(t.at(x), o.a, o.b)
    lo, hi = part
    for _ in range(80):
        x, y = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        lo, hi = (lo, y) if far(x) <= far(y) else (x, hi)
    if far(lo) > NEAR_M + EPS:
        return None

    def end(inner: float, outer: float) -> float:
        if far(outer) <= NEAR_M + EPS:
            return outer
        for _ in range(60):
            mid = (inner + outer) / 2
            inner, outer = (mid, outer) if far(mid) <= NEAR_M else (inner, mid)
        return inner
    got = end(lo, part[0]), end(lo, part[1])
    return got if got[1] - got[0] > EPS else None


def _joined(parts: Sequence[Part]) -> list[Part]:
    """Parts that may lie over one another, each metre once."""
    out: list[Part] = []
    for a, b in sorted(parts):
        if out and a <= out[-1][1]:
            out[-1] = out[-1][0], max(out[-1][1], b)
        else:
            out.append((a, b))
    return out


def _pieces(walls: Sequence[_Wall], parts: Mapping[str, Sequence[Part]]) -> list[_Wall]:
    return [_Wall(f"{w.id}/{n}", w.kind, w.at(a), w.at(b)) for w in walls for n, (a, b) in enumerate(parts[w.id])]


# ---- all floors, and what is printed -----------------------------------------------------------------------------------------------------------------

def score(measure: Mapping, ours: Mapping) -> list[Walls]:
    return floors(measure, ours, TRUTH, _floor)


def not_measured(measure: Mapping) -> list[str]:
    """The floors whose walls nobody measured: they have no score, and are never a 0."""
    return [f"{h}, floor {n}" for h, x in measure["houses"].items() for n, f in enumerate(x["floors"], 1) if f["walls"] is None]


def table(title: str, houses: Mapping[str, Metres]) -> list[str]:
    all_ = sum(houses.values(), Metres())
    out = [f"{title}: inside walls, m", "| House | True | Ours | NET | GROSS | over | missed | warned of | of it by `reader` alone | SILENT |", "|" + "---|" * 10]
    for name, x in (*houses.items(), ("all", all_)):
        out.append(f"| {name} | {x.true:.1f} | {x.ours:.1f} | {share(x.net, x.true, '+')} | {share(x.gross, x.true)} | {x.over:.1f} | {x.missed:.1f} | {x.warned:.1f} | {x.vague:.1f} "
                   f"| {share(x.silent, x.true)} |")
    long = "; ".join(f"{h}: {what} {i}, {m:.1f} m" for h, x in houses.items() for what, i, m in x.stretches)
    return [*out, f"Beside it: {all_.off_line:.1f} m held 100 to 300 mm off; {all_.as_other:.1f} m missed here and held as outside wall; {all_.asked_though_right:.1f} m held rightly, and "
            f"asked about; {all_.crumbs:.1f} m of the gross in pieces under 0.15 m; {all_.aside:.1f} m of ours on what is no wall and no mistake.", *([f"Silent over 1 m: {long}."] if long else [])]


def main(argv: Sequence[str] | None = None) -> int:
    return compared(sys.argv[1:] if argv is None else argv, score, table, "the length of inside walls", "m", not_measured)


if __name__ == "__main__":
    sys.exit(main())
