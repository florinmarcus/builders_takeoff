"""The tables by house for the lengths of walls, metre by metre, by place alone: inside walls, outside walls, and those shared with what is not of this job (W1.551,
step 2; design: architecture/design/evals-by-house.md, "Walls, metre by metre").
Our file, a blind set in two parts and the verdict are those of `net_gross.py`.

    uv run python -m evals.net_gross_walls MEASURE.json --new OURS.json [OURS_2.json] [--old OURS.json [OURS_2.json]] [--saved]

MEASURE.json: {"form": "w1551-walls-1", "houses": {"P-999": {"floors": [{"floor": "Ground floor", "walls": [{"id": "T1", "kind": "inside", "line": [[2.0, -3.0],
[6.0, -3.0]]}]}]}}}, in metres of the page with y up. `kind`: inside, along its middle; outside, along its outer face ("earth": true where it stands against earth); shared, along its near
face, the one in the room; "can not tell", which of the last two; boxing or either way. `walls` is null where nobody measured them; "shared_marked" is true on a floor
where somebody looked and no wall is shared. `"not_measured": ["inside"]` on a floor, or no
wall of a kind on any floor of the house: nobody measured that kind there; `"looked_for": ["inside"]`: somebody looked, and there is none."""
from __future__ import annotations

import math
import sys
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace

from evals.net_gross import (
    EPS,
    Floor,
    NoScore,
    Stopped,
    Sums,
    compared,
    floors,
    nobody_looked,
    share,
    warns,
)
from evals.our_walls import AT_ENDS, INSIDE_WALL, ROUND

TRUTH = "w1551-walls-1"
# each table: what it is called, and the length of the list that its questions must move. A shared wall is a part of the length round the outside
TABLES = {"inside": ("inside walls", INSIDE_WALL), "outside": ("outside walls", ROUND), "shared": ("walls shared with what is not of this job", ROUND)}
LINE = {"inside": "line", "outside": "outer", "shared": "near"}             # which line of a wall of ours that is not inside is laid beside a true one
UNSURE = "can not tell"                   # outside or shared, as nobody can see it on the sheet: in neither table
NEITHER = ("boxing", "either way")        # no true wall and no mistake of ours: ours there come out of the count
KINDS = (*TABLES, UNSURE, *NEITHER)
BESIDE_M, TURNED = 0.30, 5.0              # a metre is held where ours runs this near and turned this little (degrees): the scorer's rules, ticket 482
OFF_LINE_M = 0.10                         # held, and told beside: further off than this
SPECK_M = 0.0001                          # a shorter piece that is missed comes from rounding: no question on a lost wall is spent on it
NEAR_M = 0.50                             # a question on a wall speaks of what is missed this near to it
CRUMB_M, LONG_M = 0.15, 1.0               # pieces shorter than the one are added up beside the table; silent ones longer than the other are named one by one

Pt = tuple[float, float]
Part = tuple[float, float]                # from where to where along a wall, in metres from its start


@dataclass
class Metres(Sums):
    off_line: float = 0.0                 # held, but over 100 mm off
    missed_as: Counter = field(default_factory=Counter)    # of the missed, what we have as a wall of another kind: over in that table
    over_as: Counter = field(default_factory=Counter)      # of the over, what is truly of another kind: missed in that table
    earth: float = 0.0                    # of the true, what stands against earth
    part: float = 0.0                     # of ours, said to be shared, and nobody said which metres of their side
    by_lost: float = 0.0                  # of the warned, what only a wall read and not held speaks of: how long that one is, the list does not say
    rings: int = 0                        # floors whose outside walls do not close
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


@dataclass(frozen=True)
class _Ours:
    """A wall of ours, or a part of it from one share of its length to another; with the line that each table lays beside a true wall."""
    id: str
    kind: str
    asks: tuple[str, ...]
    lines: Mapping[str, tuple[Pt, Pt]]
    of: Part = (0.0, 1.0)
    counts: bool = True                   # it is in one of our lengths. What is no part of the way round is in none

    def as_(self, kind: str) -> _Wall:
        a, b = self.lines[kind]
        whole = _Wall(self.id, self.kind, a, b, self.asks)
        return replace(whole, a=whole.at(self.of[0] * whole.long), b=whole.at(self.of[1] * whole.long))


def _ours(got: Mapping, where: str, kind: str) -> list[_Ours]:
    _walls(got.get("walls", ()), where)                       # what it refuses is refused here too
    out = []
    for x in got.get("walls", ()):
        if x["kind"] != "inside" and not {"outer", "near"} <= set(x):
            if kind != "inside" and not x.get("in_no_length"):
                raise Stopped(f"{where}: the faces of the outside walls are not in our file: make it again with `net_gross plain`")
            x = {**x, "outer": x["line"], "near": x["line"]}
        out.append(_Ours(x["id"], x["kind"], tuple(x.get("asks", ())), {k: tuple(tuple(p) for p in x[LINE[k] if x["kind"] != "inside" else "line"]) for k in TABLES},
                         counts=not x.get("in_no_length")))
    return out


