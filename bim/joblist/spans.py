"""Which metres of a wall a line of the list holds: from where to where along it, by wall (W1.572; design: architecture/design/part-of-a-job.md, "A part of a
wall"). The one place that adds them up. A line with no spans holds its walls whole."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Protocol

from bim.bimmodel import BimModel, Opening, Wall
from bim.bimmodel.elements import Pt

Span = tuple[float, float]                # metres along a wall, from its start
Spans = Mapping[str, tuple[Span, ...]]    # by wall
HAIR_M = 1e-9                             # shorter than this is the noise of two sums
POINT_M = 1e-4                            # as little of a wall as an opening can stand on
WHOLE = 1e-6                              # a share nearer than this to none or all of it is that


class Holds(Protocol):
    """A line of the list, as far as it says what it holds."""
    @property
    def elements(self) -> tuple[str, ...]: ...
    @property
    def spans(self) -> tuple[tuple[str, tuple[Span, ...]], ...]: ...


def whole(w: Wall) -> tuple[Span, ...]:
    return ((0.0, w.length),)


def of_line(m: BimModel, x: Holds) -> dict[str, tuple[Span, ...]]:
    """Each wall of a line, and what of it the line holds."""
    parts = dict(x.spans)
    return {i: parts.get(i, whole(m.walls[i])) for i in x.elements if i in m.walls}


def parts(m: BimModel, of: Spans) -> tuple[tuple[str, tuple[Span, ...]], ...]:
    """As a line keeps them: only of the walls that it does not hold whole."""
    return tuple((i, s) for i, s in of.items() if not is_whole(m.walls[i], s))


def is_whole(w: Wall, of: Sequence[Span]) -> bool:
    """Whether these are all of a wall, but for the noise of a sum."""
    return w.length - long(of) <= HAIR_M


def joined(of: Iterable[Span]) -> tuple[Span, ...]:
    """Those that meet are one."""
    out: list[Span] = []
    for a, b in sorted(of):
        if out and a - out[-1][1] <= HAIR_M:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return tuple(out)


def common(one: Sequence[Span], other: Sequence[Span]) -> tuple[Span, ...]:
    """What is in both."""
    return joined((max(a, c), min(b, d)) for a, b in one for c, d in other if min(b, d) - max(a, c) > HAIR_M)


def rest(w: Wall, of: Iterable[Span]) -> tuple[Span, ...]:
    """What of a wall is in none of them."""
    at, out = 0.0, []
    for a, b in (*joined(of), (w.length, w.length)):
        out += [(at, min(a, w.length))] if min(a, w.length) - at > HAIR_M else []
        at = max(at, b)
    return tuple(out)


def long(of: Iterable[Span]) -> float:
    return sum(b - a for a, b in of)


def length(of: Spans) -> float:
    return sum(long(s) for s in of.values())


def holds(w: Wall, of: Sequence[Span], o: Opening) -> bool:
    """Whether an opening stands in them: by its middle, and where two of a wall's parts meet there, in the one that begins."""
    t = min(max(o.offset.number + (o.width.number or 0.0) / 2, 0.0), w.length - HAIR_M)
    return any(a <= t < b for a, b in of)


def along(w: Wall, o: Opening) -> Span:
    """Where an opening of known width stands on the wall's middle line. A face may run past that line, and a door with it: then at that end."""
    a, b = (min(max(t, 0.0), w.length) for t in (o.offset.number, o.offset.number + o.width.number))
    return (a, b) if b - a > POINT_M else (a, a + POINT_M) if a < w.length / 2 else (b - POINT_M, b)


def share(w: Wall, of: Sequence[Span], o: Opening) -> float:
    """How much of an opening of known width stands in them, 0 to 1. What of it lies past an end of the wall's middle line goes with that end; the shares of
    all the parts of a wall are 1 together."""
    a, b = along(w, o)
    got = long(common(of, [(a, b)])) / (b - a)
    return 0.0 if got < WHOLE else 1.0 if got > 1.0 - WHOLE else got


def pieces(m: BimModel, of: Spans) -> list[tuple[str, Pt, Pt]]:
    """Each as a line on the plan, along the middle of its wall."""
    def at(w: Wall, t: float) -> Pt:
        return w.start if t == 0.0 else w.end if t == w.length else tuple(p + (q - p) * t / w.length for p, q in zip(w.start, w.end, strict=True))
    return [(i, at(m.walls[i], a), at(m.walls[i], b)) for i, s in of.items() for a, b in s]


__all__ = ["Span", "Spans", "along", "common", "holds", "is_whole", "joined", "length", "long", "of_line", "parts", "pieces", "rest", "share", "whole"]
