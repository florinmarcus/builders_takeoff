"""A roof's parts from the line ids the AI picked: code finds the corners (design: architecture/design/reader-heights.md, "Roofs").

The AI gives ids and words only. A side is a whole line; a corner is where two sides in a row cross. Metres on plan, up is up.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import geometry as g
from bim.bimmodel.roof_elements import ROOF_PARTS, SIDE_KINDS
from bim.faults import Refused
from bim.reader.job.roof_lines import RoofLine
from bim.reader.tolerances import TOL

Pt = tuple[float, float]
Line = tuple[Pt, Pt]
MISSING = "missing"           # the AI's word for a side that no line shows
STANDING = ("dormer", "chimney")


@dataclass(frozen=True)
class Side:
    line: Line                # as drawn, metres
    ids: str                  # as picked: "L3", or "L3+L4"
    kind: str = "other"


@dataclass(frozen=True)
class Part:
    name: str                 # the AI's own: S1, F1 ...
    kind: str                 # one of ROOF_PARTS
    sides: tuple[Side, ...]
    corners: tuple[Pt, ...]   # corners[i] is where sides[i] starts
    pitch_ids: tuple[str, ...] = ()
    on: str | None = None

    @property
    def guessed(self) -> bool:
        """It has a side the AI says is not drawn."""
        return any(s.ids == MISSING for s in self.sides)


@dataclass(frozen=True)
class NoShape:
    """A part the AI named that code could make no outline of: only what was said of it."""
    name: str
    kind: str | None
    on: str | None


@dataclass(frozen=True)
class RoofPicks:
    outline: tuple[tuple[Pt, ...], ...]
    outline_guessed: bool            # a side of it is not drawn
    parts: tuple[Part, ...]
    problems: tuple[str, ...]        # said back to the AI; a part with a problem is left out
    no_shape: tuple[NoShape, ...] = ()        # those parts
    outline_short: bool = False      # a loop of the outline could not be made


class Bad(Refused, ValueError):
    """What is wrong with an answer, in words the AI can act on."""


def read_picks(answer: Mapping, lines: Sequence[RoofLine], scale: float) -> RoofPicks:
    """`answer`: {"outline": [[id, ...], ...], "parts": {name: {"kind", "sides": [[id, side kind], ...] or [id, ...], "pitch": [id, ...], "on"}}}."""
    drawn = {ln.id: (_metres(ln.a, scale), _metres(ln.b, scale)) for ln in lines}
    problems, outline, parts, no_shape, guessed = [], [], [], [], False
    said_parts, said_outline = answer.get("parts") or {}, answer.get("outline") or []
    if not isinstance(said_parts, Mapping):
        problems.append("parts: give a name for each part, {name: {kind, sides, ...}}")
        said_parts = {}
    if not isinstance(said_outline, list):
        problems.append("outline: give a list of loops, each a list of line ids")
        said_outline = []
    over: list[tuple[Pt, ...]] = []                         # dormers and chimneys first: a line may run on under them
    for name in sorted(said_parts, key=lambda n: not (isinstance(said_parts[n], Mapping) and said_parts[n].get("kind") in STANDING)):
        try:
            parts.append(_part(name, said_parts[name], drawn, over))
            over += [parts[-1].corners] if parts[-1].kind in STANDING else []
        except Bad as why:
            problems.append(f"{name}: {why}")
            no_shape.append(_no_shape(name, said_parts[name]))
    for i, ids in enumerate(said_outline, 1):
        try:
            if not _words(ids):
                raise Bad("give the loop as a list of line ids")
            outline.append(_ring([(x, "other") for x in ids], drawn, over)[1])
            guessed = guessed or MISSING in ids
        except Bad as why:
            problems.append(f"outline {i}: {why}")
    if not outline:
        problems.append("no outline of the roof can be made")
    parts.sort(key=lambda p: list(said_parts).index(p.name))
    rings = knit([*outline, *(p.corners for p in parts)])
    return RoofPicks(tuple(rings[:len(outline)]), guessed, tuple(replace(p, corners=ring) for p, ring in zip(parts, rings[len(outline):], strict=True)), tuple(problems), tuple(no_shape), len(outline) < len(said_outline))


def loose_lines(picks: RoofPicks, lines: Sequence[RoofLine], scale: float) -> dict[str, list[str]]:
    """Lines well inside a slope that no part uses, tile courses left out: a dormer or a slope nobody named shows here."""
    used = {x.strip() for p in picks.parts for s in p.sides for x in s.ids.split("+")}
    over = [p.corners for p in picks.parts if p.kind in STANDING]
    out: dict[str, list[str]] = {}
    for ln in lines:
        a, b = _metres(ln.a, scale), _metres(ln.b, scale)
        inner = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in (0.1, 0.5, 0.9)]
        if ln.course or ln.id in used or any(all(g.point_in(q, [ring]) for q in inner) for ring in over):
            continue
        for p in picks.parts:
            ring = _sides(p.corners)
            if p.kind == "slope" and all(g.point_in(q, [p.corners]) and min(g.distance_to_segment(q, s) for s in ring) > TOL["roof_knit_m"] for q in inner):
                out.setdefault(p.name, []).append(ln.id)
                break
    return out


def _metres(p: Pt, scale: float) -> Pt:
    return p[0] * scale / 1000, -p[1] * scale / 1000


def _words(x: object) -> bool:
    return isinstance(x, list) and all(isinstance(w, str) for w in x)


def _part(name: str, said: object, drawn: Mapping[str, Line], over: Sequence[Sequence[Pt]]) -> Part:
    if not isinstance(said, Mapping):
        raise Bad("give the part as {kind, sides, ...}")
    kind, sides_said, pitch, on = said.get("kind"), said.get("sides") or [], said.get("pitch") or [], said.get("on")
    if kind not in ROOF_PARTS:
        raise Bad(f"kind {kind!r} is not one of {', '.join(ROOF_PARTS)}")
    if not isinstance(sides_said, list) or not all(isinstance(s, str) or (_words(s) and len(s) == 2) for s in sides_said):
        raise Bad('give each side as a line id, or as [line id, side kind], all of them words')
    if not _words(pitch) or not (on is None or isinstance(on, str)):
        raise Bad("pitch is a list of ids, and on is the name of one dormer")
    picked = [(s, "other") if isinstance(s, str) else (s[0], s[1]) for s in sides_said]
    if kind == "slope" and (wrong := [k for _, k in picked if k not in SIDE_KINDS]):
        raise Bad(f"side kind {wrong[0]!r} is not one of {', '.join(SIDE_KINDS)}")
    sides, corners = _ring(picked, drawn, over)
    return Part(name, kind, sides, corners, tuple(pitch), on)


def _no_shape(name: str, said: object) -> NoShape:
    kind, on = (said.get("kind"), said.get("on")) if isinstance(said, Mapping) else (None, None)
    return NoShape(name, kind if isinstance(kind, str) else None, on if isinstance(on, str) else None)


def side_line(ids: str, drawn: Mapping[str, Line]) -> Line:
    """The line an id stands for. Two or more joined by +: pieces of one side that run on, or a band (both its edges): its middle line."""
    names = [x.strip() for x in ids.split("+")]
    if unknown := [x for x in names if x not in drawn]:
        raise Bad(f"there is no line {unknown[0]}")
    lines = [drawn[x] for x in names]
    lead = max(lines, key=g.length)
    n = g.length(lead)
    u = ((lead[1][0] - lead[0][0]) / n, (lead[1][1] - lead[0][1]) / n)
    ends = []
    for ln in lines:
        if g.angle_between_deg(lead, ln) > TOL["roof_band_deg"]:
            raise Bad(f"the lines of {ids} do not run the same way")
        ends.append(sorted((g.dot(g.sub(p, lead[0]), u), g.cross(u, g.sub(p, lead[0]))) for p in ln))
    lo, hi = min(e[0][0] for e in ends), max(e[1][0] for e in ends)

    def off(ln: Sequence[tuple[float, float]], t: float) -> float:
        (t0, o0), (t1, o1) = ln
        return o0 + (o1 - o0) * (t - t0) / (t1 - t0)

    beside = _side_by_side(ends)
    offs = [(off(ends[i], t) + off(ends[j], t)) / 2 for t in (lo, hi) for i, j in [beside]] if beside else [0.0, 0.0]
    a, b = ((lead[0][0] + u[0] * t - u[1] * o, lead[0][1] + u[1] * t + u[0] * o) for t, o in zip((lo, hi), offs, strict=True))
    return a, b


def _side_by_side(ends: Sequence) -> tuple[int, int] | None:
    """The two longest lines that lie beside each other, the edges of a band; None: the lines run on in one another."""
    order = sorted(range(len(ends)), key=lambda i: ends[i][0][0] - ends[i][1][0])
    for i in order[1:]:
        (a0, _), (a1, _) = ends[order[0]]
        (b0, _), (b1, _) = ends[i]
        if min(a1, b1) - max(a0, b0) > 0.5 * (b1 - b0):
            return order[0], i
    return None


def _ring(picked: Sequence[tuple[str, str]], drawn: Mapping[str, Line], over: Sequence[Sequence[Pt]]) -> tuple[tuple[Side, ...], tuple[Pt, ...]]:
    picked = [p for i, p in enumerate(picked) if tuple(p) != tuple(picked[i - 1]) or p[0] == MISSING or len(picked) == 1]
    if len(picked) < 3:
        raise Bad("a part needs 3 sides or more")
    lines = [None if ids == MISSING else side_line(ids, drawn) for ids, _ in picked]
    if any(ln is None and lines[i - 1] is None for i, ln in enumerate(lines)):
        raise Bad("two missing sides in a row: code cannot close them")
    n = len(lines)
    sides = [Side(ln or _between(lines[i - 2], lines[i - 1], lines[(i + 1) % n], lines[(i + 2) % n]), ids, kind) for i, (ln, (ids, kind)) in enumerate(zip(lines, picked, strict=True))]
    corners = tuple(_corner(sides[i - 1], s, over) for i, s in enumerate(sides))
    for i, s in enumerate(sides):
        a, b = corners[i], corners[(i + 1) % len(sides)]
        if math.dist(a, b) <= 0.01:
            raise Bad(f"side {s.ids} has no length between the sides before and after it: the order is wrong, or a side too many")
    for i, a in enumerate(corners):
        for j in range(i + 2, len(corners) - (i == 0)):
            if g.segment_distance((a, corners[i + 1]), (corners[j], corners[(j + 1) % len(corners)])) <= 0.001:
                raise Bad(f"side {sides[i].ids} crosses side {sides[j].ids}: the order is wrong, or a side is missing")
    return tuple(sides), corners


def _between(earlier: Line | None, before: Line, after: Line, later: Line | None) -> Line:
    """A side nobody drew: straight from the free end of the side before it to the free end of the side after it. An end is free when it is the
    one further from the side on the other side of it."""
    def free(line: Line, held: Line | None) -> tuple[Pt, ...]:
        return line if held is None else (max(line, key=lambda q: g.distance_to_segment(q, held)),)
    a, b = min(((p, q) for p in free(before, earlier) for q in free(after, later)), key=lambda e: math.dist(*e))
    if math.dist(a, b) <= 0.01:
        raise Bad("the sides round a missing one meet: nothing is missing between them")
    return a, b


def _corner(s: Side, t: Side, over: Sequence[Sequence[Pt]]) -> Pt:
    """Where two sides in a row cross. Neither line may run on far past its end to get there: then a side between them is missing. What a dormer or a
    chimney hides of the way does not count."""
    d, e = g.sub(s.line[1], s.line[0]), g.sub(t.line[1], t.line[0])
    turn = g.cross(d, e)
    if abs(turn) < math.sin(math.radians(TOL["roof_band_deg"])) * math.hypot(*d) * math.hypot(*e):
        raise Bad(f"sides {s.ids} and {t.ids} run the same way and do not meet: the side between them is missing, or both are one side (join them with +)")
    k = g.cross(g.sub(t.line[0], s.line[0]), e) / turn
    p = (s.line[0][0] + d[0] * k, s.line[0][1] + d[1] * k)
    for side in (s, t):
        gap = _bare(p, min(side.line, key=lambda q: math.dist(p, q)), over) if g.distance_to_segment(p, side.line) > TOL["roof_corner_m"] else 0.0
        if gap > TOL["roof_corner_m"]:
            raise Bad(f"sides {s.ids} and {t.ids} meet {gap:.1f} m past the end of {side.ids}: is a side between them missing?")
    return p


def _bare(p: Pt, end: Pt, over: Sequence[Sequence[Pt]], step: float = 0.02) -> float:
    """How much of the way from a line's end to a corner no dormer or chimney covers, metres."""
    n = max(1, round(math.dist(p, end) / step))
    way = [(end[0] + (p[0] - end[0]) * (k + 0.5) / n, end[1] + (p[1] - end[1]) * (k + 0.5) / n) for k in range(n)]
    return math.dist(p, end) * sum(not any(g.point_in(q, [ring]) for ring in over) for q in way) / n


