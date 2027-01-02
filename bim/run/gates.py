"""A gate's question and its answer as files, and what an answer may hold (design: architecture/design/run.md, "An answer"). An answer that cannot be used is
refused with the reason; so is a word the gate does not know, a person's name among them."""
from __future__ import annotations

import datetime as dt
import json
import re
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import partial
from pathlib import Path

from bim import faults
from bim.joblist.floor_said import PLACE, FloorAnswer
from bim.run import whole
from bim.run.clock import TIMES

STOP = {1: "the first stop", 2: "the second stop", 3: "the third stop"}                  # as a person is told of a gate
QUESTION, ANSWER, PICTURE = "question.json", "answer.json", "picture.png"
YES, NEARLY, SCALE, WRONG, OUT = "yes", "nearly", "another scale", "outline wrong", "leave it out"
MEASURED = (YES, NEARLY)                   # the floor is measured, and the answer may speak of its spaces and its walls
FIRST = "the first reading"                # of a floor read twice: that one stands, with what was said of it
PUT_RIGHT = "put right"
ITSELF = 0.5                               # two boxes on one page that share so much of the smaller are one plan
NONE, ALL = "none", "all"                  # how much of a space that is not counted is floor; or a number of m2


class Refused(faults.BadAnswer):
    """An answer the run cannot use, and why."""


@dataclass(frozen=True)
class Page:
    """One page of one PDF, 1 for the first."""
    file: str
    page: int


@dataclass(frozen=True)
class OldPlan:
    """The plan of a floor as it is now, which a person named. `scale` None: that of the new plan."""
    page: Page
    box_mm: tuple[float, float, float, float]
    scale: float | None = None


@dataclass(frozen=True)
class Floor:
    """One floor plan, as gate 1 gave it. `scale`: a person's, with the gate it came from; none: code finds it."""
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
    old: OldPlan | None = None            # no reading stands on it
    again: bool = False                   # its second reading, which a person asked for after it was read whole
    nearly: str = ""                      # what a person said is wrong with its outline, which is nearly right (W1.593)
    said: tuple[FloorAnswer, ...] = ()    # gate 2, of its spaces that are not counted; no reading stands on it
    told: Mapping[str, object] = field(default_factory=dict)             # gate 2, by the key of each question of `floor_questions`; nor on this

    def at(self, scale: float, sure: bool, gate: int) -> Floor:
        return replace(self, scale=scale, sure=sure, scale_gate=gate)

    @property
    def pages(self) -> tuple[Page, ...]:
        return self.plan, *((self.ceilings,) if self.ceilings else ()), *self.schedules, *self.plans, *((self.old.page,) if self.old else ())


def ask(folder: Path, question: Mapping, picture: Callable[[Path], None] | None) -> None:
    """The question and its picture, written once: the same question asked again changes neither. No `picture`: it is drawn each time it is shown, and none is kept."""
    folder.mkdir(parents=True, exist_ok=True)
    words, path, png = json.dumps({**question, **({"picture": PICTURE} if picture else {})}, indent=1), folder / QUESTION, folder / PICTURE
    had = path.read_text(encoding="utf-8") if path.exists() else None
    if had == words and (png.exists() or not picture):
        return
    if picture:
        if had is not None:                                   # none there: another start may be writing it now
            path.unlink(missing_ok=True)
        whole.by_way_of(png, picture)
    whole.write(path, words)                                  # last, so that a question on file always has its own picture


def _once(path: Path, pairs: list[tuple[str, object]]) -> dict:
    """A name that stands twice in one place of an answer: JSON would keep the last and lose the first without a word."""
    if len(out := dict(pairs)) < len(pairs):
        raise Refused(f"{path}: one name stands twice in one place of the answer. Write it once, with all that belongs to it")
    return out


def answered(folder: Path) -> dict | None:
    """The answer on file, as it was written. None: nobody answered yet."""
    path = folder / ANSWER
    if not path.exists():
        return None
    try:
        got = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=partial(_once, path))
    except Refused:
        raise
    except ValueError as e:
        raise Refused(f"{path}: it is no JSON ({e})") from e
    if not isinstance(got, dict):
        raise Refused(f"{path}: it holds no answer")
    return got


@dataclass(frozen=True)
class WhatJob:
    """What a person said the job is. `kind` empty: as it was offered; `old` None: the pages of the old house as they were shown."""
    kind: str
    old: tuple[Page, ...] | None
    when: str


def what_job(got: Mapping, says: Sequence[str], kinds: Collection[str], pages: Collection[Page]) -> WhatJob:
    """Gate 1, first question. `says`: what it could be answered with; where no kind is offered there is nothing to say yes to."""
    at, word = "the first stop, what the job is", got.get("says")
    if word not in says:
        raise Refused(f"{at}: says {word!r}; it is {' or '.join(map(repr, says))}")
    _known(got, ("says", *(("kind", "old") if word == PUT_RIGHT else ())), at)
    if word == PUT_RIGHT and got.get("kind") not in kinds:
        raise Refused(f"{at}: kind {got.get('kind')!r}; it is one of {', '.join(kinds)}")
    old = None if got.get("old") is None else tuple(dict.fromkeys(_page(p, pages, at, "page of the old house") for p in _list(got["old"], f"{at}, old")))
    return WhatJob(got.get("kind", ""), old, when(got, at, "with what the job is"))


