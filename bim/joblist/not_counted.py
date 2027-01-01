"""The spaces of a storey that no line of the list counts, by one rule for the second stop of the run and for the draft (design:
architecture/design/quantities.md, "Spaces left out"). It names them and changes no quantity."""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.floor_said import most_floor
from bim.bimmodel.regions import Region
from bim.bimmodel.room_rules import OVERLAP_M2
from bim.bimmodel.seen_through import round_space, spaces_between
from bim.joblist import floor_said as fs
from bim.joblist.doubts import Doubt
from bim.joblist.held import SCRAP_M2, Held, is_listed
from bim.joblist.places import UNDER_M2
from bim.joblist.stairs import Seen

ADD = "If any of it should count, add its m2 to the floor and ceiling totals of the draft yourself, less what another room already covers: no answer can put it in yet."
SAY = "If any of it should count, say how much at the second stop, or add its m2 to the floor and ceiling totals of the draft yourself, less what another room already covers."


ROUGH = re.compile(r"^About ([\d.]+) m2 between these walls")             # the size in the words of the doubt `space`, as `doubts.of_reader` writes them
IN_NO_ROOM = "between walls, in no room"
LARGE_M2 = 4.0                            # one as large as this is named also where the walls do not show that it is inside (a guess: rules-register.md)
ROUGH_PCT = 10                            # refused rooms fill a space where their sizes as read come to within this much of its rough one (a guess: rules-register.md)


@dataclass(frozen=True)
class Space:
    storey: str
    id: str                               # the room held, or the words of the doubt of one that was refused
    called: str                           # its name as printed, and its size
    m2: float | None                      # None: not known
    why: str
    place: str = ""                       # what an answer names it by; empty: no answer can put it in
    at: tuple[float, float] | None = None                     # a space between walls that is in no room: a point in it, metres on the plan, as it has no outline. Its size is rough

    is_inside: bool = True                # False: a space between walls that they do not show to be inside the house: a room, or outside, we cannot tell

    @property
    def add(self) -> str:
        return SAY if self.place else ADD

    @property
    def is_scrap(self) -> bool:
        return self.m2 is not None and self.m2 < SCRAP_M2


def not_counted(h: Held) -> list[Space]:
    """A stair, a lift, a void, a scrap, a room the BIM model refused, or a space between walls that is in no room: storey by storey, the largest first, one of no known size after those. Not one that a person judged."""
    none = {(d.storey, x) for d in h.doubts if d.settled and d.kind in ("scrap", "room_lost") for x in (d.text, *d.about)}
    out = [Space(r.storey, r.id, fs.called(r), r.outline_area or 0.0, h.no_floor.get(r.id, ""), fs.place_of(r) if r.id in h.no_floor and most_floor(h.model, r.id) >= OVERLAP_M2 else "")
           for r in h.model.rooms.values() if not is_listed(r) and r.id not in h.model.floor_said]
    out += [Space(st, words, called if m2 else f"{called}, of no known size", m2 or None, words) for (st, words), (called, m2) in h.lost_rooms.items()]
    out += _in_no_room(h)
    storeys = list(h.model.storeys)
    return sorted((s for s in out if (s.storey, s.id) not in none), key=lambda s: (storeys.index(s.storey), -(s.m2 or 0.0)))


def _in_no_room(h: Held) -> list[Space]:
    """What the floor check alone saw, by the doubt `space` that nobody has settled. Not where a room is held after all, nor where the refused rooms in the same empty space fill it: they are
    named, and their sizes were read. Else a refused room that may be a part of it is said beside it. Where the walls round it do not show that it is inside the house
    (`seen_through.py`), a large one is named with that we cannot tell, and a small one keeps its question and is on no list."""
    out, walls, spaces = [], {}, {}                           # by storey: its walls and the empty spaces between them, worked out once
    for d in (d for d in h.doubts if d.kind == "space" and not d.settled and d.at):
        size = ROUGH.match(d.text)
        m2 = float(size[1]) if size else None
        if m2 is not None and m2 < SCRAP_M2 or _is_held(h, d):
            continue
        if d.storey not in spaces:
            walls[d.storey] = [w for w in h.model.walls.values() if w.storey == d.storey]
            spaces[d.storey] = spaces_between(walls[d.storey])
        around = round_space(spaces[d.storey], walls[d.storey], (r for r in h.model.rooms.values() if r.storey == d.storey), d.at)
        is_inside = around is not None and around.is_inside
        if not is_inside and (m2 or 0.0) < LARGE_M2:
            continue
        refused = [(x, *h.lost_rooms[x.storey, x.text]) for x in h.doubts if x.kind == "room_lost" and x.storey == d.storey and not x.settled and (x.storey, x.text) in h.lost_rooms]
        same = _in_one(spaces[d.storey], d.at, [x.at for x, *_ in refused if x.at])
        within = [(called, size_) for x, called, size_ in refused if x.at in same]
        if m2 is not None and within and sum(size_ or 0.0 for _, size_ in within) >= (1 - ROUGH_PCT / 100) * m2:
            continue
        may = [*(called for called, _ in within), *(called for x, called, _ in refused if not x.at)]             # one with no place on the plan may be anywhere
        called = _rough([m2], is_inside) + (f", which may hold {' and '.join(may)}" if may else "")
        out.append(Space(d.storey, d.text, called, m2, d.text, at=d.at, is_inside=is_inside))
    return out


