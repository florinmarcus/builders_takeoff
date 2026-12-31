"""The spaces of a storey that no line of the list counts, by one rule for the second stop of the run and for the draft (design:
architecture/design/quantities.md, "Spaces left out"). It names them and changes no quantity."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from bim.bimmodel import geometry as g
from bim.bimmodel.floor_said import most_floor
from bim.bimmodel.room_rules import OVERLAP_M2
from bim.joblist import floor_said as fs
from bim.joblist.held import SCRAP_M2, Held, is_listed
from bim.joblist.places import UNDER_M2
from bim.joblist.stairs import Seen

ADD = "If any of it should count, add its m2 to the floor and ceiling totals of the draft yourself, less what another room already covers: no answer can put it in yet."
SAY = "If any of it should count, say how much at gate 2, or add its m2 to the floor and ceiling totals of the draft yourself, less what another room already covers."


@dataclass(frozen=True)
class Space:
    storey: str
    id: str                               # the room held, or the words of the doubt of one that was refused
    called: str                           # its name as printed, and its size
    m2: float | None                      # None: not known
    why: str
    place: str = ""                       # what an answer names it by; empty: no answer can put it in

    @property
    def add(self) -> str:
        return SAY if self.place else ADD

    @property
    def is_scrap(self) -> bool:
        return self.m2 is not None and self.m2 < SCRAP_M2


def not_counted(h: Held) -> list[Space]:
    """A stair, a lift, a void, a scrap, or a room the BIM model refused: storey by storey, the largest first, one of no known size after those. Not one that a person judged."""
    none = {(d.storey, x) for d in h.doubts if d.settled and d.kind in ("scrap", "room_lost") for x in (d.text, *d.about)}
    out = [Space(r.storey, r.id, fs.called(r), r.outline_area or 0.0, h.no_floor.get(r.id, ""), fs.place_of(r) if r.id in h.no_floor and most_floor(h.model, r.id) >= OVERLAP_M2 else "")
           for r in h.model.rooms.values() if not is_listed(r) and r.id not in h.model.floor_said]
    out += [Space(st, words, called if m2 else f"{called}, of no known size", m2 or None, words) for (st, words), (called, m2) in h.lost_rooms.items()]
    storeys = list(h.model.storeys)
    return sorted((s for s in out if (s.storey, s.id) not in none), key=lambda s: (storeys.index(s.storey), -(s.m2 or 0.0)))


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
    """How many and how much, as a total says it."""
    large = [s for s in of if not s.is_scrap]
    known = [s.m2 for s in large if s.m2 is not None]
    parts = [*([f"{len(known)} space{'s' * (len(known) > 1)}, {sum(known):.2f} m2"] if known else []), *([f"{n} of no known size"] if (n := len(large) - len(known)) else []), *([small] if (small := scraps(of)) else [])]
    return ", and ".join(parts)


__all__ = ["ADD", "SAY", "Space", "added_up", "asked", "named", "not_counted", "scraps"]
