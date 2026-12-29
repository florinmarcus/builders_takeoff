"""What the list takes (`bim/joblist/printed.py`): each storey's heights, ceilings and levels, with the questions beside them (design:
architecture/design/heights.md, "Handed on")."""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from bim.reader.job.heights.settle import (
    CAUSES,
    DISAGREE,
    NOT_PRINTED,
    NOT_SURE,
    Height,
    Room,
    Settled,
)

LOOKS = "; picked by id, the same in two looks"
TEXT = {NOT_SURE: "What is the floor to ceiling height here? We could not tell which printed number it is.",
        DISAGREE: "Which floor to ceiling height is right? The sheets print two.",
        NOT_PRINTED: "What is the floor to ceiling height here? We found none printed for it on the sheets."}

LEVELS = "What is the storey's floor level, and its height from floor to floor? We could not tell which printed numbers they are."


def hand_on(storeys: Sequence[tuple[Settled, Sequence[Room], float]]) -> dict:
    """For each storey (what was settled, its rooms, its plan's scale); and the house's questions, one a cause."""
    return {"storeys": [_storey(*x) for x in storeys], "questions": _questions([(s, {r.id: r.name for r in rooms}) for s, rooms, _ in storeys])}


def _storey(s: Settled, rooms: Sequence[Room], scale: float) -> dict:
    names = Counter(r.name for r in rooms)
    ref = {r.id: r.name if names[r.name] == 1 else [round(r.at[0] * scale / 1000, 3), round(-r.at[1] * scale / 1000, 3)] for r in rooms}
    whole = s.rest if s.rest and not s.sloping and not s.no_ceiling and not any(q.rooms for q in s.asked) else None
    items = [_item(whole)] if whole else []
    called = {r.id: r.name for r in rooms}

    def of(ids: Sequence[str]) -> dict:
        """The rooms; and, where one goes by a place, all their names, so that the list can check it stands in a room of that name."""
        return {"rooms": [ref[i] for i in ids], **({"called": [called[i] for i in ids]} if any(names[called[i]] > 1 for i in ids) else {})}
    items += [{**_item(h), **of(h.rooms)} for h in s.heights if not whole or h.metres != whole.metres]
    return {"name": s.storey, "by_eye": items, "assumed": [{**_item(h), **of(h.rooms)} for h in s.assumed],
            "ceilings": [{"kind": "ceiling", **of(s.sloping), "word": "sloping or stepped"}] if s.sloping else [],
            "asked": [{"cause": q.cause, "says": q.says, **of(q.rooms)} for q in s.asked],
            "levels": {"floor_level": _level(s.floor), "floor_to_floor": _level(s.floor_to_floor)}}


def _item(h: Height) -> dict:
    return {"kind": "height", "of": "ceiling", "number": h.metres, "sheet": h.sheet, "page": h.page, "basis": h.basis.value, "how": f"{h.basis.value}: {h.how}{LOOKS}"}


def _level(h: Height | None) -> dict | None:
    return h and {"number": h.metres, "basis": h.basis.value, "sheet": h.sheet, "page": h.page, "how": h.how}


def _questions(storeys: Sequence[tuple[Settled, dict[str, str]]]) -> list[dict]:
    out = []
    for cause in CAUSES:
        said = [(s.storey, [name[i] for i in q.rooms], q.says) for s, name in storeys for q in s.asked if q.cause == cause]
        if said:
            where = "; ".join(f"{st}, {', '.join(rooms)}" + (f": {says}" if says else "") for st, rooms, says in said if rooms)
            levels = ", ".join(st for st, rooms, _ in said if not rooms)       # one question still, in the words of what is asked
            text = " ".join(f"{words} {of}." for words, of in ((TEXT[cause], where), (LEVELS, levels)) if of)
            out.append({"cause": cause, "text": text, "rooms": [[st, *rooms] for st, rooms, _ in said]})
    return out
