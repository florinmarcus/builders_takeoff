"""Saved readings of a house's storeys to one BIM model, through the validator (design: architecture/design/quantities.md, "One BIM model for the house").

What a reading knows and the BIM model has no place for goes in as a question on the element. Nothing refused is dropped: it is a question too.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import (
    Basis,
    BimModel,
    Edge,
    HoleIn,
    LeafSize,
    OpeningIn,
    RoomIn,
    Source,
    StoreyIn,
    Told,
    Under,
    Value,
    WallIn,
)
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.bimmodel.room_rules import AREA_PCT
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye

LEVEL = "Storey and wall heights are not taken yet, so no wall area is measured. The section drawings are the next step."
SCALE = "The sheet says not to scale from it, and most sizes here are scaled. May we use them, or will you check them against the printed sizes?"
STATUS = "Is all of this new work? The plan does not say of each wall and door."
TYPE = "Which wall type is each inside wall? The plan does not say it wall by wall; here they are grouped by drawn thickness."
JOINED = "No wall is drawn between these spaces, so where one stops and the next starts is our guess. Where should the line be? Their area together is not in doubt."
CEILING = "Is this ceiling flat? No section we looked at cuts through this space, so it is taken as flat."
FINISH = "What floor, wall and ceiling finish goes in each room? No finish was read against a room."
STAIR = "What size is the stair? It is not measured, and this space is not in the floor or ceiling areas."
STAIR_IN = "The stair, or its hole in the floor, stands inside this area and is not taken off. How much should come off?"
LIFT_IN = "A lift is printed inside this area and is not taken off. Does the floor or the ceiling stop at it?"
STAIR_BESIDE = "The stair beside this space may run on into it. How much of this area is stair?"
VOID_IN = "A void is printed inside this area and is not taken off. How much should come off?"
SCRAP = "Is this a boxing or a gap in the drawn lines? It is a leftover space under 0.25 m2, and is not in the list as a room."
OPEN_PLAN = "One open space has more than one name. Is it one floor finish throughout, or where does it change?"
NO_NAME = "What is this room? No name was read for it."
PRINTS, BETWEEN = (' The sheet prints "', '" there.'), '", "'       # what follows it, when a text stands in the room
NO_RING = "The outside walls as read do not all meet, so the length round the house is rough and the area inside it is not known. Where do they join?"
LOOSE_DOOR = "Please check this door: its tag stands by the outside wall, but we could not tell its exact place. Its size is as the schedule prints."
NO_WALL = "stands on the plan in a wall that could not be held, so it is not counted."
SWING = "What may be a door's swing is drawn at an outside wall, with no door tag by it. Is there an outside door? It is not counted."
INSIDE_PLACES = {                         # what the AI saw in an inside wall that is no inside door; "not a door" is nothing found
    "lift door": "A lift's door stands in an inside wall. It is not counted. Is the lift part of the work?",
    "outside door or window": "What may be an outside door or a window stands in a wall with rooms on both sides. It is not counted. What is it?"}
SCREEN = "A glass screen stands between two spaces. It is in no wall length and not measured. What is it made of?"
FLOOR_HOLE, CEILING_HOLE = "Not taken off the floor: ", "Not taken off the ceiling: "      # a hole seen by eye that could not be held
OPEN_ABOVE = "The floor above is open over this space, so no ceiling is measured. Does it have one, such as the underside of a stair?"
NO_WIDTH = "The width of this door was not read. What is it? Without it the skirting of the rooms beside it is not measured."
ALL_HOLE = "The floor of this space is all hole, so no floor is measured. Is that right?"
UNSURE_SIDE = "One side of this room is a line our code drew. What stands there?"

SCRAP_M2 = 0.25
SAME_PLACE_M, CORNERS = 0.025, 4         # two storeys are laid over each other when this many corners of their outside walls agree this well
TAG_M = 1.2                               # a door's tag stands this near its wall, as `door_tags.REACH_M`
HOLES = ((re.compile(r"\blift\b", re.IGNORECASE), LIFT_IN), (re.compile(r"\bstairs?\b|\bstaircase\b", re.IGNORECASE), STAIR_IN), (re.compile(r"\bvoid\b", re.IGNORECASE), VOID_IN))
GENERIC = ("ceiling height not printed", "room with no name, or with two", "storey height and floor level", "existing wall's height",
           "which of these printed texts", "the outside walls do not close")      # said here in plain words, from what the reading holds


@dataclass(frozen=True)
class Reading:
    """One storey as read: `answers` and `doors` as `proto/w1232` saves them. `scale` turns their paper mm into metres."""
    storey: str
    answers: dict
    doors: dict
    scale: float
    sheet: str
    page: int = 1
    no_scaling: bool = False                                  # the sheet says not to scale from it
    seen: tuple = ()                                          # what a look at other sheets adds: `by_eye.Level`, `Ceiling`, `Hole`, `Bay`


@dataclass(frozen=True)
class Held:
    model: BimModel
    refused: tuple[str, ...]                                  # one sentence each
    ids: dict[tuple[str, str], str]                           # (storey, the reading's id): the id held
    asks: tuple[ak.Ask, ...] = ()                             # as given, with their answers


def hold(readings: Sequence[Reading], asks: Sequence[ak.Ask] = ()) -> Held:
    """One BIM model of all the storeys, lowest first. An element the validator refuses is a question on its storey."""
    known = {r.storey for r in readings}
    for x in asks:
        if lost := sorted({st for st, _ in (*x.rooms, *x.units)} - known):
            raise ValueError(f"question {x.number}: no storey {', '.join(lost)}")
    m, refused, ids = BimModel(), [], {}
    held: list[Reading] = []                                  # as held, bays and splits put in
    for r in readings:
        held.append(_storey(m, r, held[-1] if held else None, len(readings) > 1, refused, ids, asks))
    for x in list(m.rooms.values()):                          # last: a hole in the floor above may leave a room no ceiling
        if x.ceiling != "none" and (x.outline_area or 0.0) >= SCRAP_M2:
            floor, ceiling = qty.floor_area(m, x.id).number, qty.ceiling_area(m, x.id).number
            for cause in [*([ALL_HOLE] if floor < SCRAP_M2 else []), *([OPEN_ABOVE] if ceiling < SCRAP_M2 else [CEILING] if x.ceiling_told is None and x.ceiling in ("flat", "not said") else [])]:
                m.ask(cause, x.storey, (x.id,))
    return Held(m, tuple(refused), ids, tuple(asks))


def _storey(m: BimModel, r: Reading, low: Reading | None, stacked: bool, refused: list, ids: dict, asks: Sequence[ak.Ask]) -> Reading:
    st, k = r.storey, r.scale / 1000
    gone: list[str] = []                                      # what was found and is not held, one entry each: two alike are said to be two
    a, lost = _changed(r, asks, k)
    r = replace(r, answers=a)

    def ask(cause: str, *on: str) -> str:
        return m.ask(cause, st, on or (st,)).id

    def answer(result, i: str, what: str) -> str | None:
        if result.accepted:
            ids[st, i] = result.id
            return result.id
        refused.append(f"{st} {i}: {result.rule}: {result.message}")
        gone.append(f"{what} was found and could not be held, so it is in no quantity: {result.message}")
        return None

    none = Value(None, Basis.MISSING, ask(LEVEL))
    for x in asks:                                            # held on the storey first, so that an answer can stand on it
        if x.kind == ak.SCALING or any(s == st for s, _ in (*x.rooms, *x.units)):
            q = ask(x.text)
            if x.said:
                m.answer(q, x.said)
    if r.no_scaling and not any(x.kind == ak.SCALING for x in asks):
        ask(SCALE)
    for cause in lost:
        ask(cause)
    level = next((x for x in r.seen if isinstance(x, eye.Level)), None)
    at = (Value(level.number, Basis.BY_EYE), level.source) if level else (none, Source(r.sheet, r.page, "the plan's title"))
    held_storey = m.add_storey(StoreyIn(st, at[0], none, at[1]))
    if not held_storey.accepted:
        raise ValueError(held_storey.message)
    q_status, q_type = ask(STATUS), ask(TYPE)
    for i, w in a["walls"].items():
        inside = not w["external"]
        got = answer(m.add_wall(WallIn(st, _line(w["face_a"]), _line(w["face_b"]), w["external"], w.get("by_eye") or Source(r.sheet, r.page, w["source"]),
                                 Basis.BY_EYE if w.get("by_eye") else Basis.SCALED, height=none,
                                 status_question=q_status, type_question=q_type if inside else None, own_wall=True)), i, "A wall")
        if got and inside:
            ask(TYPE, got)
    for d in a["not_held"]:
        gone.append(f"A {d['what']} was found and could not be held, so it is in no quantity: {d.get('message') or d.get('rule')}")
    _doors(m, r, ids, none, q_status, ask, answer, gone)
    _rooms(m, r, ids, k, stacked, none, ask, answer, asks, gone)
    for h in (x for x in r.seen if isinstance(x, eye.Hole)):
        _hole(m, h, r, low, refused, ids)
    for cause, n in Counter(gone).items():
        ask(cause if n == 1 else f"{n} times: {cause}")
    closed = m.close_storey(st)
    if not closed.accepted:
        ask(NO_RING, *([w.id for w in m.walls.values() if w.storey == st and w.external] or [st]))
    return r


def _places(r: Reading) -> dict[str, tuple[tuple[str, ...], list]]:
    """Each room of a reading: what it may be called (its names, else what the sheet prints in it), and its outline's corners."""
    k = r.scale / 1000
    texts = [(t["text"], _up(((t["box"][0] + t["box"][2]) / 2, (t["box"][1] + t["box"][3]) / 2), k)) for t in r.answers["unsure_texts"]]
    out = {}
    for i, x in r.answers["rooms"].items():
        loops = [[tuple(e["from"]) for e in loop] for loop in x["loops"]]
        out[i] = tuple(x["names"]) or tuple(t for t, p in texts if g.point_in(p, loops)), loops
    return out


