"""One command from a job's drawings to a draft, stopping only where a person decides (design: architecture/design/run.md, "How it runs").

Nothing is remembered but files: every start goes through all the steps and finds what is done. The steps are handed in, so this file reads no drawing and
asks no AI, and the tests run with neither.
"""
from __future__ import annotations

import contextlib
import json
import os
import sys
from collections.abc import Callable, Collection, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Protocol, TypeVar

from bim import faults
from bim.draft import takeoff as dr
from bim.draft.beside import Beside
from bim.joblist import answers as an
from bim.joblist import questions as qs
from bim.joblist.held import Held, Reading, hold
from bim.joblist.lines import HOUSE
from bim.joblist.not_counted import ADD
from bim.joblist.old_walls import OldWalls
from bim.run import (
    by_type,
    far_off,
    gates,
    height_on_walls,
    how_many,
    large_gap,
    left_pages,
    listing,
    money,
    old_plans,
    on_picture,
    part,
    refusals,
    theirs,
    view,
    work,
    worked,
)
from bim.run import floor_questions as fq
from bim.run import job as jb
from bim.run.clock import SET_UP, Clock
from bim.run.gates import Floor, Page, Refused, slug
from bim.run.listing import Storey
from bim.run.question import AtFloor
from bim.run.status import DONE, FAILED, STARTED, WAITING, Status

FIRST = "Which page is which floor, and which of this work is yours?"
GATES = ("gate 1, sheets and scope", "gate 2, scale and outline", "gate 3, the biggest doubts")
AGAIN = "read again.txt"                   # of a floor, beside the folder of its readings: which of them a person had read anew
STANDS = "stands.txt"                      # and the one the second stop last showed, by its first reading
AT_ONCE = 2                               # floors read at the same time
STATUS, RUN, READING, PAPERS = "status.jsonl", "run", "reading", "papers"
ONCE = "Each floor stands on one reading, and nothing here says that two readings agree."
T = TypeVar("T")


@dataclass(frozen=True)
class Read:
    """What came of one floor's reading. `scale` None: `how` says why, and nothing was read. `failed`: why it could not be read. `no_stairs`: it was, but for its stairs, and why."""
    scale: float | None
    how: str
    failed: str = ""
    no_stairs: str = ""
    seen: Mapping[str, object] = field(default_factory=dict)              # the longest printed size and what we measure for it; the spaces not counted


class Steps(Protocol):
    """The pieces that do the work (`proto/w1451/steps.py`). `at`: the folder of one floor's reading."""
    def pages(self) -> Sequence[Page]: ...
    def shut(self) -> int: ...                                # the files of the folder that nobody may open: they are in no list of pages
    def show_pages(self, to: Path) -> None: ...
    def mark(self) -> str: ...                                # stands on the bytes of all the job's PDFs
    def what_job(self, at: Path) -> jb.Found: ...             # what the papers say the job is; what is saved in `at` is not asked again, and no word of a paper is saved there
    def show_job(self, x: jb.Found, at: Path) -> str: ...     # draws its picture outside the run's folder, and says where
    def drop_job(self, at: Path) -> None: ...                 # takes its pictures away: a page of a paper may name people
    def key(self, f: Floor) -> str: ...                       # all a reading stands on
    def read(self, f: Floor, at: Path, tell: Callable[..., None]) -> Read: ...              # goes on where it stopped; what is done is not done again. `tell(step, state)`: for each step it does
    def reading(self, f: Floor, at: Path) -> Reading: ...
    def show_floor(self, f: Floor, at: Path, got: Read, to: Path) -> None: ...
    def show_doubt(self, x: money.Asked, floors: Mapping[str, tuple[Floor, Reading]], to: Path) -> None: ...      # its places numbered, in their order
    def check(self, floors: Sequence[tuple[Floor, Path, float]], answers: Sequence[an.Answer], to: Path) -> list[str]: ...
    def write(self, d: dr.Draft, notes: Sequence[str], to: Path, beside: Beside) -> Path: ...
    def names(self) -> Mapping[str, str]: ...                 # for the viewer: `made_by`, the version of the tool; `job`, its name; `run`, its id
    def drawing(self, f: Floor, at: Path) -> Mapping | None: ...                # a plan as it is drawn: its `picture` and `box`; None: no scale


@dataclass(frozen=True)
class Stop:
    """Where the run waits: the questions with no answer yet, each a folder. `shown`: what to show a person in place of the question's file, where that may not hold it all."""
    gate: int
    folders: tuple[Path, ...]
    shown: str = ""