def _parted(ours: Sequence[_Ours], true: Sequence[_Wall], said: Sequence[Mapping]) -> list[_Ours]:
    """Ours, where a person said of a side that so many of its metres are shared, and not which: they are laid where the truth has shared metres beside that side, never
    more than were said; what is left of them lies where the side begins. It favours us, so the table says how many they are."""
    out = list(ours)
    for x in said:
        left, mine = x["m"], [w for w in out if w.id in x["walls"] and w.counts]
        for only_true in (True, False):
            for w in [w for w in mine if w in out]:
                near = w.as_("shared")
                held = [on_ours for _, _, _, on_ours, _ in _held([t for t in true if t.kind == "shared"], [near])] if only_true else [(0.0, near.long)]
                lo, hi = w.of
                longer = w.as_("outside").long / near.long    # the person gave metres of the outer face
                cuts = []
                for a, b in sorted(held):
                    b = min(b, a + left / longer)
                    if b - a > EPS:
                        cuts.append((lo + a / near.long * (hi - lo), lo + b / near.long * (hi - lo)))
                        left -= (b - a) * longer
                rest = [(lo, hi)]
                for c in cuts:
                    rest = [(a, b) for p, q in rest for a, b in ((p, min(q, c[0])), (max(p, c[1]), q)) if b - a > EPS]
                new = [*(replace(w, kind="shared", of=c, id=f"{w.id}#{n}") for n, c in enumerate(cuts)), *(replace(w, of=c, id=f"{w.id}#{len(cuts) + n}") for n, c in enumerate(rest))]
                if cuts:
                    out[out.index(w):out.index(w) + 1] = new
                    mine += [y for y in new if y.kind != "shared"]
    if len({w.id for w in out}) < len(out):                   # a metre would count for two walls
        raise Stopped("a part of a wall of ours has the id of another")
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

def _floor(house: str, f: Mapping, got: Mapping, kind: str = "inside") -> Walls | None:
    if f["walls"] is None or kind == "shared" and not _is_marked(f):
        return None
    if "walls" not in got and got["ran"]:
        raise Stopped(f"{house}, {f['floor']}: our file has no walls: make it again with `net_gross plain`")
    if kind != "inside" and got.get("no_way_round"):
        raise NoScore(f"the list of {house} was made before it held the way round the house. Play it again")
    true = _walls(f["walls"], f"{house}, {f['floor']}, measure")
    said = got.get("part_shared", ())
    ours, item = _parted(_ours(got, f"{house}, {f['floor']}, ours", kind), true, said), TABLES[kind][1]
    if kind == "outside" and "round" in got and abs(sum(w.as_(kind).long for w in ours if w.kind != "inside" and w.counts) - got["round"]) > 0.005:
        raise Stopped(f"{house}, {f['floor']}: the pieces of our way round do not add up to the list's own length round the outside")
    out = Walls(house=house, name=f["floor"], rings=int(bool(kind != "inside" and got.get("ring_open"))), part=sum(x["m"] for x in said) if kind != "inside" else 0.0,
                earth=sum(math.dist(*w["line"]) for w in f["walls"] if w["kind"] == kind and w.get("earth")))
    these, mine, pairs = _laid(true, ours, kind)
    warned = {w.id: {k for k in w.asks if k not in AT_ENDS and warns(k, False, item)} for w in mine}
    missed, over = ({w.id: [(0.0, w.long)] for w in of} for of in (these, mine))
    held = 0.0
    for t, o, on_true, on_ours, off in pairs:
        over[o.id], long = _less(over[o.id], on_ours), _sum([on_true])
        if t.kind != kind:
            out.aside += _sum([on_ours])
            continue
        missed[t.id], held = _less(missed[t.id], on_true), held + long
        out.off_line += long if off > OFF_LINE_M + EPS else 0.0
        out.asked_though_right += long if warned[o.id] else 0.0
    out.true, out.ours = sum(w.long for w in these), sum(w.long for w in mine) - out.aside
    out.missed, out.over = (max(x - held, 0.0) for x in (out.true, out.ours))             # what is held has one length, that of the true metres: a slant is longer, and that little is over
    beside = {"outside": "shared", "shared": "outside"}.get(kind)           # one outside wall not held is one missed wall, in the one table or the other
    told, by_lost = _told(these, missed, [w.as_(kind) for w in ours], got, item, _missed(*_laid(true, ours, beside)) if beside else [])
    ends = () if kind == "inside" else got.get("ring_ends", ())
    for w in mine:
        parts = over[w.id]
        out.add("over", w.id, parts, parts if warned[w.id] else _at_ends(w, parts, ends), warned[w.id] == {"reader"})
    for w in these:
        near = _joined([*told[w.id], *_at_ends(w, missed[w.id], ends)])
        parts = list(missed[w.id]) if w.id in by_lost else near
        out.add("missed", w.id, missed[w.id], parts, False)
        out.by_lost += _sum(parts) - _sum(near)
    out.silent += max(out.gross - out.warned - out.silent, 0.0)         # the little that slants are longer than what they hold: no stretch shows it
    lacking, too_much = _pieces(these, missed), {w.id: over[w.id] for w in mine}
    for other in (k for k in TABLES if k != kind):
        out.missed_as[other] = _sum([p for _, _, p, _, _ in _held(lacking, [w.as_(kind) for w in ours if w.kind == other and w.counts])])
        beyond = [p for w in ours if w.kind == kind and w.counts for p in _pieces([w.as_(other)], {w.id: _stretched(too_much[w.id], w.as_(other).long / w.as_(kind).long)})]
        out.over_as[other] = _sum([p for _, _, _, p, _ in _held([t for t in true if t.kind == other], beyond)])
    out.missed_as, out.over_as = +out.missed_as, +out.over_as                             # none is no entry
    if abs(out.net - (out.ours - out.true)) > 1e-4 or abs(out.warned + out.silent - out.gross) > 1e-4 or abs(sum(map(_sum, missed.values())) - out.missed) > 1e-4:
        raise Stopped(f"{house}, {f['floor']}: the metres do not add up")
    return out


