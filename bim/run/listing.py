"""The floors that were read to the list, and the list to the draft, with every floor and kind of work that is not in it said (design: architecture/design/run.md,
"Where the pieces do not fit by themselves"). It works out no quantity: `bim/joblist` does, and the totals are added up by its own code."""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import pairwise

from bim.bimmodel import Basis
from bim.draft import takeoff as dr
from bim.joblist import answers as an
from bim.joblist import doubts as db
from bim.joblist import held, linings, needs, new_walls, old_walls, scope
from bim.joblist import lines as li
from bim.joblist.held import Reading
from bim.joblist.needs import NotMeasured
from bim.joblist.not_counted import not_counted
from bim.joblist.old_work import WorkSaid
from bim.joblist.wall_types import STANDS
from bim.run import floor_questions as fq
from bim.run import theirs, work

NO_FLOOR = "Everything on this floor"
NO_STAIRS = "The stairs drawn on this floor"
UNREAD = "the stairs could not be read, no stair is taken off this floor"
SOME_STAYS = "some of this may be there already, and all of it is counted as new"
STAIR_ABOVE = "The floor above the {0} is {1}, so nobody can say whether the stair or shaft drawn on the {0} also opens this ceiling."


@dataclass(frozen=True)
class Storey:
    """One floor of the job, lowest first: read and said to be right, or not measured and why."""
    name: str
    reading: Reading | None
    why: str = ""
    where: str = ""                       # its sheet and page
    no_stairs: str = ""                   # read, but for its stairs: why
    note: str = ""                        # what every line of it says besides, as a scale a person gave
    told: Mapping[str, object] = field(default_factory=dict)            # what a person said of it, by the key of each question of `floor_questions`
    marked: Mapping[str, Sequence[Mapping]] = field(default_factory=dict)          # what has a number or a letter on its picture (`on_picture.marked`)
    is_theirs: bool = True                                    # no: a person said at the first stop that it is not their work, so it was not read

    @property
    def part(self) -> scope.PartSaid | None:
        """Which of its rooms are not their work, as a person said (`part.QUESTION`)."""
        return self.told.get("not_mine") if self.reading else None

    @property
    def aside(self) -> dict[str, scope.PartSaid]:
        """Which of its rooms are not in the draft, by the reason a person gave."""
        home = self.told.get("shared") if self.reading else None
        return {why: p for why, p in ((scope.NOT_HOME, home and home.rooms), (scope.NOT_YOURS, self.part)) if p}

    @property
    def work(self) -> WorkSaid | None:
        """What their work is on its floors and ceilings, where the old house stands."""
        return self.told.get("old_work") if self.reading else None


def blocks(storeys: Sequence[Storey]) -> list[list[Storey]]:
    """The floors that stand on one another with none missing between them. The list takes each floor to stand on the one before it."""
    out: list[list[Storey]] = [[]]
    for s in storeys:
        out = [*out, []] if s.reading is None else [*out[:-1], [*out[-1], s]]
    return [b for b in out if b]


def works(storeys: Sequence[Storey], said: Mapping[str, str], m2: Mapping[str, an.nf.M2] | None = None) -> list[an.Work]:
    """The list with these answers, a part for each block. One reading a floor, given as both: that finds no difference and proves nothing.
    `m2`: as `answers.work` takes it."""
    return [an.work([r := [s.reading for s in b], r], said=said, m2=m2) for b in blocks(storeys)]


def as_drawn(done: Sequence[an.Work], not_yours: Collection[str] = (), in_part: bool = False) -> list[str]:
    """Said once for the job, in place of a question at each (W1.532): how the widths of these doors are known. `in_part`: some rooms are not their work."""
    n = sum(len(w.both[0].as_drawn) for w in done) if li.INSIDE_DOOR in work.kept(not_yours) else 0
    its = "their widths are" if n > 1 else "its width is"
    return [f"{n} inside door{'s' * (n > 1)}: no printed size was read, {its} as drawn{f', {theirs.WHOLE}' * in_part}."] if n else []


