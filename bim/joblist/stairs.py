"""A stair takes its outline off the floor of the room it is drawn in (W1.372; design: architecture/design/quantities.md, "A stair drawn in a room"). Metres; what the stairs step
saved, no AI. Always assumed and asked about, and anything less sure is a question and takes nothing off: the finder of stairs is not proved on a new house."""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Pt
from bim.joblist.places import UNDER_M2

SAME = 0.5                                # a hole read by eye, or another stair, that covers this much of a stair is the same one
SPILL = 0.1                               # so much of a stair in a second room is more than its outline drawn a little over the wall
PAST = 0.15                               # so much of a stair past its break line is more than the slant of that line
FAR_M = 1000.0
FILLS = 0.75                              # a stair over so much of a room may be over a cupboard under it
WIDTH = "the treads of a flight do not say how wide it is"           # the doubt as the stairs step writes it: `stair_labels.WIDTH`, which needs the bim group and the list does not
DRAWN = "the stair as drawn on this plan"


@dataclass(frozen=True)
class Seen:
    """One stair as the stairs step found it on one plan, its flights, landing and well in one outline. `sure`: its outline is right."""
    outline: tuple[Pt, ...]               # with none measured: the box round its treads
    is_stair: bool
    sure: bool
    doubts: tuple[str, ...] = ()
    measured: bool = True
    cuts: tuple[tuple[Pt, Pt], ...] = ()  # the pieces of the break lines drawn on it
    up_to: tuple[Pt, ...] = ()            # its steps up to that line, the side drawn solid; empty: the drawing does not tell
    climbs: bool = False                  # its numbers or its arrow run to that line: it starts on this floor
    box: tuple[float, ...] = ()           # round its treads: its name in the other file of the same run, `stair_runs.json`
    arrives: bool = False                 # the plan of the floor below draws it too, and that of the floor above does not (`stairs_paired`): it comes up here
    ended: bool = False                   # its outline is cut at that line, by `where_it_starts`: nothing of it runs on past

    @property
    def area(self) -> float:
        return g.shoelace_area(list(self.outline))


def seen(saved: Iterable[Mapping]) -> tuple[Seen, ...]:
    """The stairs of one plan, from `stairs.json` as `proto/w1232/stairs.py` writes it."""
    out = []
    for x in saved:
        ring = tuple(tuple(p) for p in x["outline"])
        if not ring:
            x0, y0, x1, y1 = x["box"]
            ring = (x0, y0), (x1, y0), (x1, y1), (x0, y1)
        out.append(Seen(ring, x["is_stair"], bool(x["outline"]) and x["is_stair"] and x["outline_sure"], tuple(x["doubts"]), bool(x["outline"]), tuple((tuple(p), tuple(q)) for p, q in x["cuts"]),
                        tuple(tuple(p) for p in x["up_to"]), x["climbs"], tuple(x["box"]) if "box" in x else ()))
    return tuple(out)


def past_its_cut(s: Seen) -> float:
    """The share of its outline on the smaller side of its break line, taken straight from end to end: a break line at the last tread leaves next to nothing there."""
    points = [p for c in s.cuts for p in c]
    a, b = max(((p, q) for p in points for q in points), key=lambda c: math.dist(*c))
    if a == b:
        return 0.0
    n = math.dist(a, b)
    u = (b[0] - a[0]) / n, (b[1] - a[1]) / n
    side = [(a[0] + u[0] * x - u[1] * y, a[1] + u[1] * x + u[0] * y) for x, y in ((-FAR_M, 0), (FAR_M, 0), (FAR_M, FAR_M), (-FAR_M, FAR_M))]
    one = g.shared_area([list(s.outline)], [side]) / s.area
    return min(one, 1 - one)


