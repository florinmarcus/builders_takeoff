"""The spaces of a storey that no line of the list counts, by one rule for the second stop of the run and for the draft (design:
architecture/design/quantities.md, "Spaces left out"). It names them and changes no quantity."""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.floor_said import most_floor
from bim.bimmodel.regions import empty_regions, open_spaces
from bim.bimmodel.room_rules import OVERLAP_M2
from bim.joblist import floor_said as fs
from bim.joblist.held import SCRAP_M2, Held, is_listed
from bim.joblist.places import UNDER_M2
from bim.joblist.stairs import Seen

ADD = "If any of it should count, add its m2 to the floor and ceiling totals of the draft yourself, less what another room already covers: no answer can put it in yet."
SAY = "If any of it should count, say how much at gate 2, or add its m2 to the floor and ceiling totals of the draft yourself, less what another room already covers."


ROUGH = re.compile(r"^About ([\d.]+) m2 between these walls")             # the size in the words of the doubt `space`, as `doubts.of_reader` writes them
IN_NO_ROOM = "between walls, in no room"
MOST = 0.5                                # a refused room is the space it lies in only where its size as read is over this much of the rough one


@dataclass(frozen=True)
class Space:
    storey: str
    id: str                               # the room held, or the words of the doubt of one that was refused
    called: str                           # its name as printed, and its size
    m2: float | None                      # None: not known
    why: str
    place: str = ""                       # what an answer names it by; empty: no answer can put it in
    at: tuple[float, float] | None = None                     # a space between walls that is in no room: a point in it, metres on the plan, as it has no outline. Its size is rough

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
    """What the floor check alone saw, by the doubt `space` that nobody has settled. Not where a room is held after all, nor where one that was refused is the same empty space: it is named, and its size was read."""
    out = []
    for d in (d for d in h.doubts if d.kind == "space" and not d.settled and d.at):
        size = ROUGH.match(d.text)
        if size is None or (m2 := float(size[1])) < SCRAP_M2 or any(r.storey == d.storey and r.points and g.point_in(d.at, r.points) for r in h.model.rooms.values()):
            continue
        refused = [x.at for x in h.doubts if x.kind == "room_lost" and x.storey == d.storey and not x.settled and x.at and ((h.lost_rooms.get((x.storey, x.text)) or ("", None))[1] or 0.0) > MOST * m2]
        if refused and _in_one(h, d.storey, d.at, refused):
            continue
        out.append(Space(d.storey, d.text, f"about {size[1]} m2 {IN_NO_ROOM}", m2, d.text, at=d.at))
    return out


def _in_one(h: Held, st: str, at: tuple[float, float], others: Sequence[tuple[float, float]]) -> bool:
    """Whether one of the others lies in the same empty space between the walls held, closed all round or open by a gap."""
    walls = [w for w in h.model.walls.values() if w.storey == st]
    return any(g.point_in(at, r.points) and any(g.point_in(p, r.points) for p in others) for r in (*empty_regions(walls), *open_spaces(walls)))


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
    """Each with its size, and the scraps last."""
    out, small = [s.called for s in of if not s.is_scrap], scraps(of)
    return [*out, *([f"and {small}" if out else small] if small else [])]


def added_up(of: Sequence[Space]) -> str:
    """How many and how much, as a total says it. A rough size is never added to a measured one, nor to another."""
    large, rough = [s for s in of if not s.is_scrap and not s.at], [s.called.removesuffix(f" {IN_NO_ROOM}") for s in of if s.at]
    known = [s.m2 for s in large if s.m2 is not None]
    parts = [*([f"{len(known)} space{'s' * (len(known) > 1)}, {sum(known):.2f} m2"] if known else []), *([f"{n} of no known size"] if (n := len(large) - len(known)) else []), *([f"{' and '.join(rough)} {IN_NO_ROOM}"] if rough else []), *([small] if (small := scraps(of)) else [])]
    return ", and ".join(parts)


__all__ = ["ADD", "SAY", "Space", "added_up", "asked", "named", "not_counted", "scraps"]