def _hole(m: BimModel, h: eye.Hole, r: Reading, low: Reading | None, refused: list, ids: dict) -> None:
    """A hole read by eye into the BIM model. What cannot be held, or not placed over the storey below, is a question on the rooms it cuts."""
    here = [(i, loops) for i, (known, loops) in _places(r).items() if (r.storey, i) in ids and eye.is_room(h.room, known, loops)]
    shape = eye.outline(h, here[0][1][0]) if here else None
    shift = _over(m, r.storey, low.storey) if low else None
    size = f"{h.source.drawing}, page {h.source.page}, prints an opening {h.sides[0] * 1000:.0f} x {h.sides[1] * 1000:.0f} mm ({h.sides[0] * h.sides[1]:.2f} m2) in the floor "
    got = m.add_hole(HoleIn(r.storey, shape, h.source, Basis.BY_EYE, under=Under(low.storey, shift, Basis.CALCULATED) if shift else None)) if shape else None
    if got is None or not got.accepted:
        why = "we could not place it in the room" if got is None else f"it could not be held: {got.message}"
        refused += [f"{r.storey} hole: {got.rule}: {got.message}"] if got else []
        m.ask(f"{FLOOR_HOLE}{size}here, read by eye, and {why}", r.storey, tuple(ids[r.storey, i] for i, _ in here) or (r.storey,))
    if low and (got is None or not got.accepted or shift is None):
        under = [ids[low.storey, i] for i, (known, loops) in _places(low).items() if (low.storey, i) in ids and any(eye.is_room(ref, known, loops) for ref in h.below)]
        m.ask(f"{CEILING_HOLE}{size}above this space, read by eye. The part under it has no ceiling.", low.storey, tuple(under) or (low.storey,))