def draft(storeys: Sequence[Storey], done: Sequence[an.Work], not_yours: Collection[str] = (), all_new: bool = True) -> dr.Draft:
    """The draft of what the run covers and is the person's work, and all that is not in it with the reason. `done`: `works` with every answer. `all_new`: false where a person said that the job is an extension, a refurbishment or a mix."""
    items, out = work.kept(not_yours), [s for s in storeys if s.reading is None and s.is_theirs]
    lines, doubts, left = [], [], []
    for b, w in zip(blocks(storeys), done, strict=True):
        above = storeys[i + 1] if (i := storeys.index(b[-1])) + 1 < len(storeys) else None
        mine = [x for x in w.lines if x.storey != li.HOUSE]
        mine = _under_a_gap(w, b, mine, above) if above else mine
        mine = _doors_left_in(_windows_left_in(w, mine))
        lines += _stair_somewhere(w, b[0], mine) if len(b) == 1 < len(storeys) else mine
        doubts += w.both[0].doubts
        left += needs.left_out(w.both[0])
    names = [s.name for s in storeys if s.reading]
    notes = {s.name: s.note for s in storeys if s.note}
    lines = [_said(x, notes[x.storey]) if x.storey in notes and x.what != li.TOTAL else x for x in lines if x.item in (need := {*items, *work.needed(items)})]
    own: dict[str, li.Line] = {}                              # the whole house's totals: what each part says of its own
    for x in (x for w in done for x in w.lines if x.storey == li.HOUSE and x.item in need):
        own[x.item] = replace(x, own=tuple(dict.fromkeys((*own[x.item].own, *x.own)))) if x.item in own else x
    lines = li.with_totals([*lines, *own.values()], [s for w in done for s in not_counted(w.both[0])])
    if unread := [s for s in storeys if s.no_stairs]:
        lines = _under_unread_stairs(_stairs_unread(lines, {s.name for s in unread}, done), storeys)
    lines = _by_what_was_said(lines, storeys, done)           # each part of a line takes every doubt and word of the whole
    behind = theirs.behind(lines)
    cut = _cut(lines, storeys, done)                          # the one place that knows of a part: all before it is of the whole floor
    def old_and_new(of: list[li.Line]) -> list[li.Line]:
        return _old_and_new(of, storeys, done, doubts, all_new)
    cut = replace(cut, theirs=old_and_new(cut.theirs), aside={why: old_and_new(of) for why, of in cut.aside.items()})
    cut = _with_those_of_their_own(cut, items, _held(done), notes)
    lines = _without(theirs.totals(cut, theirs.not_read(storeys)), out, done, cut)
    counted = [*lines, *cut.aside.get(scope.STAYS, ())]       # what stays as it is was measured: no gap
    missing = _gaps(out, unread) + behind + theirs.there_too(work.not_measured(counted, theirs.floors(names, cut), left, not_yours), cut.rest, names)
    return replace(dr.draft(lines, missing, [d for d in theirs.asked(doubts, lines, cut) if work.bears(d, items)]), aside=theirs.sheet(cut))


def _with_those_of_their_own(cut: scope.Cut, items: Collection[str], of: Mapping[str, held.Held], notes: Mapping[str, str]) -> scope.Cut:
    """What is told out of finished lines: the new inside walls together, and the inside face of the outside walls. Then what was needed for it alone goes."""
    gone = work.needed(items) - {*items}

    def told(lines: list[li.Line], has_totals: bool) -> list[li.Line]:
        its = linings.added(lines, of, notes, has_totals) if li.LINING in items else lines
        return [x for x in its if x.item not in gone]
    return replace(cut, theirs=told(new_walls.added(cut.theirs, of), True), aside={why: told(its, False) for why, its in cut.aside.items()})


def _gaps(out: Sequence[Storey], unread: Sequence[Storey]) -> list[NotMeasured]:
    """The floors that were not measured, and those measured but for their stairs."""
    return [NotMeasured(NO_FLOOR, s.name, s.why, s.where) for s in out] + [NotMeasured(NO_STAIRS, s.name, s.no_stairs, s.where) for s in unread]


