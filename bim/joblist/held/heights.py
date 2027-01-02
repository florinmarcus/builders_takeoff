"""How high rooms, walls and doors are
(design: architecture/design/quantities.md, "The picture" and "Doubts")."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from bim.faults import BadAnswer
from bim.bimmodel import Basis, Source, Value, rules
from bim.bimmodel import geometry as g
from bim.bimmodel.leaf import FRAME_M
from bim.bimmodel.room_rules import ROOM_H_M
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import places as pl
from bim.joblist.doubts import text
from bim.joblist.held.reading import (
    FLAT,
    Reading,
    ceiling_read,
    region_of,
    rooms_called,
)
from bim.joblist.held.state import SCRAP_M2, Held


def heights_again(a: dict, highs: dict[str, eye.Height]) -> dict[str, eye.Height]:
    """The height of each space found again without a wall: its parts' where they all have the same, and else none; the storey's where no room stood."""
    whole, out = next((x for x in highs.values() if not x.rooms), None), {}
    for x in (x for x in a["rooms"].values() if "parts" in x):
        of = [highs.get(p["region"]) for p in x["parts"].values()] or [whole]
        if all(of) and len({y.number for y in of}) == 1:
            out[region_of(x)] = of[0]
    return out


def heights_given(h: Held, r: Reading) -> tuple[dict[str, eye.Height], eye.Height | None]:
    """The floor to ceiling height given for each region of the reading, its own before its storey's; and the inside walls' own. By region, which stays when
    an answer parts a room. Two for one thing stop the run."""
    given, (lo, hi) = [], ROOM_H_M
    for x in (x for x in r.seen if isinstance(x, eye.Height)):
        where = f"{x.source.drawing}, page {x.source.page}"
        if x.number is not None and not lo <= x.number <= hi:
            h.note(r.storey, "no_effect", said=f"A height of {x.number:.3f} m was read by eye on {where}, and is not used: a room is {lo} to {hi} m high.")
            x = replace(x, number=None)
        for ref in (ref for ref in x.rooms if not rooms_called(r, ref)):
            h.note(r.storey, "no_effect", said=f"A height was read by eye on {where}, and no room for it was found: {ref}.")
        given.append(x)
    walls, whole = [x for x in given if x.of_walls], [x for x in given if not x.of_walls and not x.rooms]
    each = [(r.answers["rooms"][i]["region"], x) for x in given for i in {i for ref in x.rooms for i in rooms_called(r, ref)}]
    if len(whole) > 1 or len(walls) > 1 or len(dict(each)) < len(each) or any(x.rooms for x in walls):
        raise BadAnswer(f"{r.storey}: more than one height is given for the storey, for one room or for its walls, or a wall height names rooms. Give one.")
    return {x["region"]: y for x in r.answers["rooms"].values() for y in whole} | dict(each), next(iter(walls), None)


@dataclass(frozen=True)
class WallTop:
    """How high one inside wall goes, by which sheets, and what is asked of it alone: the kind of that question and its words. `number` None: not known."""
    number: float | None = None
    sources: tuple[Source, ...] = ()
    kind: str = ""
    words: str = ""


Beside = tuple[str | None, dict, bool, eye.Height | None]                  # a room at a wall: the face it touches, the room, whether its ceiling is flat, its height
WallTops = dict[str, tuple[Value, tuple[Source, ...]]]


def wall_heights(h: Held, r: Reading, highs: dict[str, eye.Height], own: eye.Height | None, none: Value,
                  tallest: float) -> tuple[WallTops, str, dict[tuple[str, str], list[str]]]:
    """The height of each inside wall of the reading with its sheets, the kind of question the storey's raise, and the walls with a question of their own,
    by its kind and words. Their own height where a sheet prints it; else by the rooms beside each (`wall_top`)."""
    walls = [i for i, w in r.answers["walls"].items() if not w["external"]]
    if own and own.number:
        return dict.fromkeys(walls, (Value(own.number, Basis.BY_EYE), (own.source,))), "", {}
    if not walls or not any(x.number for x in highs.values()):
        return dict.fromkeys(walls, (none, ())), "", {}
    rooms = [(x, ceiling_read(r, h.asks, i)[0] in FLAT, y if (y := highs.get(region_of(x))) and y.number else None)
             for i, x in r.answers["rooms"].items() if x["ceiling"] != "none" and x["outline_m2"] >= SCRAP_M2]
    doors: dict[str, list[dict]] = {}                         # by the wall they stand in
    for d in (d for d in r.doors["doors"] if (r.storey, d["id"]) not in h.without):
        doors.setdefault(d["wall"], []).append(d)
    tops = {i: wall_top(r, h.asks, highs, rooms, i, doors.get(i, ()), tallest) for i in walls}
    kind, sides = "wall_head" if all(x.number for x in tops.values()) else "wall_wait", asked_alone(tops)
    q = h.question(text(kind), r.storey)
    own_q = {i: h.question(text(*of), r.storey) for of, on in sides.items() for i in on}
    return {i: (Value(x.number, Basis.ASSUMED if x.number else Basis.MISSING, own_q.get(i, q)), x.sources) for i, x in tops.items()}, kind, sides


def wall_top(r: Reading, asks: Sequence[ak.Ask], highs: dict[str, eye.Height], rooms: Sequence[tuple], wall: str, doors: Sequence[dict], tallest: float) -> WallTop:
    """That of the listed rooms on its two sides, assumed, where they have one and are flat; or of one side, where nothing is known of the other (ADR 0164);
    or the highest flat ceiling beside it, where two heights or a slope stand there (ADR 0188); else none. With no listed room on either side: that of all
    the storey's, where it is one. Such a wall goes up to the head of a taller door printed in it (ADR 0177), and has none where that is over the
    storey, `tallest`."""
    touch: list[Beside] = [(e["face"], *room) for room in rooms for loop in room[0]["loops"] for e in loop if (e["kind"], e["id"]) == ("wall", wall)]
    beside = touch or [(None, *room) for room in rooms]
    known, blank, flat = [x for x in beside if x[3]], [x for x in beside if not x[3]], all(x[2] for x in beside)
    tops = sorted({y.number for *_, level, y in known if level}) if touch else []
    mixed = bool(tops) and (len(tops) > 1 or not flat)        # it closes each of those rooms, so it goes up to the highest at least
    if not (one := tops[-1] if mixed else shared_height(r, asks, highs, beside)):
        return WallTop()
    sources, thick = tuple(dict.fromkeys(y.source for *_, y in known)), pl.wall_group(_thick(r.answers["walls"][wall]))
    if door := up_to_door(doors, one, ", the highest beside it" if mixed else " read on one side only" if blank else "", sources, tallest):
        return door
    if mixed:
        high = " and ".join(f"{x:.3f}" for x in tops)
        return WallTop(one, sources, "wall_two", f"{thick}, beside {high} m{'' if flat else ' and a slope'}, up to {one:.3f} m")
    if blank:
        return WallTop(one, sources, "wall_side", f"{thick}, between {_called(blank)} with no height, and {_called(known)}, {one:.3f} m")
    return WallTop(one, sources)


def up_to_door(doors: Sequence[dict], ceiling: float, by: str, sources: tuple[Source, ...], tallest: float) -> WallTop | None:
    """A wall up to the head of the tallest door printed in it, where that is above its ceiling; none where that is over the storey. None: no such door."""
    door, head = max(((x, _door_head(x, ceiling)) for x in doors), key=lambda x: x[1], default=(None, 0.0))
    if not head:
        return None
    over = head > tallest + rules.EPS
    then = f", and higher than the storey, {tallest:.3f} m: the wall has no area yet" if over else ": the wall goes up to the door for now"
    words = f"door {door['mark'] or 'with no tag'}, {head:.3f} m, under a ceiling of {ceiling:.3f} m{by}{then}"
    return WallTop(None, (), "wall_door", words) if over else WallTop(head, sources, "wall_door", words)


def shared_height(r: Reading, asks: Sequence[ak.Ask], highs: dict[str, eye.Height], beside: Sequence[Beside]) -> float | None:
    """The one height of the flat rooms beside a wall. Where some have none, one side must be known whole, and nothing else be known of the other."""
    known, blank = [x for x in beside if x[3]], [x for x in beside if not x[3]]
    heights = {y.number for *_, y in known}
    if len(heights) != 1 or not all(x[2] for x in beside):
        return None
    one = next(iter(heights))
    if not blank:
        return one
    whole = {x[0] for x in known} - {x[0] for x in blank}
    other = any(word not in (*FLAT, "none") or n not in (None, one) for x in beside for word, n in _parts(r, asks, highs, x[1]))
    return one if whole and not other else None


def asked_alone(tops: dict[str, WallTop]) -> dict[tuple[str, str], list[str]]:
    """The walls with a question of their own, by its kind and words. Doors taller than their ceiling, and walls beside two heights, are one question a storey."""
    out: dict[tuple[str, str], list[str]] = {}
    for i, x in ((i, x) for i, x in tops.items() if x.kind == "wall_side"):
        out.setdefault((x.kind, x.words), []).append(i)
    if lifted := {i: x.words for i, x in tops.items() if x.kind == "wall_door"}:
        out["wall_door", "; ".join(lifted.values())] = list(lifted)
    if least := {i: x.words for i, x in tops.items() if x.kind == "wall_two"}:
        out["wall_two", "; ".join(dict.fromkeys(least.values()))] = list(least)
    return out


def _door_head(d: dict, ceiling: float) -> float:
    """How high a door goes that is printed taller than the ceiling, also under a doubt (then its basis is `assumed`): its hole's head. 0: none is printed taller. A hole's
    height we worked out, the leaf's and the frame, is no print: there the leaf says whether it is taller."""
    hole, leaf = ((d.get(k) or [None])[0] or 0.0 for k in ("hole_h", "leaf_h"))
    worked_out = hole and leaf and d["hole_h"][1] == Basis.ASSUMED.value and abs(hole - leaf - FRAME_M) <= rules.EPS
    return max(hole, leaf) if (leaf if worked_out else hole or leaf) > ceiling + rules.EPS else 0.0


