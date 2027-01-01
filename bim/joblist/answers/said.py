"""What an answer says of rooms, walls and doors, for the readings to be held again
(design: architecture/design/questions.md). Cut out of one file as it was (W1.550)."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel.regions import body_of
from bim.joblist import door_said as ds
from bim.joblist import no_floor as nf
from bim.joblist import places as pl
from bim.joblist import questions as qs
from bim.joblist.answers.names import Name, _held, own_ids
from bim.joblist.answers.state import _told, told_from
from bim.joblist.answers.walls import NEEDLESS
from bim.joblist.compare import same_shape
from bim.joblist.doubts import Doubt, text, told
from bim.joblist.held import Held, RoomSaid, Taken

TOLD = (qs.NO_FLOOR, qs.ADDS)             # `no_floor.hold` and `door_said.hold` say themselves what came of the answer
NO_SLOPE = "We write it down. We could not hold that ceiling so, and it stays in doubt."
NO_LINE = "We write it down. We found no line of ours between them that could go, so they stay lines of their own."


def _chosen(both: Sequence[Held], said: Mapping[str, str], m2: Mapping[str, nf.M2]) -> dict[str, qs.Choice]:
    """The choice at each place, out of those offered there: the first reading's, if it doubts the place too. One place, one answer, in both readings."""
    out: dict[str, qs.Choice] = {}
    for h in both:
        for d in h.doubts:
            if d.waits is None and d.place not in out and qs.is_asked(d) and (c := told_from(d.place, qs.choices(d), said)):
                out[d.place] = nf.with_m2(c, m2.get(d.place))
    return out


def _needless(both: Sequence[Held], said: Mapping[str, str], asked: Mapping[str, Doubt]) -> list[Doubt]:
    """The answers whose question another answer took away, as the name of a room that is part of another now, and that no question of today took over: said, never lost in silence.
    `said`: with those carried; `asked`: every doubt there was, by its place."""
    now = {d.place for h in both for d in h.doubts}
    used = {x for p in now if p in said for x in qs.asked_before(p, said)}
    out = []
    for place, d in asked.items():
        if place in said and place not in now | used and d.asks in qs.ASKED and qs.is_asked(d) and (c := qs.pick(qs.choices(d), said[place])).then and c.does not in (qs.DROPS, qs.NO_WALL):
            out.append(told(Doubt("no_effect", d.storey, d.text, of=d.asks, place=place), c.words, True, NEEDLESS))
    return out


@dataclass(frozen=True)
class Gone:
    """A door or a wall an answer took out of a reading."""
    key: Name                             # the reading's own id
    does: str
    text: str
    words: str                            # the answer
    place: str = ""                       # a wall: under one name in both readings, so that a line says it once
    rooms: tuple[Name, ...] = ()          # a door: the rooms beside it, by their lasting names
    kind: str = ""                        # the doubt that says so, where it is not the usual one

    def said(self, h: Held, names: Mapping[str, Name]) -> Doubt:
        """What the rooms beside it say, once the reading is held again without it."""
        about = h.into.get(self.key, ()) if self.does == qs.NO_WALL else tuple(i for st, x in self.rooms for i in _held(names, st, (x,)))
        return told(Doubt(self.kind or ("wall_out" if self.does == qs.NO_WALL else "door_out"), self.key[0], self.text, tuple(dict.fromkeys(about)), place=self.place), self.words, True, qs.THEN[self.does])


def _said_of_rooms(both: Sequence[Held], names: Sequence[Mapping[str, Name]], chosen: Mapping[str, qs.Choice],
                   m2: Mapping[str, nf.M2]) -> dict[str, tuple[qs.Choice, str, str, list[RoomSaid]]]:
    """What the answers say of rooms, by place: the choice, the kind of question, the storey, and the same rooms in each reading, by its own ids."""
    out = {}
    for h, n in zip(both, names, strict=True):
        for d in h.doubts:
            if d.waits is not None or d.answer or not (c := chosen.get(d.place)) or d.place in out:
                continue
            if c.does == qs.ADDS and (both_ := ds.said(h, d, c, RoomSaid)):
                out[d.place] = c, d.asks, d.storey, both_
            if c.does in (qs.ONE_SPACE, *qs.SLOPING, qs.NO_FLOOR):
                about, said = {n[i] for i in d.about if i in n and i in h.model.rooms}, []
                for x, of in zip(both, names, strict=True):
                    said.append(RoomSaid(d.storey, c.does, nf.read_as(x, of, about),
                                         *((nf.by_room(x, of, about, m2[d.place]), d.asks, d.text, c.words, d.place) if c.does == qs.NO_FLOOR else ())))
                out[d.place] = c, d.asks, d.storey, said
    return out


def _room_told(h: Held, names: Mapping[str, Name], place: str, c: qs.Choice, asks: str, x: RoomSaid) -> Doubt | None:
    """What the rooms say once the reading is held again with that answer in it. None: it could not be worked in.
    Nor of m2, or a door that is there: the doubt itself says it (`TOLD`)."""
    if c.does in TOLD:
        return None
    kind, own = "one_space" if c.does == qs.ONE_SPACE else "slope_said", own_ids(h)
    here = h.into.get((x.storey, "+".join(x.rooms)), ()) if c.does == qs.ONE_SPACE else tuple(i for i in h.model.rooms if own[i][0] == x.storey and set(own[i][1].split("+")) & set(x.rooms))
    return _told(Doubt(kind, x.storey, text(kind), here, of=asks, place=place), c) if here else None