def _cut(lines: Sequence[li.Line], storeys: Sequence[Storey], done: Sequence[an.Work]) -> scope.Cut:
    """What is their work, and the rest."""
    return scope.parted(lines, *_whose(storeys, done), _work(storeys))


def staying(storeys: Sequence[Storey], done: Sequence[an.Work]) -> frozenset[scope.Of]:
    """The floors and ceilings that stay as they are (W1.569)."""
    return scope.staying(_whose(storeys, done)[0], _work(storeys))


def some_work(storeys: Sequence[Storey]) -> bool:
    """Whether a person said what their work is on any floor or ceiling of an old house."""
    return bool(_work(storeys))


def _work(storeys: Sequence[Storey]) -> dict[str, WorkSaid]:
    return {s.name: s.work for s in storeys if s.work}


def parts(storeys: Sequence[Storey], done: Sequence[an.Work]) -> dict[str, scope.Part]:
    """Each floor with a room that is not their work, as their part has it."""
    return scope.floors_of(*_whose(storeys, done))


def _held(done: Sequence[an.Work]) -> dict[str, held.Held]:
    return {st: w.both[0] for w in done for st in w.both[0].model.storeys}


def _whose(storeys: Sequence[Storey], done: Sequence[an.Work]) -> tuple[dict[str, held.Held], scope.Said]:
    return _held(done), {s.name: s.aside for s in storeys if s.aside}


def _by_what_was_said(lines: list[li.Line], storeys: Sequence[Storey], done: Sequence[an.Work]) -> list[li.Line]:
    """The finished lines of a floor as an answer of the second stop changes them, as a wall shared with a neighbour stands on a line of its own (W1.531)."""
    models = {st: w.both[0].model for w in done for st in w.both[0].model.storeys}
    for q in (q for q in fq.QUESTIONS if q.onto_lines):
        for s in (s for s in storeys if s.reading and s.told.get(q.key)):
            lines = q.onto_lines(lines, s.name, models[s.name], s.told[q.key])
    return lines


def _old_and_new(lines: list[li.Line], storeys: Sequence[Storey], done: Sequence[an.Work], doubts: Sequence[db.Doubt], all_new: bool) -> list[li.Line]:
    """One of the two lists, once no length moves any more."""
    lines = _by_old_plan(lines, storeys, done)
    return lines if all_new else _some_stays(lines, doubts, _held(done))


def _by_old_plan(lines: list[li.Line], storeys: Sequence[Storey], done: Sequence[an.Work]) -> list[li.Line]:
    """What of each length of walls stands by the old plan of its floor (W1.529)."""
    part = {s.name: f"only a part of side {n} is {what}" for s in storeys if (x := s.told.get("shared"))
            for what, of in (("shared", x.sides or ()), ("not of this home", x.not_home)) for _, n, metres in of if metres is not None}
    return old_walls.on_lines(lines, {st: (h.model, old) for w in done for h in w.both[:1] for st, old in h.old.items()}, part)


def _without(lines: list[li.Line], out: Sequence[Storey], done: Sequence[an.Work], cut: scope.Cut) -> list[li.Line]:
    """No total passes for the whole house's: each floor that is not in it is in its name, and why in its words (W1.537). One that was not measured, and one
    with no line of that item in the total, as its ceiling height is not known. A line listed apart is in no total."""
    gone, on = tuple(s.name for s in out), [(st, w.both[0]) for w in done for st in w.both[0].model.storeys]
    parts, elsewhere = cut.floors, theirs.elsewhere(cut)
    held_ = [(st, h) for st, h in on if st not in parts or not parts[st].is_none]
    there = {(x.storey, x.item) for x in lines if x.room and not x.apart and not x.is_finish}

    def said(x: li.Line) -> li.Line:
        empty = (new_walls.lacking(lines, _held(done), x.item) if x.item in db.NEW_WALLS.values() else {
            st: elsewhere.get((st, x.item)) or _why_none(h, st, x.item, parts.get(st)) for st, h in held_ if (st, x.item) not in there and not x.is_finish})
        how = [x.how, *([f"without {' and '.join(gone)}, not measured"] if gone else []), *(f"the {st} is not in it: {why}" for st, why in empty.items())]
        return replace(x, how="; ".join(how), without=(*gone, *empty))
    return [said(x) if (x.storey, x.what) == (li.HOUSE, li.TOTAL) else x for x in lines]


