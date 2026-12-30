"""A height for each piece of a cut ceiling, from what is printed or read (design: architecture/design/bim-model-ceiling.md#heights).

Pure code, standard library: a cut, words and numbers by id in, the height on each side of each edge out, or a refusal. Each piece
is one flat plane. A height crosses an edge only where that edge is said to be a fold. No area, and nothing calls it yet.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import combinations

from bim.bimmodel import geometry as g
from bim.bimmodel.ceiling_cut import CeilingCut, CeilingEdge
from bim.bimmodel.elements import Basis, Pt, Refused, Value
from bim.bimmodel.roof_rules import PITCH_DEG

AGREE_M = 0.025             # two numbers for one place agree within this: the mark for ceiling heights
MOVED_M = 0.010             # an end of a line moved farther makes the heights over that line assumed
SPREAD_M = 0.3              # three heights fix a slope when each is at least this far from the line through the other two
ONE_SIDE_M = 0.010          # a slope may lie this far beyond the line of its foot
KINDS = ("level", "sloping", "open above", "not read")
WORDS = ("fold", "upright")
WEAK = (Basis.ASSUMED, Basis.BY_EYE, Basis.INFERRED, Basis.SAID)   # weakest first; a height rests on its weakest number


@dataclass(frozen=True)
class PieceSaid:
    """What a piece is: one of KINDS. A slope's `pitch` is in degrees; `prints` names where that is printed; `foot` and `top` are the ids
    of its lowest and its highest side."""
    piece: str
    kind: str
    pitch: Value | None = None
    prints: tuple[str, ...] = ()
    foot: str | None = None
    top: str | None = None


@dataclass(frozen=True)
class LineSaid:
    """What a line is, all along it or at one of its edges: one of WORDS. The word for an edge goes before the word for its line."""
    word: str
    line: str | None = None
    edge: str | None = None


@dataclass(frozen=True)
class HeightIn:
    """A height above the room's floor, metres: of a level piece, or along a side of a piece, or at one end of that side (`at`: start or end).
    `prints` names what it is printed in: one text in one place of a sheet is one print, however often it is used. Two for a sum of two."""
    id: str
    piece: str
    height: Value
    prints: tuple[str, ...] = ()
    edge: str | None = None
    at: str | None = None


@dataclass(frozen=True)
class CeilingAsk:
    """One question: its cause, and the ids of the pieces, lines or numbers it is about."""
    id: str
    cause: str
    about: tuple[str, ...]


Ends = tuple[Value, Value]


@dataclass(frozen=True)
class EdgeHeights:
    """The height on each side of an edge, at its start and its end. `right` is none along a wall."""
    edge: str
    left: Ends
    right: Ends | None = None


@dataclass(frozen=True)
class CeilingHeights:
    """`rests`: the numbers each piece's height rests on, by id. `unchecked`: the pieces with a height that rests on a number nothing else says."""
    edges: tuple[EdgeHeights, ...]
    asked: tuple[CeilingAsk, ...]
    unchecked: tuple[str, ...]
    rests: Mapping[str, tuple[str, ...]]


class _No(Exception):
    def __init__(self, rule: str, message: str, hint: str, about: Iterable[str] = (), **numbers: float):
        self.refused = Refused(rule, message, numbers, tuple(about)[:5], hint)


def heights_of(cut: CeilingCut, pieces: Sequence[PieceSaid], lines: Sequence[LineSaid], heights: Sequence[HeightIn]) -> CeilingHeights | Refused:
    """The height on each side of each edge of a cut, or its question."""
    try:
        return _answer(_Given(cut, pieces, lines, heights))
    except _No as no:
        return no.refused


# ---- what comes in ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Number:
    """A printed or read number: a height at places of a piece (none: all over it), or a slope's pitch."""
    id: str
    piece: str
    value: Value
    prints: frozenset[str]
    at: tuple[Pt, ...] = ()
    moved: bool = False                  # its place is on a line with a moved end
    pitch: bool = False

    @property
    def sure(self) -> bool:
        return self.value.basis is not Basis.ASSUMED


