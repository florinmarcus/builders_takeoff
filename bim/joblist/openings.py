"""The windows, outside doors and open ways the openings' step saved, into the BIM model (design: architecture/design/quantities.md, "Windows and outside
doors on the list"). One look a floor, given to both readings: each goes on the outside wall that stands at its place. Nothing found is dropped."""
from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from bim.bimmodel import Basis, LeafSize, OpeningIn, Source, Value
from bim.bimmodel import geometry as g
from bim.joblist import by_eye as eye
from bim.joblist import places as pl
from bim.joblist.doubts import text
from bim.reader.job.door_offer import offset

if TYPE_CHECKING:
    from bim.joblist.held import Held, Reading

OFF_M = 0.05                              # a place this far off a wall's body is still in it
PART_M = 0.10                             # two places that share less along the wall stand beside each other
TAG_FAR_M = 8.0                           # a tag stands no further out from its opening: `opening_tags.OUT_M`
SAME_M = 0.010                            # two printed sizes no further apart are one
NEAR_M, TAG_M = 0.4, 1.2                  # as `held.NEAR_M` and `TAG_M`: the rooms beside a place, and beside a tag
KIND = {"window": "window", "door": "door", "opening": "way"}          # what is held: the kind of its doubts
KNOWN = {"schedule": 0, "assumed": 1, "scaled": 2, "missing": 3}       # how well a size is known, best first


@dataclass(frozen=True)
class Same:
    """What both steps found: by an opening's id, the other step's door; the other doors that are none of ours; and the tags at no opening that step asks about."""
    doors: Mapping[str, dict]
    alone: tuple[dict, ...]
    tags: frozenset[str]


def key(mark: str | None) -> str:
    """A tag without its signs: D-07 is D07."""
    return re.sub(r"[^A-Z0-9]", "", (mark or "").upper())


def who(tag: str | None, at: Iterable[float] | None, more: bool = True) -> str:
    """The id of what the sheet names by a tag alone. `more`: that tag stands at other places too, so its place says which. One tag at one place is
    its tag, as saved answers have it: an answer from before to a tag that stands twice fits neither, and is asked again."""
    return f"tag {tag}" + (" at ({:.2f}, {:.2f})".format(*at) if more and at else "")


def like_ours(tag: str | None, at: Iterable[float] | None) -> str:
    """`who`, for a printed tag that reads as an id of ours, like W1: said apart from the words, where ids are left out. Else the words say who it is."""
    return who(tag, at) if re.search(r"\b[WROH]\d+\b", tag or "") else ""


def pair(r: Reading, doors: Iterable[dict]) -> Same:
    """The openings and the other step's `doors` in outside walls that are one: they share a place, the nearest two first; then a tag that step found at no
    place, and the opening of that name near it."""
    doors = list(doors)
    if r.openings is None:
        return Same({}, tuple(doors), frozenset())
    ours, out = r.openings["openings"], {}
    near = [(off, n, o["id"]) for n, d in enumerate(doors) if not d.get("loose") for o in ours if (off := math.dist(d["at"], o["at"])) < ((d["hole_w"] or [None])[0] or o["width"][0]) / 2 + o["width"][0] / 2 - PART_M]
    tags = [(off, n, o["id"]) for n, d in enumerate(doors) if d.get("loose") for o in ours if o["mark"] and key(o["mark"]) == key(d["mark"]) and (off := math.dist(d["at"], o["at"])) <= TAG_FAR_M]
    for _, n, o in (*sorted(near), *sorted(tags)):
        if n not in out.values() and o not in out:
            out[o] = n
    alone = tuple(d for n, d in enumerate(doors) if n not in out.values())
    return Same({o: doors[n] for o, n in out.items()}, alone, frozenset(key(d["mark"]) for d in alone if d.get("loose")))


def stands(r: Reading, at: tuple[float, float]) -> bool:
    """Whether the step saw something at a place, held or not: it is asked about there, if it is in doubt."""
    return r.openings is not None and any(math.dist(at, o["at"]) < o["drawn_m"] / 2 + PART_M for o in (*r.openings["openings"], *r.openings["not_held"]))


