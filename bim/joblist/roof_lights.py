"""The roof lights a reading saved, into the BIM model (W1.419; design: architecture/design/bim-reader-job.md, "Roof lights"). Each comes off the ceiling of the room it lies in, on
the plan where that ceiling is the roof. What cannot be held, what nobody could tell and what may be seen through the floor above comes off nothing and is a question."""
from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
from typing import TYPE_CHECKING

from bim.bimmodel import Basis, BimModel, CeilingHoleIn, Room, Source
from bim.bimmodel import geometry as g
from bim.bimmodel.regions import body_of
from bim.joblist import places as pl
from bim.joblist.doubts import text

if TYPE_CHECKING:
    from bim.joblist.held import Held, Reading

ROOF_LIGHT, UNSURE = "roof light", "cannot tell"          # what the reading saves; its other words are of things that open no ceiling
SLACK = 0.05                                               # a box is clear of the floor above, or all under it, but for this share of it: how true two plans are drawn
ALIKE = 0.05                                               # of one size: each side within this share. For the question's words only
FAR_M = 100.0                                              # farther than any house is wide
SAME = 0.5                                                 # two drawings at one place share more than this of the smaller
WHY = {"ceiling-hole-in-room": "it lies over a wall, or in two rooms, and we do not cut it in two", "ceiling-holes-overlap": "another one is held in the same place"}
Box = Sequence[tuple[float, float]]


def offer(h: Held, done: Sequence[Reading]) -> None:
    """After every storey is held: whether a light opens its ceiling hangs on what stands above it."""
    for r, up in pairwise((*done, None)):
        for x in r.answers.get("roof_lights", ()):
            box = tuple(map(tuple, x["corners"])) if x["corners"] else None
            if x["what"] == ROOF_LIGHT and box:
                _light(h, r, up, x, box)
            elif x["what"] in (ROOF_LIGHT, UNSURE):
                what = f"something of {_size(box)} is drawn here that may be a roof light" if box else f'"{x["word"]}" is printed here, and we found no outline of a roof light'
                _ask(h, r, x, what, _in(h, r, box) if box else [i for i in _rooms(h, r) if g.point_in(tuple(x["at"]), i.points)])


def _light(h: Held, r: Reading, up: Reading | None, x: dict, box: Box) -> None:
    m, on, one = h.model, _in(h, r, box), f"a roof light of {_size(box)}"
    if not on:
        return _ask(h, r, x, f"{one} is drawn here, and we hold no room under it", [])
    room = next((i for i in on if i.ceiling != "none"), None)          # part over a stair or a void: only what is ceiling comes off, however much that is
    if room is None:
        return _ask(h, r, x, f"{one} is drawn in a space we read as having no ceiling", on[:1])
    if up and (why := _covered(h, r, up, box)) is not None:
        return _ask(h, r, x, f"{one} is drawn here, {why}", on) if why else None
    slopes = room.ceiling == "sloping or stepped"
    got = m.add_ceiling_hole(CeilingHoleIn(room.id, box, Source(r.sheet, r.page, "a roof light, its box as drawn on the plan"), Basis.ASSUMED if slopes else Basis.SCALED,
                                           h.question(text("slopes"), r.storey, room.id) if slopes else None))
    if h.answer(got, r.storey, x["id"]) is None:
        _ask(h, r, x, f"{one}: {WHY.get(got.rule, got.message)}", on)


def _covered(h: Held, r: Reading, up: Reading, box: Box) -> str | None:
    """None: the floor above does not reach over it, so its own ceiling is the roof. Else why nothing comes off: "" where the same light is drawn on the plan above."""
    m, above = h.model, [tuple(map(tuple, x["corners"])) for x in up.answers.get("roof_lights", ()) if x["what"] == ROOF_LIGHT and x["corners"]]
    if (shift := pl.shift_down(m, up.storey, r.storey)) is None:
        like = sum(_alike(box, b) for b in above)
        return f"and we do not know how the {up.storey} stands over it: it may be seen through the opening for the stair. {like or 'None'} like it {'is' if like == 1 else 'are'} drawn on the {up.storey}"
    here = tuple((p[0] - shift[0], p[1] - shift[1]) for p in box)
    walls = [w for w in m.walls.values() if w.storey == up.storey]
    floor = [i.points for i in _rooms(h, up)] + [[body_of(w)] for w in walls] + ([[[p for p, _ in m.loop(up.storey)]]] if m.is_closed(up.storey) else [])
    size = g.shoelace_area(list(box))
    clear = g.area_where([[list(here)], *floor], lambda s: s[0] and not any(s[1:]))[0] / size
    if clear >= 1 - SLACK and (m.is_closed(up.storey) or _outside(m, up.storey, here)):
        return None
    if clear > SLACK:
        return f"and we do not know if the {up.storey} reaches over it"
    if any(g.shared_area([list(here)], [list(b)]) > SAME * min(size, g.shoelace_area(list(b))) for b in above):
        return ""
    return f"under the {up.storey}, where none is drawn"


def _outside(m: BimModel, st: str, box: Box) -> bool:
    """Outside a storey whose outside walls do not close: looking the four ways along the box's sides, each way meets no wall, or first an outside wall with a held room behind it and
    none before it. From inside, one wall not read opens one way only, and the others show their inner faces."""
    walls = [w for w in m.walls.values() if w.storey == st]
    touched = {(e.id, e.face) for r in m.rooms.values() if r.storey == st for loop in r.loops for e in loop if e.kind == "wall"}
    mid, met = g.midpoint(box[0], box[2]), 0
    for a, b in zip(box, (*box[1:], box[0]), strict=True):
        n = g.length((a, b))
        way = (mid, (mid[0] + (b[0] - a[0]) / n * FAR_M, mid[1] + (b[1] - a[1]) / n * FAR_M))
        hits = sorted((g.length((mid, p)), w.id, face) for w in walls for face, line in (("a", w.face_a), ("b", w.face_b)) if (p := g.crossing_point(way, line)))
        if hits:
            _, i, face = hits[0]
            if not m.walls[i].external or (i, face) in touched or (i, "ab".replace(face, "")) not in touched:
                return False
            met += 1
    return met > 0


def _rooms(h: Held, r: Reading) -> list[Room]:
    return [x for x in h.model.rooms.values() if x.storey == r.storey and x.loops]


def _in(h: Held, r: Reading, box: Box) -> list[Room]:
    """The rooms the box lies in, the one with most of it first."""
    rooms = _rooms(h, r)
    each = sorted(((g.shared_area(x.points, [list(box)]), n) for n, x in enumerate(rooms)), key=lambda x: (-x[0], x[1]))
    return [rooms[n] for a, n in each if a >= 0.01]


def _ask(h: Held, r: Reading, x: dict, why: str, on: Sequence[Room]) -> None:
    h.note(r.storey, "roof_light", why, about=[i.id for i in on], at=None if on else tuple(x["at"]))


def _sides(b: Box) -> list[float]:
    return sorted((g.length((b[0], b[1])), g.length((b[1], b[2]))))


def _alike(a: Box, b: Box) -> bool:
    return all(abs(p - q) <= ALIKE * max(p, q) for p, q in zip(_sides(a), _sides(b), strict=True))


def _size(b: Box) -> str:
    return "{:.2f} x {:.2f} m".format(*_sides(b))


__all__ = ["offer"]
