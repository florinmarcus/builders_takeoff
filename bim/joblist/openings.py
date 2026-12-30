"""The windows the openings' step saved, into the BIM model (design: architecture/design/quantities.md, "Windows on the list"). One look a floor, given to
both readings: each window goes on the outside wall that stands at its place. No answer takes one off, and nothing found is dropped."""
from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import TYPE_CHECKING

from bim.bimmodel import Basis, OpeningIn, Source, Value
from bim.bimmodel import geometry as g
from bim.joblist import by_eye as eye
from bim.joblist import places as pl
from bim.joblist.doubts import KINDS, OUTSIDE_GROSS, OUTSIDE_NET, Doubt, text
from bim.reader.job.door_offer import offset

if TYPE_CHECKING:
    from bim.joblist.held import Held, Reading

OFF_M = 0.05                              # a place this far off a wall's body is still in it
NEAR_M, TAG_M = 0.4, 1.2                  # as `held.NEAR_M` and `TAG_M`: the rooms beside a place, and beside a tag
DOORS = ("outside door", "garage door", "open way")        # not this piece's: counted on the "not measured" page

BESIDE = "tags printed beside the plan stand at no opening of it: are they of this storey?"
# What the step asks of a storey that says nothing against an outside door held: the list counts those from the doors' step, each with its own tag, size and doubts.
# Told by the words, as saved files hold nothing else; any other words may hide a door, and reach the doors too.
NOT_OF_DOORS = (BESIDE, "no schedule prints the sizes of the windows and outside doors", "the plan prints no tag for any window or outside door")


def key(mark: str | None) -> str:
    """A tag without its signs: D-07 is D07."""
    return re.sub(r"[^A-Z0-9]", "", (mark or "").upper())


def hold(h: Held, r: Reading, none: Value, status: str) -> None:
    """Every window found into the BIM model, through the validator; what is not held, and what the step asks, into the table of doubts."""
    st, m, x = r.storey, h.model, r.openings
    h.looked.add(st)
    tall: list[str] = []
    for o in (o for o in x["openings"] if o["kind"] == "window"):
        wall = _wall(h, r, o)
        if wall is None:
            _lost(h, st, o, [*o["why"], "the outside wall it stands in could not be held"])
            continue
        why = [c.rstrip("?. ") for c in dict.fromkeys(o["why"] or (["its size is our guess"] if "assumed" in (o["width"][1], o["height"][1]) else []))]
        q = h.question(text("window", why[0]), st) if why else none.question

        def value(pair, q=q) -> Value:
            return none if pair[0] is None else Value(pair[0], Basis(pair[1]), q if pair[1] == "assumed" else None)
        wide, w = value(o["width"]), m.walls[wall]
        start = offset(w.length, g.dot(g.sub(tuple(o["at"]), w.start), g.sub(w.end, w.start)) / w.length, wide.number or 0.0)
        high = value(o["height"])
        got = _offer(h, r, o, wall, start, wide, high, none, status)
        if not got.accepted and got.rule == "opening-in-height":                     # the heights given and the window do not fit: neither is dropped
            got, why = _offer(h, r, o, wall, start, wide, none, none, status), [*why, "it is taller than the height given for its wall, so its size comes off no wall"]
            if got.accepted:
                h.printed[got.id] = high
        held = h.answer(got, st, f"window {o['id']}")
        if held is None:
            _lost(h, st, o, [*o["why"], got.message])
            continue
        h.windows[held] = tuple(o["at"])
        for c in why:                                         # a place a window: which others share the cause may differ between the readings, and with an answer
            h.note(st, "window", c, about=with_rooms(h, held), who=c)            # `who`: its words name printed tags, and W1 looks like an id of ours
        if high.number is None:
            tall.append(held)
    if tall:
        h.note(st, "no_height", f"{len(tall)} window(s) of the {st} ({', '.join(called(h, i) for i in tall)})", about=[x for i in tall for x in with_rooms(h, i)], who="no height")
    for o in (o for o in x["not_held"] if o["what"] not in DOORS):
        _lost(h, st, o, o["why"] or [o["message"]])
    if n := sum(o["what"] in DOORS for o in (*x["openings"], *x["not_held"])):
        h.other_openings[st] = n
    _asked(h, r)
    _left_in(h, r)


