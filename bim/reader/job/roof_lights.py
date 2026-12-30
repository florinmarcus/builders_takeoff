"""Which boxes on a plan may be roof lights (W1.419; design: architecture/design/bim-reader-job.md, "Roof lights"). Code finds, the AI says by id what each is, code measures.
Plain geometry in metres, no AI. A word helps to find a box and never decides."""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt

LEAST_M2 = 0.3               # no roof light seen is smaller: 0.41
ROOM = 0.9                   # a plain box over so much of a space is the room itself, not a thing in it
NEXT_M = 0.5                 # a word in no box, this near one with a cross, is that box's

ROOF_LIGHT, HATCH, OTHER, UNSURE = "roof light", "hatch", "something else", "cannot tell"
WHAT = frozenset({ROOF_LIGHT, HATCH, OTHER, UNSURE})
# RL alone, or with a short number, is a tag; "RL 45.230" and "+RL" with a decimal are levels
WORD = re.compile(r"roof[ -]?lights?\b|sky[ -]?lights?\b|\bRF?L(?:[ .-]?\d{1,2}[a-z]?)?\b(?!\s*[+-]?\d)(?![.,]\d)", re.IGNORECASE)

Space = Sequence[Sequence[Pt]]


class Box(Protocol):
    """A box as the one finder gives it (W1.420, `boxes.Box`)."""
    corners: tuple[Pt, Pt, Pt, Pt]
    cross: str | None


@dataclass(frozen=True)
class Candidate:
    """`corners`: none where only a word is printed. `word`, `word_at`: the roof light's word it is offered for, if any; more than one box may be offered for one word."""
    id: str
    at: Pt
    corners: tuple[Pt, ...] | None
    crossed: bool
    word: str = ""
    word_at: Pt | None = None


def candidates(boxes: Sequence[Box], words: Sequence[tuple[str, Pt]], spaces: Mapping[str, Space]) -> list[Candidate]:
    """What is asked about, K1 ... from the lowest left: each box with a cross that reaches into a held space, every plain box round a roof light's word there, and each such word
    with no box but the room's own. A box that only lies outside, as on a lower roof seen from above, is none."""
    inside = [b for b in boxes if any(g.shared_area(s, [list(b.corners)]) >= 0.01 for s in spaces.values()) and g.shoelace_area(list(b.corners)) >= LEAST_M2 - 1e-6]
    found: dict[int, tuple[Box, str, Pt | None]] = {n: (b, "", None) for n, b in enumerate(inside) if b.cross}
    alone: list[tuple[str, Pt]] = []
    named = [(text, at, [n for n, b in enumerate(inside) if g.point_in(at, [list(b.corners)]) and not _a_room(b, spaces)]) for text, at in words
             if WORD.search(text) and any(g.point_in(at, s) for s in spaces.values())]
    for text, at, mine in sorted(named, key=lambda x: not x[2]):       # first the words that stand in a box
        if crossed := [n for n in mine if inside[n].cross]:
            mine = [min(crossed, key=lambda n: g.shoelace_area(list(inside[n].corners)))]
        elif not mine:                                        # beside a crossed box that has no word yet
            beside = [n for n, b in enumerate(inside) if b.cross and not found[n][1] and _off(at, b.corners) <= NEXT_M]
            mine = [min(beside, key=lambda n: (_off(at, inside[n].corners), g.shoelace_area(list(inside[n].corners))))] if beside else []
        for n in mine:
            if n not in found or not found[n][1]:
                found[n] = inside[n], text, at
        if not mine:
            alone.append((text, at))
    every = [(_middle(b.corners), tuple(b.corners), bool(b.cross), text, at) for b, text, at in found.values()] + [(at, None, False, text, at) for text, at in alone]
    every.sort(key=lambda x: (round(x[0][1], 3), round(x[0][0], 3), g.shoelace_area(list(x[1] or ()))))
    return [Candidate(f"K{n}", *x) for n, x in enumerate(every, 1)]


def settled(found: Sequence[Candidate], said: Sequence[Mapping[str, str]]) -> list[tuple[Candidate, str]]:
    """What each is, by the looks together. A word with no box is not shown to them: it is a question. So is, at the word, one whose boxes hold no light or more than one. Nothing
    comes off for either."""
    what = agreed(said, [c.id for c in found if c.corners])
    out: list[tuple[Candidate, str]] = []
    done: set[Pt] = set()
    for c in found:
        if c.corners is None:
            out.append((c, UNSURE))
        elif c.word_at is None or c.crossed and what[c.id] in (ROOF_LIGHT, UNSURE):
            out.append((c, what[c.id]))
        elif c.word_at not in done:
            done.add(c.word_at)
            lights = [o for o in found if o.word_at == c.word_at and what[o.id] == ROOF_LIGHT]
            out.append((lights[0], ROOF_LIGHT) if len(lights) == 1 else (Candidate(c.id, c.word_at, None, False, c.word, c.word_at), UNSURE))
    return out


def agreed(said: Sequence[Mapping[str, str]], ids: Sequence[str]) -> dict[str, str]:
    """A word only where all looks say it, else "cannot tell", which is a question. A hatch to one and something else to the other is no roof light to both, so it is
    "something else" and nobody is asked."""
    out = {}
    for i in ids:
        words = {s[i] for s in said}
        out[i] = words.pop() if len(words) == 1 else OTHER if words == {HATCH, OTHER} else UNSURE
    return out


def _a_room(b: Box, spaces: Mapping[str, Space]) -> bool:
    return any(g.shared_area(s, [list(b.corners)]) >= ROOM * g.area_where([s], lambda x: x[0])[0] for s in spaces.values())


def _middle(c: Sequence[Pt]) -> Pt:
    return g.midpoint(c[0], c[2])


def _off(p: Pt, c: Sequence[Pt]) -> float:
    """How far a place is from a box; 0 in it."""
    return 0.0 if g.point_in(p, [list(c)]) else min(g.segment_distance((p, p), (c[i], c[(i + 1) % 4])) for i in range(4))


__all__ = ["HATCH", "LEAST_M2", "OTHER", "ROOF_LIGHT", "UNSURE", "WHAT", "WORD", "Candidate", "agreed", "candidates", "settled"]
