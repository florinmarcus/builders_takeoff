"""The held house and its finished draft as the one thing the BIM model viewer reads (design: architecture/design/viewer.md). Plain data out of what is there:
no file, no drawing, no clock. It works out no quantity and changes nothing: each number of the draft is copied, and each outline is the BIM model's own."""

from __future__ import annotations

import math
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import combinations

from bim.bimmodel import Basis, LoneDoor, Opening, Room, Wall
from bim.bimmodel import geometry as g
from bim.draft import takeoff as dr
from bim.draft.causes import key, short, together
from bim.joblist import doubts as db
from bim.joblist import lines as li
from bim.joblist import places as pl
from bim.joblist.answers import Work
from bim.joblist.held import SCRAP_M2, Held
from bim.joblist.not_counted import not_counted
from bim.joblist.scope import NOT_HOME, NOT_YOURS, STAYS
from bim.joblist.wall_types import WORDS
from bim.viewer import states, words

CONTRACT = "1.2"
COUNTED, NOT_COUNTED, THROWN_OUT = "counted", "not counted", "thrown out"
WORST = (dr.IN_DOUBT, dr.WAITS, dr.BY_EYE, dr.SAID, dr.NO_DOUBT)  # the draft's own five words, the one to look at first
OF_WALLS = (*db.ANY_WALL, *li.PARTED.values())
OF_OPENINGS = (*db.DOORS, db.WINDOW)
KINDS = {"window": db.WINDOW, "outside door": li.OUTSIDE_DOOR, "inside door": li.INSIDE_DOOR}
MANY = 3                                  # what every one of so many things of a kind on a floor is asked about is asked about that floor
NO_GAPS = "Not worked out yet."
NOT_THERE = (
    (
        "What our checks threw out, but for rooms",
        "We keep only a sentence on each yet, and not where it stood. So what you see is not all that was read.",
    ),
)
NO_LINE = "No line of the draft counts it."
SCREEN = "It is glass and no wall for us: it is in no length of walls, and the skirting beside it leaves it out."
NO_OUTLINE = "Its name was read, and no line round it, so it has no area."
ASIDE = {NOT_YOURS: "You said that it is not your work.", NOT_HOME: "You said that it is not of this home.", STAYS: "You said that it stays as it is."}


@dataclass(frozen=True)
class Floor:
    """One floor of the job, lowest first. `why_not`: why it is not measured; empty: it is.
    `drawing`: its picture and the box that lies in, metres; None: there is none."""

    name: str
    why_not: str = ""
    drawing: Mapping | None = None


@dataclass(frozen=True)
class About:
    """What the run says of itself. `number`: which making of the draft this is; `at`: when."""

    made_by: str
    job: str
    run: str
    number: int
    at: str


def scene(about: About, floors: Sequence[Floor], works: Sequence[Work], d: dr.Draft) -> dict:
    """All that the viewer shows. `works`: the parts of the list, as the draft was made from them."""
    held = {st: w.both[0] for w in works for st in w.both[0].model.storeys}
    ids = {f.name: f"f{n}" for n, f in enumerate(floors)}
    house = _House(held, ids, d)
    things = [x for st in ids if st in held for x in house.things(st)]
    whole = _told_once(things, house.state)
    lines = house.lines()
    of = sorted((x for x in d.lines if x.is_total and x.line.item == li.FLOOR), key=lambda x: not x.line.is_finish)
    totals = {x.line.storey: x.ref for x in of}               # that of a new finish only where the floor has no other
    return {
        "contract": CONTRACT,
        "made_by": about.made_by,
        "job": about.job,
        "run": about.run,
        "edition": {"number": about.number, "at": about.at},
        "floors": [
            {
                "id": ids[f.name],
                "name": f.name,
                "order": n,
                "main_line": totals.get(f.name),
                "measured": f.name in held,
                "why_not": None if f.name in held else f.why_not or "No reason is known.",
                "drawing": dict(f.drawing) if f.drawing else None,
                **_over(held, floors, n),
            }
            for n, f in enumerate(floors)
        ],
        "things": things,
        "questions": [
            *({"id": c.name, "text": c.text, "answer": None, "whole": whole.get(c.name, [])} for c in d.causes),
            *({"id": r.name, "text": r.about, "answer": r.said, "whole": whole.get(r.name, [])} for r in d.replies),
        ],
        "gaps": None,
        "why_no_gaps": NO_GAPS,
        "lines": lines,
        "changed": [] if about.number == 1 else None,
        "not_measured": [
            *({"what": f"{x.name}{f', {x.storey}' if x.storey else ''}", "why": " ".join((*([x.why] if x.why else []), *x.words))} for x in d.not_measured),
            *({"what": what, "why": why} for what, why in NOT_THERE),
        ],
    }