def _why_none(h: held.Held, st: str, item: str, part: scope.Part | None) -> str:
    rooms = [r for r in h.model.rooms.values() if r.storey == st and h.is_listed(r.id) and (part is None or part.has(r.id))]
    if not rooms:
        return "no room is held there"
    if item not in (li.ROOM_WALLS, li.LINING):
        return "none is counted there"
    if all(r.height.number is None for r in rooms):
        return "no ceiling height"
    return "no flat ceiling with a height is in the total" if item == li.ROOM_WALLS else "no room in the total has a flat ceiling, a height and an outside wall"


def _said(x: li.Line, note: str) -> li.Line:
    """A line measured at a scale a person gave: no better known than said, and its totals with it. A count needs no scale."""
    return replace(x, how=f"{x.how}; {note}", known=Basis.SAID if x.known not in li.WEAKEST and x.unit != "nr" else x.known)


def _windows_left_in(w: an.Work, lines: list[li.Line]) -> list[li.Line]:
    """The walls of a room that has an outside wall, on a floor whose windows nobody looked for: too large, and never sure (W1.518)."""
    h = w.both[0]
    outside = {i for i, x in h.model.walls.items() if x.external}
    rooms = {st: tuple(x.room for x in lines if (x.storey, x.item) == (st, li.ROOM_WALLS) and x.what != li.TOTAL and outside & set(x.elements))
             for st in h.model.storeys if st not in h.looked}
    return li.doubted(lines, lambda x: [db.Doubt("windows_in", x.storey, db.text("windows_in"), rooms[x.storey])]
                      if x.item == li.ROOM_WALLS and x.room in rooms.get(x.storey, ()) else [])


def _doors_left_in(lines: list[li.Line]) -> list[li.Line]:
    """An area of walls that still holds a door is too large, whatever else is known of that door: a doubt of its own, and none where all are off (W1.518)."""
    about = {st: tuple(dict.fromkeys(i for x in lines if x.storey == st for i in x.still_in)) for st in {x.storey for x in lines}}
    return li.doubted(lines, lambda x: [db.Doubt("doors_in", x.storey, db.text("doors_in"), about[x.storey])] if x.still_in and x.what != li.TOTAL else [])


def _stair_somewhere(w: an.Work, s: Storey, lines: list[li.Line]) -> list[li.Line]:
    """A floor listed alone passes for a house of one floor, which needs no stair; this one is of a taller house. The list's own rule is asked where the stair may
    be, by standing the floor under a copy of itself: a hall that holds it has too much floor and ceiling."""
    tall = held.hold([s.reading, replace(s.reading, storey=f"above the {s.name}")])
    own, had = an.own_ids(tall), {(d.asks, d.about) for d in w.both[0].doubts}
    new = []
    for d in (d for d in tall.doubts if d.storey == s.name and d.kind in ("no_stair", "stair_in")):
        d = replace(d, about=w.held(s.name, [own[i][1] for i in d.about]))
        new += [d] if (d.kind, d.about) not in had else []
    return li.doubted(lines, lambda x: [d for d in new if x.item in li.ROOM and (x.room in d.about if d.about else x.what == li.TOTAL)])


def _given(w: an.Work) -> set[tuple[str, str, str]]:
    """The lines whose floor a person gave, by storey, room and item. Of a space given at gate 2 the ceiling too; of a room of the list the floor alone, as how
    many m2 of it are stair says nothing of the ceiling. The m2 of a lift, a void or another hole say nothing of a stair: such a room is not among them."""
    h = w.both[0]
    other = {i for i, (asked, _) in h.less.items() if asked not in db.SAYS_THE_STAIR}
    return {(h.model.rooms[i].storey, i, item) for i in h.model.floor_said if i not in other
            for item in ((li.FLOOR,) if h.is_listed(i) else (li.FLOOR, li.CEILING))}