class _Given:
    def __init__(self, cut: CeilingCut, pieces: Sequence[PieceSaid], lines: Sequence[LineSaid], heights: Sequence[HeightIn]):
        self.cut = cut
        self.edge = {e.id: e for e in cut.edges}
        self.ids = [p.id for p in cut.pieces]
        self.corners = {p: [q for loop in cut.points(p) for q in loop] for p in self.ids}
        self.moved = {m.line for m in cut.moved if m.by > MOVED_M}
        self.on_moved = {q: e.line for e in cut.edges if e.line in self.moved for q in (e.start, e.end)}
        self.said = {w.piece: w for w in pieces}
        if len(self.said) < len(pieces):
            raise _No("ceiling-word", "A piece is spoken of twice.", "Give one word for each piece.")
        for w in pieces:
            self._piece(w)
        self.word = self._lines(lines)
        self.numbers = self._numbers(pieces, heights)

    def kind(self, piece: str) -> str:
        return self.said[piece].kind if piece in self.said else "not read"

    def _piece(self, w: PieceSaid) -> None:
        if w.piece not in self.corners or w.kind not in KINDS:
            raise _No("ceiling-word", f"{w.piece} is no piece of this cut, or {w.kind!r} is no word for one.", f"Name a piece of the cut, and one of: {', '.join(KINDS)}.", [w.piece])
        if w.kind != "sloping" and (w.pitch, w.foot, w.top) != (None, None, None):
            raise _No("ceiling-word", f"Piece {w.piece} is {w.kind}, with a pitch, a foot or a top.", "Only a sloping piece has them.", [w.piece])
        for side in (w.foot, w.top):
            if side is None:
                continue
            e = self._side(w.piece, side)
            off = min(_beyond(e, w.piece, q) for q in self.corners[w.piece])
            if off < -ONE_SIDE_M:
                raise _No("ceiling-word", f"Piece {w.piece} lies on both sides of {side}, said to be its foot or top.", "Name its lowest or its highest side, or cut it where it turns.", [w.piece, side], off_m=-off)
        if w.pitch is not None:
            _basis(w.pitch, f"The pitch of {w.piece}", w.piece)
            if w.foot is None and w.top is None:
                raise _No("ceiling-word", f"Nothing says which way piece {w.piece} falls.", "Name its foot or its top.", [w.piece])
            if w.pitch.number is not None and not PITCH_DEG[0] <= w.pitch.number <= PITCH_DEG[1]:
                raise _No("slope-pitch", f"The pitch is {w.pitch.number:.1f} degrees ({PITCH_DEG[0]:g} to {PITCH_DEG[1]:g}).",
                          "Less is a level ceiling, more is a wall: look at the pitch again.", [w.piece], pitch=w.pitch.number)

    def _side(self, piece: str, edge: str) -> CeilingEdge:
        e = self.edge.get(edge)
        if e is None or piece not in (e.left, e.right):
            raise _No("ceiling-word", f"{edge} is no side of piece {piece}.", "Name an edge of that piece.", [piece, edge])
        return e

    def _lines(self, lines: Sequence[LineSaid]) -> dict[str, str]:
        """The word of each edge between two pieces, where there is one."""
        by_line: dict[str, str] = {}
        by_edge: dict[str, str] = {}
        inner = {e.id: e.line for e in self.cut.edges if e.right is not None}
        for w in lines:
            into, known, name = (by_line, set(inner.values()), w.line) if w.edge is None else (by_edge, set(inner), w.edge)
            if (w.line is None) == (w.edge is None) or w.word not in WORDS or name not in known or name in into:
                raise _No("ceiling-word", f"A word for a line does not fit: {w.word!r} for {w.line or w.edge}.",
                          "Give one word, fold or upright, to a line or to an edge that has a piece on both sides. A line that cuts nothing has none.", [n for n in (w.line, w.edge) if n])
            into[name] = w.word
        out = {e: by_edge.get(e) or by_line[line] for e, line in inner.items() if e in by_edge or line in by_line}
        for e, word in out.items():
            if word == "fold" and "open above" in (self.kind(self.edge[e].left), self.kind(self.edge[e].right or "")):
                raise _No("ceiling-word", f"Edge {e} is said to be a fold, beside a part that is open above.", "Say that it is upright.", [e])
        return out

    def _numbers(self, pieces: Sequence[PieceSaid], heights: Sequence[HeightIn]) -> list[_Number]:
        out = []
        for h in heights:
            _basis(h.height, f"Height {h.id}", h.id)
            if h.piece not in self.corners or h.at not in (None, "start", "end") or (h.at is not None and h.edge is None):
                raise _No("ceiling-word", f"Height {h.id} names no place of this cut.", "Name a piece; for one end, its edge too, and start or end.", [h.id, h.piece])
            if h.edge is None:
                if self.kind(h.piece) == "sloping":
                    raise _No("ceiling-word", f"Height {h.id} is of a slope and says not where.", "Name the side of the slope it is printed at.", [h.id, h.piece])
                out.append(_Number(h.id, h.piece, h.height, frozenset(h.prints)))
                continue
            e = self._side(h.piece, h.edge)
            at = {"start": (e.start,), "end": (e.end,), None: (e.start, e.end)}[h.at]
            out.append(_Number(h.id, h.piece, h.height, frozenset(h.prints), at, any(q in self.on_moved for q in at)))
        for w in pieces:
            if w.pitch is not None:
                out.append(_Number(f"pitch of {w.piece}", w.piece, w.pitch, frozenset(w.prints), pitch=True, moved=self.edge[w.foot or w.top or ""].line in self.moved))
        if len({n.id for n in out}) < len(out):
            raise _No("ceiling-word", "Two heights have one id.", "Give each printed number once, with an id of its own.")
        _prints(out)
        order = {e.id: i for i, e in enumerate(self.cut.edges)}
        place = {h.id: (order.get(h.edge or "", -1), h.at or "") for h in heights}
        return sorted(out, key=lambda n: (self.ids.index(n.piece), place.get(n.id, (-1, "")), n.id))