def _laid(true: Sequence[_Wall], ours: Sequence[_Ours], kind: str) -> tuple[list[_Wall], list[_Wall], list]:
    """The true walls of a table, ours, and which holds which. What is no mistake of ours, or cannot be told, takes part: it is of another kind than the table's."""
    these, mine = [w for w in true if w.kind == kind], [w.as_(kind) for w in ours if w.kind == kind and w.counts]
    neither = NEITHER if kind == "inside" else (*NEITHER, UNSURE)
    return these, mine, list(_held([*these, *(w for w in true if w.kind in neither)], mine))


def _missed(these: Sequence[_Wall], mine: Sequence[_Wall], pairs: Sequence) -> list[tuple[_Wall, list[Part]]]:
    """Each true wall of a table with what is missed of it, those held whole left out."""
    left = {w.id: [(0.0, w.long)] for w in these}
    for t, _, on_true, _, _ in pairs:
        if t.id in left:
            left[t.id] = _less(left[t.id], on_true)
    return [(w, left[w.id]) for w in these if left[w.id]]


def _is_marked(f: Mapping) -> bool:
    return bool(f.get("shared_marked")) or "shared" in f.get("looked_for", ()) or any(w["kind"] == "shared" for w in f["walls"])


def _stretched(parts: Sequence[Part], by: float) -> list[Part]:
    return [(a * by, b * by) for a, b in parts]


def _at_ends(w: _Wall, parts: Sequence[Part], ends: Sequence[Pt]) -> list[Part]:
    """Each whole stretch that comes near a loose end of a ring that is open: what is wrong there may be all of it."""
    return [(a, b) for a, b in parts if any(_off(tuple(p), w.at(a), w.at(b)) <= NEAR_M + EPS for p in ends)]


def _told(these: Sequence[_Wall], missed: Mapping[str, Sequence[Part]], ours: Sequence[_Wall], got: Mapping, item: str,
          others: Sequence[tuple[_Wall, list[Part]]] = ()) -> tuple[dict[str, list[Part]], set[str]]:
    """Of each true wall, which of its missed parts the draft speaks of: all where it says that the floor was not measured; what is near a wall of ours, of any kind,
    that a question names; and which are warned of whole, for each wall that it read and could not hold one missed wall: the one at its place, or with no place the one with the least missed.
    `others`: what is missed in another table that such a wall may belong to: then it warns of nothing here."""
    if got.get("told") and not got["ran"]:                    # one that ran and holds no room is told so of its rooms alone
        return {i: list(parts) for i, parts in missed.items()}, set()
    named = [o for o in ours if any(warns(k, lacks, item) for k in o.asks if k not in AT_ENDS for lacks in (False, True))]
    out = {t.id: _joined([x for p in missed[t.id] for o in named if (x := _near(t, p, o))]) for t in these}
    whole, lost = set(), [x["at"] for x in got.get("lost_walls", ()) if warns(x["kind"], True, item)]
    left = {t.id: (t, real) for t, parts in (*((t, missed[t.id]) for t in these), *others) if (real := [(a, b) for a, b in parts if b - a > SPECK_M])}
    for at in sorted(lost, key=lambda at: at is None):        # those with a place first
        def far(i: str, at: Sequence[float] | None = at) -> tuple[float, str]:
            t, parts = left[i]
            return (_sum(parts) if at is None else min(_off(tuple(at), t.at(a), t.at(b)) for a, b in parts)), i      # of two alike the same one for both tables
        if left and (at is None or min(map(far, left))[0] <= NEAR_M + EPS):
            i = min(left, key=far)
            whole.add(i)
            del left[i]
    return out, whole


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
    return [_Wall(f"{w.id}~{n}", w.kind, w.at(a), w.at(b)) for w in walls for n, (a, b) in enumerate(parts[w.id])]