def knit(rings: Sequence[Sequence[Pt]]) -> list[tuple[Pt, ...]]:
    """Corners of different rings that are one point on the building, made one; a corner beside another ring's side, laid on it. Hips and a
    ridge as drawn seldom cross in exactly one point. Nearest first, and never two corners of one ring: what one part shows apart is apart."""
    near = TOL["roof_knit_m"]
    groups: list[dict[int, tuple[int, Pt]]] = [{r: (c, p)} for r, ring in enumerate(rings) for c, p in enumerate(ring)]     # ring -> (its corner's place, the point)
    while True:
        pairs = [(math.dist(_middle(a), _middle(b)), i, j) for i, a in enumerate(groups) for j, b in enumerate(groups[:i]) if not a.keys() & b.keys()]
        far, i, j = min(pairs, default=(math.inf, 0, 0))
        if far > near:
            break
        groups[j] |= groups.pop(i)
    out = [list(ring) for ring in rings]
    for grp in groups:
        for r, (c, _) in grp.items():
            out[r][c] = _middle(grp)
    for grp in groups:
        p = _middle(grp)
        on = [(g.distance_to_segment(p, s), s) for r, ring in enumerate(out) if r not in grp for s in _sides(ring)]
        best = min(on, default=None)
        if best and 0 < best[0] <= near and not any(_same_line(t, best[1]) for r in grp for t in _sides(out[r])):
            for r, (c, _) in grp.items():
                out[r][c] = _foot(p, best[1])
    return [tuple(ring) for ring in out]


def _sides(ring: Sequence[Pt]) -> list[Line]:
    return list(zip(ring, [*ring[1:], ring[0]], strict=True))


def _same_line(s: Line, t: Line) -> bool:
    return max(g.distance_to_line(q, t) for q in s) <= 0.01


def _middle(grp: Mapping[int, tuple[int, Pt]]) -> Pt:
    return sum(p[0] for _, p in grp.values()) / len(grp), sum(p[1] for _, p in grp.values()) / len(grp)


def _foot(p: Pt, s: Line) -> Pt:
    d = g.sub(s[1], s[0])
    k = min(1.0, max(0.0, g.dot(g.sub(p, s[0]), d) / g.dot(d, d)))
    return s[0][0] + d[0] * k, s[0][1] + d[1] * k