def wall_of(h: Held, r: Reading, x: dict) -> str | None:
    """The outside wall held at its place: the one it was found in if that stands there, else the nearest."""
    def off(i: str) -> float:
        w = h.model.walls[i]
        return g.distance_to_segment(tuple(x["at"]), (w.start, w.end)) - w.thickness / 2
    named = h.ids.get((r.storey, eye.wall_at(r.answers.get("parted", {}), x["wall"], x["at"])))
    walls = [w.id for w in h.model.walls.values() if w.storey == r.storey and w.external and off(w.id) <= OFF_M]
    return named if named in walls else min(walls, key=off, default=None)


def hold(h: Held, r: Reading, none: Value, status: str, same: Same, checks: Mapping[str, str]) -> None:
    """Every opening found into the BIM model, through the validator; what is not held, and what the step asks, into the table of doubts. `same`: what
    the inside doors' step found too; `checks`: that step's words for a doubt, in ours."""
    st, m, x = r.storey, h.model, r.openings
    h.looked.add(st)
    tags: dict[str, str] = {}                                 # a cause that names printed tags, and those tags
    causes: dict[tuple[str, str], list[str]] = {}             # one cause on many openings is one question
    tall: list[str] = []
    for o in x["openings"]:
        door = same.doors.get(o["id"])
        if (st, o["id"]) in h.without or (door and (st, door["id"]) in h.without):
            continue                                          # said by whoever took it out: `answers.work`
        kind, wall = KIND[o["kind"]], wall_of(h, r, o)
        if wall is None:
            _lost(h, st, o, [*o["why"], "the outside wall it stands in could not be held"])
            continue
        why, width, height = _known(o, door)
        if door:
            why += [checks.get(c, c) for c in (door["by_schedule"] if door.get("loose") else door["doubts"])]      # loose: its place is known now, its size is as it was
            if o["kind"] != door["kind"]:
                why.append(f"one of our two looks at the plan calls it {_a(o['kind'])} and the other {_a(door['kind'])}")
            if o["mark"] and door["mark"] and key(o["mark"]) != key(door["mark"]):
                apart = f"{o['mark']} and {door['mark']}"
                why.append(c := f"our two looks read two tags at it: {apart}")
                tags[c] = apart
        if not why and "assumed" in (width[1], height[1]):
            why = ["its size is our guess"]
        why = [c.rstrip("?. ") for c in dict.fromkeys(why)]
        q = h.question(text(kind, why[0]), st) if why else none.question

        def value(pair, q=q) -> Value:
            return none if pair[0] is None else Value(pair[0], Basis(pair[1]), q if pair[1] == "assumed" else None)
        wide, w, mark = value(width), m.walls[wall], o["mark"] or (door["mark"] if door else None)
        start = offset(w.length, g.dot(g.sub(tuple(o["at"]), w.start), g.sub(w.end, w.start)) / w.length, wide.number or 0.0)
        leaf = {"leaf": door["leaf"], "leaf_size": LeafSize(value(door["leaf_w"]), value(door.get("leaf_h") or (None, "missing"))) if door["leaf_w"] else None,
                "fire": door.get("fire") or "not said"} if door and o["kind"] == "door" else {}
        offered = OpeningIn(wall, o["kind"], Value(start, Basis.SCALED), Value(0.0, Basis.ASSUMED, none.question) if o["kind"] == "door" else Value(None, Basis.MISSING, none.question), wide, value(height),
                            Source(r.sheet, r.page, "place from the plan" + ("; width as drawn" if width[1] == "scaled" else "; size from the schedule by its tag")),
                            mark=mark, status_question=status, **leaf)
        got = m.add_opening(offered)
        if not got.accepted and got.rule == "opening-in-height":                     # the heights given and the opening do not fit: neither is dropped
            got, why = m.add_opening(replace(offered, height=none)), [*why, "it is taller than the height given for its wall, so its size comes off no wall"]
            if got.accepted:
                h.printed[got.id] = offered.height
        held = h.answer(got, st, o["id"])
        if held is None:
            _lost(h, st, o, [*o["why"], got.message])
            continue
        if door:
            h.ids[st, door["id"]] = held                      # last: the name the other step's door had stays its lasting one
        else:
            h.once.add(held)
        h.outside[held] = tuple(o["at"])
        for c in why:
            causes.setdefault((kind, c), []).append(held)
        if m.openings[held].height.number is None and held not in h.printed:
            tall.append(held)
    for (kind, c), ids in causes.items():
        h.note(st, kind, c, about=[*ids, *(room for i in ids for room in pl.doorway(m, m.openings[i]))], who=tags.get(c, ""))
    if tall:
        h.note(st, "no_height", f"{len(tall)} window(s), outside door(s) or open way(s) of the {st} ({', '.join(called(h, i) for i in tall)})", about=[*tall, *(room for i in tall for room in pl.doorway(m, m.openings[i]))])
    for o in x["not_held"]:
        _lost(h, st, o, o["why"] or [o["message"]])
    for t in x["loose_tags"]:
        if key(t["mark"]) not in same.tags:                        # that step holds it at its wall, and asks where it is
            n = len(t["prints"])
            size = " x ".join(f"{v * 1000:.0f}" for v in (t["width"][0], t["height"][0]) if v is not None)
            h.lost(st, "opening_lost", f"The plan prints the tag {t['mark']}{f' at {n} places' if n > 1 else ''}, and no opening was found by it, so {'they are' if n > 1 else 'it is'} not counted"
                   + (f" ({size} mm in the schedule)" if size else "") + (", beside the one of that name we hold" if t.get("again") else "") + f": {_words(t['why'])}.", about=pl.rooms_near(m, st, t["at"], TAG_M), at=tuple(t["at"]), who=who(t["mark"], t["at"]))
    beside = x.get("tags_beside_the_plan", ())
    if x["storey_questions"]:
        h.note(st, "openings_asked", f"About the windows and outside doors of the {st}: {'; '.join(x['storey_questions'])}" + (f" Printed beside the plan: {', '.join(beside)}." if beside else ""))
    for c in x.get("job_questions", ()):
        h.note(st, "openings_asked", c[0].upper() + c[1:])
    if x.get("roof_lights"):
        h.roof_lights[st] = tuple(x["roof_lights"])


