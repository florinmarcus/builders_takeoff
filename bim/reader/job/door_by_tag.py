"""Where a door may stand that no door was found by, though its tag is printed there: between two frame marks as far apart as its schedule row says, or, with
none, its printed hole laid at the tag. Metres; the AI then says what it is (design: architecture/design/bim-reader-job.md, "Inside doors").
"""
from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence
from itertools import combinations

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line
from bim.reader.job.door_schedule import Row
from bim.reader.job.door_tags import DRAWN, REACH_M, Given, Tag, _close
from bim.reader.job.doors import (
    ALONG_DEG,
    BESIDE_M,
    BROKEN,
    FACE_M,
    JOIN_M,
    Candidate,
    Host,
    Ink,
    _along,
    _away,
    _covered,
    _face_cover,
    point_on,
)

LAID = "no frame is seen on the plan: its place is taken from its tag, not measured"


def no_door_by(tags: Sequence[Tag], given: Given, rows: Mapping[str, Row]) -> list[Tag]:
    """The tags of the doors' own sheet that no found door carries, none is in doubt over, and whose row does not say outside, window or gate."""
    doubted = [f" {why} " for why in given.doubts.values()]
    return [t for t in tags if t.own and t.mark not in given.given.values() and not rows[t.mark].not_inside and not any(f" {t.mark} " in d for d in doubted)]


def printed_width(row: Row) -> float | None:
    """The hole the row prints, or its leaves where it prints none."""
    return row.hole_w or sum(x[0] for x in row.leaves) or None


def places_by_tag(tags: Sequence[Tag], wide: Mapping[str, float | None], walls: Sequence[Host], drawn: Sequence[Line], ink: Ink, stand: Collection[Candidate],
                  no: Collection[Candidate]) -> list[tuple[Tag, Candidate]]:
    """One place at most for each tag, `how` "frame" or "tag" (laid). `stand`: the places found already, where none is offered again; `no`: those the AI
    says are no door, which draw no tag. Two marks at one place give none; one mark printed twice there gives one."""
    marks = {w.id: _marks(w, drawn) for w in walls}
    got = [(t, w, how, span) for t in tags if (n := wide.get(t.mark)) and (one := _place(t, n, walls, marks, no))
           for w, how, span in [one] if not _taken(w, span, stand)]
    out = []
    for i, (t, w, how, (a, b)) in enumerate(got):
        same = [(j, u.mark) for j, (u, v, _, (c, d)) in enumerate(got) if j != i and v.id == w.id and min(b, d) - max(a, c) > 2 * FACE_M]
        if all(m == t.mark and j > i for j, m in same):
            out.append((t, Candidate(w.id, how, 0, a, b, (a, b), min(_covered(_face_cover(w, ink), a, b)) < BROKEN)))
    return out


def _place(t: Tag, wide: float, walls: Sequence[Host], marks: Mapping[str, list[float]], no: Collection[Candidate]) -> tuple[Host, str, tuple[float, float]] | None:
    """The one frame clearly nearest in the walls the tag stands by; with none in any of them, the hole laid in the one wall."""
    frames, laid, away = {}, {}, {}
    for w in walls:
        def near(s, w=w):
            return math.dist(point_on(w, sum(s) / 2), t.at) <= REACH_M and not _taken(w, s, no)
        n = g.length(w.axis)
        start = min(max(0.0, _along(t.at, w.axis) - wide / 2), n - wide)
        frames[w.id] = [s for s in _frames(marks[w.id], wide, n) if near(s)]
        laid[w.id] = (start, start + wide) if start >= 0 and near((start, start + wide)) else None
        if (frames[w.id] or laid[w.id]) and (d := _away(t.at, [[*w.face_a, *w.face_b[::-1]]], w)) <= REACH_M:
            away[w.id] = d
    by_id = {w.id: w for w in walls}
    close = _close(away)
    framed = {(i, s): math.dist(point_on(by_id[i], sum(s) / 2), t.at) for i in close for s in frames[i]}
    if framed:
        best = _close(framed)
        return (by_id[best[0][0]], "frame", best[0][1]) if len(best) == 1 else None
    return (by_id[close[0]], "tag", laid[close[0]]) if len(close) == 1 and laid[close[0]] else None


def _frames(marks: Sequence[float], wide: float, n: float) -> list[tuple[float, float]]:
    """The stretches between two marks, or a mark and the wall's end, as wide as printed; of those that lie over each other the one nearest to it."""
    at = sorted({0.0, *marks, n})
    fit = [(a, b) for a, b in combinations(at, 2) if abs(wide - (b - a)) <= DRAWN * (b - a) and (a > FACE_M or b < n - FACE_M)]
    out: list[tuple[float, float]] = []
    for a, b in sorted(fit, key=lambda s: abs(s[1] - s[0] - wide)):
        if all(min(b, d) - max(a, c) <= (b - a) / 2 for c, d in out):
            out.append((a, b))
    return out


def _marks(w: Host, drawn: Sequence[Line]) -> list[float]:
    """Where a line crosses the wall from face to face and stops there, along its axis: the side of a frame."""
    axis, n = w.axis, g.length(w.axis)
    half = g.distance_to_line(w.face_a[0], w.face_b) / 2
    slack = min(FACE_M, half / 2)
    out: list[float] = []
    for s in drawn:
        if not 2 * (half - slack) <= g.length(s) <= 2 * (half + BESIDE_M) or g.angle_between_deg(axis, s) < 90 - ALONG_DEG:
            continue
        lo, hi = sorted(g.cross(g.sub(axis[1], axis[0]), g.sub(p, axis[0])) / n for p in s)
        x = _along(g.midpoint(*s), axis)
        if -half - BESIDE_M <= lo <= slack - half and half - slack <= hi <= half + BESIDE_M and 0 <= x <= n and all(abs(x - o) > JOIN_M for o in out):
            out.append(x)
    return out


def _taken(w: Host, span: tuple[float, float], places: Collection[Candidate]) -> bool:
    """One of the places lies over this stretch of the same wall."""
    return any(c.wall == w.id and min(span[1], hi) - max(span[0], lo) > 2 * FACE_M for c in places for lo, hi in [c.hole or (c.start, c.end)])


__all__ = ["LAID", "no_door_by", "places_by_tag", "printed_width"]