@dataclass(frozen=True)
class Done:
    path: Path
    draft: dr.Draft
    notes: tuple[str, ...]
    view: Path | None = None              # the viewer's file; None: it could not be written, and the status file says why


def go(steps: Steps, home: Path, no_answer: bool = False, status: Status | None = None) -> Stop | Done:
    """From where it stands to the next question, or to the draft. `no_answer`: what the job is, and gates 2 and 3, are not waited for, and the draft says so."""
    clock, status = Clock(home / "clock.json"), status or Status(home / STATUS)
    clock.begin()
    status.tell(RUN, STARTED)
    os.environ[faults.LOG] = str(home / faults.NAME)          # for every process that this start begins too
    faults.missed.clear()
    try:
        _aside(home)
        got = _go(steps, home, no_answer, clock, status)
    except BaseException as e:                                # the top of the run. Stopped by hand too, and that is no fault
        if isinstance(e, KeyboardInterrupt):
            status.tell(RUN, FAILED, why="stopped by hand")
        else:
            got = faults.log(e, faults.RUN)
            status.tell(RUN, FAILED, why=got.shared(), fault=got.record())
        raise
    finally:
        clock.end()
        os.environ.pop(faults.LOG)
    if isinstance(got, Stop):
        for folder in got.folders:
            floor = json.loads((folder / gates.QUESTION).read_text(encoding="utf-8")).get("floor", "")
            status.tell(GATES[got.gate - 1], WAITING, floor, at=folder.relative_to(home).as_posix())
    else:
        steps.drop_job(home / "job" / steps.mark())           # also where nobody answered: the run is over
        status.tell("draft", DONE, at=got.path.relative_to(home).as_posix())
    status.tell(RUN, DONE)                                    # this start is over: it waits at a gate, or there is a draft
    return got


def _go(steps: Steps, home: Path, no_answer: bool, clock: Clock, status: Status) -> Stop | Done:
    pages = steps.pages()
    if not pages:
        raise Refused("there is no PDF page in the folder")
    seems, job, wait = _job(steps, home, pages, clock, status)
    if wait and not no_answer:
        return Stop(1, (wait,), f"{jb.text(seems)}\nIts picture: {steps.show_job(seems, wait)}")
    first = home / "gate1"
    gates.ask(first, {"gate": 1, "text": FIRST + part.FIRST_ASK + by_type.FIRST_ASK, "how_to_answer": f"{part.FIRST_HOW} {by_type.FIRST_HOW}", "pages": [{**vars(p), "larger": f"pages/{n:02}.png"} for n, p in enumerate(pages, 1)], "kinds of work": list(work.NAMES),
                      "covered by the run": [w.name for w in work.WORKS if w.items]}, steps.show_pages)
    if (got := gates.answered(first)) is None:
        return Stop(1, (first,))
    floors, not_yours = gates.sheets(got, pages, work.NAMES)
    if again := jb.stands_on_old(job, {f.name: f.plan for f in floors}, _beside(floors)):
        return Stop(1, (first,), f"{again} {jb.STAY}")        # before anything is read: at the draft's end it would be told too late
    by_type.wanted(got, not_yours)                            # refused here, before a floor is read
    not_mine = part.not_my_floors(got, floors)
    mine = [f for f in floors if f.name not in (not_mine or ())]
    clock.add(GATES[0], "", "gate1", {k: v for k, v in got.items() if k != "set_up"})
    clock.add(SET_UP, "", "gate1", {"floors": got["floors"]}, got.get("set_up") or {})

    lost: dict[str, faults.Told] = {}                         # of each floor that tripped here: why, so that it is not tried, and logged, once more
    with ThreadPoolExecutor(AT_ONCE) as pool:                 # only the reading: the gates that follow go floor by floor, and find it done
        list(pool.map(lambda f: _top(f, lambda: _read(steps, home, f, steps.key(f), status), lambda why: lost.update({f.name: why})), mine))
    all_new = job is None or job.is_all_new
    looked = _look(steps, home, mine, clock, status, AtFloor("", not_yours, got, all_new=all_new), lost)
    for x in looked:
        if x.storey.reading is None and (no_answer or not x.waits):          # whatever its reading came to, the draft has no number of it
            status.tell(READING, FAILED, x.storey.name, at=x.at.relative_to(home).as_posix(), why=x.storey.why, **x.told)
    if (wait := tuple(x.waits for x in looked if x.waits)) and not no_answer:
        return Stop(2, wait)
    storeys = _storeys(floors, looked)
    keys = {x.storey.name: x.key for x in looked}
    done = _doubts(steps, home, storeys, {f.name: f for f in (x.floor for x in looked)}, keys, not_yours, no_answer, clock, job)
    if isinstance(done, Stop):
        return done
    works, answers, notes = done
    d = replace(listing.draft(storeys, works, not_yours, all_new), on_picture=on_picture.rooms(storeys, works))
    missed = []                                               # the checks of the list that did not pass
    for n, b in enumerate(blocks := listing.blocks(storeys), 1):
        names = {s.name for s in b}
        of = [(x.floor, x.at, x.storey.reading.scale) for x in looked if x.storey.name in names]
        missed += steps.check(of, answers[n - 1], home / "list" / str(n) if len(blocks) > 1 else home / "list")
    used = {p for f in floors for p in f.pages}
    left = [p for p in pages if p not in used]
    some = listing.parts(storeys, works)                      # the floors with rooms that are not theirs
    read_, old = [x.floor for x in looked if x.storey.reading], _old(looked)
    walls, named = old_plans.of_draft(d), listing.some_work(storeys)
    notes = [*large_gap.notes(works, some), *part.notes(not_mine, {s.name: s.part for s in storeys if s.part}), *jb.notes(job, seems, {f.name: f.plan for f in read_}, _beside(read_), old_plans.of_job(old, named, walls)), *old_plans.notes(job, old, walls, named), *_nothing(looked), ONCE, *_gone(looked, d), *(x.note for x in looked if x.note), *by_type.notes(looked), *_scope(not_yours, d), *theirs.stays(d.aside), *listing.as_drawn(works, not_yours, bool(some)), *notes, *(f"A check of the list did not pass: {x}." for x in dict.fromkeys(missed)),
             *([f"{n} file{'s' if n > 1 else ''} of the folder {'were' if n > 1 else 'was'} not opened, as never_open.txt says."] if (n := steps.shut()) else []),
             *left_pages.note(left, seems.drawn),
             *_took(home, floors, clock), *_log_closed(home)]
    e = view.edition(home)
    path = steps.write(d, [*notes, e.words], home / "draft", Beside(_stops(looked), unused=left_pages.rows(left, seems.drawn)))
    return Done(path, d, tuple(notes), view.write(home, e, lambda: _shown(steps, storeys, looked), works, d, status))