def _page(p: object, pages: Collection[Page], at: str, what: str) -> Page:
    if not isinstance(p, Mapping) or (out := Page(p.get("file"), p.get("page", 1))) not in pages:
        raise Refused(f"{at}: the {what} {p!r} is no page of the folder")
    _known(p, ("file", "page"), f"{at}, the {what}", timed=False)
    return out


def slug(name: str) -> str:
    """A floor's name as its folder has it."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "floor"


def sheets(got: Mapping, pages: Collection[Page], works: Sequence[str]) -> tuple[tuple[Floor, ...], tuple[str, ...]]:
    """Gate 1: the floors, lowest first, and the kinds of work that are not the person's."""
    _known(got, ("floors", "not_yours", "set_up", "by_type", "only_a_part", "not_my_floors"), "the first stop")
    _known(got.get("set_up") or {}, (), "the first stop, set_up")
    floors = tuple(_floor(x, pages) for x in _list(got.get("floors"), "the first stop, floors"))
    if not floors:
        raise Refused("the first stop names no floor")
    if len({f.name.casefold() for f in floors}) < len(floors):
        raise Refused("the first stop: two floors have one name")
    for n, f in enumerate(floors):                            # one folder would hold the readings of both
        if other := next((x.name for x in floors[:n] if slug(x.name) == slug(f.name)), None):
            raise Refused(f"the first stop: the floors {other!r} and {f.name!r} differ in signs alone: give one of them another word")
    if why := next((why for f in floors if f.old for why in _new_work(f.old, floors)), ""):
        raise Refused(f"the first stop, {why}. Its walls would all be said to stand. Leave it out, or give the page of the old plan alone")
    out = tuple(_list(got.get("not_yours") or [], "the first stop, not_yours"))
    if lost := [x for x in out if x not in works]:
        raise Refused(f"the first stop, not_yours: {', '.join(map(str, lost))} is no kind of work; they are {', '.join(works)}")
    return floors, out


def _floor(x: Mapping, pages: Collection[Page]) -> Floor:
    if not isinstance(x, Mapping):
        raise Refused(f"the first stop: {x!r} is no floor")
    name = _words(x.get("name"), "the first stop: a floor's name")
    _known(x, ("name", "file", "page", "box_mm", "number", "scale", "sure", "ceilings", "schedules", "plans", "old"),
           f"the first stop, {name}", timed=False)

    def page(p: object, what: str) -> Page:
        return _page(p, pages, f"the first stop, {name}", what)
    plan, box = page({"file": x.get("file"), "page": x.get("page", 1)}, "plan"), _box(x, f"the first stop, {name}")
    scale = _scale(x["scale"], f"the first stop, {name}") if x.get("scale") is not None else None
    return Floor(name, plan, box, _words(x.get("number"), f"the first stop, {name}: the sheet's own number"), scale, _sure(x, f"the first stop, {name}"),
                 1 if scale else None, page(x["ceilings"], "ceiling plan") if x.get("ceilings") else None, *(tuple(page(p, what) for p in _list(x.get(k) or [], f"the first stop, {name}, {k}"))
                                                                                                               for k, what in (("schedules", "schedule"), ("plans", "plan"))),
                 old=_old(x["old"], pages, f"the first stop, {name}, old") if x.get("old") is not None else None)


def _box(x: Mapping, at: str) -> tuple[float, float, float, float]:
    box = x.get("box_mm")
    if not isinstance(box, list) or len(box) != 4 or not all(_number(v) for v in box) or not (box[0] < box[2] and box[1] < box[3]):
        raise Refused(f"{at}: box_mm must be the plan's left, top, right and bottom on the sheet, in mm")
    return tuple(box)


def _old(x: object, pages: Collection[Page], at: str) -> OldPlan:
    if not isinstance(x, Mapping):
        raise Refused(f"{at}: {x!r} is no old plan")
    _known(x, ("file", "page", "box_mm", "scale"), at, timed=False)
    return OldPlan(_page({"file": x.get("file"), "page": x.get("page", 1)}, pages, at, "old plan"), _box(x, at), _scale(x["scale"], at) if x.get("scale") is not None else None)


def _new_work(old: OldPlan, floors: Sequence[Floor]) -> Iterator[str]:
    """Why the old plan that was named is a sheet of the new work, which draws the new walls too. Beside a floor's plan it may stand, in a box of its own; a
    ceiling plan and another plan have no box in an answer, so for them the page decides."""
    a = old.box_mm
    for f in floors:
        b, name = f.box_mm, f"old: {old.page.file}, page {old.page.page}"
        both = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
        if old.page == f.plan and both >= ITSELF * min((x[2] - x[0]) * (x[3] - x[1]) for x in (a, b)):
            yield f"{name} is the new plan of {f.name}"
        if old.page == f.ceilings:
            yield f"{name} is given as the ceiling plan of {f.name}"
        if old.page in f.plans:
            yield f"{name} is given as another plan of {f.name}"