def _known(o: dict, door: dict | None) -> tuple[list[str], list, list]:
    """Its doubts, width and height: each side from the step that knows it better, this one where they are as good."""
    why, sides = list(o["why"]), []
    for ours, theirs, name in ((o["width"], door and door["hole_w"], "wide"), (o["height"], door and door["hole_h"], "high")):
        if not theirs or theirs[0] is None:
            sides.append(ours)
            continue
        sides.append(theirs if KNOWN[theirs[1]] < KNOWN[ours[1]] else ours)
        if "schedule" == ours[1] == theirs[1] and abs(ours[0] - theirs[0]) > SAME_M:
            why.append(f"our two looks read two printed sizes: {ours[0] * 1000:.0f} and {theirs[0] * 1000:.0f} mm {name}")
    return why, *sides


def _a(kind: str) -> str:
    return {"window": "a window", "door": "a door"}.get(kind, "an open way")


def called(h: Held, i: str) -> str:
    """An opening by its tag; none: by the place the one look gives it, the same in both readings."""
    return h.model.openings[i].mark or "no tag, at ({:.1f}, {:.1f})".format(*(h.outside.get(i) or pl.middle(h.model, h.model.openings[i])))


def _words(why: Iterable[str]) -> str:
    return "; ".join(dict.fromkeys(c.rstrip("?. ") for c in why))


def _lost(h: Held, st: str, o: dict, why: Iterable[str]) -> None:
    """Found, and not held: the rooms beside it may lose wall to it, and skirting where it is not known to be a window."""
    door = o["what"] in ("outside door", "garage door")
    name = {"wall and opening": "An opening", "cannot tell": "Something that may be an opening"}.get(o["what"], o["what"][0].upper() + o["what"][1:])
    h.lost(st, "outside_door_lost" if door else "window_lost" if o["what"] == "window" else "opening_lost", f"{name}, {o['mark'] or 'with no tag'}, was found and could not be held, so it is not counted: {_words(why)}.",
           about=pl.rooms_near(h.model, st, o["at"], NEAR_M), at=tuple(o["at"]), who=o["id"])


__all__ = ["Same", "called", "hold", "key", "like_ours", "pair", "wall_of", "who"]