def _over(m: BimModel, st: str, low: str) -> tuple[float, float] | None:
    """What to add to a place on one storey's plan to stand on the same place of the storey below: the move that lays most corners of the outside
    walls on each other. None: too few agree, or two moves do as well."""
    a, b = ([p for p in dict.fromkeys((round(x, 3), round(y, 3)) for w in m.walls.values() if w.storey == s and w.external for face in (w.face_a, w.face_b) for x, y in face)]
            for s in (st, low))
    cells: dict[tuple[int, int], list] = {}
    for p in a:
        for q in b:
            d = g.sub(q, p)
            cells.setdefault((round(d[0] / SAME_PLACE_M), round(d[1] / SAME_PLACE_M)), []).append((p, d))

    def near(c: tuple[int, int]) -> list:
        return [x for i in (-1, 0, 1) for j in (-1, 0, 1) for x in cells.get((c[0] + i, c[1] + j), ())]
    count = {c: len({p for p, _ in near(c)}) for c in cells}
    best = max(count, key=lambda c: (count[c], len(cells[c])), default=None)
    if best is None or count[best] < CORNERS or any(n == count[best] and max(abs(c[0] - best[0]), abs(c[1] - best[1])) > 3 for c, n in count.items()):
        return None
    moves = [d for _, d in near(best)]
    return sum(d[0] for d in moves) / len(moves), sum(d[1] for d in moves) / len(moves)