def _offer(h: Held, r: Reading, o: dict, wall: str, start: float, wide: Value, high: Value, none: Value, status: str):
    how = "place from the plan" + ("; width as drawn" if o["width"][1] == "scaled" else "; size from the schedule by its tag")
    return h.model.add_opening(OpeningIn(wall, "window", Value(start, Basis.SCALED), Value(None, Basis.MISSING, none.question), wide, high, Source(r.sheet, r.page, how), mark=o["mark"], status_question=status))


def _asked(h: Held, r: Reading) -> None:
    """The tags at no opening, but for those the doors' step has; the questions of the storey and of the job; the roof lights."""
    st, x = r.storey, r.openings
    doors = {key(d.get("mark")) for d in (*r.doors["doors"], *r.doors["outside"], *r.doors.get("loose_tags", ()), *r.doors.get("not_held", ()), *(d for d in r.doors.get("alone", ()) if (st, d["id"]) in h.ids))} | {key(x.tag) for x in h.taken if x.storey == st}
    for t in (t for t in x["loose_tags"] if key(t["mark"]) not in doors):
        n = len(t["prints"])
        size = " x ".join(f"{v * 1000:.0f}" for v in (t["width"][0], t["height"][0]) if v is not None)
        h.lost(st, "opening_lost", f"The plan prints the tag {t['mark']}{f' at {n} places' if n > 1 else ''}, and no opening was found by it, so {'they are' if n > 1 else 'it is'} not counted"
               + (f" ({size} mm in the schedule)" if size else "") + (", beside the one of that name we hold" if t.get("again") else "") + f": {_words(t['why'])}.",
               about=pl.rooms_near(h.model, st, t["at"], TAG_M), at=tuple(t["at"]), who="tag {} at {:.2f};{:.2f}".format(t["mark"], *t["at"]))
    beside = x.get("tags_beside_the_plan", ())
    for kind, of in (("windows_asked", [c for c in x["storey_questions"] if c in NOT_OF_DOORS]), ("openings_asked", [c for c in x["storey_questions"] if c not in NOT_OF_DOORS])):
        if of:
            h.note(st, kind, f"About the windows and outside doors of the {st}: {'; '.join(of)}" + (f" Printed beside the plan: {', '.join(beside)}." if beside and BESIDE in of else ""), who="storey")
    for c in x.get("job_questions", ()):
        h.note(st, "openings_asked", c[0].upper() + c[1:], who=c)
    if x.get("roof_lights"):
        h.roof_lights[st] = tuple(x["roof_lights"])


def _left_in(h: Held, r: Reading) -> None:
    """The outside doors and open ways that look found, and the gaps nobody named, where the list holds no opening: nothing comes off for them, and it is said once a storey.
    One of the look's is one we hold where the two places lie in one hole's width, or by its tag where ours stands at a guessed place: one tag may be the type of two doors."""
    st, m, x = r.storey, h.model, r.openings
    def one_hole(p: Sequence[float], q: Sequence[float], *wide: float | None) -> bool:
        return math.dist(p, q) <= max((NEAR_M, *((w or 0.0) / 2 for w in wide)))
    here = {o.id: o for o in m.openings.values() if o.storey == st and m.walls[o.wall].external}
    free = {i: o for i, o in here.items() if o.kind != "window"}
    asked = [*(d.at for d in h.doubts if d.storey == st and d.at and OUTSIDE_NET in KINDS[d.kind].adds and OUTSIDE_GROSS not in KINDS[d.kind].adds), *(t.at for t in h.taken if t.storey == st)]      # told already (a lost wall tells of no opening), or taken out by an answer
    found = [o for o in (*x["openings"], *x["not_held"]) if o["what"] in DOORS]
    for same in (lambda o, y: one_hole(o["at"], pl.middle(m, y), o["drawn_m"], y.width.number), lambda o, y: y.offset.basis is Basis.ASSUMED and key(o["mark"]) == key(y.mark) != ""):
        for o in tuple(found):
            if (i := next((i for i, y in free.items() if same(o, y)), None)) is not None:
                del free[i]
                found.remove(o)
    left = [(o["at"], f"{'an' if o['what'][0] in 'aeiou' else 'a'} {o['what']}, {o['mark'] or 'with no tag'}", o["why"]) for o in found if not any(one_hole(o["at"], p, o["drawn_m"]) for p in asked)]
    for d in (d for d in r.doors["outside"] if not d.get("mark") and not r.doors.get("places", {}).get(d["id"], {}).get("leaves")):
        if not any(one_hole(d["at"], o["at"], o["drawn_m"]) for o in (*x["openings"], *x["not_held"])) and not any(one_hole(d["at"], pl.middle(m, y), y.width.number) for y in here.values()) and not any(one_hole(d["at"], p) for p in asked):
            left.append((d["at"], "a gap with no tag and no swing", ()))
    if left:
        h.note(st, "outside_left_in", st, "; ".join(f"{says} at ({at[0]:.1f}, {at[1]:.1f})" + (f" ({_words(why)})" if why else "") for at, says, why in left), "it" if len(left) == 1 else "them", who="left in")


