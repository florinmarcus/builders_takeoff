"""Saved readings of a house's storeys to one BIM model, through the validator (design: architecture/design/quantities.md, "One BIM model for the house").

What a reading knows and the BIM model has no place for goes in as a question on the element. Nothing refused is dropped: it is a question too.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from bim.bimmodel import (
    Basis,
    BimModel,
    Edge,
    LeafSize,
    OpeningIn,
    RoomIn,
    Source,
    StoreyIn,
    Value,
    WallIn,
)
from bim.bimmodel import geometry as g

LEVEL = "How high is each storey, floor to floor and floor to ceiling? The plan does not say, so no wall area can be measured."
SCALE = "The sheet says not to scale from it, and most sizes here are scaled. May we use them, or will you check them against the printed sizes?"
STATUS = "Is all of this new work? The plan does not say of each wall and door."
TYPE = "Which wall type is each inside wall? The plan does not say it wall by wall; here they are grouped by drawn thickness."
JOINED = "No wall is drawn between these spaces, so where one stops and the next starts is our guess. Where should the line be? Their area together is not in doubt."
CEILING = "Is each ceiling flat, with no bulkhead or drop? No ceiling plan was read: the ceiling is taken as the same area as the floor."
FINISH = "What floor, wall and ceiling finish goes in each room? No finish was read against a room."
STAIR = "What size are the stair and its hole in the floor? They are not measured, and this space is not in the floor or ceiling areas."
STAIR_IN = "The stair, or its hole in the floor, stands inside this area and is not taken off. How much should come off?"
LIFT_IN = "A lift is printed inside this area and is not taken off. Does the floor or the ceiling stop at it?"
STAIR_BESIDE = "The stair beside this space may run on into it. How much of this area is stair?"
VOID_IN = "A void is printed inside this area and is not taken off. How much should come off?"
SCRAP = "Is this a boxing or a gap in the drawn lines? It is a leftover space under 0.25 m2, and is not in the list as a room."
OPEN_PLAN = "One open space has more than one name. Is it one floor finish throughout, or where does it change?"
NO_NAME = "What is this room? No name was read for it."
NO_RING = "The outside walls as read do not all meet, so the length round the house is rough and the area inside it is not known. Where do they join?"
LOOSE_DOOR = "Please check this door: its tag stands by the outside wall, but we could not tell its exact place. Its size is as the schedule prints."
UNSURE_SIDE = "One side of this room is a line our code drew. What stands there?"

SCRAP_M2 = 0.25
TAG_M = 1.2                               # a door's tag stands this near its wall, as `door_tags.REACH_M`
HOLES = ((re.compile(r"\blift\b", re.I), LIFT_IN), (re.compile(r"\bstairs?\b|\bstaircase\b", re.I), STAIR_IN), (re.compile(r"\bvoid\b", re.I), VOID_IN))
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


@dataclass(frozen=True)
class Held:
    model: BimModel
    refused: tuple[str, ...]                                  # one sentence each
    ids: dict[tuple[str, str], str]                           # (storey, the reading's id): the id held


def hold(readings: Sequence[Reading]) -> Held:
    """One BIM model of all the storeys, lowest first. An element the validator refuses is a question on its storey."""
    m, refused, ids = BimModel(), [], {}
    for r in readings:
        _storey(m, r, len(readings) > 1, refused, ids)
    return Held(m, tuple(refused), ids)


def _storey(m: BimModel, r: Reading, stacked: bool, refused: list, ids: dict) -> None:
    st, a, k = r.storey, r.answers, r.scale / 1000

    def ask(cause: str, *on: str) -> str:
        return m.ask(cause, st, on or (st,)).id

    def answer(result, i: str, what: str) -> str | None:
        if result.accepted:
            ids[st, i] = result.id
            return result.id
        refused.append(f"{st} {i}: {result.rule}: {result.message}")
        ask(f"{what} was found and could not be held, so it is in no quantity: {result.message}")
        return None

    none = Value(None, Basis.MISSING, ask(LEVEL))
    if r.no_scaling:
        ask(SCALE)
    m.add_storey(StoreyIn(st, none, none, Source(r.sheet, r.page, "the plan's title")))
    q_status, q_type = ask(STATUS), ask(TYPE)
    for i, w in a["walls"].items():
        inside = not w["external"]
        got = answer(m.add_wall(WallIn(st, _line(w["face_a"]), _line(w["face_b"]), w["external"], Source(r.sheet, r.page, w["source"]), Basis.SCALED, height=none,
                                 status_question=q_status, type_question=q_type if inside else None, own_wall=True)), i, "A wall")
        if got and inside:
            ask(TYPE, got)
    for d in a["not_held"]:
        ask(f"A {d['what']} was found and could not be held, so it is in no quantity: {d.get('message') or d.get('rule')}")
    _doors(m, r, ids, none, q_status, ask, answer)
    _rooms(m, r, ids, k, stacked, none, ask, answer)
    closed = m.close_storey(st)
    if not closed.accepted:
        ask(NO_RING, *(w.id for w in m.walls.values() if w.storey == st and w.external) or (st,))


def _doors(m: BimModel, r: Reading, ids: dict, none: Value, q_status: str, ask, answer) -> None:
    st = r.storey
    for d in r.doors["doors"]:
        wall = ids.get((st, d["wall"]))
        if wall is None:
            ask("A door was found in a wall that could not be held, so it is not counted.")
            continue
        why = [ask(_check(x)) for x in d["doubts"]]

        def value(pair, q=why[0] if why else None) -> Value:
            if pair is None or pair[0] is None:
                return none
            basis = Basis(pair[1])
            return Value(pair[0], basis, (q or none.question) if basis is Basis.ASSUMED else None)
        width = value(d["hole_w"])
        got = answer(m.add_opening(OpeningIn(
            wall, d["kind"], Value(_offset(m, wall, d["at"], width.number), Basis.SCALED), Value(0.0, Basis.ASSUMED, none.question), width, value(d["hole_h"]),
            Source(r.sheet, r.page, d.get("source") or "place from the plan; size from the door schedule by its tag"), mark=d["mark"], leaf=d["leaf"],
            leaf_size=LeafSize(value(d["leaf_w"]), value(d.get("leaf_h"))) if d["leaf_w"] else None, fire=d.get("fire") or "not said", status_question=q_status)), d["id"], "A door")
        for x in d["doubts"] if got else ():
            ask(_check(x), got)
    def outside(d: dict, wall: str, place: Basis, question: str | None) -> None:
        w, h = d["hole"]                                      # as the schedule prints it, metres; None: not printed
        if w is None:
            ask(f"Outside door {d['mark']} stands on the plan and no size was read for it. What size is it?")
            return
        answer(m.add_opening(OpeningIn(
            wall, "door", Value(_offset(m, wall, d["at"], w), place, question), Value(0.0, Basis.ASSUMED, none.question), Value(w, Basis.SCHEDULE),
            Value(h, Basis.SCHEDULE) if h else none, Source(r.sheet, r.page, "place from the plan; size of the hole from the door schedule by its tag"),
            mark=d["mark"], status_question=q_status)), f"tag {d['mark']}", "An outside door")
    for d in r.doors["outside"]:                              # with no tag: a window, or not known. Windows are not measured, and the list says so
        if d.get("mark") and ids.get((st, d["wall"])):
            outside(d, ids[st, d["wall"]], Basis.SCALED, None)
    for d in r.doors.get("loose_tags", ()):                   # tagged, and at no one place: held by the outside wall it stands at, as a question
        near = min((w for w in m.walls.values() if w.storey == st), key=lambda w: g.distance_to_segment(tuple(d["at"]), (w.start, w.end)), default=None)
        if near is None or not near.external or g.distance_to_segment(tuple(d["at"]), (near.start, near.end)) > TAG_M:
            ask(f"The plan prints a tag for door {d['mark']} and no door was found by it. Where is it?")
            continue
        outside(d, near.id, Basis.ASSUMED, ask(LOOSE_DOOR))
        if (st, f"tag {d['mark']}") in ids:
            ask(LOOSE_DOOR, ids[st, f"tag {d['mark']}"])


def _rooms(m: BimModel, r: Reading, ids: dict, k: float, stacked: bool, none: Value, ask, answer) -> None:
    st, a = r.storey, r.answers
    shapes = {i: [[tuple(e["from"]) for e in loop] for loop in x["loops"]] for i, x in a["rooms"].items()}
    texts = [(t["text"], _up(((t["box"][0] + t["box"][2]) / 2, (t["box"][1] + t["box"][3]) / 2), k)) for t in a["unsure_texts"]]
    names = [_up(n["at"], k) for n in a["names_read"]]
    is_stair = {i for i, x in a["rooms"].items() if x["ceiling"] == "none" and x["outline_m2"] >= SCRAP_M2}
    halls = {i for i, x in a["rooms"].items() if x["is"] == "corridor"} or set(a["rooms"]) - is_stair
    joined = {i: {n for q in a["questions"] if "an open line" in q["cause"] and x["region"] in q["elements"] for n in q["elements"]} for i, x in a["rooms"].items()}
    for i, x in a["rooms"].items():
        inside = [t for t, p in texts if g.point_in(p, shapes[i])]
        scrap = x["outline_m2"] < SCRAP_M2
        causes = [] if scrap else [c for find, c in HOLES if any(find.search(t) for t in inside)]
        if i in is_stair:
            causes = [STAIR]
        elif not scrap and stacked and not is_stair and i in halls and STAIR_IN not in causes:
            causes.append(STAIR_IN)
        if joined[i]:
            causes.append(JOINED)
            if i not in is_stair and any(a["rooms"][s]["region"] in joined[i] for s in is_stair):
                causes.append(STAIR_BESIDE)
        if any(e["kind"] == "assumed" for loop in x["loops"] for e in loop):
            causes.append(UNSURE_SIDE)
        if x["outline_basis"] == "assumed" and not causes:
            causes += [q["cause"] for q in a["questions"] if x["region"] in q["elements"] and not q["cause"].startswith(GENERIC)] or [UNSURE_SIDE]
        about = []                                            # what the space is, not how large
        if scrap:
            about = [SCRAP]
        elif not x["names"] and i not in is_stair:
            about = [NO_NAME + (f' The sheet prints "{", ".join(inside)}" there.' if inside else "")]
        elif len(x["names"]) > 1:
            about = [OPEN_PLAN]
        doubt = next((c for c in causes if c != STAIR), UNSURE_SIDE if x["outline_basis"] == "assumed" else None)
        assumed = ask(doubt) if doubt else None
        named = None if len(x["names"]) == 1 else ask((about or [STAIR])[0])
        rid = answer(m.add_room(RoomIn(
            st, Source(r.sheet, r.page, f"the space between the walls held, scaled at 1:{r.scale:g}"), tuple(tuple(_edge(e, st, ids) for e in loop) for loop in x["loops"]),
            Basis.ASSUMED if assumed else Basis(x["outline_basis"]), none, names=tuple(x["names"]),
            label_at=tuple(p for p in names if g.point_in(p, shapes[i])) if x["names"] else (), names_question=named, outline_question=assumed, ceiling=x["ceiling"],
            printed_area=Value(x["printed_m2"], Basis.DIMENSIONED) if x["printed_m2"] else None)), i, "A room")
        if rid is None:
            continue
        for c in dict.fromkeys((*causes, *([doubt] if doubt else []), *about, *(() if scrap or i in is_stair else (CEILING, FINISH)))):
            ask(c, rid)
    held = {**{x["region"]: ids.get((st, i)) for i, x in a["rooms"].items()}, **{i: ids.get((st, i)) for i in (*a["rooms"], *a["walls"])},
            **{x["id"]: ids.get((st, i)) for i, x in a["walls"].items()}, **{x["id"]: ids.get((st, x["from"])) for x in a["gaps"]}}
    for q in a["questions"]:                                  # what is left of the reading's own questions, its ids said as ours
        if q["cause"].startswith(GENERIC) or "an open line" in q["cause"] or "holds 2 names" in q["cause"]:
            continue
        on = [held[e] for e in q["elements"] if held.get(e)]
        ask(_plain(q["cause"]), *(dict.fromkeys(on) or (st,)))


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