@dataclass(frozen=True)
class Look:
    """What a person said of one floor's scale and outline."""
    says: str
    scale: float | None = None
    sure: bool = False
    where: str = ""
    said: tuple[FloorAnswer, ...] = ()
    lost: tuple[str, ...] = ()            # the spaces it speaks of that are not asked about, or not any more


def look(got: Mapping, floor: str, says: Sequence[str], spaces: Sequence[Mapping] = (), keys: Collection[str] = ()) -> Look:
    """Gate 2. `says`: what it could be answered with; where no scale is known, there is no outline to be right or wrong. `spaces`: those not counted, as the question has them.
    `keys`: what else a yes may hold, a word for each of `floor_questions`."""
    at, word = f"the second stop, {floor}", got.get("says")
    if word not in says:
        raise Refused(f"{at}: says {word!r}; it is one of {', '.join(says)}")
    _known(got, ("says", *{SCALE: ("scale", "sure"), WRONG: ("where",), YES: ("spaces", *keys), NEARLY: ("where", "spaces", *keys)}.get(word, ())), at)
    if word == SCALE:
        return Look(word, _scale(got.get("scale"), at), _sure(got, at))
    where = _words(got.get("where"), f"{at}: where the outline is wrong") if word in (WRONG, NEARLY) else ""
    if word in MEASURED and got.get("spaces"):
        return replace(_spaces(got, at, {x["space"]: x for x in spaces}), says=word, where=where)
    return Look(word, where=where)


def _spaces(got: Mapping, at: str, asked: Mapping[str, Mapping]) -> Look:
    """How much of each space is floor. A space is named by where it lies, so an answer never moves to another one; one that is not asked about is not used, and told."""
    if not isinstance(got["spaces"], Mapping):
        raise Refused(f"{at}: spaces must name each space it speaks of, as the question does")
    out, lost = [], []
    for name, x in got["spaces"].items():
        if name not in asked:                                 # it goes in the draft's notes: only a place may, never a letter or other words
            if not PLACE.fullmatch(name):
                raise Refused(f"{at}, spaces: a space goes by its \"space\" in the question, as {next(iter(asked), '30.00 m2 at 2.50;3.00')!r}, not by its letter or other words")
            lost.append(name)
            continue
        where, most = f"{at}, the space {asked[name]['letter']} ({asked[name]['called']})", asked[name]["most_m2"]
        _known(x, ("floor", "ceiling"), where, timed=False)
        floor, ceiling = x.get("floor"), x.get("ceiling")
        if floor not in (NONE, ALL) and not (_number(floor) and floor > 0):
            raise Refused(f"{where}: floor is {NONE!r}, {ALL!r}, or a number of m2 over 0")
        if _number(floor) and floor > most + 1e-9:
            raise Refused(f"{where}: {floor:g} m2 is more than the {most:.2f} m2 that can be floor there: its size, less what another room or hole covers")
        if not isinstance(ceiling, bool | None) or (floor == NONE and ceiling):
            raise Refused(f"{where}: ceiling is true or false, and only over a floor")
        out.append(FloorAnswer(name, {NONE: 0.0, ALL: None}.get(floor, floor), ceiling, when(got, at)))
    return Look(YES, said=tuple(out), lost=tuple(lost))


def when(got: Mapping, at: str, beside: str = "with the m2") -> str:
    """What a person said stands in the draft with its date and time."""
    try:
        if (when := dt.datetime.fromisoformat(got["answered"])).tzinfo is None:      # a date alone too: it would pass for midnight
            raise ValueError("no offset")
        return when.isoformat(timespec="minutes")
    except (KeyError, TypeError, ValueError) as e:
        raise Refused(f"{at}: say when it was answered (\"answered\": date, time and offset), as the draft gives it {beside}") from e


def doubt(got: Mapping, places: Sequence[str], choices: Collection[str]) -> dict[str, str]:
    """Gate 3: a choice for each place. Its `m2` are for `how_many.taken` to read."""
    _known(got, ("choice", "places", "m2"), "the third stop")
    if ("choice" in got) == ("places" in got):
        raise Refused("the third stop: give one choice for all its places, or a choice for each of its places")
    said = dict.fromkeys(places, got["choice"]) if "choice" in got else got["places"]
    if not isinstance(said, Mapping) or set(said) != set(places):
        raise Refused(f"the third stop: places must name each of {', '.join(places)}")
    if lost := [c for c in said.values() if c not in choices]:
        raise Refused(f"the third stop: {lost[0]!r} is no choice; they are {', '.join(choices)}")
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


__all__ = ["ALL", "ANSWER", "FIRST", "NONE", "OUT", "PICTURE", "PUT_RIGHT", "QUESTION", "SCALE", "STOP", "TIMES", "WRONG", "YES", "Floor", "Look", "OldPlan", "Page", "Refused", "WhatJob", "answered", "ask", "doubt", "look", "sheets", "slug", "what_job", "when"]