def _shown(steps: Steps, storeys: Sequence[Storey], looked: Sequence[_Looked]) -> tuple[Mapping[str, str], list[view.Floor]]:
    """What the viewer's file says of the run, and its floors with their drawings. One that is not their work has its place among them, and no drawing."""
    drawn = {x.storey.name: x for x in looked}
    return steps.names(), [view.Floor(s.name, s.why, steps.drawing(x.floor, x.at) if (x := drawn.get(s.name)) else None) for s in storeys]


def _stops(looked: Sequence[_Looked]) -> dict[str, Path]:
    """By floor, where the picture lies that a person said yes to."""
    return {x.storey.name: x.stop for x in looked if x.stop}


def _log_closed(home: Path) -> list[str]:
    why = faults.missed[-1:]                                  # it opens on a full disk too, and then holds nothing
    try:
        (home / faults.NAME).open("ab").close()
    except OSError as e:
        why = [type(e).__name__]
    return [f"The log of faults could not be written ({x}): what broke in this run, if anything did, stands on the terminal alone."
            for x in why]


def _old(looked: Sequence[_Looked]) -> dict[str, OldWalls | None]:
    """Of each floor that is measured, what its old plan says."""
    return {x.storey.name: x.storey.reading.old for x in looked if x.storey.reading}


# ---- gate 1, first: what the job is ------------------------------------------------------------------------------------------------------------

def _job(steps: Steps, home: Path, pages: Sequence[Page], clock: Clock, status: Status) -> tuple[jb.Found, jb.Job | None, Path | None]:
    """What the papers say, what a person made of it, and the question's folder while nobody answered. Once answered, what was shown then is what was answered: the papers are not read again."""
    folder = home / "job" / steps.mark()
    where, asked = folder.relative_to(home).as_posix(), folder / gates.QUESTION
    said = gates.answered(folder)
    if said is None or not asked.exists():
        status.tell(PAPERS, STARTED, at=where)
        seems = steps.what_job(folder)
        gates.ask(folder, {"gate": 1, "text": jb.text(jb.without_words(seems)), "says": list(jb.says(seems)), "how_to_answer": jb.HOW, "kinds": {k: x.words for k, x in jb.KINDS.items()}, "found": jb.saved(seems)}, None)
        status.tell(PAPERS, DONE, at=where)
    else:
        seems = jb.read(json.loads(asked.read_text(encoding="utf-8"))["found"])
    if said is None:
        return seems, None, folder
    steps.drop_job(folder)
    a = gates.what_job(said, jb.says(seems), tuple(jb.KINDS), pages)
    clock.add(GATES[0], "", where, said)
    return seems, jb.confirmed(seems, a), None


