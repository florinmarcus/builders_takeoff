"""The spaces of a storey that no line of the list counts, by one rule for the second stop of the run and for the draft (design:
architecture/design/quantities.md, "Spaces left out"). It names them and changes no quantity."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from bim.joblist.held import SCRAP_M2, Held, is_listed

ADD = "If any of it should count, add its m2 to the floor and ceiling totals of the draft yourself, less what another room already covers: no answer can put it in yet."


@dataclass(frozen=True)
class Space:
    storey: str
    id: str                               # the room held, or the words of the doubt of one that was refused
    called: str                           # its name as printed, and its size
    m2: float | None                      # None: not known
    why: str

    @property
    def is_scrap(self) -> bool:
        return self.m2 is not None and self.m2 < SCRAP_M2


def not_counted(h: Held) -> list[Space]:
    """A stair, a lift, a void, a scrap, or a room the BIM model refused: storey by storey, the largest first, one of no known size after those. Not one a person said is nothing."""
    none = {(d.storey, x) for d in h.doubts if d.settled and d.kind in ("scrap", "room_lost") for x in (d.text, *d.about)}
    out = [Space(r.storey, r.id, f"{' + '.join(r.names) or 'a space with no name read'}, {r.outline_area or 0:.2f} m2", r.outline_area or 0.0, h.no_floor.get(r.id, ""))
           for r in h.model.rooms.values() if not is_listed(r)]
    out += [Space(st, words, called if m2 else f"{called}, of no known size", m2 or None, words) for (st, words), (called, m2) in h.lost_rooms.items()]
    storeys = list(h.model.storeys)
    return sorted((s for s in out if (s.storey, s.id) not in none), key=lambda s: (storeys.index(s.storey), -(s.m2 or 0.0)))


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


__all__ = ["ADD", "Space", "added_up", "named", "not_counted", "scraps"]
