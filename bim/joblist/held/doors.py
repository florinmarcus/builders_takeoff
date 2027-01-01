"""The doors of a storey, those with no wall, and what is not sure of them
(design: architecture/design/quantities.md, "The picture" and "Doubts"). Cut out of one file as it was (W1.550)."""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace

from bim.bimmodel import Basis, LeafSize, LoneDoorIn, OpeningIn, Source, Value
from bim.bimmodel import geometry as g
from bim.joblist import by_eye as eye
from bim.joblist import door_said as ds
from bim.joblist import height_said as hs
from bim.joblist import places as pl
from bim.joblist.doubts import text
from bim.joblist.held.reading import Reading
from bim.joblist.held.state import NEAR_M, TAG_M, Held

ASKED_M = 0.75                            # a lost door asked about this near a swing is asked about there
CHECKS = {"the wall is drawn right through": "the plan draws the wall running on where the door stands",
          "no size is printed for it": "we read no printed size for it"}
NOT_PRINTED = ["no size is printed for it"]                # of an inside door with its width scaled off the plan: no doubt, if nothing else is said (W1.532)
TOO_TALL = "it is taller than the height given for its wall, so its size comes off no wall"
LOOSE = "its tag stands by the outside wall, but we could not tell its exact place. Its size is as the schedule prints"


def tag_id(d: dict, twice: bool) -> str:
    """The id of a door the sheet names by its tag alone. `twice`: that tag stands at another place of the storey too, so its own place says which."""
    return f"tag {d['mark']}" + (" at {:.2f};{:.2f}".format(*d["at"]) if twice else "")