def _is_held(h: Held, d: Doubt) -> bool:
    """Whether a room is held after all where the doubt is."""
    return any(r.storey == d.storey and r.points and g.point_in(d.at, r.points) for r in h.model.rooms.values())


def _rough(sizes: Sequence[float | None], is_inside: bool) -> str:
    """Spaces between walls in no room, each by its rough size; and that we cannot tell what they are, where the walls do not say."""
    what = "it is a room" if len(sizes) == 1 else "they are rooms"
    return f"{' and '.join(map(about, sizes))} {IN_NO_ROOM}{'' if is_inside else f' (we cannot tell if {what} or outside)'}"


def about(m2: float | None) -> str:
    return "a space of no known size" if m2 is None else f"about {m2:.1f} m2"


def _in_one(spaces: Sequence[Region], at: tuple[float, float], others: Sequence[tuple[float, float]]) -> set[tuple[float, float]]:
    """Those of the others that lie in the same one of these empty spaces."""
    return {p for r in spaces if g.point_in(at, r.points) for p in others if g.point_in(p, r.points)}


def asked(h: Held, stairs: Sequence[Seen] = ()) -> list[dict]:
    """Those a person may say how much of is floor, each with a letter for the picture. Not a scrap, nor a room the BIM model refused: it may lie over one we hold.
    `stairs`: as the stairs step measured them on that plan; what of them is drawn in the space stands beside it as a help, and nothing is worked out from it."""
    steps = [[list(s.outline)] for s in stairs if s.is_stair and s.measured]
    def stair(i: str) -> dict:
        m2 = g.area_where([h.model.rooms[i].points, *steps], lambda s: s[0] and any(s[1:]))[0] if steps else 0.0
        return {"stair_m2": round(m2, 2)} if m2 > UNDER_M2 else {}
    of = [s for s in not_counted(h) if s.place]
    return [{"letter": f"{chr(65 + n % 26)}{n // 26 or ''}", "space": s.place, "called": s.called, "most_m2": round(most_floor(h.model, s.id), 2), **stair(s.id)} for n, s in enumerate(of)]


def scraps(of: Sequence[Space]) -> str:
    """Those too small to name, as one count; empty: none."""
    n = sum(s.is_scrap for s in of)
    return f"{n} scrap{'s' * (n > 1)} under {SCRAP_M2} m2" if n else ""


def named(of: Sequence[Space]) -> list[str]:
    """Each with its size; those of which we cannot tell whether they are inside as one, in the place of the first, but for one that may hold a refused room;
    and the scraps last."""
    unsure, small = [s for s in of if not s.is_inside and s.called == _rough([s.m2], False)], scraps(of)
    out = [s.called if s not in unsure else _rough([x.m2 for x in unsure], False) for s in of if not s.is_scrap and s not in unsure[1:]]
    return [*out, *([f"and {small}" if out else small] if small else [])]


def added_up(of: Sequence[Space]) -> str:
    """How many and how much, as a total says it. A rough size is never added to a measured one, nor to another."""
    large = [s for s in of if not s.is_scrap and not s.at]
    known = [s.m2 for s in large if s.m2 is not None]
    parts = [f"{len(known)} space{'s' * (len(known) > 1)}, {sum(known):.2f} m2"] if known else []
    parts += [f"{n} of no known size"] if (n := len(large) - len(known)) else []
    for is_inside in (True, False):
        parts += [_rough(sizes, is_inside)] if (sizes := [s.m2 for s in of if s.at and s.is_inside == is_inside]) else []
    return ", and ".join((*parts, *([small] if (small := scraps(of)) else [])))


def marks(of: Sequence[Space]) -> list[dict]:
    """Each space between walls that is in no room, for the picture: a point in it, metres on the plan, and what stands beside the mark. It has no outline."""
    return [{"at": list(s.at), "words": f"{about(s.m2)}, in no room{'' if s.is_inside else ': a room, or outside?'}"} for s in of if s.at]


__all__ = ["ADD", "LARGE_M2", "SAY", "Space", "about", "added_up", "asked", "marks", "named", "not_counted", "scraps"]