# ---- all floors, and what is printed -----------------------------------------------------------------------------------------------------------------

def score(measure: Mapping, ours: Mapping, kind: str = "inside") -> list[Walls]:
    none = _nobody(measure, kind) if measure.get("form") == TRUTH else set()               # another form is refused by `floors`
    return floors(measure, ours, TRUTH, lambda house, f, got: None if (house, f["floor"]) in none else _floor(house, f, got, kind))


def _nobody(measure: Mapping, kind: str) -> set[tuple[str, str]]:
    none = nobody_looked(measure, "walls", kind, TABLES, (UNSURE, *NEITHER))
    return none if kind != "shared" else {(h, f["floor"]) for h, x in measure["houses"].items() for f in x["floors"] if (h, f["floor"]) in none and
                                          (not _is_marked(f) or kind in f.get("not_measured", ()))}


def not_measured(measure: Mapping, kind: str = "inside") -> list[str]:
    """The floors whose walls nobody measured, or where nobody marked what is shared: they have no score, and are never a 0."""
    none = _nobody(measure, kind)
    return [f"{h}, floor {n}" for h, x in measure["houses"].items() for n, f in enumerate(x["floors"], 1)
            if f["walls"] is None or kind == "shared" and not _is_marked(f) or (h, f["floor"]) in none]


def table(title: str, houses: Mapping[str, Metres], kind: str = "inside") -> list[str]:
    all_ = sum(houses.values(), Metres())
    out = [f"{title}: {TABLES[kind][0]}, m", "| House | True | Ours | NET | GROSS | over | missed | warned of | of it by `reader` alone | SILENT |", "|" + "---|" * 10]
    for name, x in (*houses.items(), ("all", all_)):
        out.append(f"| {name} | {x.true:.1f} | {x.ours:.1f} | {share(x.net, x.true, '+')} | {share(x.gross, x.true)} | {x.over:.1f} | {x.missed:.1f} | {x.warned:.1f} | {x.vague:.1f} "
                   f"| {share(x.silent, x.true)} |")
    long = "; ".join(f"{h}: {what} {i}, {m:.1f} m" for h, x in houses.items() for what, i, m in x.stretches)
    same = [*(f"{m:.1f} m of the missed are called {k} by us" for k, m in all_.missed_as.items()), *(f"{m:.1f} m of the over are truly {k}" for k, m in all_.over_as.items())]
    more = [f"{all_.earth:.1f} m of the true stand against earth"] if all_.earth else []
    more += [f"{all_.part:.1f} m shared in part, place not said: they are laid where they fit best, which favours us"] if all_.part else []
    more += [f"{all_.by_lost:.1f} m warned of by a wall read and not held alone, however long that one is: this favours us"] if all_.by_lost else []
    more += [f"ring open on {all_.rings:g} floor{'s' * (all_.rings != 1)}"] if all_.rings else []
    return [*out, f"Beside it: {all_.off_line:.1f} m held 100 to 300 mm off; {all_.asked_though_right:.1f} m held rightly, and asked about; {all_.crumbs:.1f} m of the gross in pieces "
            f"under 0.15 m; {all_.aside:.1f} m of ours on what is no wall and no mistake, or that nobody can tell{''.join(f'; {x}' for x in more)}.",
            *([f"The same metres in two tables, which are never added together: {'; '.join(same)}."] if same else []), *([f"Silent over 1 m: {long}."] if long else [])]


def main(argv: Sequence[str] | None = None) -> int:
    for kind, (what, _) in TABLES.items():
        compared(sys.argv[1:] if argv is None else argv, lambda m, o, k=kind: score(m, o, k), lambda t, h, k=kind: table(t, h, k), f"the length of {what}", "m",
                 lambda m, k=kind: not_measured(m, k), whose=f" whose {what} were measured")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
