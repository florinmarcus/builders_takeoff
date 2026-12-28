"""Item to NRM 1 section, by number only (design: architecture/design/quantities.md, "NRM"). A table beside the list: no line knows it. No code where the item does not surely map."""
from __future__ import annotations

from bim.joblist import lines as li

NRM1 = {li.INSIDE_DOOR: "2.8.1", li.OUTSIDE_DOOR: "2.6.2", li.WALL_GROSS: "2.7.1", li.ROOM_WALLS: "3.1.1"}      # 2.7.1 leaves openings in; less them is NRM 2 section 20


def section(line: li.Line) -> str | None:
    return NRM1.get(line.item)


__all__ = ["section"]