def _changed(r: Reading, asks: Sequence[ak.Ask], k: float) -> tuple[dict, list[str]]:
    """The reading with its bays put in and an open space parted where the estimator said; and what could not be."""
    a, lost = r.answers, []
    for b in (x for x in r.seen if isinstance(x, eye.Bay)):
        new = eye.with_bay(a, b)
        a = new or a
        lost += [] if new else [f"A bay was seen by eye on {b.source.drawing} and no room and wall for it was found, so it is in no quantity."]
    for x in asks:
        if x.kind == ak.SPLIT and x.choice == "two" and x.rooms[0][0] == r.storey:
            new = ak.split(a, x, lambda p: _up(p, k))
            a = new or a
            lost += [] if new else [f"We could not part this space where question {x.number} says: it is still one line."]
    return a, lost


def _doors(m: BimModel, r: Reading, ids: dict, none: Value, q_status: str, ask, answer, gone: list[str]) -> None:
    st, parted = r.storey, r.answers.get("parted", {})
    for d in r.doors["doors"]:
        wall = ids.get((st, eye.wall_at(parted, d["wall"], d["at"])))
        if wall is None:
            gone.append(f"Door {d['mark'] or 'with no tag'} {NO_WALL}")
            continue
        why = [ask(_check(x)) for x in d["doubts"]]

        def value(pair, q=why[0] if why else None) -> Value:
            if pair is None or pair[0] is None:
                return none
            basis = Basis(pair[1])
            return Value(pair[0], basis, (q or none.question) if basis is Basis.ASSUMED else None)
        unread = [NO_WIDTH] if any(w is not None and w[0] is None for w in (d["hole_w"], d["leaf_w"])) or d["hole_w"] is None else []
        for c in unread:
            ask(c)
        width = value(d["hole_w"])
        got = answer(m.add_opening(OpeningIn(
            wall, d["kind"], Value(_offset(m, wall, d["at"], width.number), Basis.SCALED), Value(0.0, Basis.ASSUMED, none.question), width, value(d["hole_h"]),
            Source(r.sheet, r.page, d.get("source") or "place from the plan; size from the door schedule by its tag"), mark=d["mark"], leaf=d["leaf"],
            leaf_size=LeafSize(value(d["leaf_w"]), value(d.get("leaf_h"))) if d["leaf_w"] else None, fire=d.get("fire") or "not said", status_question=q_status)), d["id"], "A door")
        for c in (*map(_check, d["doubts"]), *unread) if got else ():
            ask(c, got)
    for d in r.doors.get("not_held", ()):
        gone.append(f"Door {d['mark'] or 'with no tag'} was found and could not be held, so it is not counted: {d.get('message') or d.get('rule')}")

    def outside(d: dict, wall: str, place: Basis, question: str | None) -> None:
        w, h = d["hole"]                                      # as the schedule prints it, metres; None: not printed
        if w is None:
            ask(f"Outside door {d['mark']} stands on the plan and no size was read for it. What size is it?")
            return
        answer(m.add_opening(OpeningIn(
            wall, "door", Value(_offset(m, wall, d["at"], w), place, question), Value(0.0, Basis.ASSUMED, none.question), Value(w, Basis.SCHEDULE),
            Value(h, Basis.SCHEDULE) if h else none, Source(r.sheet, r.page, "place from the plan; size of the hole from the door schedule by its tag"),
            mark=d["mark"], status_question=q_status)), f"tag {d['mark']}", "An outside door")

    for d in r.doors["outside"]:
        wall = ids.get((st, eye.wall_at(parted, d["wall"], d["at"])))
        if d.get("mark") and wall:
            outside(d, wall, Basis.SCALED, None)
        elif d.get("mark"):
            gone.append(f"Outside door {d['mark']} {NO_WALL}")
        elif r.doors.get("places", {}).get(d["id"], {}).get("leaves"):
            gone.append(SWING)                                # a break with no tag and no swing: a window. "Not measured" says windows are not read
    gone += [INSIDE_PLACES[what] for what in r.doors.get("said", {}).values() if what in INSIDE_PLACES]
    loose = {d["mark"] for d in r.doors.get("loose_tags", ())}
    for mark in r.doors.get("tags_with_no_door", ()):         # a tag of another sheet that does not fit this one has no place
        if mark not in loose:
            gone.append(f"Another sheet prints a tag for door {mark} and no door was found by it. Where is it?")
    for d in r.doors.get("loose_tags", ()):                   # tagged, and at no one place: held by the outside wall it stands at, as a question
        near = min((w for w in m.walls.values() if w.storey == st), key=lambda w: g.distance_to_segment(tuple(d["at"]), (w.start, w.end)), default=None)
        if near is None or not near.external or g.distance_to_segment(tuple(d["at"]), (near.start, near.end)) > TAG_M:
            ask(f"The plan prints a tag for door {d['mark']} and no door was found by it. Where is it?")
            continue
        outside(d, near.id, Basis.ASSUMED, ask(LOOSE_DOOR))
        if (st, f"tag {d['mark']}") in ids:
            ask(LOOSE_DOOR, ids[st, f"tag {d['mark']}"])