def _doors(h: Held, r: Reading, none: Value, status: str) -> None:
    st, m, doors = r.storey, h.model, r.doors
    parted = r.answers.get("parted", {})

    def wall_of(d: dict) -> str | None:
        return h.ids.get((st, eye.wall_at(parted, d["wall"], d["at"]))) if "wall" in d and "at" in d else None

    def lost(kind: str, said: str, d: dict, reach: float = NEAR_M) -> None:
        """A door found, or possibly there, and not held: the rooms on both sides of it may lose skirting to it."""
        wall, at = wall_of(d), d.get("at")
        along = g.dot(g.sub(tuple(at), m.walls[wall].start), g.sub(m.walls[wall].end, m.walls[wall].start)) / m.walls[wall].length if wall else 0.0
        h.lost(st, kind, *([said] if said else []), about=pl.faced(m, m.walls[wall], along - 0.1, along + 0.1) if wall else pl.rooms_near(m, st, at, reach) if at else (), at=tuple(at) if at else None)

    tags = Counter(d.get("mark") for d in (*doors["outside"], *doors.get("loose_tags", ())))

    def printed(d: dict, wall: str, **more) -> dict:
        """An outside door, in the shape of an inside one: the schedule prints its hole, and nothing says its leaf."""
        why = d.get("by_schedule", [])
        basis = "assumed" if why else "schedule"
        return {"id": tag_id(d, tags[d["mark"]] > 1), "kind": "door", "wall": wall, "at": d["at"], "hole_w": [d["hole"][0], basis], "hole_h": [d["hole"][1], basis], "leaf": "not said", "leaf_w": None,
                "mark": d["mark"], "source": "place from the plan; size of the hole from the door schedule by its tag", **more, "by_schedule": why, "doubts": [*more.get("doubts", []), *why]}
    found = [*doors["doors"], *(printed(d, d["wall"], outside=True) for d in doors["outside"] if d.get("mark"))]
    for d in doors.get("loose_tags", ()):                     # tagged, and at no one place: held by the outside wall it stands at, as a question
        near = min(((i, w) for (s, i), k in h.ids.items() if s == st and (w := m.walls.get(k))), key=lambda x: g.distance_to_segment(tuple(d["at"]), (x[1].start, x[1].end)), default=None)
        if near and near[1].external and g.distance_to_segment(tuple(d["at"]), (near[1].start, near[1].end)) <= TAG_M:
            found.append(printed(d, near[0], doubts=[LOOSE]))
        else:
            lost("door_lost", f"The plan prints a tag for door {d['mark']} and no door was found by it. Where is it?", d, TAG_M)
    times = Counter(x for d in found for x in dict.fromkeys(d.get("by_schedule", ())))
    shared: dict[str, list[str]] = {x: [] for x, n in times.items() if n > 1}          # one cause on many doors is one question, also when an answer takes a door out
    for d in found:
        if (st, d["id"]) in h.without:
            continue                                          # said by whoever took it out: `answers.work`
        wall, name = wall_of(d), f"{'Outside door' if d.get('outside') else 'Door'} {d['mark'] or 'with no tag'}"
        gone = "outside_door_lost" if d.get("outside") or (wall and m.walls[wall].external) else "inside_door_lost"
        if wall is None:
            lost(gone, f"{name} stands on the plan in {'what you said is no wall' if (st, d.get('wall')) in h.without else 'a wall that could not be held'}, so it is not counted.", d)
            continue
        sizes = [x for x in (d["hole_w"], d["leaf_w"]) if x]
        kind = "door" if d["kind"] == "door" else "way"
        cause = [x for x in d["doubts"] if x in shared and x in d.get("by_schedule", ())]
        kind, why = _not_sure(d, kind, cause, sizes, not m.walls[wall].external)
        asked = [h.question(x, st) for x in (*why, *(text("schedule", x) for x in cause))]

        def value(pair, q=asked[0] if asked else none.question) -> Value:
            return none if pair is None or pair[0] is None else Value(pair[0], Basis(pair[1]), q if pair[1] == "assumed" else None)
        width, w = value(d["hole_w"]), m.walls[wall]
        start = g.dot(g.sub(tuple(d["at"]), w.start), g.sub(w.end, w.start)) / w.length - (width.number or 0) / 2
        fits = max(0.0, min(w.length - (width.number or 0), start))                  # moved up to 150 mm to stay in its wall
        door = OpeningIn(
            wall, d["kind"], Value(fits if abs(fits - start) <= 0.15 else start, *((Basis.ASSUMED, asked[0]) if LOOSE in d["doubts"] else (Basis.SCALED,))),
            Value(0.0, Basis.ASSUMED, none.question), width, value(d["hole_h"]), Source(r.sheet, r.page, d.get("source") or "place from the plan; size from the door schedule by its tag"),
            mark=d["mark"], leaf=d["leaf"], leaf_size=LeafSize(value(d["leaf_w"]), value(d.get("leaf_h"))) if d["leaf_w"] else None, fire=d.get("fire") or "not said", status_question=status)
        got = _added(h, r, d, door)
        if not got.accepted and got.rule == "opening-in-height":                     # the heights given and the door do not fit: neither is dropped
            got, (kind, why) = m.add_opening(replace(door, height=none)), _not_sure(d, kind, cause, sizes, False, TOO_TALL)
        held = h.answer(got, st, d["id"])
        if held is None:
            lost(gone, f"{name} was found and could not be held, so it is not counted: {got.message}", d)
            continue
        _noted(h, st, kind, held, why, d["doubts"] and not cause)
        for x in cause:
            shared[x] += held, *pl.doorway(m, m.openings[held])
        if d["hole_w"] is None or any(x[0] is None for x in sizes):
            h.note(st, "no_width", about=(held, *pl.doorway(m, m.openings[held])))
    for x, about in shared.items():
        if about:
            h.note(st, "schedule", x, about=about)
    for d in doors.get("not_held", ()):
        lost("inside_door_lost", f"Door {d['mark'] or 'with no tag'} was found and could not be held, so it is not counted: {d.get('message') or d.get('rule')}", d)
    for d in doors["outside"]:                                # a break with no tag and no swing is a window: "not measured" says windows are not read
        if not d.get("mark") and doors.get("places", {}).get(d["id"], {}).get("leaves"):
            lost("outside_door_lost", "What may be a door's swing is drawn at an outside wall, with no door tag by it. Is there an outside door? It is not counted.", d)
    for i, what in doors.get("said", {}).items():             # what the AI saw in an inside wall that is no inside door
        if what == "lift door":
            lost("lift_door", "", doors.get("places", {}).get(i, {}))
        elif what == "outside door or window":
            lost("door_lost", "What may be an outside door or a window stands in a wall with rooms on both sides. It is not counted. What is it?", doors.get("places", {}).get(i, {}))
    for d in doors.get("loose_swings", ()):                   # the AI says its door is not in the wall code gave it, and no other place has it
        asked = [*(x.at for x in h.doubts if x.storey == st and x.kind.endswith("door_lost") and x.at), *(t["at"] for t in doors.get("loose_tags", ()))]
        if all(math.dist(p, d["at"]) > ASKED_M for p in asked):
            lost("inside_door_lost", "A door's swing is drawn here, and it does not shut in the wall we tried. Is there a door here? It is not counted.", d)
    for mark in (x for x in doors.get("tags_with_no_door", ()) if x not in {d["mark"] for d in doors.get("loose_tags", ())}):       # it has no place on this sheet
        lost("door_lost", f"Another sheet prints a tag for door {mark} and no door was found by it. Where is it?", {})