def where_it_starts(s: Seen, lowest: bool, top: bool) -> Seen:
    """A stair that starts on this floor and is drawn past its break line, up to that line (W1.416): the floor past it stays. On the lowest floor read every stair starts; between
    two floors it must say so, as one that arrives has a break line too. One that the floor below tells arrives is never cut (W1.430). Any other stair as it is."""
    if s.arrives or top and not lowest or not (s.up_to and s.cuts and (lowest or s.climbs)) or past_its_cut(s) <= PAST:
        return s
    return replace(s, outline=s.up_to, ended=True)


def why_not(s: Seen, rooms: Mapping[str, list[list[Pt]]], lowest: bool = False, top: bool = False) -> str:
    """Why this stair does not come off the rooms it is drawn in; empty: it does. On the lowest floor read it starts, on the `top` one it arrives, and between
    the two a break line says that it may start, unless the plan of the floor below shows that it arrives (W1.430). Where it starts only the steps up to that line come off; where it arrives,
    the whole opening."""
    if not s.sure:
        return f"we are not sure of it{': ' + '; '.join(s.doubts) if s.doubts else ''}"
    if lowest and not s.cuts:
        return "it starts on this floor and we found no break line on it, so where its steps end here is not known"
    if (lowest or not top) and s.cuts and not s.ended and past_its_cut(s) > PAST and not (s.arrives and not s.climbs):
        if s.arrives:
            return "its steps run up to its break line as if it started here, but a stair like it is drawn on the floor below"
        return "it runs on past its break line, and the floor under that part may be open to the room"
    whole, on = s.area, {i: g.shared_area([list(s.outline)], shape) for i, shape in rooms.items()}
    if sum(x > SPILL * whole for x in on.values()) > 1:
        return "it is drawn over more than one room, and one of them may be a room under it, which keeps its floor"
    if any(x >= FILLS * g.shared_area(rooms[i], rooms[i]) for i, x in on.items()):
        return "it is drawn over nearly all of this room, which may be a room under it and keep its floor"
    return ""


def in_its_own(s: Seen, rooms: Mapping[str, list[list[Pt]]], own: Iterable[list[list[Pt]]]) -> bool:
    """It stands in a space of its own, and only its outline runs a little over the line into a room."""
    return sum(g.shared_area([list(s.outline)], x) for x in own) > UNDER_M2 and sum(g.shared_area([list(s.outline)], x) for x in rooms.values()) <= SPILL * s.area


@dataclass
class Group:
    """Rooms and stairs that touch: one question names them all."""
    rooms: tuple[str, ...]
    off: list[Seen]
    kept: list[tuple[Seen, str]]          # not taken off, and why


def groups(stairs: Iterable[tuple[Seen, tuple[str, ...], str]]) -> list[Group]:
    """Each stair with the rooms it stands in and why it stays, if it does. No room is ever in two groups."""
    out: list[Group] = []
    for s, rooms, why in stairs:
        near = [x for x in out if set(x.rooms) & set(rooms)]
        out = [x for x in out if not any(x is y for y in near)]
        out.append(Group(tuple(dict.fromkeys((*(i for x in near for i in x.rooms), *rooms))), [y for x in near for y in x.off] + [s] * (not why),
                         [y for x in near for y in x.kept] + ([(s, why)] if why else [])))
    return out


def said_of(x: Group) -> tuple[str, str]:
    """What is off, and what is not and why: every area by its size."""
    return " and ".join(f"{s.area:.2f}" for s in x.off), "; ".join(f"{f'{s.area:.2f} m2' if s.measured else 'a stair of no known size'}, as {why.rstrip('.')}" for s, why in x.kept)


def rooms_of(s: Seen, rooms: Mapping[str, list[list[Pt]]]) -> tuple[str, ...]:
    """The rooms it stands in; one it shares next to nothing with, it only touches."""
    return tuple(i for i, shape in rooms.items() if g.shared_area([list(s.outline)], shape) > UNDER_M2)


__all__ = ["DRAWN", "WIDTH", "Group", "Seen", "groups", "in_its_own", "past_its_cut", "rooms_of", "said_of", "seen", "where_it_starts", "why_not"]
