"""Which doubt a person is asked next: only one whose true answer would change a number, the biggest money first, ten a job at most, each fact once, a small one never (design: architecture/design/run.md, "Which doubts",
after architecture/design/questions.md, "Biggest money first"). We hold no prices: a kind of doubt is big, medium or small."""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from bim.joblist import lines as li
from bim.joblist import questions as qs
from bim.joblist import scope
from bim.joblist.answers import Spot, Work
from bim.joblist.doubts import KINDS, Doubt, sizes
from bim.joblist.looks_out import OPENS
from bim.run import work

MOST = 10                                 # doubts put to a person in one job (ADR 0212)
CUPBOARD_M2 = 2.0                         # a guess: under this a room is a cupboard, and a doubt about cupboards alone is small
BIG, MEDIUM, SMALL = "big", "medium", "small"
SIZES = {
    BIG: ("status", "finish", "type", "no_rooms", "outside_wall_lost", "outside_door_lost", "window_lost", "opening_lost", "openings_asked", "windows_asked", "no_height", "window"),
    MEDIUM: ("room_lost", "joined", "side", "stair_in", "stair_off", "stair_more", "lift_in", "void_in", "walked", "hole_lost", "no_stair", "stair_beside", "floor_hole", "open_above", "ceiling_hole", "all_hole", "all_open", "ceiling", "drop", "two_parts",
             "space", "open_end", "not_new", "no_ring", "ring_bodies", "beside",
             "roof_behind", "wall_head", "wall_wait", "wall_side", "wall_two", "wall_door", "inside_wall_lost",
             "two_doors",
             "door", "schedule", "inside_door_lost", "door_lost", "lone_door",
             "door_in_front", "door_before_way", "reader", "differ", "second", "only_second", "looked"),
    SMALL: ("open_plan", "no_name", "words", "screen", "scrap", "at_hole", "at_screen", "no_width", "way", "lift_door", "size_walls"),
}
SIZE = {kind: size for size, kinds in SIZES.items() for kind in kinds}
RANK = {kind: n for n, kind in enumerate(SIZE)}
TEXT = {"ceiling": "Is the ceiling flat here? This is a floor plan and does not show it: look at the section."}         # the question in other words, where the picture shows less than it asks
EACH_FLOOR = " It is asked of all floors at once: give one answer for all, or, where one room or floor is not like the others, an answer for each numbered place."
EACH_PLACE = " Give one answer for all of them, or, where one is not like the others, an answer for each numbered place."
SAID = {"a wall that is none, or in the wrong place?": "we may have drawn a wall that is not there, or put one in the wrong place."}           # the reader's words, as a person is told them
ALWAYS, ALL_NEW = "status", "new"         # the one question asked though no line moves by it, first of all: nothing here reads "existing" off a sheet, so a wall that stays would pass for new, and nobody told (W1.471)
SAID_NEW = "By your answer nothing here is existing or to be demolished: the numbers take all of it as new."
SAID_MIXED = "You said that some of it is there already. That is written down. Which part it is we do not know, so no number has changed for it."
MAY_STAY = "Some of this may be existing or to be demolished: the numbers take all of it as new work."
TAKEN = {                                 # what stands in the draft where a question that moves no number is not asked, in plain words
    "finish": "no floor, wall or ceiling finish is named: none was read against a room",
    "type": "each thickness of inside wall is taken as one type of wall: the plan does not say it wall by wall",
}


@dataclass(frozen=True)
class Asked:
    """One doubt as a person is asked it: one picture, one answer, or one for each place."""
    question: str
    text: str
    says: tuple[str, ...]                 # what the code has to say of it, place by place
    on: tuple[tuple[Work, Spot], ...]     # each place, with the list whose elements it names
    size: str
    weight: float                         # the share of the measured work it can change

    @property
    def spots(self) -> tuple[Spot, ...]:
        return tuple(s for _, s in self.on)

    @property
    def places(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(s.place for s in self.spots))

    @property
    def storeys(self) -> tuple[str, ...]:
        """The floors whose reading an answer stands on; none: the whole job, whatever is read again."""
        return () if self.question == ALWAYS else tuple(dict.fromkeys(s.storey for s in self.spots))

    @property
    def choices(self) -> tuple[qs.Choice, ...]:
        return (*self.spots[0].choices, qs.DONT_KNOW)

    @property
    def is_used(self) -> bool:
        """Whether the code works some answer into the list; else each is only written down."""
        return any(c.does not in (qs.KEPT, qs.NAMES) for c in self.spots[0].choices)

    @property
    def order(self) -> tuple:
        return self.question != ALWAYS, (BIG, MEDIUM, SMALL).index(self.size), not self.is_used, -round(self.weight, 6), RANK[self.question], self.places