def _beside(floors: Sequence[Floor]) -> list[tuple[str, str, Page]]:
    """The pages a floor is read with beside its plan: what each was given as, of which floor."""
    return [(what, f.name, p) for f in floors for what, of in (("ceiling plan", (f.ceilings,)), ("schedule", f.schedules), ("other plan", f.plans)) for p in of if p]


def _aside(home: Path) -> None:
    """An earlier draft never stands beside answers it was not made from. It is moved, never deleted."""
    for name in ("draft", "list"):
        if (old := home / name).exists():
            n = 1 + max((int(p.name) for p in (home / "earlier").glob("*") if p.name.isdigit() and (p / name).exists()), default=0)
            (home / "earlier" / str(n)).mkdir(parents=True, exist_ok=True)
            with contextlib.suppress(FileNotFoundError):      # another start, at the same moment, moved it
                old.rename(home / "earlier" / str(n) / name)


def _nothing(looked: Sequence[_Looked]) -> list[str]:
    way = f" {refusals.WAY_BACK}" if any(refusals.KEY in x.told for x in looked) else ""
    return [] if any(x.storey.reading for x in looked) else [f"No floor is measured: this draft has no quantities.{way}"]


def _gone(looked: Sequence[_Looked], d: dr.Draft) -> list[str]:
    """The floors that were to be measured and were not."""
    gone = [x.storey.name + (f" ({x.left_m2:.2f} m2 of floor as read)" if x.left_m2 else "") for x in looked if x.storey.reading is None]
    total = " So no total is of the whole house." if any(x.line.storey == HOUSE for x in d.lines) else ""
    return [f"NOT MEASURED: {', '.join(gone)}.{total} Why: the sheet 'Not measured'."] if gone else []


def _storeys(floors: Sequence[Floor], looked: Sequence[_Looked]) -> list[Storey]:
    """Every floor of the house, lowest first. One that is not their work too: the floor under it has no more to stand on than under one that was not read."""
    of = {x.floor.name: x.storey for x in looked}
    return [of.get(f.name) or Storey(f.name, None, part.NOT_THEIRS, f"{f.number}, page {f.plan.page} of {f.plan.file}", is_theirs=False) for f in floors]


def _scope(not_yours: Sequence[str], d: dr.Draft) -> list[str]:
    out = work.not_covered(not_yours, [x.line for x in d.lines])
    return [*([f"Ruled out at the first stop, as not your work: {', '.join(not_yours)}."] if not_yours else []), f"Not covered by the run yet, so not in the numbers: {', '.join(out)}."]


# ---- gate 2: a floor's scale and outline -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Looked:
    floor: Floor
    storey: Storey
    key: str
    at: Path
    note: str = ""
    waits: Path | None = None
    stop: Path | None = None              # of one that is measured: the folder of the question it was answered on
    asked: Mapping[str, object] = field(default_factory=dict)            # what was said there, by the key of each question that was asked, or None
    told: Mapping[str, object] = field(default_factory=dict)             # what the status file says of it besides
    left_m2: float | None = None                                         # of one that is not measured, its floor as read


def _took(home: Path, floors: Sequence[Floor], clock: Clock) -> list[str]:
    """The minutes and the calls of this house, all its starts together, whatever the papers or the floors' names were then."""
    of = {f.name: sorted((home / "floors" / slug(f.name)).glob("*/")) for f in floors}
    now = {x for its in of.values() for x in its}
    return worked.said(clock, [*sorted((home / "job").glob("*/")), *(x for x in sorted((home / "floors").glob("*/*/")) if x not in now)], of)


def _at(home: Path, f: Floor, key: str) -> Path:
    return home / "floors" / slug(f.name) / key


def noted(folder: Path, what: str) -> Path:
    """`AGAIN` or `STANDS` of the floor whose readings are in `folder`. Not in it: all that stands there is a reading."""
    return folder.with_name(f"{folder.name} {what}")


def read_anew(folder: Path) -> set[str]:
    """The marks of a floor's readings that a person had read anew, once each, after they were read whole."""
    return set(at.read_text(encoding="utf-8").split()) if (at := noted(folder, AGAIN)).exists() else set()