def _basis(v: Value, what: str, about: str) -> None:
    ok = v.basis is not Basis.SCALED and (v.number is None) == (v.basis is Basis.MISSING) and (v.number is None or math.isfinite(v.number))
    if not ok or (v.basis in (Basis.MISSING, Basis.ASSUMED) and v.question is None):
        raise _No("height-basis", f"{what} is measured off the drawing, or has no number or no question where it needs one.",
                  "A height or a pitch is printed or read, never scaled. With none, or a guess: say so, with its question.", [about])


def _prints(numbers: Sequence[_Number]) -> None:
    """A number that is printed or read says where; and one print is one number."""
    one: dict[frozenset[str], _Number] = {}
    for n in numbers:
        if not n.prints and n.value.basis not in (Basis.MISSING, Basis.ASSUMED):
            raise _No("ceiling-word", f"{n.id} does not say which print it comes from.", "Name the print: one text in one place of a sheet. Two numbers of one print never confirm each other.", [n.id])
        had = one.setdefault(n.prints, n) if n.prints else n
        if (had.value.number, had.pitch) != (n.value.number, n.pitch):
            raise _No("ceiling-word", f"{had.id} and {n.id} come from one print and are not one number.", "Name the print of each, and all of them for a sum.", [had.id, n.id])


def _inward(e: CeilingEdge, piece: str) -> Pt:
    """Square to an edge, into a piece: a unit vector."""
    d, n = g.sub(e.end, e.start), math.dist(e.start, e.end)
    return (-d[1] / n, d[0] / n) if piece == e.left else (d[1] / n, -d[0] / n)


def _beyond(e: CeilingEdge, piece: str, at: Pt) -> float:
    """How far a place is from an edge's line, on the piece's side of it."""
    return g.dot(g.sub(at, e.start), _inward(e, piece))


# ---- the planes ---------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Plane:
    """`z` at the place `at`, and how much it rises for each metre along x and y. `over`: the lines with a moved end it was worked out over."""
    at: Pt
    z: float
    rise: Pt
    rests: frozenset[str]
    over: frozenset[str] = frozenset()

    def height(self, q: Pt) -> float:
        return self.z + g.dot(g.sub(q, self.at), self.rise)


@dataclass(frozen=True)
class _Point:
    at: Pt
    z: float
    rests: frozenset[str]
    over: frozenset[str]


