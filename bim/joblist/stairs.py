"""The stair's opening in the floor it comes up through (W1.372; design: architecture/design/quantities.md, "The stair's opening"). Metres; what the stairs step saved, no AI.
Every opening is assumed and asked about, and anything less sure is a question with no opening: the finder of stairs is not proved on a new house."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.joblist.places import UNDER_M2

SAME = 0.5                                # a hole read by eye that covers this much of a stair is its opening


@dataclass(frozen=True)
class Seen:
    """One stair as the stairs step found it on one plan, its flights, landing and well in one outline. `sure`: its outline is right."""
    outline: tuple[Pt, ...]               # with none measured: the box round its treads
    is_stair: bool
    sure: bool
    doubts: tuple[str, ...] = ()


def seen(saved: Iterable[Mapping]) -> tuple[Seen, ...]:
    """The stairs of one plan, from `stairs.json` as `proto/w1232/stairs.py` writes it."""
    out = []
    for x in saved:
        ring = tuple(tuple(p) for p in x["outline"])
        if not ring:
            x0, y0, x1, y1 = x["box"]
            ring = (x0, y0), (x1, y0), (x1, y1), (x0, y1)
        out.append(Seen(ring, x["is_stair"], bool(x["outline"]) and x["is_stair"] and x["outline_sure"], tuple(x["doubts"])))
    return tuple(out)


def why_not(s: Seen, here: Sequence[Seen], below: Sequence[Seen]) -> str:
    """Why this stair makes no opening in this floor; empty: it makes one."""
    if not s.sure:
        return f"we are not sure of it{': ' + '; '.join(s.doubts) if s.doubts else ''}"
    if len(here) > 1:                     # runs are not joined into a staircase yet (P555), so two found may be one, or one of them may go up from here
        return "we found more than one stair on this floor: they may be parts of one, or one of them may go up from here"
    if not any(x.sure for x in below):
        return "we are sure of no stair on the floor below, so nothing shows that it comes up through this floor"
    return ""


def rooms_of(s: Seen, rooms: Mapping[str, list[list[Pt]]]) -> tuple[str, ...]:
    """The rooms it stands in; one it shares next to nothing with, it only touches."""
    return tuple(i for i, shape in rooms.items() if g.shared_area([list(s.outline)], shape) > UNDER_M2)


__all__ = ["Seen", "rooms_of", "seen", "why_not"]