def _read(steps: Steps, home: Path, f: Floor, key: str, status: Status) -> Read:
    """One floor read as far as it can be, and told: its reading, then each step done now."""
    at = _at(home, f, key)
    where = at.relative_to(home).as_posix()
    status.tell(READING, STARTED, f.name, at=where)
    got = steps.read(f, at, lambda step, state, **more: status.tell(step, state, f.name, at=where, **more))
    if got.failed:
        status.tell(READING, FAILED, f.name, at=where, why=got.failed)
    elif got.scale is None:                                   # nothing was read: gate 2 asks for its scale
        status.tell(READING, WAITING, f.name, at=where, why=got.how)
    else:
        status.tell(READING, DONE, f.name, at=where)
    return got


def _second(steps: Steps, home: Path, f: Floor, key: str, status: Status) -> Read:
    """The reading of a floor that was read whole before. What trips in it costs this reading alone: the first one stands."""
    def failed(why: faults.Told) -> Read:
        status.tell(READING, FAILED, f.name, at=_at(home, f, key).relative_to(home).as_posix(), why=why.shared(), fault=why.record())
        return Read(None, "", why.shared())
    return _top(f, lambda: _read(steps, home, f, key, status), failed, "the first of its two readings stands")


def _top(f: Floor, do: Callable[[], T], instead: Callable[[faults.Told], T], recovered: str = "") -> T:
    """The top of a floor: what trips in all that is done for it is logged, and costs this floor alone. An answer that cannot be used is a person's to
    mend, and stops the run. `recovered`: what stands in its place, where the floor is not lost by it."""
    try:
        return do()
    except faults.BadAnswer:
        raise
    except Exception as e:  # noqa: BLE001  one of the three places that catch everything
        got = faults.log(e, faults.FLOOR, f.name, recovered=recovered)
        what = f", {recovered}" if recovered else " is not measured"
        print(f"{f.name}{what}: {got.whole()}{f' ({got.line})' if got.line else ''}", file=sys.stderr, flush=True)
        return instead(got)


def _look(steps: Steps, home: Path, floors: Sequence[Floor], clock: Clock, status: Status, job: AtFloor, lost: Mapping[str, faults.Told]) -> list[_Looked]:
    """Each floor in its order, with what was said of those before it. `job`: what the questions may ask about that is of every floor. `lost`: why a floor
    tripped already."""
    out: list[_Looked] = []

    def whole(f: Floor) -> _Looked:
        got = _floor(steps, home, f, clock, status, replace(job, floor=f.name, before=[(x.floor.name, x.asked) for x in out]))
        if got.storey.reading:
            listing.works([got.storey], {})                   # laid down alone first: a fault in it is this floor's, and not the house's
        return got

    def gone(f: Floor, why: faults.Told) -> _Looked:
        where = f"{f.number}, page {f.plan.page} of {f.plan.file}"
        storey = Storey(f.name, None, f"It could not be read: {why.shared()}", where)
        return _Looked(f, storey, "", home / "floors" / slug(f.name), told={"fault": why.record()})
    for f in floors:
        out.append(gone(f, lost[f.name]) if f.name in lost else _top(f, lambda f=f: whole(f), lambda why, f=f: gone(f, why)))
    return out