def _noted(h: Held, st: str, kind: str, held: str, why: Sequence[str], more: bool) -> None:
    """Each question at a door or an open way held. None, and `more` was said of it: its width is as drawn, and no size is printed."""
    if more and not why:
        h.as_drawn.add(held)
    for x in why:
        h.note(st, kind, about=(held, *pl.doorway(h.model, h.model.openings[held])), said=x)


def _added(h: Held, r: Reading, d: dict, door: OpeningIn):
    """A door into the BIM model, with the height a person gave where none was read and it fits (`Held.door_by`)."""
    if given := hs.door_value(h, r.storey, r.seen, d, h.model.walls[door.wall]):
        if (got := h.model.add_opening(replace(door, height=given[0]))).accepted:
            h.door_by[got.id] = given[1]
            return got
    return h.model.add_opening(door)


def _not_sure(d: dict, kind: str, cause: Sequence[str], sizes: Sequence, inside: bool, *more: str) -> tuple[str, list[str]]:
    """The kind of question at a door or an open way, and the words of each: all that is in doubt there but the `cause` it shares with other doors.
    One that may be two doors side by side is one question, which says all of it (W1.495)."""
    if kind == "door" and inside and d["doubts"] == NOT_PRINTED and [x[1] for x in sizes] == ["scaled"]:
        return kind, []
    said = [CHECKS.get(x, x) for x in d["doubts"] if x not in cause and x != d.get("two_doors")]
    if two := d.get("two_doors"):
        return "two_doors", [text("two_doors", "; ".join((two[0].upper() + two[1:], *said, *more)))]
    if not d["doubts"] and any(x[0] is not None and x[1] == "assumed" for x in sizes):
        said = ["its size is our guess"]
    return kind, [text(kind, x) for x in (*said, *more)]


def _lone_doors(h: Held, r: Reading) -> None:
    """The doors drawn where no wall is held (W1.377): an inside one is held by itself and counted, always in question. No room is named by it: nothing of theirs changes."""
    st, who = r.storey, ds.names(r)
    source = Source(r.sheet, r.page, "place and width from its leaf as drawn; no wall held")
    for d in (d for d in r.doors.get("alone", ()) if (st, d["id"]) not in h.without):
        at = tuple(d["at"])
        door = LoneDoorIn(st, tuple(map(tuple, d["shut"])), Value(d["width_m"], Basis.ASSUMED), source, d["leaf"], d["mark"])
        if d["held"]:
            q = h.question(text("lone_door"), st)
            held = h.answer(h.model.add_lone_door(replace(door, width=replace(door.width, question=q))), st, d["id"])
            if held:
                h.note(st, "lone_door", about=(held,))
                continue
        if d.get("faces") and (behind := h.model.openings.get(h.ids.get((st, d["faces"]["id"]), ""))):
            h.note(st, "door_in_front" if behind.kind == "door" else "door_before_way", "A pair of doors" if d["leaf"] == "pair" else "A door", f"{d['faces']['far_m']:.2f}", about=(behind.id,), who=who[d["id"]])
            h.in_front[behind.id, who[d["id"]]] = door
            continue
        said = {"outside door": ("outside_door_lost", "What looks like an outside door is drawn here, and we hold no wall. It is not counted."),
                "screen or shower door": ("screen_door", None), "not a door": None}.get(
                    d["what"], ("inside_door_lost", "What may be a door is drawn here, and we hold no wall it can stand in. Is there a door here? It is not counted."))
        if said is None:
            continue
        kind, words = said
        if kind == "screen_door":
            h.lost(st, kind, at=at)
        elif all(math.dist(x.at, at) > ASKED_M for x in h.doubts if x.storey == st and x.kind.endswith("door_lost") and x.at):
            h.lost(st, kind, words, about=pl.rooms_near(h.model, st, at, NEAR_M), at=at)
    ds.hold(h, st)