@dataclass
class _Solver:
    """Every plane the numbers give, in rounds: a round goes only by what was known before it, so no order matters."""
    given: _Given
    planes: dict[str, _Plane] = field(default_factory=dict)

    def solve(self, numbers: Sequence[_Number]) -> dict[str, _Plane]:
        use = [n for n in numbers if n.value.number is not None]
        for sure, moved in ((True, False), (True, True), (False, True)):          # what is weaker only where the surer say nothing
            now = [n for n in use if n.sure or not sure]
            while new := {p: got for p in self.given.ids if p not in self.planes and (got := self._plane(p, now, moved)) is not None}:
                self.planes |= new
        return self.planes

    def _plane(self, piece: str, numbers: list[_Number], moved: bool) -> _Plane | None:
        kind = self.given.kind(piece)
        if kind == "not read":
            return None
        own = [n for n in numbers if n.piece == piece and (moved or not n.moved or kind != "sloping")]
        points = [_Point(q, n.value.number or 0.0, frozenset([n.id]), self._over(q) if kind == "sloping" and n.moved else frozenset())
                  for n in own if not n.pitch for q in (n.at or (self.given.corners[piece][0],))]
        rise: Pt | None = (0.0, 0.0) if kind != "sloping" else None
        by: frozenset[str] = frozenset()
        over: frozenset[str] = frozenset()
        for n in own:
            if n.pitch:
                rise, by, over = self._rise(piece, n)
        for some in (points, points + self._folds(piece, moved)):
            if rise is not None and some:
                p = some[0]
                return _Plane(p.at, p.z, rise, p.rests | by, p.over | over)
            if rise is None and (got := _through(some)) is not None:
                return got
        return None

    def _over(self, q: Pt) -> frozenset[str]:
        return frozenset([self.given.on_moved[q]]) if q in self.given.on_moved else frozenset()     # type: ignore[list-item]

    def _rise(self, piece: str, n: _Number) -> tuple[Pt, frozenset[str], frozenset[str]]:
        w = self.given.said[piece]
        e = self.given.edge[w.foot or w.top or ""]
        up, steep = _inward(e, piece), math.tan(math.radians(n.value.number or 0.0)) * (1 if w.foot else -1)
        return (up[0] * steep, up[1] * steep), frozenset([n.id]), frozenset([e.line] if n.moved and e.line else [])

    def _folds(self, piece: str, moved: bool) -> list[_Point]:
        out = []
        for e in self.given.cut.edges:
            if self.given.word.get(e.id) != "fold" or piece not in (e.left, e.right) or (e.line in self.given.moved and not moved):
                continue
            other = self.planes.get(e.right if piece == e.left else e.left)       # type: ignore[arg-type]
            if other is not None:
                over = other.over | (frozenset([e.line]) if e.line in self.given.moved else frozenset())
                out += [_Point(q, other.height(q), other.rests, over) for q in (e.start, e.end)]      # type: ignore[arg-type]
        return out


def _through(points: Sequence[_Point]) -> _Plane | None:
    """The plane through the three points that spread widest: at least SPREAD_M each from the line through the other two."""
    best: tuple[float, _Plane] | None = None
    for a, b, c in combinations(points, 3):
        u, v = g.sub(b.at, a.at), g.sub(c.at, a.at)
        twice = u[0] * v[1] - u[1] * v[0]
        longest = max(math.dist(a.at, b.at), math.dist(b.at, c.at), math.dist(a.at, c.at))
        if longest == 0 or abs(twice) / longest < SPREAD_M - 1e-9 or (best is not None and abs(twice) <= best[0] + 1e-9):
            continue
        dz, dw = b.z - a.z, c.z - a.z
        rise = ((dz * v[1] - dw * u[1]) / twice, (dw * u[0] - dz * v[0]) / twice)
        best = abs(twice), _Plane(a.at, a.z, rise, a.rests | b.rests | c.rests, a.over | b.over | c.over)
    return best[1] if best else None


# ---- do the numbers agree -----------------------------------------------------------------------------------

@dataclass
class _Judged:
    against: list[tuple[str, frozenset[str]]]        # a cause, and the numbers that do not go together
    seen: set[str]                                   # the numbers that others say too


def _judge(given: _Given, planes: dict[str, _Plane]) -> _Judged:
    out = _Judged([], set())
    sure = {n.id for n in given.numbers if n.sure}
    for n in given.numbers:
        if n.value.number is None or given.kind(n.piece) == "not read":
            continue
        own = planes.get(n.piece)                                              # its piece as it comes out must say it too, at both ends
        if own is not None and (n.sure or not own.rests <= sure) and _off(given, n, own) > AGREE_M:
            out.against.append(("heights disagree", own.rests | {n.id}))
        rest = [m for m in given.numbers if m is not n and not m.prints & n.prints and (m.sure or not n.sure)]
        other = _Solver(given).solve(rest).get(n.piece)
        if other is None or (not n.sure and other.rests <= sure):               # a guess does not speak against a sure number
            continue
        if _off(given, n, other) > AGREE_M:
            out.against.append(("heights disagree", other.rests | {n.id}))
        else:
            out.seen.add(n.id)
    for e in given.cut.edges:
        a, b = planes.get(e.left), planes.get(e.right or "")
        if given.word.get(e.id) == "fold" and a and b and max(abs(a.height(q) - b.height(q)) for q in (e.start, e.end)) > AGREE_M:
            out.against.append(("heights disagree", a.rests | b.rests))
    for piece, plane in planes.items():
        out.against += [(cause, plane.rests) for cause in _shape(given, piece, plane)]
    prints = {n.id: n.prints for n in given.numbers}                              # a print in doubt is in doubt wherever it is used
    out.against = [(cause, about | {m for m, p in prints.items() if any(p & prints[i] for i in about)}) for cause, about in out.against]
    return out


