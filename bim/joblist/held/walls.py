"""The walls of a storey into the BIM model, each with its height, and what is asked of them
(design: architecture/design/quantities.md, "The picture" and "Doubts")."""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence

from bim.bimmodel import Basis, Source, Value, WallIn, rules
from bim.bimmodel import geometry as g
from bim.joblist import by_eye as eye
from bim.joblist import places as pl
from bim.joblist import wall_types as wt
from bim.joblist.doubts import LESS, of_reader, text
from bim.joblist.held.heights import wall_heights
from bim.joblist.held.reading import Reading, in_names
from bim.joblist.held.rooms import sides_of
from bim.joblist.held.state import NEAR_M, Held, is_thin

Gone = tuple[str, dict, str]              # a wall that could not be held: its id in the reading, the wall, why


def hold_walls(h: Held, r: Reading, highs: Mapping[str, eye.Height], own: eye.Height | None, none: Value, status: str, tallest: float) -> list[Gone]:
    """Each wall of the reading with its height. Returns those that could not be held."""
    st, m, gone = r.storey, h.model, []
    high, head, sides = wall_heights(h, r, highs, own, none, tallest)
    causes = {x["id"]: x["cause"] for x in r.answers["questions"] if x["cause"] != rules.UNEVEN}       # an uneven wall the BIM model marks itself
    for i, w in r.answers["walls"].items():
        taken = None if w.get("by_eye") else causes.get(w.get("question"))                       # W1.356: a wall taken to run on through an opening
        got = m.add_wall(wall_in(h, r, w, none if w["external"] else high[i][0], taken, status))
        if (now := h.answer(got, st, i)) is None:
            gone.append((i, w, got.message))
            continue
        if not w["external"]:
            h.high[now] = high[i][1]
        if (thick := m.walls[now].thickness) > rules.new_range(w["external"])[1] + rules.EPS:
            h.note(st, "not_new", f"{thick:.3f}", "more", about=(now,))
    if inside := [w.id for w in m.walls.values() if w.storey == st and not w.external]:
        ask_of_inside(h, r, inside, head, sides)
    return gone


def wall_in(h: Held, r: Reading, w: dict, height: Value, taken: str | None, status: str) -> WallIn:
    """A wall as the reading has it. `taken`: the reading's question on it, where it was taken to be there: then it is assumed."""
    st, seen = r.storey, w.get("by_eye")
    face_a, face_b = (tuple(map(tuple, w[f])) for f in ("face_a", "face_b"))
    return WallIn(st, face_a, face_b, w["external"], seen or Source(r.sheet, r.page, w["source"]), Basis.BY_EYE if seen else Basis.ASSUMED if taken else Basis.SCALED,
                  question=h.question(of_reader(in_names(taken, r))[1], st) if taken else None, height=height, status_question=status,
                  type_question=None if w["external"] else h.question(text("type"), st), own_wall=True, grid_step=w.get("grid_step_m"))


def ask_of_inside(h: Held, r: Reading, inside: Sequence[str], head: str, sides: Mapping[tuple[str, str], Collection[str]]) -> None:
    """The types of the inside walls held; the storey's one question on their height (`head`, none: nothing to ask); and those of some walls alone."""
    st = r.storey
    wt.hold(h, r, inside)
    if head:
        h.note(st, head, about=inside)
    for (kind, words), walls in sides.items():
        if on := [h.ids[st, i] for i in walls if (st, i) in h.ids]:
            h.note(st, kind, words, about=on)


def ask_of_thin(h: Held, st: str) -> None:
    """Each wall too thin to be a new one, with the rooms beside it: where it is none, they may be none either."""
    for w in [w for w in h.model.walls.values() if w.storey == st and is_thin(w)]:
        beside = [x.id for x in h.model.rooms.values() if x.storey == st and any(e.id == w.id for loop in x.loops for e in loop)]
        h.note(st, "not_new", f"{w.thickness:.3f}", LESS, about=(w.id, *beside))


def ask_of_uneven(h: Held, st: str) -> None:
    """The walls the BIM model marked as uneven, which are assumed, and so is each room beside one (W1.346, W1.354)."""
    m = h.model
    if uneven := [w.id for w in m.walls.values() if w.storey == st and w.question in m.questions and m.questions[w.question].cause == rules.UNEVEN]:
        beside = [x.id for x in m.rooms.values() if x.storey == st and any(e.id in uneven for loop in x.loops for e in loop)]
        h.note(st, "reader", about=(*uneven, *beside), said=rules.UNEVEN)


def tell_walls_lost(h: Held, r: Reading, gone: Iterable[Gone]) -> None:
    """Each wall that could not be held, with the rooms near its middle and those it is a side of."""
    st = r.storey
    for i, w, why in gone:
        middle = g.midpoint(g.midpoint(*map(tuple, w["face_a"])), g.midpoint(*map(tuple, w["face_b"])))
        sides = (h.ids[st, k] for k, x in r.answers["rooms"].items() if (st, k) in h.ids and i in sides_of(x))
        h.lost(st, "outside_wall_lost" if w["external"] else "inside_wall_lost", why, about=(*pl.rooms_near(h.model, st, middle, NEAR_M), *sides), at=middle)


__all__ = ["ask_of_inside", "ask_of_thin", "ask_of_uneven", "hold_walls", "tell_walls_lost", "wall_in"]
