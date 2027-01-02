"""How high rooms, walls and doors are
(design: architecture/design/quantities.md, "The picture" and "Doubts"). Cut out of one file as it was (W1.550)."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import replace

from bim.faults import BadAnswer
from bim.bimmodel import Basis, Source, Value, rules
from bim.bimmodel import geometry as g
from bim.bimmodel.leaf import FRAME_M
from bim.bimmodel.room_rules import ROOM_H_M
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import places as pl
from bim.joblist.doubts import text
from bim.joblist.held.reading import FLAT, Reading, _ceiling, _find, _region
from bim.joblist.held.state import SCRAP_M2, Held


def _heights_again(a: dict, highs: dict[str, eye.Height]) -> dict[str, eye.Height]:
    """The height of each space found again without a wall: its parts' where they all have the same, and else none; the storey's where no room stood."""
    whole, out = next((x for x in highs.values() if not x.rooms), None), {}
    for x in (x for x in a["rooms"].values() if "parts" in x):
        of = [highs.get(p["region"]) for p in x["parts"].values()] or [whole]
        if all(of) and len({y.number for y in of}) == 1:
            out[_region(x)] = of[0]
    return out


def _heights(h: Held, r: Reading) -> tuple[dict[str, eye.Height], eye.Height | None]:
    """The floor to ceiling height given for each region of the reading, its own before its storey's; and the inside walls' own. By region, which stays when
    an answer parts a room. Two for one thing stop the run."""
    given, (lo, hi) = [], ROOM_H_M
    for x in (x for x in r.seen if isinstance(x, eye.Height)):
        where = f"{x.source.drawing}, page {x.source.page}"
        if x.number is not None and not lo <= x.number <= hi:
            h.note(r.storey, "no_effect", said=f"A height of {x.number:.3f} m was read by eye on {where}, and is not used: a room is {lo} to {hi} m high.")
            x = replace(x, number=None)
        for ref in (ref for ref in x.rooms if not _find(r, ref)):
            h.note(r.storey, "no_effect", said=f"A height was read by eye on {where}, and no room for it was found: {ref}.")
        given.append(x)
    walls, whole = [x for x in given if x.of_walls], [x for x in given if not x.of_walls and not x.rooms]
    each = [(r.answers["rooms"][i]["region"], x) for x in given for i in {i for ref in x.rooms for i in _find(r, ref)}]
    if len(whole) > 1 or len(walls) > 1 or len(dict(each)) < len(each) or any(x.rooms for x in walls):
        raise BadAnswer(f"{r.storey}: more than one height is given for the storey, for one room or for its walls, or a wall height names rooms. Give one.")
    return {x["region"]: y for x in r.answers["rooms"].values() for y in whole} | dict(each), next(iter(walls), None)


def _wall_heights(h: Held, r: Reading, highs: dict[str, eye.Height], own: eye.Height | None, none: Value, tallest: float) -> tuple[dict[str, tuple[Value, tuple[Source, ...]]], str, dict[tuple[str, str], list[str]]]:
    """The height of each inside wall of the reading with its sheets, the kind of question the storey's raise, and the walls with a question of their own, by its kind and words.
    Their own where a sheet prints it; else that of the listed rooms on its two sides, assumed, where they have one and are flat; or of one side, where nothing is
    known of the other (ADR 0164); or the highest flat ceiling beside it, where two heights or a slope stand there (ADR 0188); else none. With no listed room on either
    side: that of all the storey's, where it is one. Such a wall goes up to the head of a taller door printed in it
    (ADR 0177), and has none where that is over the storey, `tallest`."""
    walls, sides = [i for i, w in r.answers["walls"].items() if not w["external"]], {}
    if own and own.number:
        return dict.fromkeys(walls, (Value(own.number, Basis.BY_EYE), (own.source,))), "", sides
    if not walls or not any(x.number for x in highs.values()):
        return dict.fromkeys(walls, (none, ())), "", sides
    rooms = [(x, _ceiling(r, h.asks, i)[0] in FLAT, y if (y := highs.get(_region(x))) and y.number else None)
             for i, x in r.answers["rooms"].items() if x["ceiling"] != "none" and x["outline_m2"] >= SCRAP_M2]
    doors: dict[str, list[dict]] = {}                         # by the wall they stand in
    for d in (d for d in r.doors["doors"] if (r.storey, d["id"]) not in h.without):
        doors.setdefault(d["wall"], []).append(d)
    lifted: dict[str, str] = {}                               # a wall with a door taller than its ceiling: that door, in words
    least: dict[str, str] = {}                                # a wall beside two heights or a slope, with a flat height: what stands there, in words
    out: dict[str, tuple[float, tuple[Source, ...], str] | None] = {}
    for i, w in ((i, r.answers["walls"][i]) for i in walls):
        touch = [(e["face"], *room) for room in rooms for loop in room[0]["loops"] for e in loop if (e["kind"], e["id"]) == ("wall", i)]
        beside = touch or [(None, *room) for room in rooms]
        known, blank, flat = [x for x in beside if x[3]], [x for x in beside if not x[3]], all(x[2] for x in beside)
        heights = {y.number for *_, y in known}
        out[i], one = None, next(iter(heights)) if flat and len(heights) == 1 else None
        if one and blank:                                     # one side must be known whole
            whole = {x[0] for x in known} - {x[0] for x in blank}
            other = any(word not in (*FLAT, "none") or n not in (None, one) for x in beside for word, n in _parts(r, h.asks, highs, x[1]))
            one = one if whole and not other else None
        tops = sorted({y.number for *_, level, y in known if level}) if touch else []
        if mixed := bool(tops) and (len(tops) > 1 or not flat):   # it closes each of those rooms, so it goes up to the highest at least
            one = tops[-1]
        door, head = max(((x, _door_head(x, one)) for x in doors.get(i, ())), key=lambda x: x[1], default=(None, 0.0)) if one else (None, 0.0)
        if head:
            over = head > tallest + rules.EPS
            then = f", and higher than the storey, {tallest:.3f} m: the wall has no area yet" if over else ": the wall goes up to the door for now"
            lifted[i] = f"door {door['mark'] or 'with no tag'}, {head:.3f} m, under a ceiling of {one:.3f} m{', the highest beside it' if mixed else ' read on one side only' if blank else ''}{then}"
            one = None if over else head
        if one:
            words = f"{pl.wall_group(_thick(w))}, between {_called(blank)} with no height, and {_called(known)}, {one:.3f} m" if blank and not head and not mixed else ""
            out[i] = one, tuple(dict.fromkeys(y.source for *_, y in known)), words
            if words:
                sides.setdefault(("wall_side", words), []).append(i)
            if mixed and not head:
                least[i] = f"{pl.wall_group(_thick(w))}, beside {' and '.join(f'{x:.3f}' for x in tops)} m{'' if flat else ' and a slope'}, up to {one:.3f} m"
    kind = "wall_head" if all(out.values()) else "wall_wait"
    q = h.question(text(kind), r.storey)
    if lifted:                                                # one question a storey, whatever the number of doors
        sides["wall_door", "; ".join(lifted.values())] = list(lifted)
    if least:
        sides["wall_two", "; ".join(dict.fromkeys(least.values()))] = list(least)
    own_q = {i: h.question(text(*of), r.storey) for of, on in sides.items() for i in on}
    return {i: (Value(x[0], Basis.ASSUMED, own_q.get(i, q)), x[1]) if x else (Value(None, Basis.MISSING, own_q.get(i, q)), ()) for i, x in out.items()}, kind, sides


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
    return [(_ceiling(old, asks, p)[0], y.number if (y := highs.get(_region(x))) else None) for p, x in room.get("parts", {}).items()]


def _drops(r: Reading, asks: Sequence[ak.Ask], highs: dict[str, eye.Height]) -> Reading:
    """The reading with that height as the `drop` of each room whose ceiling only the look at the rooms calls not flat, where two blind looks at the sheets both picked one
    printed height for it (ADR 0178). It goes as flat, assumed and asked; the word seen is kept. What an answer or a section says of it stands."""
    def is_drop(i: str, x: dict) -> bool:
        word, says = _ceiling(r, asks, i)
        return word not in (*FLAT, "none") and says is None and (y := highs.get(_region(x))) is not None and bool(y.number) and any(i in _find(r, ref) for ref in y.printed)
    return replace(r, answers={**r.answers, "rooms": {i: {**x, "drop": highs[_region(x)].number} if is_drop(i, x) else x for i, x in r.answers["rooms"].items()}})