def _off(given: _Given, n: _Number, other: _Plane) -> float:
    """How far a number is from the plane the others give, metres; a pitch, by the most it moves a place of its piece."""
    if not n.pitch:
        return max(abs(other.height(q) - (n.value.number or 0.0)) for q in (n.at or given.corners[n.piece]))
    rise, *_ = _Solver(given)._rise(n.piece, n)
    turn = [g.dot(q, g.sub(rise, other.rise)) for q in given.corners[n.piece]]
    return max(turn) - min(turn)


def _shape(given: _Given, piece: str, plane: _Plane) -> list[str]:
    """What cannot be of a plane worked out."""
    corners, out = [plane.height(q) for q in given.corners[piece]], []
    w = given.said[piece]
    if min(corners) < -AGREE_M:
        out.append("below the floor")
    pitch = math.degrees(math.atan(math.hypot(*plane.rise)))
    if w.kind == "sloping" and not PITCH_DEG[0] - 1e-6 <= pitch <= PITCH_DEG[1] + 1e-6:
        out.append("pitch out of range")
    for side, sign in ((w.foot, 1), (w.top, -1)):
        if side is not None:
            ends = [plane.height(q) * sign for q in (given.edge[side].start, given.edge[side].end)]
            if max(ends) - min(z * sign for z in corners) > AGREE_M:
                out.append("heights disagree")
    return out


# ---- what goes out ------------------------------------------------------------------------------------------

def _answer(given: _Given) -> CeilingHeights:
    planes = _Solver(given).solve(given.numbers)
    judged = _judge(given, planes)
    asks: list[CeilingAsk] = []

    def ask(cause: str, about: Iterable[str]) -> str:
        names = tuple(sorted(set(about)))
        if (had := next((a for a in asks if (a.cause, a.about) == (cause, names)), None)) is None:
            asks.append(had := CeilingAsk(f"C{len(asks) + 1}", cause, names))
        return had.id

    waits: dict[str, str] = {}
    for cause, about in _joined(judged.against):
        q = ask(cause, about)
        for p in given.ids:
            if p in planes and planes[p].rests & about:
                waits.setdefault(p, q)
    missing = {n.piece: n.value.question for n in reversed(given.numbers) if n.value.number is None}
    for p in given.ids:
        if p not in planes:
            waits[p] = missing.get(p) or ask("no height" if given.kind(p) != "not read" else "piece not read", [p])
    for e in given.cut.edges:
        if e.right is not None and e.id not in given.word:
            ask("line not said", [e.line or e.id])

    number = {n.id: n for n in given.numbers}

    def value(p: str, q: Pt) -> Value:
        if p in waits:
            return Value(None, Basis.MISSING, waits[p])
        plane = planes[p]
        by = [number[i].value for i in sorted(plane.rests)]
        over = plane.over | (_Solver(given)._over(q) if given.kind(p) == "sloping" else frozenset())
        basis = next((b for b in WEAK if any(v.basis is b for v in by)), None)
        if over and basis is not Basis.ASSUMED:
            return Value(plane.height(q), Basis.ASSUMED, ask("line moved", over))
        if basis is None:
            basis = by[0].basis if len(by) == 1 and given.kind(p) != "sloping" and number[next(iter(plane.rests))].piece == p else Basis.CALCULATED
        return Value(plane.height(q), basis, next((v.question for v in by if v.basis is basis and v.question), None))

    edges = tuple(EdgeHeights(e.id, (value(e.left, e.start), value(e.left, e.end)), (value(e.right, e.start), value(e.right, e.end)) if e.right else None) for e in given.cut.edges)
    known = [p for p in given.ids if p not in waits]
    return CeilingHeights(edges, tuple(asks), tuple(p for p in known if not planes[p].rests <= judged.seen), {p: tuple(sorted(planes[p].rests)) for p in given.ids if p in planes})


def _joined(against: list[tuple[str, frozenset[str]]]) -> list[tuple[str, frozenset[str]]]:
    """One question for all that disagrees and shares a number."""
    out: list[tuple[str, frozenset[str]]] = []
    for cause, about in against:
        near = [x for x in out if x[0] == cause and x[1] & about]
        out = [x for x in out if x not in near] + [(cause, about.union(*(x[1] for x in near)))]
    return out