def _floor(steps: Steps, home: Path, f: Floor, clock: Clock, status: Status, here_: AtFloor) -> _Looked:
    """One floor read, looked at, and read again at each other scale a person gives. `here_`: what its questions may ask about."""
    tried, short, back = set(), "", False                     # `short`: what the draft must say of it besides; `back`: the first of two readings stands
    anew = read_anew(home / "floors" / slug(f.name))
    while True:
        once = steps.key(f := replace(f, again=False))
        twice = once in anew
        key = steps.key(f := replace(f, again=twice and not back))
        at, here = _at(home, f, key), f"{f.number}, page {f.plan.page} of {f.plan.file}"
        got = _second(steps, home, f, key, status) if f.again else _read(steps, home, f, key, status)

        def out(why: str, where: str = here, waits: Path | None = None, f=f, key=key, at=at) -> _Looked:
            return _Looked(f, Storey(f.name, None, why, where), key, at, waits=waits, asked=dict.fromkeys(asked) if waits else {},
                           left_m2=got.seen.get("floor_m2"))
        if got.failed and f.again:                            # the first reading stands till the second is read whole
            back, short = True, f" The second reading did not end: {got.failed.rstrip('.')}."
            continue
        if got.failed:
            return out(f"It could not be read: {got.failed}")
        folder = home / "gate2" / f"{slug(f.name)}-{key}"
        known = got.scale is not None
        says = (*((gates.YES, gates.NEARLY, gates.SCALE, gates.WRONG, gates.OUT) if known else (gates.SCALE, gates.OUT)), *([gates.FIRST] if f.again else []))
        asked = fq.asked_here(got.seen, here_) if known else {}
        if known:
            at.parent.mkdir(parents=True, exist_ok=True)
            noted(at.parent, STANDS).write_text(once, encoding="utf-8")
        shown = replace(got, seen=fq.on_the_picture(got.seen, asked))
        gates.ask(folder, _question(f, got, says, asked, here_), lambda to, f=f, at=at, got=shown: steps.show_floor(f, at, got, to))
        if (said_ := gates.answered(folder)) is None:
            return out("Nobody answered whether its scale and outline are right." if known else f"Nobody knows its scale: {got.how}", waits=folder)
        a = gates.look(said_, f.name, says, got.seen.get("spaces", ()), [q.key for q in fq.QUESTIONS])
        told = fq.taken(said_, asked, here_)
        clock.add(GATES[1], f.name, folder.name, said_)
        if a.says == gates.FIRST:                             # with its own answer at this stop, and those of the third that stood on it
            back = True
            continue
        if a.says == gates.OUT:
            return out("A person left this floor out at the second stop.")
        if a.says == gates.WRONG:
            return out("A person said at the second stop that its outline is wrong, and nothing mends an outline yet.", f"{a.where} ({here})")
        if a.says in gates.MEASURED:
            by = f"scale 1:{f.scale:g} typed by you at {gates.STOP[f.scale_gate]}" if f.scale else ""
            short += _besides(got, a)
            why, its = _stays_out(hold([steps.reading(f, at)]), f.name, told, _once_more(f, twice, got.no_stairs))
            if why:                                           # what was typed here for the whole house stands
                return replace(out(why), asked={k: told[k] for k in asked}, told=its, **({} if its else {"left_m2": None}))
            f = replace(f, said=a.said, told=told, nearly=a.where)
            note = f"{f.name} ({here}): scale 1:{got.scale:g}, {_how(f, got)}. {_agreed(a)}{large_gap.which(f, twice)}{fq.typed(said_, told, asked)}{short}"
            floor = Storey(f.name, steps.reading(f, at), where=here, no_stairs=got.no_stairs, note=by, told=told, marked=on_picture.marked(asked, got.seen))
            return _Looked(f, floor, key, at, note, stop=folder, asked={k: told[k] for k in asked})
        tried.add((f.scale, f.sure))
        f, short, back = f.at(a.scale, a.sure, 2), "", False                  # what came of a second reading is of that scale alone
        if (f.scale, f.sure) in tried:
            raise Refused(f"the second stop, {f.name}: 1:{f.scale:g} was given before, and another scale after it. "
                          f"Change one of the answers in {home / 'gate2'}")


def _stays_out(h: Held, floor: str, told: Mapping[str, object], way_on: str) -> tuple[str, dict]:
    """Why a floor that a person said yes to is in no number after all, and what the status file says of it; empty: it is counted."""
    if why := far_off.why_not(h, floor):
        return f"{why}. {way_on}", {}
    no = {} if told[refusals.KEY] else refusals.seen(h, floor)
    return (refusals.why_not(no, way_on), refusals.record(no)) if no else ("", {})


def _agreed(a: gates.Look) -> str:
    """What the first sheet says of a person's word on the scale and the outline of a floor that is measured."""
    if a.says == gates.NEARLY:
        return (f'A person said at the second stop that its outline is nearly right, and what is wrong: "{a.where}". '
                "It is measured as it stands: its rooms, its walls and every total they stand in are in doubt.")
    return "A person said at the second stop that its scale and its outline are right."


def _besides(got: Read, a: gates.Look) -> str:
    """What the first sheet says of a floor that is measured and lacks something."""
    stairs = " Its stairs could not be read, and no stair is taken off this floor. Why: the sheet 'Not measured'." if got.no_stairs else ""
    return stairs + "".join(f" What was said there of the space of {x} is not used: no space that is left out lies there now." for x in a.lost)


def _once_more(f: Floor, twice: bool, no_stairs: str) -> str:
    """The way on for a floor whose reading cannot be used. Stairs that failed come first, as the same words only mend those."""
    if no_stairs:
        return f"Its stairs could not be read either, and come first: {no_stairs.rstrip('.')}."
    if f.again:
        return f"It was read twice: to take the first reading, change the answer at the second stop to \"{gates.FIRST}\"."
    return "It was read twice." if twice else f"It can be read once more: start the same run again with --read-again '{f.name}'."