def _thick(w: dict) -> float:
    a, b = (tuple(map(tuple, w[f])) for f in ("face_a", "face_b"))
    return (g.distance_to_line(b[0], a) + g.distance_to_line(b[1], a)) / 2


def _called(beside: Iterable[Sequence]) -> str:
    """The rooms on a side of a wall, by the names read."""
    return " and ".join(dict.fromkeys(" + ".join(x["names"]) or "a space with no name" for _, x, *_ in beside))


def _parts(r: Reading, asks: Sequence[ak.Ask], highs: dict[str, eye.Height], room: dict) -> list[tuple[str, float | None]]:
    """The ceiling and the height of each room that a space found again without a wall is made of; the space itself does not say where they differ."""
    old = replace(r, answers={**r.answers, "rooms": room.get("parts", {})})
    return [(ceiling_read(old, asks, p)[0], y.number if (y := highs.get(region_of(x))) else None) for p, x in room.get("parts", {}).items()]


def with_drops(r: Reading, asks: Sequence[ak.Ask], highs: dict[str, eye.Height]) -> Reading:
    """The reading with that height as the `drop` of each room whose ceiling only the look at the rooms calls not flat, where two blind looks at the sheets both picked one
    printed height for it (ADR 0178). It goes as flat, assumed and asked; the word seen is kept. What an answer or a section says of it stands."""
    def is_drop(i: str, x: dict) -> bool:
        word, says = ceiling_read(r, asks, i)
        return word not in (*FLAT, "none") and says is None and (y := highs.get(region_of(x))) is not None and bool(y.number) and any(i in rooms_called(r, ref) for ref in y.printed)
    return replace(r, answers={**r.answers, "rooms": {i: {**x, "drop": highs[region_of(x)].number} if is_drop(i, x) else x for i, x in r.answers["rooms"].items()}})