def doubts(works: Sequence[Work], items: Collection[str], floors: Mapping[str, scope.Part] | None = None,
           staying: Collection[scope.Of] = ()) -> list[Asked]:
    """The open doubts that make a number of these items a guess, the biggest money first; the small ones too, last. One that moves none is `to_confirm`;
    one that asks a fact another asks: `follow`. `works`: the list, in one part or more. `floors`: those with rooms that are not their work: a place that bears
    on lines of those rooms alone is not put to a person (W1.543); nor one that bears on nothing but floors and ceilings that stay, `staying` (W1.569)."""
    whole, count = {}, {}
    for x in (x for w in works for x in w.lines if x.what != li.TOTAL):
        whole[x.item], count[x.item] = whole.get(x.item, 0.0) + x.quantity, count.get(x.item, 0) + 1

    def much(w: Work, s: Spot) -> float:
        """A total stands for what may be missing from it: as much as a line of it, on the average."""
        of = _moved(w, s, items)
        of = [x for x in of if x.item != li.DOORWAY] or of
        return sum(1 / count[x.item] if x.what == li.TOTAL else x.quantity / whole[x.item] if whole[x.item] else 0.0 for x in of)
    found: dict[tuple, list[tuple[Work, Spot]]] = {}
    texts = {}
    for w in works:
        led = {s.place for s, _ in _followers(w)}
        for q in w.open:
            for s in q.spots:
                if s.place in led or not (q.id == ALWAYS or scope.are_in_theirs(_moved(w, s, items), floors or {}, staying)):
                    continue
                floor = "" if KINDS[q.id].one_fact or q.id == ALWAYS else s.storey
                key = (q.id, s.storey, s.place) if qs.touches(q.id) else (q.id, floor, s.text.partition(OPENS)[0], s.choices)
                found.setdefault(key, []).append((w, s))
                texts[key] = TEXT.get(q.id, q.text)
    out, floors = [], [s for w in works for s in w.both[0].model.storeys]
    for key, of in found.items():
        of.sort(key=lambda x: floors.index(x[1].storey))      # its places floor by floor
        size = SIZE[key[0]]
        if size == MEDIUM and all(_cupboard(w, s) for w, s in of):
            size = SMALL
        floors_, places = {s.storey for _, s in of}, {s.place for _, s in of}
        words = texts[key] + (EACH_FLOOR if key[0] != ALWAYS and len(floors_) > 1 else EACH_PLACE if len(places) > 1 and any(c.does in (qs.ONE_SPACE, *qs.SLOPING) for c in of[0][1].choices) else "")
        out.append(Asked(key[0], words, tuple(dict.fromkeys(_plain(s.text) for _, s in of)), tuple(of), size, sum(much(w, s) for w, s in of)))
    return sorted(out, key=lambda x: x.order)


def _moved(w: Work, s: Spot, items: Collection[str]) -> list[li.Line]:
    """The lines of these items that an answer there can change."""
    return [x for n in s.moves if (x := w.lines[n - 1]).item in items]


def _plain(text: str) -> str:
    for a, b in SAID.items():
        text = text.replace(a, b)
    return text


def to_confirm(works: Sequence[Work], items: Collection[str]) -> list[str]:
    """What the draft takes for granted where a big or medium question moves no number: each once a job, never one of the ten."""
    out = {}
    for w in works:
        for q in (q for q in w.open if q.id != ALWAYS and SIZE[q.id] != SMALL and not any(s.moves for s in q.spots) and work.bears(Doubt(q.id, "", ""), items)):
            out[q.id] = _of_types(works) if q.id == "type" else \
                f"To confirm: {TAKEN[q.id]}." if q.id in TAKEN else f"Not asked, as it moves no number here: {q.text}"
    return [out[k] for k in sorted(out, key=RANK.__getitem__) if out[k]]