def _carried(both: Sequence[Held], said: Mapping[str, str], known: Iterable[str]) -> dict[str, str]:
    """The answers with those that hold in other words too: a space that is one now has the answers of its parts, where each part that was asked has one. If they
    are not the same, the one that settles least goes first, so that nothing is said to be right that a person said is not. `known`: every place asked about so far."""
    out, now = dict(said), {d.place for h in both for d in h.doubts}
    before = [x for x in known if x not in now]
    for d in (d for h in both for d in h.doubts if d.waits is None and d.asks in qs.ASKED and qs.is_asked(d) and d.place not in said):
        of, options = qs.asked_before(d.place, before), qs.choices(d)
        if of and all(x in said for x in of) and all(said[x] in {qs.UNKNOWN, *(c.key for c in options)} for x in of):
            out[d.place] = min((qs.pick(options, said[x]) for x in of), key=lambda c: (c.does == qs.SETTLES, c.key == qs.UNKNOWN)).key
    return out


def _taken_out(both: Sequence[Held], names: Sequence[Mapping[str, Name]], chosen: Mapping[str, qs.Choice]) -> list[list[Gone]]:
    """The doors and the walls an answer took out, in each reading, whichever of them had the doubt. A wall of another shape at the same place, as a thin one
    where the other reading has a thick one, is not what was asked about: it stays, and the two readings differ there."""
    gone = {n[i]: c for h, n in zip(both, names, strict=True) for d in h.doubts if d.waits is None and (c := chosen.get(d.place)) and c.does in (qs.DROPS, qs.NO_WALL)
            for i in d.about if i in ({**h.model.openings, **h.model.lone_doors} if c.does == qs.DROPS else h.model.walls)}
    shapes = [(n[i], body_of(h.model.walls[i])) for h, n in zip(both, names, strict=True) for d in h.doubts if d.kind == "not_new" for i in d.about]
    out = []
    for h, n in zip(both, names, strict=True):
        ids, mine = {i: k for k, i in h.ids.items()}, []
        for o in (o for o in h.model.openings.values() if n.get(o.id) in gone):
            mark = f"door {o.mark}" if o.mark else "a door with no tag" if o.kind == "door" else "the open way"
            mine.append(Gone(ids[o.id], qs.DROPS, text("door_out", mark), gone[n[o.id]].words, rooms=tuple(n[r] for r in pl.doorway(h.model, o))))
        for x in (x for x in h.model.lone_doors.values() if n.get(x.id) in gone):
            mine.append(Gone(ids[x.id], qs.DROPS, text("lone_door_out", f"door {x.mark}" if x.mark else "a door with no tag"), gone[n[x.id]].words, kind="lone_door_out"))
        for w in (w for w in h.model.walls.values() if n.get(w.id) in gone and any(k == n[w.id] and same_shape(body_of(w), x) for k, x in shapes)):
            mine.append(Gone(ids[w.id], qs.NO_WALL, text("wall_out", f"what we read as a wall {w.thickness:.3f} m thick"), gone[n[w.id]].words, "|".join(("wall_out", *n[w.id]))))
        out.append(mine)
    return out


def _doors_out(h: Held, of: Sequence[Gone]) -> list[Taken]:
    """The doors that go with what an answer took out of a reading: those said not to be there, and those in a wall that is none. Told while they are still held."""
    ids, out = {h.ids[x.key] for x in of}, []
    for o in (o for o in h.model.openings.values() if o.kind == "door" and ids & {o.id, o.wall}):
        out.append(Taken(o.storey, o.mark, pl.middle(h.model, o), 0.0 if o.id in ids else h.model.walls[o.wall].thickness))
    return out + [Taken(x.storey, x.mark, x.middle) for x in h.model.lone_doors.values() if x.id in ids]


def _written_down(both: Sequence[Held], of_rooms: Mapping[str, tuple]) -> dict[str, qs.Choice]:
    """The answers about rooms that changed nothing in the first reading, whose numbers the list shows, though that asks them: by place, as they are written down."""
    out = {}
    for place, (c, *_) in of_rooms.items():
        if c.does in TOLD:
            continue
        first, second = ([d for d in h.doubts if d.place == place] for h in both)
        if not any(d.answer for d in first or second):
            both[1].doubts = [d for d in both[1].doubts if not (d.place == place and d.answer)]
            out[place] = replace(c, does=qs.KEPT, did=NO_LINE if c.does == qs.ONE_SPACE else NO_SLOPE, settles=())
    return out


def _do_not_meet(said: Mapping[str, str]) -> frozenset[str]:
    """The floors whose outside walls only touch, by the places that were shown, of which a person said that they do not meet: held again, open (W1.505)."""
    return frozenset(place for place, key in said.items() if place.startswith("ring_bodies|") and key == "no")
