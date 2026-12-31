"""Which doubt a person is asked next: the biggest money first, ten a job at most, a small one never (design: architecture/design/run.md, "Which doubts",
after architecture/design/questions.md, "Biggest money first"). We hold no prices: a kind of doubt is big, medium or small."""
from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass

from bim.joblist import lines as li
from bim.joblist import questions as qs
from bim.joblist.answers import Spot, Work

MOST = 10                                 # doubts put to a person in one job (ADR 0212)
CUPBOARD_M2 = 2.0                         # a guess: under this a room is a cupboard, and a doubt about cupboards alone is small
BIG, MEDIUM, SMALL = "big", "medium", "small"
WHOLE_JOB = ("status", "finish", "type")  # said of the whole job, so asked before all others
SIZES = {
    BIG: (*WHOLE_JOB, "no_rooms", "outside_wall_lost", "outside_door_lost", "window_lost", "opening_lost", "openings_asked", "windows_asked", "no_height", "window"),
    MEDIUM: ("room_lost", "joined", "side", "stair_in", "stair_off", "stair_more", "lift_in", "void_in", "walked", "hole_lost", "no_stair", "stair_beside", "floor_hole", "open_above", "ceiling_hole", "all_hole", "all_open", "ceiling", "drop", "two_parts",
             "space", "open_end", "not_new", "no_ring", "roof_behind", "wall_head", "wall_wait", "wall_side", "wall_two", "wall_door", "inside_wall_lost", "door", "schedule", "inside_door_lost", "door_lost", "lone_door",
             "door_in_front", "door_before_way", "reader", "differ", "second", "only_second", "looked"),
    SMALL: ("open_plan", "no_name", "words", "screen", "scrap", "at_hole", "at_screen", "no_width", "way", "lift_door"),
}
SIZE = {kind: size for size, kinds in SIZES.items() for kind in kinds}
RANK = {kind: n for n, kind in enumerate(SIZE)}
TEXT = {"ceiling": "Is the ceiling flat here? This is a floor plan and does not show it: look at the section."}         # the question in other words, where the picture shows less than it asks
SAID = {"a wall that is none, or in the wrong place?": "we may have drawn a wall that is not there, or put one in the wrong place."}           # the reader's words, as a person is told them
ABOUT = {"finish": (li.FLOOR, li.CEILING), "type": (li.INSIDE_WALL,)}            # the whole-job doubts that wait for these items; "status" is for all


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
        """The floors it is about; none: the whole job."""
        return () if self.question in WHOLE_JOB else tuple(dict.fromkeys(s.storey for s in self.spots))

    @property
    def choices(self) -> tuple[qs.Choice, ...]:
        return (*self.spots[0].choices, qs.DONT_KNOW)

    @property
    def order(self) -> tuple:
        return (BIG, MEDIUM, SMALL).index(self.size), self.question not in WHOLE_JOB, -round(self.weight, 6), RANK[self.question], self.places


def doubts(works: Sequence[Work], items: Collection[str]) -> list[Asked]:
    """The open doubts that bear on these items, the biggest money first; the small ones too, last. `works`: the list, in one part or more."""
    whole, count = {}, {}
    for x in (x for w in works for x in w.lines if x.what != li.TOTAL):
        whole[x.item], count[x.item] = whole.get(x.item, 0.0) + x.quantity, count.get(x.item, 0) + 1

    def much(w: Work, s: Spot) -> float:
        """A total stands for what may be missing from it: as much as a line of it, on the average."""
        of = [w.lines[n - 1] for n in s.moves if w.lines[n - 1].item in items]
        of = [x for x in of if x.item != li.DOORWAY] or of
        return sum(1 / count[x.item] if x.what == li.TOTAL else x.quantity / whole[x.item] if whole[x.item] else 0.0 for x in of)
    found: dict[tuple, list[tuple[Work, Spot]]] = {}
    texts = {}
    for w in works:
        for q in w.open:
            for s in q.spots:
                if not (_whole(q.id, items) if q.id in WHOLE_JOB else any(w.lines[n - 1].item in items for n in s.moves)):
                    continue
                key = (q.id,) if q.id in WHOLE_JOB else (q.id, s.storey, s.place) if qs.touches(q.id) else (q.id, s.storey, s.text, s.choices)
                found.setdefault(key, []).append((w, s))
                texts[key] = TEXT.get(q.id, q.text)
    out = []
    for key, of in found.items():
        size = SIZE[key[0]]
        if size == MEDIUM and all(_cupboard(w, s) for w, s in of):
            size = SMALL
        out.append(Asked(key[0], texts[key], tuple(dict.fromkeys(_plain(s.text) for _, s in of)), tuple(of), size, sum(much(w, s) for w, s in of)))
    return sorted(out, key=lambda x: x.order)


def _plain(text: str) -> str:
    for a, b in SAID.items():
        text = text.replace(a, b)
    return text


def _whole(kind: str, items: Collection[str]) -> bool:
    return kind not in ABOUT or bool(set(ABOUT[kind]) & set(items))


def _cupboard(w: Work, s: Spot) -> bool:
    """Whether it is about small rooms and nothing else."""
    m, on = w.both[0].model, s.about[0]
    return bool(on) and all(i in m.rooms and m.rooms[i].outline_area < CUPBOARD_M2 for i in on)


def to_ask(found: Sequence[Asked], put: int) -> Asked | None:
    """The next one for a person, after so many put to them. A small one never fills up the ten."""
    return next((x for x in found if x.size != SMALL), None) if put < MOST else None


__all__ = ["BIG", "CUPBOARD_M2", "MEDIUM", "MOST", "SIZE", "SMALL", "WHOLE_JOB", "Asked", "doubts", "to_ask"]