def _rooms(m: BimModel, r: Reading, ids: dict, k: float, stacked: bool, none: Value, ask, answer, asks: Sequence[ak.Ask], gone: list[str]) -> None:
    st, a = r.storey, r.answers
    by_number = {x.number: x for x in asks}
    ceilings, holes = [x for x in r.seen if isinstance(x, eye.Ceiling)], [x for x in r.seen if isinstance(x, eye.Hole)]
    places = _places(r)
    shapes = {i: loops for i, (_, loops) in places.items()}
    texts = [(t["text"], _up(((t["box"][0] + t["box"][2]) / 2, (t["box"][1] + t["box"][3]) / 2), k)) for t in a["unsure_texts"]]
    names = [_up(n["at"], k) for n in a["names_read"]]
    stair_rooms = {i for i, x in a["rooms"].items() if x["ceiling"] == "none" and x["outline_m2"] >= SCRAP_M2}
    halls = {i for i, x in a["rooms"].items() if x["is"] == "corridor"} or set(a["rooms"]) - stair_rooms
    region = {i: x.get("was", x["region"]) for i, x in a["rooms"].items()}        # as the reading's questions call it, parted since or not
    joined = {i: {n for q in a["questions"] if "an open line" in q["cause"] and region[i] in q["elements"] for n in q["elements"]} for i, x in a["rooms"].items()}
    for c in ceilings:
        gone += [f"A ceiling was read by eye on {c.source.drawing}, page {c.source.page}, and no room for it was found: {ref}." for ref in c.rooms
                 if not any(eye.is_room(ref, known, loops) for known, loops in places.values())]
    gone += [SCREEN for x in a.get("glass", ()) if x["what"] == "glass screen"]
    for i, x in a["rooms"].items():
        inside = [t for t, p in texts if g.point_in(p, shapes[i])]
        known = places[i][0]
        cut = [h for h in holes if eye.is_room(h.room, known, shapes[i])]
        mine = [q for q in asks if any(s == st and eye.is_room(ref, known, shapes[i]) for s, ref in (*q.rooms, *q.units))]
        scrap = x["outline_m2"] < SCRAP_M2
        causes = [] if scrap else [c for find, c in HOLES if any(find.search(t) for t in inside)]
        if i in stair_rooms:
            causes = [STAIR]
        elif not scrap and not cut and stacked and not stair_rooms and i in halls and STAIR_IN not in causes:
            causes.append(STAIR_IN)
        if cut:                                               # the lift stands in the same hole
            causes = [c for c in causes if c not in (STAIR_IN, LIFT_IN)]
        if joined[i]:
            causes.append(JOINED)
            if i not in stair_rooms and any(region[s] in joined[i] for s in stair_rooms):
                causes.append(STAIR_BESIDE)
        printed, both = x.get("printed_whole", (None, None))
        if printed and abs(both - printed) / printed * 100 > AREA_PCT:
            causes.append(f"The sheet prints {printed:.2f} m2 for this open space, and its two parts measure {both:.2f} m2 together. Which is right?")
        if any(e["kind"] == "assumed" for loop in x["loops"] for e in loop):
            causes.append(UNSURE_SIDE)
        open_split = "asked" in x and by_number[x["asked"]].waits
        if x["outline_basis"] == "assumed" and not causes and not open_split:
            causes += [q["cause"] for q in a["questions"] if region[i] in q["elements"] and not q["cause"].startswith(GENERIC)] or [UNSURE_SIDE]
        about = []                                            # what the space is, not how large
        if scrap:
            about = [SCRAP]
        elif not x["names"] and i not in stair_rooms:
            about = [no_name(inside)]
        elif len(x["names"]) > 1:
            about = [next((q.text for q in mine if q.kind == ak.SPLIT), OPEN_PLAN)]
        doubt = by_number[x["asked"]].text if open_split else next((c for c in causes if c != STAIR), UNSURE_SIDE if x["outline_basis"] == "assumed" else None)
        assumed = ask(doubt) if doubt else None
        named = None if len(x["names"]) == 1 else ask((about or [STAIR])[0])
        word, told = x["ceiling"], None
        if (over := next((q for q in mine if q.kind == ak.CEILING), None)) and i not in stair_rooms:
            word = "flat" if over.choice == "flat" else "sloping or stepped"
            told = Told(Basis.ASSUMED if over.waits else Basis.SAID, Source(r.sheet, r.page, f"question {over.number}"), ask(over.text))
        elif (drawn := next((c for c in ceilings if any(eye.is_room(ref, known, shapes[i]) for ref in c.rooms)), None)) and i not in stair_rooms:
            word, told = drawn.word, Told(Basis.BY_EYE, drawn.source)
        basis = Basis.ASSUMED if assumed else Basis(x["outline_basis"])
        how = f"the space between the walls held, scaled at 1:{r.scale:g}" + (f"; parted where the answer to question {x['asked']} says" if "asked" in x else "")
        rid = answer(m.add_room(RoomIn(
            st, Source(r.sheet, r.page, how), tuple(tuple(_edge(e, st, ids) for e in loop) for loop in x["loops"]),
            basis, none, names=tuple(x["names"]),
            label_at=tuple(p for p in names if g.point_in(p, shapes[i])) if x["names"] else (), names_question=named, outline_question=assumed or (ask(by_number[x["asked"]].text) if "asked" in x else None), ceiling=word,
            ceiling_told=told,
            printed_area=Value(x["printed_m2"], Basis.DIMENSIONED) if x["printed_m2"] else None)), i, "A room")
        if rid is None:
            continue
        for c in dict.fromkeys((*causes, *([doubt] if doubt else []), *about, *(q.text for q in mine), *(() if scrap or i in stair_rooms else (FINISH,)))):
            ask(c, rid)
    for x in asks:                                            # a question about a room no reading has would change nothing, in silence
        for ref in (ref for s, ref in (*x.rooms, *x.units) if s == st):
            if not any((st, i) in ids and eye.is_room(ref, known, loops) for i, (known, loops) in places.items()):
                gone.append(f"Question {x.number} is about {ref if isinstance(ref, str) else f'the place {ref}'}, and no such room was read here: an answer changes nothing for it.")
    held = {**{i: ids.get((st, i)) for i in (*a["rooms"], *a["walls"])},
            **{x["id"]: ids.get((st, i)) for i, x in a["walls"].items()}, **{x["id"]: ids.get((st, x["from"])) for x in a["gaps"]}}
    for q in a["questions"]:                                  # what is left of the reading's own questions, its ids said as ours
        if q["cause"].startswith(GENERIC) or "holds 2 names" in q["cause"] or ("an open line" in q["cause"] and set(region.values()) & set(q["elements"])):
            continue
        on = [y for e in q["elements"] for y in (held.get(e), *(ids.get((st, i)) for i, was in region.items() if was == e)) if y]
        ask(_plain(q["cause"]), *(dict.fromkeys(on) or (st,)))