def _told_once(things: Sequence[dict], state: Mapping[str, Callable[[Collection[str]], str | None]]) -> dict[str, list[dict]]:
    """Each question that stands on a whole floor, with the kinds of thing there that it is about; and takes it off the doubts of the single things.
    One stands on all of a kind where it names none of them, or says the very same of every one that is counted, of `MANY` or more; what it says goes
    along. Where any of them has a case of its own, each keeps its line. `state`: how sure a thing is without
    the questions that went to its floor; where it is in doubt by those alone, `floor_only` says it. `sure` stays."""
    of: dict[tuple[str, str], list[dict]] = {}
    for x in things:
        of.setdefault((x["floor"], x["kind"]), []).append(x)
    out: dict[str, list[dict]] = {}
    for (floor, kind), its in of.items():
        each = [{a["question"]: a["text"] for a in x["doubts"]} for x in its if x["held"] == COUNTED]
        every = dict(set.intersection(*(set(a.items()) for a in each))) if len(each) >= MANY else {}
        for x in (x for x in its if x["held"] == COUNTED):
            x["doubts"] = [a for a in x["doubts"] if a["question"] not in every]
            x["floor_only"] = x["sure"] == _low(dr.IN_DOUBT) != _low(state[x["id"]](every) or "")
        for q in dict.fromkeys(q for x in its for q in x["questions"] if q not in {a["question"] for a in x["doubts"]}):
            out.setdefault(q, []).append({"floor": floor, "kind": kind, "text": every.get(q)})
    return out


def _over(held: Mapping[str, Held], floors: Sequence[Floor], n: int) -> dict:
    """How a floor lies over the one below it: what to add to a place on it to stand on the same place there."""
    if n == 0:
        return {"over": None, "why_beside": None}
    here, low = floors[n].name, floors[n - 1].name
    if here not in held or low not in held:
        return {"over": None, "why_beside": f"The {low if here in held else here} is not measured."}
    move = pl.shift_down(held[here].model, here, low)
    return {"over": _mm(move) if move else None, "why_beside": None if move else f"Too few corners of its outside walls stand over those of the {low}."}


def _mm(p: Iterable[float]) -> list[float]:
    return [round(v, 3) + 0.0 for v in p]