def _question(f: Floor, got: Read, says: Sequence[str], asked: Mapping[str, dict], at: AtFloor) -> dict:
    """The question of the second stop, for its file. `asked`: what it holds for each of `floor_questions` that is asked here, by its key."""
    mine = [(q, asked[q.key]) for q in fq.QUESTIONS if q.key in asked]
    known, seen = got.scale is not None, fq.rest_of(got.seen)
    first = fq.words(asked, at, first=True)
    gap = "" if first else large_gap.words(seen)
    does = _answers(seen.get("floor_m2"), not first)
    text = f"{first} {_right(seen.get('not_counted', ()), seen.get('spaces', ()), does)}{gap}".lstrip() if known else f"What is the scale of this drawing? {got.how}"
    how = [*([NEARLY] if known else []), *([SPACES] if known and seen.get("spaces") else []), *(q.how for q, _ in mine)]
    return {"gate": 2, "floor": f.name, "text": text + seen.get("old_walls", "") + fq.words(asked, at, first=False),
            "scale": got.scale, "scale_how": _how(f, got), **seen, **{k: v for _, its in mine for k, v in its.items()},
            "says": list(says), **({"how_to_answer": " ".join(how)} if how else {})}


# for the one who writes the answer file, never read out to a person
NEARLY = '"nearly" and "outline wrong" need "where": what is wrong, in the person\'s words. With "nearly" the answer may hold all that it may with "yes".'
SPACES = 'With "yes" the answer may hold "spaces": by the "space" of each, not its letter, "floor": "none", "all" or a number of m2, and "ceiling": true or false.'


def _answers(m2: float | None, is_measured: bool) -> str:
    """What each answer does with the floor. `m2`: its floor as read. Not `is_measured`: it is not supported, and none of these words alone measures it."""
    size = f", {m2:.2f} m2 of floor as read," if m2 else ""
    stays = ('"Yes": it is measured. "Nearly": it is measured as it stands and marked in doubt; '
             'say in one line what is wrong, and about how much if you know. ') if is_measured else ""
    return f'{stays}"Outline wrong" or "leave it out": this floor{size} is in no number, and you measure it by hand.'


def _right(not_counted: Sequence[str], spaces: Sequence[Mapping], answers: str) -> str:
    """`spaces`: those of them that a person may say more of, each with its letter on the picture."""
    asked = f"Is the scale right, and does the outline follow the walls? {answers}"
    return f'{asked} Not counted on this floor: {"; ".join(not_counted)}. "yes" goes on without them, and the draft names them. {" ".join(map(_ask, spaces))} And has that floor a ceiling? What you do not speak of stays out.{f" Of the others: {ADD[0].lower()}{ADD[1:]}" if len(not_counted) > len(spaces) else ""}' if spaces and not_counted else f'{asked} Not counted on this floor: {"; ".join(not_counted)}. "yes" goes on without them, and the draft names them. {ADD}' if not_counted else asked


def _ask(x: Mapping) -> str:
    """One grey space, as said to a person. How to write the answer down stands apart, for whoever shows the question (`SPACES`)."""
    name, _, size = x["called"].rpartition(", ")
    less = f" At most {x['most_m2']:.2f} m2: another room or hole covers the rest." if f"{x['most_m2']:.2f} m2" != size else ""
    stair = f" The stair drawn in it is {x['stair_m2']:.2f} m2." if "stair_m2" in x else ""
    return f"The grey space {x['letter']} ({name}) is {size}. How much of it is floor: none, all, or how many m2?{less}{stair}"


def _how(f: Floor, got: Read) -> str:
    return f"typed by you at {gates.STOP[f.scale_gate]}; {got.how}" if f.scale and got.scale is not None else got.how


# ---- gate 3: the biggest doubts ----------------------------------------------------------------------------------------------------------------