def no_name(texts: Sequence[str]) -> str:
    return NO_NAME + (f"{PRINTS[0]}{BETWEEN.join(texts)}{PRINTS[1]}" if texts else "")


def texts_in(cause: str) -> tuple[str, ...]:
    """The texts `no_name` put in its question."""
    said = cause.removeprefix(NO_NAME)
    return tuple(said.removeprefix(PRINTS[0]).removesuffix(PRINTS[1]).split(BETWEEN)) if said else ()


def _check(doubt: str) -> str:
    said = {"the wall is drawn right through": "the plan draws the wall running on where the door stands"}
    return f"Please check this door: {said.get(doubt, doubt)}."


def _plain(cause: str) -> str:
    """The reading's question with its own ids and places taken out: the elements are listed beside it."""
    if "a wall's end that stands open" in cause:
        return "This wall ends on the plan with nothing drawn to close it. What stands at its end?"
    if (x := re.match(r"about ([\d.]+) m2 at \(.*?\) is held as no room", cause)):
        return f"About {x[1]} m2 between these walls is in no room, and is open on one side. Is it outside, or was a wall missed?"
    return cause[0].upper() + cause[1:]


def _offset(m: BimModel, wall: str, at: Sequence[float], width: float | None) -> float:
    """Where an opening centred at a place starts along its wall; moved up to 150 mm to stay in it."""
    w = m.walls[wall]
    u = g.sub(w.end, w.start)
    start = g.dot(g.sub(tuple(at), w.start), u) / w.length - (width or 0) / 2
    fits = max(0.0, min(w.length - (width or 0), start))
    return fits if abs(fits - start) <= 0.15 else start


def _edge(e: dict, st: str, ids: dict) -> Edge:
    held = e["kind"] in ("wall", "end")
    return Edge(tuple(e["from"]), tuple(e["to"]), e["kind"], ids.get((st, e["id"]), e["id"]) if held else e["id"], e["face"])


def _line(face) -> tuple:
    return tuple(map(tuple, face))


def _up(p, k: float):
    return p[0] * k, -p[1] * k


__all__ = ["Held", "Reading", "hold"]