def _stairs_unread(lines: list[li.Line], of: Collection[str], done: Sequence[an.Work]) -> list[li.Line]:
    """The stairs step failed on these floors, so a stair may still be in their floor and ceiling: one mark on each room and on the totals (W1.512), which no answer
    at gate 3 settles. Not on a floor that a person gave."""
    but = {x for w in done for x in _given(w)}
    asks = f"{UNREAD[0].upper()}{UNREAD[1:]}, so its floor and ceiling may be too big. Is a stair drawn in one of its rooms?"
    return li.doubted(lines, lambda x: [db.Doubt("reader", x.storey, asks, (x.storey,), found=UNREAD)]
                      if x.storey in of and x.item in (li.FLOOR, li.CEILING) and (x.storey, x.room, x.item) not in but else [])


def _under_unread_stairs(lines: list[li.Line], storeys: Sequence[Storey]) -> list[li.Line]:
    """A stair that nobody read may open the floor it comes up through: the ceilings of the floor below are as open to doubt as with one that was."""
    below = {low.name for low, s in pairwise(storeys) if s.no_stairs}
    why = "the stairs of the floor above could not be read"
    return li.doubted(lines, lambda x: [db.Doubt("open_above", x.storey, db.text("open_above"), (x.room,), found=why)]
                      if x.storey in below and x.item == li.CEILING and x.what != li.TOTAL and not any(d.kind == "open_above" for d in x.doubts) else [])


def _some_stays(lines: list[li.Line], doubts: Sequence[db.Doubt], of: Mapping[str, held.Held]) -> list[li.Line]:
    """A job that is not all new, and nothing tells the old from the new: every line and every total says so. It is the open question "Is all of this new work?" itself, now on what it bears on, so it stands on "Questions" once.
    A length of walls that the old plan parts says how much of it is not clear; where nothing of it is, and the floor has a new wall,
    this one doubt does not reach it (W1.529)."""
    new = [replace(d, kind="some_there", of=d.asks, found=SOME_STAYS) for d in doubts if d.asks == "status"][:1]
    of_rooms = {(x.storey, x.item) for x in lines if x.what != li.TOTAL and not x.work}
    settled = new_walls.settled(lines, of)

    def found(x: li.Line) -> list[db.Doubt]:
        # a person said so of this very wall (W1.572), or of all that stands on its floor (W1.589), or what the work is (W1.569)
        if x.made == STANDS or x.work or x.storey in settled and x.item in (li.INSIDE_WALL, *db.AREAS):
            return []
        if x.what == li.TOTAL and not any(x.storey in (st, li.HOUSE) and item == x.item for st, item in of_rooms):
            return []
        return new if not x.of_it else [replace(d, found=x.of_it.doubt) for d in new if x.of_it.doubt]
    return li.doubted(lines, found)


def _under_a_gap(w: an.Work, b: Sequence[Storey], lines: list[li.Line], above: Storey) -> list[li.Line]:
    """The ceilings that hang on a floor nobody measured: those of the floor below it, and those the list opened as if there were no such floor."""
    top, m, why = b[-1].name, w.both[0].model, "not measured" if above.is_theirs else "not your work, and was not read"
    opened = {i for i, h in m.holes.items() if h.storey == top}
    named = {e for x in lines if x.item == li.CEILING and x.what != li.TOTAL for e in x.elements}

    def found(x: li.Line) -> list[db.Doubt]:
        if x.item != li.CEILING:
            return []
        if x.storey == top and x.what != li.TOTAL:
            return [db.Doubt("open_above", top, db.text("open_above"), (x.room,), found=f"the floor above is {why}")]
        here = {i for i in opened if m.holes[i].under and m.holes[i].under.storey == x.storey}
        on = here - named if x.what == li.TOTAL else here & set(x.elements)              # a ceiling that is all hole has no line: its storey's total says it
        return [db.Doubt("reader", x.storey, STAIR_ABOVE.format(top, why), tuple(sorted(on)))] if on else []
    return li.doubted(lines, found)


__all__ = ["NO_FLOOR", "NO_STAIRS", "UNREAD", "Storey", "as_drawn", "blocks", "draft", "some_work", "staying", "works"]