def _of_types(works: Sequence[Work]) -> str:
    """By thickness alone go the walls that nobody gave a type. Where somebody gave some, these are named by floor; empty: there is none (W1.592)."""
    walls = [x for w in works for x in w.lines if x.item == li.INSIDE_WALL]
    if not any(x.typed for x in walls):
        return f"To confirm: {TAKEN['type']}."
    of = ", ".join(dict.fromkeys(x.storey for x in walls if not x.typed))
    return f"To confirm, of the inside walls that you gave no type ({of}): {TAKEN['type']}." if of else ""


def not_all_new(works: Sequence[Work], said: Mapping[str, str]) -> list[str]:
    """What the draft says of its being new work: what a person said, and while nobody said that all of it is new, what its numbers take for granted."""
    asked = [s for w in works for q in w.questions if q.id == ALWAYS for s in q.spots]
    keys = {said.get(s.place) for s in asked}
    return ([MAY_STAY] if keys - {ALL_NEW} else [SAID_NEW] if keys else []) + ([SAID_MIXED] if keys - {ALL_NEW, None, qs.UNKNOWN} else [])


def said_too(works: Sequence[Work], said: Mapping[str, str]) -> list[str]:
    """Where an answer went on a place that was not asked, as it is the same fact in other words."""
    return list(dict.fromkeys(f"Your answer on \"{' and '.join(x.text for x in by)}\" stands for \"{s.text}\" too: the same sizes of the same room, asked once." for w in works for s, by in _followers(w) if s.place in said and all(x.place in said for x in by)))


def _facts(w: Work, s: Spot) -> frozenset[tuple]:
    """The sizes this place sets side by side, each with its room. Another place that has them too asks the same thing in other words."""
    rooms, pairs = [i for i in s.about[0] if i in w.both[0].model.rooms], sizes(s.text)
    return frozenset((i, *p) for i, p in zip(rooms, pairs, strict=True)) if len(rooms) == len(pairs) else frozenset()


def _followers(w: Work) -> list[tuple[Spot, tuple[Spot, ...]]]:
    """Each place that asks nothing but what others ask, with those: the one that names most speaks for a fact."""
    of = [(s, f) for q in w.questions for s in q.spots if (f := _facts(w, s))]
    first: dict[tuple, Spot] = {}
    for s, facts in sorted(of, key=lambda x: (len(x[1]), -len(x[0].about[0]), x[0].place)):
        for f in facts:
            first.setdefault(f, s)
    return [(s, by) for s, facts in of if s not in (by := tuple({first[f].place: first[f] for f in sorted(facts)}.values()))]


def follow(works: Sequence[Work], said: Mapping[str, str]) -> list[dict[str, str]]:
    """For each list, the answers that others give already: one fact, one answer. All of its rooms look right, or it does not."""
    out = []
    for w in works:
        got = {}
        for s, by in _followers(w):
            if s.place in said or any(x.place not in said for x in by):
                continue
            picked = [qs.pick(x.choices, said[x.place]) for x in by]
            got[s.place] = next((c.key for c in picked if c.does != qs.SETTLES and c.key != qs.UNKNOWN), qs.UNKNOWN if any(c.key == qs.UNKNOWN for c in picked) else picked[0].key)
        out.append(got)
    return out


def _cupboard(w: Work, s: Spot) -> bool:
    """Whether it is about small rooms and nothing else."""
    m, on = w.both[0].model, s.about[0]
    return bool(on) and all(i in m.rooms and m.rooms[i].outline_area < CUPBOARD_M2 for i in on)


def to_ask(found: Sequence[Asked], put: int) -> Asked | None:
    """The next one for a person, after so many put to them. A small one never fills up the ten."""
    return next((x for x in found if x.size != SMALL), None) if put < MOST else None


__all__ = ["BIG", "CUPBOARD_M2", "MEDIUM", "MOST", "SIZE", "SMALL", "Asked", "doubts", "follow", "not_all_new", "said_too", "to_ask", "to_confirm"]