class _House:
    """The floors held, with what the draft says of each thing in them."""

    def __init__(self, held: Mapping[str, Held], floors: Mapping[str, str], d: dr.Draft) -> None:
        self.held, self.floors, self.d = held, floors, d
        self.own = [x for x in d.lines if not x.is_total]
        self.states = states.States(held, d)
        self.asked = {key(y): c.name for c in d.causes for y in c.doubts}
        self.told = {y: r.name for r in d.replies for y in r.doubts}
        self.state: dict[str, Callable[[Collection[str]], str | None]] = {}          # by its name in the file: how sure a thing is without some questions
        self.order = {n: i for i, n in enumerate((*(c.name for c in d.causes), *(r.name for r in d.replies)))}

    def _of_the_floor(self, st: str, items: Sequence[str]) -> set[str]:
        """The questions about a whole floor, which name nothing held: each thing that they may be about names them, or the page could not show where."""
        m = self.held[st].model
        all_ = ((name, d) for of in (self.d.causes, self.d.replies) for c in of for name, d in ((c.name, d) for d in c.doubts))
        return {
            name
            for name, d in all_
            if d.storey == st
            and not any(i in t for i in d.about for t in (m.rooms, m.walls, m.openings, m.lone_doors, m.holes, m.ceiling_holes))
            and {*(k := db.KINDS[d.kind]).changes, *k.adds, *k.named_on} & set(items)
        }

    # ---- the lines of the draft ---------------------------------------------------------------------------------------------------------------

    def lines(self) -> list[dict]:
        return [self._line(x) for x in self.d.lines]

    def _line(self, x: dr.DraftLine) -> dict:
        item, _, text = x.description.partition(": ")
        of = self._of_total(x) if x.is_total else self._things_of(x)
        sheets = f" From {'; '.join(x.sheets)}." if x.sheets else ""
        old = "".join(f" Of it, {what}: {n:.2f} {x.line.unit}, by {sheet}." for what, n, sheet in x.of_it)
        return {
            "id": x.ref,
            "floor": self.floors.get(x.line.storey),
            "item": item,
            "text": text,
            "of": self._id(x.line.storey, x.line.room) if x.line.room and not x.is_total else None,
            "number": x.line.quantity,
            "unit": x.line.unit,
            "how": f"{x.how}{sheets}{old}",
            "sure": _low(x.state),
            "things": of,
            "no_place": None if of else "It is made of no one thing that we hold.",
        }

    def _things_of(self, x: dr.DraftLine) -> list[str]:
        return list(dict.fromkeys(i for e in x.line.elements if (i := self._id(x.line.storey, e))))

    def _of_total(self, x: dr.DraftLine) -> list[str]:
        """Those of the lines it adds up. One of new walls has no wall that a person said is none of them, and none of a floor that it lacks."""
        item = db.PART_OF.get(x.line.item, x.line.item)
        less = () if item == x.line.item else WORDS
        here = [y for y in self.own if x.line.storey in (y.line.storey, li.HOUSE) and y.line.storey not in x.line.without]
        parts = [y for y in here if (y.line.item, y.line.is_finish) == (item, x.line.is_finish) and not y.line.apart and y.line.made not in less]
        return list(dict.fromkeys(i for y in parts for i in self._things_of(y)))

    def _id(self, storey: str, i: str) -> str | None:
        """The name in the file of a thing held. Two parts of the list may each have an R1, and the floor tells them apart;
        a line may name a hole of the floor above."""
        if storey not in self.held:
            return None
        m = self.held[storey].model
        x = next((of[i] for of in (m.rooms, m.walls, m.openings, m.lone_doors, m.holes) if i in of), None)
        st = m.rooms[m.ceiling_holes[i].room].storey if i in m.ceiling_holes else x.storey if x else None
        return f"{self.floors[st]}-{i}" if st else None

    # ---- what the draft says of a thing ---------------------------------------------------------------------------------------------------------

    def _lines_of(self, st: str, i: str, items: Sequence[str] | None) -> list[tuple[dr.DraftLine, tuple[db.Doubt, ...]]]:
        """The lines that count this thing, each with the doubts that reach it there. `items` None: a room, whose lines are its own, with every doubt on them.
        A line of many walls or doors: a doubt that names others of them, and not this one, is not about it."""
        on = self.held[st].model
        alike = on.walls if i in on.walls else {**on.openings, **on.lone_doors}
        out = []
        for x in (x for x in self.own if x.line.storey == st):
            if items is None and x.line.room == i:
                out.append((x, x.line.doubts))
            elif items is not None and x.line.item in items and i in x.line.elements:
                peers = {e for e in x.line.elements if e in alike}
                out.append((x, tuple(d for d in x.line.doubts if i in d.about or not peers & set(d.about))))
        return out

    def _said(self, st: str, i: str, its: Sequence[tuple[dr.DraftLine, tuple[db.Doubt, ...]]], basis: Basis | None = None, items: Sequence[str] = ()) -> dict:
        """How sure we are of a thing that is counted, by its worst line, and the questions about it. `basis`: of one that has no line of its own.
        `items`: what it is measured as; the questions about all of the floor that bear on them are about it too, and make it no less sure."""
        here = [d for d in self.held[st].doubts if i in d.about]

        def state(moved: Collection[str] = ()) -> str | None:
            """`moved`: questions that stand on the floor, and are left aside here."""

            def left(of: Iterable[db.Doubt]) -> tuple[db.Doubt, ...]:
                return tuple(d for d in of if self._asks(d) not in moved)

            states = [replace(x, line=replace(x.line, doubts=left(of), own=())).state for x, of in its]
            if not its and basis:
                states = [
                    dr.IN_DOUBT
                    if basis is Basis.ASSUMED or any(not d.settled and db.KINDS[d.kind].guess for d in left(here))
                    else {Basis.BY_EYE: dr.BY_EYE, Basis.SAID: dr.SAID}.get(basis, dr.NO_DOUBT)
                ]
            return min(states, key=WORST.index) if states else None

        self.state[f"{self.floors[st]}-{i}"] = state
        sure = state()
        return {"sure": _low(sure) if sure else None, **self._about((*(d for _, of in its for d in of), *here), self._of_the_floor(st, items))}

    def _asks(self, d: db.Doubt) -> str | None:
        return self.told.get(d) or self.asked.get(key(d))

    def _is_used(self, st: str, i: str) -> bool:
        """Whether any line of the draft has it: an open way is no item of its own, and comes off the walls."""
        m = self.held[st].model
        return any(i in x.line.elements for x in self.own if x.line.storey in self.held and self.held[x.line.storey].model is m)

    # ---- the things -----------------------------------------------------------------------------------------------------------------------------

    def things(self, st: str) -> list[dict]:
        h, m = self.held[st], self.held[st].model
        return [
            *(self._room(h, r) for r in m.rooms.values() if r.storey == st),
            *(self._wall(h, w) for w in m.walls.values() if w.storey == st),
            *(self._opening(h, o) for o in m.openings.values() if o.storey == st),
            *(self._lone(x) for x in m.lone_doors.values() if x.storey == st),
            *self._holes(h, st),
            *self._not_held(h, st),
            *self._screens(h, st),
        ]

    def _thing(self, st: str, i: str, kind: str, *parts: Mapping[str, object]) -> dict:
        """Everything a thing has, null where nothing is known. `parts`: what is known of it, and where two speak of the same field the later one counts:
        so a thing that is not counted keeps nothing of how sure we would be."""
        return {
            "id": f"{self.floors[st]}-{i}",
            "floor": self.floors[st],
            "kind": kind,
            "name": None,
            "use": None,
            "held": COUNTED,
            "sure": None,
            "outline": None,
            "at": None,
            "no_place": None,
            "foot": None,
            "top": None,
            "sizes": [],
            "first_seen": None,
            "why": None,
            "questions": [],
            "doubts": [],
            "floor_only": False,
            **{k: v for part in parts for k, v in part.items()},
        }

    def _room(self, h: Held, r: Room) -> dict:
        st, its = r.storey, self._lines_of(r.storey, r.id, None)
        names = [h.names[r.id]] if r.id in h.names else list(r.names)
        of = {
            "name": " + ".join(names) or None,
            "foot": words.level(0, "the floor"),
            **self._said(st, r.id, its, items=db.ROOM),
            **_place([_ring(loop) for loop in r.points], r.label_at[0] if r.label_at else None),
            "use": words.use(names),
            "main_line": next((x.ref for x, _ in its if x.line.item == li.FLOOR), None),
        }
        if r.ceiling in ("flat", "not said") and words.is_known(r.height):
            of["top"] = words.level(r.height.number, words.height_from(h, r.id, r.height))
        if its:
            return self._thing(st, r.id, "room", of)
        area = words.size("area, not in the draft", r.outline_area, "m2", words.FROM[r.outline_basis])
        why = (
            next((ASIDE[x.reason] for x in self.d.aside if x.line.storey == st and x.line.room == r.id), "")
            or h.no_floor.get(r.id)
            or (NO_OUTLINE if r.outline_area is None else f"It is smaller than {SCRAP_M2:g} m2." if r.outline_area < SCRAP_M2 else NO_LINE)
        )
        return self._thing(st, r.id, "room" if h.is_listed(r.id) else "space", of, {"held": NOT_COUNTED, "sure": None, "sizes": [area], "why": why})

    def _wall(self, h: Held, w: Wall) -> dict:
        its = self._lines_of(w.storey, w.id, OF_WALLS)
        high, foot = w.height or h.model.storeys[w.storey].height, w.foot_below
        whence = f"the height of the floor, {words.FROM[high.basis]}" if w.height is None else words.height_from(h, w.id, high)
        return self._thing(
            w.storey,
            w.id,
            "outside wall" if w.external else "inside wall",
            self._said(w.storey, w.id, its, items=(li.OUTSIDE_WALL, li.ROUND) if w.external else (li.INSIDE_WALL, *db.AREAS)),
            self._held(its, self._aside(w.storey, w.id)),
            _place([_ring([*w.face_a, *reversed(w.face_b)])]),
            {
                "middle": [_mm(w.start), _mm(w.end)],
                "parts": [
                    {"from": round(a, 3), "to": round(b, 3), "state": state, "by": by or None, "outline": [_ring(states.cut(w, a, b))]}
                    for (a, b), state, by in self.states.of(w)
                ],
                "foot": words.level(0, "the floor") if foot is None else words.level(-foot.number, words.FROM[foot.basis]) if words.is_known(foot) else None,
                "top": words.level(high.number, whence) if words.is_known(high) else None,
                "sizes": [words.size("length along the middle", w.length, "m", words.FROM[w.basis]), words.size_of("thickness", w.thickness_value)],
            },
        )

    def _held(self, its: Sequence, why: str = "") -> dict:
        return {"held": COUNTED} if its else {"held": NOT_COUNTED, "sure": None, "why": why or NO_LINE}

    def _aside(self, st: str, i: str) -> str:
        """Why a thing is on the sheet "Not in this draft"; empty: it is not."""
        return next((ASIDE[x.reason] for x in self.d.aside if x.line.storey == st and i in x.line.elements), "")

    def _opening(self, h: Held, o: Opening) -> dict:
        w, way = h.model.walls[o.wall], o.kind == "opening"
        its = [] if way else self._lines_of(o.storey, o.id, OF_OPENINGS)
        kind = "open way" if way else "window" if o.kind == "window" else "outside door" if w.external else "inside door"
        near, wide, high = o.offset.number, o.width.number, h.printed.get(o.id, o.height)
        along = None if near is None or wide is None else _mm((near, near + wide))
        return self._thing(
            o.storey,
            o.id,
            kind,
            {
                "name": o.mark,
                **self._said(o.storey, o.id, its, o.width.basis if way else None, () if way else (KINDS[kind],)),
                **self._held(its or way and self._is_used(o.storey, o.id)),
                **_place([_across(w, *along)] if along else [], pl.middle(h.model, o) if near is not None else None),
                "in_wall": self._id(o.storey, o.wall),
                "along": along,
                "foot": words.level(o.sill.number, "the floor" if o.sill.number == 0 else words.FROM[o.sill.basis]) if words.is_known(o.sill) else None,
                "top": words.level(o.sill.number + high.number, words.FROM[high.basis]) if words.is_known(o.sill, high) else None,
                "sizes": [words.size_of("width of the hole", o.width), words.size_of("height of the hole", high), *_leaf(o)],
            },
        )

    def _lone(self, x: LoneDoor) -> dict:
        its = self._lines_of(x.storey, x.id, OF_OPENINGS)
        return self._thing(
            x.storey,
            x.id,
            "door with no wall held",
            {
                "name": x.mark,
                **self._said(x.storey, x.id, its),
                **self._held(its),
                "at": _mm(x.middle),
                "in_wall": None,
                "along": None,
                "foot": words.level(0, "the floor"),
                "sizes": [words.size("width as drawn", x.width.number, "m", "scaled off the drawing; whether a wall stands there is asked")],
            },
        )

    def _holes(self, h: Held, st: str) -> list[dict]:
        m, out = h.model, []
        floor = [(x, "hole in a floor", None, words.level(0, "the floor")) for x in m.holes.values() if x.storey == st]
        for x, kind, name, foot in (*floor, *((x, "hole in a ceiling", x.kind, None) for x in m.ceiling_holes.values() if m.rooms[x.room].storey == st)):
            out.append(
                self._thing(
                    st,
                    x.id,
                    kind,
                    {"name": name, **self._said(st, x.id, [], x.basis), **self._held(self._is_used(st, x.id)), **_place([_ring(x.outline)]), "foot": foot},
                )
            )
        return out

    def _screens(self, h: Held, st: str) -> list[dict]:
        """Each glass screen that the AI found, which is no thing of the BIM model: its place is where the outline of a room beside it runs along it."""
        sides: dict[str, list] = {i: [] for s, i in sorted(h.screens) if s == st}
        for e in (e for r in h.model.rooms.values() if r.storey == st for loop in r.loops for e in loop if e.id in sides):
            sides[e.id] += [tuple(e.start), tuple(e.end)]
        out = []
        for i, points in sides.items():
            ends = max(combinations(points, 2), key=lambda x: math.dist(*x), default=None)
            place = {"middle": [_mm(p) for p in ends], **_place([], g.midpoint(*ends))} if ends else {"no_place": "No room that we hold lies beside it."}
            size = [words.size("length, not in the draft", math.dist(*ends), "m", "scaled off the drawing")] if ends else []
            about = self._about(d for d in h.doubts if d.kind == "screen" and d.storey == st)
            out.append(self._thing(st, f"glass{i}", "glass screen", {"held": NOT_COUNTED, "why": SCREEN, "sizes": size, **place, **about}))
        return out

    def _not_held(self, h: Held, st: str) -> list[dict]:
        """What was found and is not in the BIM model: a room it refused, a space that is in no room, and what a person said is not there."""
        out, at = [], {(d.storey, d.text): d.at for d in h.doubts if d.kind == "room_lost"}
        for n, ((_, said), (called, m2)) in enumerate(((k, x) for k, x in h.lost_rooms.items() if k[0] == st), 1):
            out.append(
                self._thing(
                    st,
                    f"lost{n}",
                    "room",
                    {
                        "name": called.rpartition(", ")[0] if m2 else called,
                        "held": THROWN_OUT,
                        "why": said,
                        **_place([], at.get((st, said))),
                        "main_line": None,
                        "sizes": [words.size("area as read, not in the draft", m2 or None, "m2", "scaled off the drawing")],
                        **self._about(d for d in h.doubts if (d.kind, d.storey, d.text) == ("room_lost", st, said)),
                    },
                )
            )
        for n, s in enumerate((s for s in not_counted(h) if s.storey == st and s.at), 1):
            out.append(
                self._thing(
                    st,
                    f"space{n}",
                    "space",
                    {
                        "held": NOT_COUNTED,
                        "why": s.why,
                        **_place([], s.at),
                        "sizes": [words.size("area, rough, not in the draft", s.m2, "m2", "what the walls round it leave")],
                        **self._about(d for d in h.doubts if (d.kind, d.storey, d.text) == ("space", st, s.id)),
                    },
                )
            )
        for n, x in enumerate((x for x in h.taken if x.storey == st), 1):
            out.append(
                self._thing(
                    st,
                    f"out{n}",
                    "door",
                    {
                        "name": x.tag,
                        "held": THROWN_OUT,
                        "at": _mm(x.at),
                        "why": "It went with its wall: you said that no wall stands there." if x.wall_m else "You said that there is no door here.",
                    },
                )
            )
        for n, x in enumerate(dict.fromkeys((d.place, d.text, d.answer) for d in h.doubts if d.kind == "wall_out" and d.storey == st), 1):
            out.append(self._thing(st, f"nowall{n}", "inside wall", {"held": THROWN_OUT, "no_place": "We did not keep where it stood.", "why": x[1]}))
        return out

    def _about(self, of: Iterable[db.Doubt], more: Iterable[str] = ()) -> dict:
        """The questions about a thing, the dearest first, and of each that one of its own doubts (`of`) asks: the line that says its own case.
        `more`: those that are about it and name it nowhere."""
        by: dict[str, dict[str, None]] = {}
        for d in of:
            if name := self._asks(d):
                by.setdefault(name, {})[short(d)] = None
        names = sorted({*by, *more}, key=self.order.get)
        return {"questions": names, "doubts": [{"question": q, "text": together(by[q])} for q in names if q in by]}