def called(h: Held, i: str) -> str:
    """A window by its tag; none: by the place the one look gives it, the same in both readings."""
    return h.model.openings[i].mark or "no tag, at ({:.1f}, {:.1f})".format(*h.windows[i])


def _wall(h: Held, r: Reading, o: dict) -> str | None:
    """The outside wall held at its place: the one it was found in if that stands there, else the nearest."""
    def off(i: str) -> float:
        w = h.model.walls[i]
        return g.distance_to_segment(tuple(o["at"]), (w.start, w.end)) - w.thickness / 2
    return nearest({w.id: off(w.id) for w in h.model.walls.values() if w.storey == r.storey and w.external}, h.ids.get((r.storey, eye.wall_at(r.answers.get("parted", {}), o["wall"], o["at"]))))


def nearest(off: Mapping[str, float], named: str | None) -> str | None:
    """The outside wall at a window's place, of those this far off it: the one it was found in if that stands there, else the nearest."""
    walls = [i for i, far in off.items() if far <= OFF_M]
    return named if named in walls else min(walls, key=off.__getitem__, default=None)


def with_rooms(h: Held, i: str) -> tuple[str, ...]:
    return i, *pl.doorway(h.model, h.model.openings[i])


def names(h: Held) -> dict[tuple[str, str], str]:
    """The windows held, by (storey, name): the name is the one look's own, so it is the same in both readings and in every run."""
    return {k: i for k, i in h.ids.items() if i in h.windows}


def pair_windows(a: Held, b: Held) -> dict[str, str]:
    """The second reading's windows: the first's of the same name."""
    ours = names(a)
    return {i: ours[k] for k, i in names(b).items() if k in ours}


def windows_apart(a: Held, b: Held) -> None:
    """One window, one place, where the two readings do not both hold it: asked about in the first reading's table alone, as held there and not in the second,
    or as lost there. And a loose tag is not asked about in one reading where the other holds, and so asks about, the door of that tag, or held it until an answer took it out."""
    mine, second = names(a), names(b)
    for k in (k for k in mine if k not in second):
        a.note(k[0], "window", "our second reading could not hold it in its walls", about=with_rooms(a, mine[k]), who="second")
    by_id = {i: k for k, i in second.items()}

    def said_already(d: Doubt) -> bool:
        return (d.kind == "window_lost" and (d.storey, d.who) in mine) or (d.kind == "window" and any(i in by_id and by_id[i] not in mine for i in d.about))
    b.doubts = [d for d in b.doubts if not said_already(d)]
    for h, other in ((a, b), (b, a)):
        held = (*(o for o in other.model.openings.values() if o.kind == "door"), *other.model.lone_doors.values())
        doors = {(st, f"tag {key(tag)}") for st, tag in (*((o.storey, o.mark) for o in held), *((x.storey, x.tag) for x in other.taken)) if tag}
        h.doubts = [d for d in h.doubts if d.kind != "opening_lost" or not d.who.startswith("tag ") or (d.storey, f"tag {key(d.who[4:].rsplit(' at ', 1)[0])}") not in doors]


def _words(why: Iterable[str]) -> str:
    return "; ".join(dict.fromkeys(c.rstrip("?. ") for c in why))


def _lost(h: Held, st: str, o: dict, why: Iterable[str]) -> None:
    """Found, and not held: the rooms beside it may lose wall to it, and skirting where it is not known to be a window."""
    name = {"wall and opening": "An opening", "cannot tell": "Something that may be an opening"}.get(o["what"], o["what"][0].upper() + o["what"][1:])
    h.lost(st, "window_lost" if o["what"] == "window" else "opening_lost", f"{name}, {o['mark'] or 'with no tag'}, was found and could not be held, so it is not counted: {_words(why)}.",
           about=pl.rooms_near(h.model, st, o["at"], NEAR_M), at=tuple(o["at"]), who=f"window {o['id']}")


__all__ = ["called", "hold", "key", "names", "nearest", "pair_windows", "windows_apart"]
