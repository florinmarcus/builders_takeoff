"""The other open questions that stand beside the one a person is asked at the third stop, so that one answer can also serve the places it is true of (W1.523;
design: architecture/design/run.md, "One answer, more places"). The session says by id which; code only lists them, and takes nothing by itself."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from bim.joblist import questions as qs
from bim.run.money import BIG, SMALL, Asked

FREE = (qs.SETTLES, qs.KEPT)              # an answer that takes nothing off, adds nothing and changes nothing


class Beside(NamedTuple):
    """One place of another open question. `id`: what the session names it by, and the number on the picture."""
    id: str
    of: Asked
    place: str


def still_open(left: Sequence[Asked], now: Asked) -> list[Beside]:
    """Every place of the other big and medium questions, the dearest first."""
    places = [(x, p) for x in left if x is not now and x.size != SMALL for p in x.places]
    return [Beside(f"a{n}", x, p) for n, (x, p) in enumerate(places, 1)]


def needs_yes(x: Asked, choice: qs.Choice) -> bool:
    """Whether the person must say yes before this answer is carried to a place of this question."""
    return choice.key != qs.UNKNOWN and (x.size == BIG or choice.does not in FREE)


def asked(beside: Sequence[Beside], keys: Mapping[str, str]) -> dict:
    """What the question's file says of them. `keys`: the mark of each floor's reading."""
    def one(b: Beside) -> dict:
        spots = [s for s in b.of.spots if s.place == b.place]
        floors = list(dict.fromkeys(s.storey for s in spots))
        return {"id": b.id, "place": b.place, "question": b.of.question, "size": b.of.size, "floors": floors, "text": b.of.text,
                "says": list(dict.fromkeys(s.text for s in spots)),
                "choices": [{"key": c.key, "words": c.words, "then": qs.THEN[c.does], "needs_yes": needs_yes(b.of, c)} for c in b.of.choices],
                "stands_on": {s: keys[s] for s in b.of.storeys if s in floors}}
    return {"also_open": [one(b) for b in beside]} if beside else {}


def picture(floor: int | str) -> str:
    """The name of a floor's picture of them, beside the question's own. By number: a floor's name may hold what no file name may."""
    return f"also-{floor}.png"


def draw(beside: Sequence[Beside], floors: Sequence[str], show: Callable[[str, list[Beside], Path], None], folder: Path) -> None:
    """A picture for each floor that has one of them, each place marked with its id."""
    for old in folder.glob(picture("*")):
        old.unlink()
    for n, name in enumerate(floors, 1):
        if on := [b for b in beside if any(s.place == b.place and s.storey == name for s in b.of.spots)]:
            show(name, on, folder / picture(n))


__all__ = ["Beside", "asked", "draw", "needs_yes", "picture", "still_open"]
