"""A gate's question and its answer as files, and what an answer may hold (design: architecture/design/run.md, "An answer"). An answer that cannot be used is
refused with the reason; so is a word the gate does not know, a person's name among them."""
from __future__ import annotations

import json
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from bim.run.clock import TIMES

QUESTION, ANSWER, PICTURE = "question.json", "answer.json", "picture.png"
YES, SCALE, WRONG, OUT, NO, CHANGED = "yes", "another scale", "outline wrong", "leave it out", "no", "changed"


class Refused(ValueError):
    """An answer the run cannot use, and why."""


@dataclass(frozen=True)
class Page:
    """One page of one PDF, 1 for the first."""
    file: str
    page: int


@dataclass(frozen=True)
class Floor:
    """One floor plan, as gate 1 gave it. `scale`: a person's, with the gate it came from; none: code finds it. `schedules`: those a person listed, `listed` true
    also where the list is empty; `found`: those code found, with a person's yes."""
    name: str
    plan: Page
    box_mm: tuple[float, float, float, float]
    number: str
    scale: float | None = None
    sure: bool = False
    scale_gate: int | None = None
    ceilings: Page | None = None
    schedules: tuple[Page, ...] = ()
    plans: tuple[Page, ...] = ()
    listed: bool = False
    found: tuple[Page, ...] = ()

    def at(self, scale: float, sure: bool, gate: int) -> Floor:
        return replace(self, scale=scale, sure=sure, scale_gate=gate)

    @property
    def pages(self) -> tuple[Page, ...]:
        return self.plan, *((self.ceilings,) if self.ceilings else ()), *self.schedules, *self.plans, *self.found


def ask(folder: Path, question: Mapping, picture: Callable[[Path], None]) -> None:
    """The question and its picture, written once: the same question asked again changes neither."""
    folder.mkdir(parents=True, exist_ok=True)
    words, path, png = json.dumps({**question, "picture": PICTURE}, indent=1), folder / QUESTION, folder / PICTURE
    if path.exists() and path.read_text() == words and png.exists():
        return
    path.unlink(missing_ok=True)                              # last, so that a question on file always has its own picture
    picture(png)
    path.write_text(words)


def answered(folder: Path) -> dict | None:
    """The answer on file, as it was written. None: nobody answered yet."""
    path = folder / ANSWER
    if not path.exists():
        return None
    try:
        got = json.loads(path.read_text())
    except ValueError as e:
        raise Refused(f"{path}: it is no JSON ({e})") from e
    if not isinstance(got, dict):
        raise Refused(f"{path}: it holds no answer")
    return got


def sheets(got: Mapping, pages: Collection[Page], works: Sequence[str]) -> tuple[tuple[Floor, ...], tuple[str, ...]]:
    """Gate 1: the floors, lowest first, and the kinds of work that are not the person's."""
    _known(got, ("floors", "not_yours", "set_up"), "gate 1")
    _known(got.get("set_up") or {}, (), "gate 1, set_up")
    floors = tuple(_floor(x, pages) for x in _list(got.get("floors"), "gate 1, floors"))
    if not floors:
        raise Refused("gate 1 names no floor")
    if len({f.name.casefold() for f in floors}) < len(floors):
        raise Refused("gate 1: two floors have one name")
    out = tuple(_list(got.get("not_yours") or [], "gate 1, not_yours"))
    if lost := [x for x in out if x not in works]:
        raise Refused(f"gate 1, not_yours: {', '.join(map(str, lost))} is no kind of work; they are {', '.join(works)}")
    return floors, out


def _floor(x: Mapping, pages: Collection[Page]) -> Floor:
    if not isinstance(x, Mapping):
        raise Refused(f"gate 1: {x!r} is no floor")
    name = _words(x.get("name"), "gate 1: a floor's name")
    _known(x, ("name", "file", "page", "box_mm", "number", "scale", "sure", "ceilings", "schedules", "plans"), f"gate 1, {name}", timed=False)

    def page(p: object, what: str) -> Page:
        if not isinstance(p, Mapping) or (out := Page(p.get("file"), p.get("page", 1))) not in pages:
            raise Refused(f"gate 1, {name}: the {what} {p!r} is no page of the folder")
        _known(p, ("file", "page"), f"gate 1, {name}, the {what}", timed=False)
        return out
    box = x.get("box_mm")
    if not isinstance(box, list) or len(box) != 4 or not all(_number(v) for v in box) or not (box[0] < box[2] and box[1] < box[3]):
        raise Refused(f"gate 1, {name}: box_mm must be the plan's left, top, right and bottom on the sheet, in mm")
    scale = _scale(x["scale"], f"gate 1, {name}") if x.get("scale") is not None else None
    return Floor(name, page({"file": x.get("file"), "page": x.get("page", 1)}, "plan"), tuple(box), _words(x.get("number"), f"gate 1, {name}: the sheet's own number"), scale, _sure(x, f"gate 1, {name}"),
                 1 if scale else None, page(x["ceilings"], "ceiling plan") if x.get("ceilings") else None, *(tuple(page(p, what) for p in _list(x.get(k) or [], f"gate 1, {name}, {k}"))
                                                                                                               for k, what in (("schedules", "schedule"), ("plans", "plan"))),
                 listed=x.get("schedules") is not None)