def _leaf(o: Opening) -> list[dict]:
    """The door's own size, which its line goes by, beside that of the hole it hangs in."""
    return [words.size_of("width of the leaf", o.leaf_size.width), words.size_of("height of the leaf", o.leaf_size.height)] if o.leaf_size else []


def _low(state: str) -> str:
    return state[0].lower() + state[1:]


def _ring(points: Iterable[Sequence[float]]) -> list[list[float]]:
    return [_mm(p) for p in points]


def _place(outline: Sequence[list[list[float]]], at: Sequence[float] | None = None) -> dict:
    """Its outline, or a point, or why neither."""
    if outline:
        return {"outline": list(outline), "at": None, "no_place": None}
    return {"outline": None, "at": _mm(at) if at else None, "no_place": None if at else "We do not know where it stands."}


def _across(w: Wall, a: float, b: float) -> list[list[float]]:
    """The four corners of an opening, through the thickness of its wall, `a` to `b` along the wall's middle."""
    x, y = ((q - p) / w.length for p, q in zip(w.start, w.end, strict=True))
    n = w.thickness / 2
    return [_mm((w.start[0] + x * t - y * s, w.start[1] + y * t + x * s)) for t, s in ((a, -n), (b, -n), (b, n), (a, n))]


__all__ = ["CONTRACT", "About", "Floor", "scene"]