def _doubts(steps: Steps, home: Path, storeys: Sequence[Storey], floors: Mapping[str, Floor], keys: Mapping[str, str], not_yours: Sequence[str], no_answer: bool,
            clock: Clock, job: jb.Job | None) -> Stop | tuple[list[an.Work], list[list[an.Answer]], list[str]]:
    """The list with every answer that still fits, or the next doubt to put to a person; and what the draft must say of them. `job`: what a person said it is, which answers whether all is new."""
    items, first, notes, n = work.kept(not_yours), [job.as_answer] if job and job.as_answer else [], [], 0
    given, m2 = {p: c for a in first for p, c in a.spots.items()}, {}
    works = listing.works(storeys, given)
    answers: list[list[an.Answer]] = [list(first) for _ in works]
    works = height_on_walls.on_the_walls(storeys, works, answers, given, floors.values())
    readings = {s.name: (floors[s.name], s.reading) for s in storeys if s.reading}
    for folder in sorted((home / "gate3").glob("*")):
        if (got := gates.answered(folder)) is None:
            continue
        q, n = json.loads((folder / gates.QUESTION).read_text(encoding="utf-8")), n + 1
        choice = gates.doubt(got, q["places"], [c["key"] for c in q["choices"]])
        old, on, choice = _still(q, choice, {s: k for s, k in keys.items() if s in readings}, works)
        much = how_many.taken(got.get("m2"), q["places"], on, works)
        clock.add(GATES[2], ", ".join(q["stands_on"]), folder.name, got)          # last: one that is refused adds no minutes
        if job and q["question"] == jb.STATUS:                # of a run begun before the job was asked first
            notes.append(f"An earlier answer at the third stop to \"{q['text']}\" is not used: what was said the job is takes its place.")
            continue
        if old or not any(on):
            notes.append(_not_used(q, old))
        if not any(on):
            continue
        m2 |= much
        for of, new in zip(answers, how_many.answers(q["question"], on, much), strict=True):
            of += new
        for of, more in zip(answers, money.follow(works, choice | given), strict=True):          # the same fact in other words
            of += [an.Answer("reader", more)] if more else []
            choice = choice | more
        given |= choice
        works = listing.works(storeys, given, m2)
    left = [x for x in money.doubts(works, items, listing.parts(storeys, works), listing.staying(storeys, works)) if not (job and x.question == jb.STATUS)]                 # who said what the job is has said it: not asked again, and where it is not all new the doubt stands
    notes += [*([] if job else money.not_all_new(works, given)), *money.to_confirm(works, items), *money.said_too(works, given)]
    if (x := money.to_ask(left, n)) and not no_answer:
        folder = next(p for p in (home / "gate3" / f"{k:02}" for k in range(1, money.MOST + 1)) if not (p / gates.ANSWER).exists())
        gates.ask(folder, {"gate": 3, "text": x.text + how_many.words(x), "says": list(x.says), "size": x.size, "number": f"{n + 1} of {money.MOST} at most", "question": x.question, "places": list(x.places),
                           "choices": how_many.choices(x), "stands_on": {s: keys[s] for s in x.storeys}, **how_many.asked(x)}, lambda to: steps.show_doubt(x, readings, to))
        return Stop(3, (folder,))
    if more := sum(y.size != money.SMALL for y in left):
        notes.append(f"{more} big or medium doubt{'s were' if more > 1 else ' was'} not put to a person ({'the run was told not to wait' if no_answer else f'{money.MOST} a job is the most'}). They are marked on their lines.")
    if small := sum(y.size == money.SMALL for y in left):
        notes.append(f"{small} small doubt{'s are' if small > 1 else ' is'} marked, and never asked.")
    return works, answers, notes


def _still(q: Mapping, choice: dict[str, str], keys: Mapping[str, str], works: Sequence[an.Work]) -> tuple[set[str], list[dict[str, str]], dict[str, str]]:
    """What of an answer of gate 3 holds: the floors whose reading it was not given on, its places that are still asked in each part of the list, and
    all that it says from here on. Its places on the other floors stand (W1.519). `keys`: the mark of each floor that is measured."""
    old = {s for s, k in q["stands_on"].items() if keys.get(s) != k}
    on = [{p: c for p, c in choice.items() if _offers(w, q["question"], p, c, old)} for w in works]
    return old, on, {p: c for a in on for p, c in a.items()} if old else choice


def _not_used(q: Mapping, old: Collection[str]) -> str:
    why = "its floor was read again or is not measured" if old else "nothing asks it any more"
    floors = ", ".join(s for s in q["stands_on"] if s in old or not old)
    return " ".join((f"An answer at the third stop was not used, as {why}:", q.get("asks", q["text"]), *([f"{floors}."] if floors else []),
                     "Where that is still in doubt, it was asked again or the list marks it."))


def _offers(w: an.Work, question: str, place: str, choice: str, old: Collection[str]) -> bool:
    """Whether this list asks the question of this place, with this choice. `old`: floors whose reading it was not given on: no place there counts, nor one of no known floor."""
    at = {s.storey for q in w.questions if q.id == question for s in q.spots if s.place == place}
    if old and (not at or at & set(old)):
        return False
    of = w.offered.get(question, ("", {}))[1].get(place)
    return of is not None and choice in (qs.UNKNOWN, *(c.key for c in of))


__all__ = ["AGAIN", "ONCE", "STANDS", "STATUS", "Done", "Read", "Steps", "Stop", "go", "noted", "read_anew", "slug"]