@dataclass(frozen=True)
class Schedules:
    """What a person said of the schedules code found."""
    says: str
    add: tuple[Page, ...] = ()
    take_off: tuple[Page, ...] = ()


def schedules(got: Mapping, says: Sequence[str], proposed: Mapping[Page, Page], pages: Collection[Page]) -> Schedules:
    """Gate 1, the second question. `proposed`: each page shown, and each that prints the same, with the one it is shown as."""
    at, word = "gate 1, schedules", got.get("says")
    if word not in says:
        raise Refused(f"{at}: says {word!r}; it is one of {', '.join(says)}")
    _known(got, ("says", *(("add", "take_off") if word == CHANGED else ())), at)

    def those(k: str) -> list[Page]:
        out = []
        for p in _list(got.get(k) or [], f"{at}, {k}"):
            _known(p, ("file", "page"), f"{at}, {k}", timed=False)
            if (page := Page(p.get("file"), p.get("page", 1))) not in pages:
                raise Refused(f"{at}, {k}: {p!r} is no page of the folder")
            out.append(page)
        return out
    add, off = those("add"), those("take_off")
    if lost := [p for p in off if p not in proposed]:
        raise Refused(f"{at}, take_off: {lost[0].file} page {lost[0].page} is not proposed; a page listed in the first answer is taken out there")
    if word == CHANGED and not (add or off):
        raise Refused(f"{at}: \"{CHANGED}\" adds nothing and takes nothing off")
    return Schedules(word, tuple(add), tuple(proposed[p] for p in off))


@dataclass(frozen=True)
class Look:
    """What a person said of one floor's scale and outline."""
    says: str
    scale: float | None = None
    sure: bool = False
    where: str = ""


def look(got: Mapping, floor: str, says: Sequence[str]) -> Look:
    """Gate 2. `says`: what it could be answered with; where no scale is known, there is no outline to be right or wrong."""
    at, word = f"gate 2, {floor}", got.get("says")
    if word not in says:
        raise Refused(f"{at}: says {word!r}; it is one of {', '.join(says)}")
    _known(got, ("says", *{SCALE: ("scale", "sure"), WRONG: ("where",)}.get(word, ())), at)
    if word == SCALE:
        return Look(word, _scale(got.get("scale"), at), _sure(got, at))
    return Look(word, where=_words(got.get("where"), f"{at}: where the outline is wrong") if word == WRONG else "")


def doubt(got: Mapping, places: Sequence[str], choices: Collection[str]) -> dict[str, str]:
    """Gate 3: a choice for each place."""
    _known(got, ("choice", "places"), "gate 3")
    if ("choice" in got) == ("places" in got):
        raise Refused("gate 3: give one choice for all its places, or a choice for each of its places")
    said = dict.fromkeys(places, got["choice"]) if "choice" in got else got["places"]
    if not isinstance(said, Mapping) or set(said) != set(places):
        raise Refused(f"gate 3: places must name each of {', '.join(places)}")
    if lost := [c for c in said.values() if c not in choices]:
        raise Refused(f"gate 3: {lost[0]!r} is no choice; they are {', '.join(choices)}")
    return dict(said)


def _known(got: Mapping, words: Collection[str], at: str, timed: bool = True) -> None:
    if not isinstance(got, Mapping):
        raise Refused(f"{at}: {got!r} is no answer")
    if lost := sorted(set(got) - set(words) - set(TIMES if timed else ())):
        raise Refused(f"{at}: it may not hold {', '.join(map(repr, lost))}")
    if timed:
        for p in _list(got.get("pauses") or [], f"{at}, pauses"):
            _known(p, ("from", "to"), f"{at}, a pause", timed=False)


def _list(x: object, at: str) -> list:
    if not isinstance(x, list):
        raise Refused(f"{at}: it must be a list")
    return x


def _words(x: object, what: str) -> str:
    if not isinstance(x, str) or not x.strip():
        raise Refused(f"{what} is missing")
    return x.strip()


def _number(x: object) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool)


def _scale(x: object, at: str) -> float:
    if not _number(x) or not x > 1:
        raise Refused(f"{at}: scale must be a number, 50 for 1:50")
    return x


def _sure(x: Mapping, at: str) -> bool:
    if not isinstance(x.get("sure", False), bool):
        raise Refused(f"{at}: sure is true or false")
    return x.get("sure", False)


__all__ = ["ANSWER", "CHANGED", "NO", "OUT", "PICTURE", "QUESTION", "SCALE", "TIMES", "WRONG", "YES", "Floor", "Look", "Page", "Refused", "Schedules", "answered", "ask", "doubt", "look", "schedules", "sheets"]
