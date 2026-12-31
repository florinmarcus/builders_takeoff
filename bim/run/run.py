"""One command from a job's drawings to a draft, stopping only where a person decides (design: architecture/design/run.md, "How it runs").

Nothing is remembered but files: every start goes through all the steps and finds what is done. The steps are handed in, so this file reads no drawing and
asks no AI, and the tests run with neither.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Protocol

from bim.draft import takeoff as dr
from bim.joblist import answers as an
from bim.joblist import questions as qs
from bim.joblist.held import Reading
from bim.joblist.not_counted import ADD
from bim.run import gates, listing, money, work
from bim.run import job as jb
from bim.run.clock import SET_UP, Clock
from bim.run.gates import Floor, Page, Refused
from bim.run.listing import Storey
from bim.run.marks import Mark, Shape, marks, saved, taken_off
from bim.run.status import DONE, FAILED, STARTED, WAITING, Status

GATES = ("gate 1, sheets and scope", "gate 2, scale and outline", "gate 3, the biggest doubts")
AT_ONCE = 2                               # floors read at the same time
STATUS, RUN, READING, PAPERS = "status.jsonl", "run", "reading", "papers"
ONCE = "Each floor was read once. No second reading was laid beside it, so nothing here says that two readings agree."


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
    def show_job(self, x: jb.Found) -> str: ...               # draws its picture outside the run's folder, and says where
    def drop_job(self) -> None: ...                           # takes that picture away: a page of a paper may name people
    def key(self, f: Floor) -> str: ...                       # all a reading stands on
    def read(self, f: Floor, at: Path, tell: Callable[..., None]) -> Read: ...              # goes on where it stopped; what is done is not done again. `tell(step, state)`: for each step it does
    def reading(self, f: Floor, at: Path) -> Reading: ...
    def show_floor(self, f: Floor, at: Path, got: Read, to: Path) -> None: ...
    def show_doubt(self, of: Sequence[Mark], floors: Mapping[str, tuple[Floor, Reading]], to: Path) -> None: ...      # draws the marks, and works out nothing
    def check(self, floors: Sequence[tuple[Floor, Path, float]], answers: Sequence[an.Answer], to: Path) -> list[str]: ...
    def write(self, d: dr.Draft, notes: Sequence[str], to: Path) -> Path: ...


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


def go(steps: Steps, home: Path, no_answer: bool = False, status: Status | None = None) -> Stop | Done:
    """From where it stands to the next question, or to the draft. `no_answer`: what the job is, and gates 2 and 3, are not waited for, and the draft says so."""
    clock, status = Clock(home / "clock.json"), status or Status(home / STATUS)
    status.tell(RUN, STARTED)
    try:
        _aside(home)
        got = _go(steps, home, no_answer, clock, status)
    except BaseException as e:                                # stopped by hand too
        status.tell(RUN, FAILED, why=str(e) or type(e).__name__)
        raise
    finally:
        clock.save()
    if isinstance(got, Stop):
        for folder in got.folders:
            floor = json.loads((folder / gates.QUESTION).read_text()).get("floor", "")
            status.tell(GATES[got.gate - 1], WAITING, floor, at=folder.relative_to(home).as_posix())
    else:
        status.tell("draft", DONE, at=got.path.relative_to(home).as_posix())
    status.tell(RUN, DONE)                                    # this start is over: it waits at a gate, or there is a draft
    return got


def _go(steps: Steps, home: Path, no_answer: bool, clock: Clock, status: Status) -> Stop | Done:
    pages = steps.pages()
    if not pages:
        raise Refused("there is no PDF page in the folder")
    seems, job, wait = _job(steps, home, pages, clock, status)
    if wait and not no_answer:
        return Stop(1, (wait,), f"{jb.text(seems)}\nIts picture: {steps.show_job(seems)}")
    first = home / "gate1"
    gates.ask(first, {"gate": 1, "text": "Which page is which floor, and which of this work is yours?", "pages": [{**vars(p), "larger": f"pages/{n:02}.png"} for n, p in enumerate(pages, 1)], "kinds of work": list(work.NAMES),
                      "covered by the run": [w.name for w in work.WORKS if w.items]}, steps.show_pages)
    if (got := gates.answered(first)) is None:
        return Stop(1, (first,))
    floors, not_yours = gates.sheets(got, pages, work.NAMES)
    beside = [(f"{what} of {f.name}", p) for f in floors for what, of in (("ceiling plan", (f.ceilings,)), ("schedule", f.schedules), ("other plan", f.plans)) for p in of if p]
    if again := jb.stands_on_old(job, {f.name: f.plan for f in floors}, beside):
        return Stop(1, (first,), f"{again} {jb.STAY}")        # before anything is read: at the draft's end it would be told too late
    clock.add(GATES[0], "", "gate1", {k: v for k, v in got.items() if k != "set_up"})
    clock.add(SET_UP, "", "gate1", {"floors": got["floors"]}, got.get("set_up") or {})

    with ThreadPoolExecutor(AT_ONCE) as pool:                 # only the reading: the gates that follow go floor by floor, and find it done
        read = list(pool.map(lambda f: _read(steps, home, f, steps.key(f), status), floors))
    whole = {f.name: steps.reading(f, _at(home, f, steps.key(f))) for f, x in zip(floors, read, strict=True) if x.scale is not None and not x.failed}

    def off(name: str, reading: Reading) -> list[Shape]:
        """What stair comes off a floor hangs on the floors above and below it, so the whole house is held, as the list will be."""
        house = listing.works([Storey(f.name, reading if f.name == name else whole.get(f.name)) for f in floors], {})
        return [x for w in house if name in w.both[0].model.storeys for x in taken_off(w.both[0].model, name)]
    looked = [_floor(steps, home, f, clock, status, off) for f in floors]
    for x in looked:
        if x.storey.reading is None and (no_answer or not x.waits):          # whatever its reading came to, the draft has no number of it
            status.tell(READING, FAILED, x.storey.name, at=x.at.relative_to(home).as_posix(), why=x.storey.why)
    if (wait := tuple(x.waits for x in looked if x.waits)) and not no_answer:
        return Stop(2, wait)
    storeys = [x.storey for x in looked]
    keys = {x.storey.name: x.key for x in looked}
    done = _doubts(steps, home, storeys, {f.name: f for f in (x.floor for x in looked)}, keys, not_yours, no_answer, clock, job)
    if isinstance(done, Stop):
        return done
    works, answers, notes = done
    d = listing.draft(storeys, works, not_yours)
    faults = []
    for n, b in enumerate(blocks := listing.blocks(storeys), 1):
        names = {s.name for s in b}
        of = [(x.floor, x.at, x.storey.reading.scale) for x in looked if x.storey.name in names]
        faults += steps.check(of, answers[n - 1], home / "list" / str(n) if len(blocks) > 1 else home / "list")
    used = {p for f in floors for p in f.pages}
    gone = [s.name for s in storeys if s.reading is None]
    notes = [*jb.notes(job, seems, {s.name: f.plan for s, f in ((x.storey, x.floor) for x in looked) if s.reading}), ONCE, *([f"NOT MEASURED: {', '.join(gone)}. A total of the whole house is without {'it' if len(gone) == 1 else 'them'}. Why: the sheet 'Not measured'."] if gone else []), *(x.note for x in looked if x.note), *_scope(not_yours), *notes, *(f"A check of the list did not pass: {x}." for x in dict.fromkeys(faults)),
             *([f"{n} file{'s' if n > 1 else ''} of the folder {'were' if n > 1 else 'was'} not opened, as never_open.txt says."] if (n := steps.shut()) else []),
             *([f"Pages of the folder that were not used: {', '.join(f'{p.file} page {p.page}' for p in left)}."] if (left := [p for p in pages if p not in used]) else [])]
    return Done(steps.write(d, notes, home / "draft"), d, tuple(notes))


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
        seems = jb.read(json.loads(asked.read_text())["found"])
    if said is None:
        return seems, None, folder
    steps.drop_job()
    a = gates.what_job(said, jb.says(seems), tuple(jb.KINDS), pages)
    clock.add(GATES[0], "", where, said)
    return seems, jb.confirmed(seems, a), None


def _aside(home: Path) -> None:
    """An earlier draft never stands beside answers it was not made from. It is moved, never deleted."""
    for name in ("draft", "list"):
        if (old := home / name).exists():
            n = 1 + max((int(p.name) for p in (home / "earlier").glob("*") if p.name.isdigit() and (p / name).exists()), default=0)
            (home / "earlier" / str(n)).mkdir(parents=True, exist_ok=True)
            old.rename(home / "earlier" / str(n) / name)


def _scope(not_yours: Sequence[str]) -> list[str]:
    out = [w.name for w in work.WORKS if not w.items and w.name not in not_yours]
    return [*([f"Ruled out at gate 1, as not your work: {', '.join(not_yours)}."] if not_yours else []), f"Not covered by the run yet, so not in the numbers: {', '.join(out)}."]


# ---- gate 2: a floor's scale and outline -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Looked:
    floor: Floor
    storey: Storey
    key: str
    at: Path
    note: str = ""
    waits: Path | None = None


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "floor"


def _at(home: Path, f: Floor, key: str) -> Path:
    return home / "floors" / slug(f.name) / key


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


def _floor(steps: Steps, home: Path, f: Floor, clock: Clock, status: Status, off: Callable[[str, Reading], list[Shape]]) -> _Looked:
    """One floor read, looked at, and read again at each other scale a person gives. `off`: the stairs that come off a floor, by its name and reading."""
    tried = set()
    while True:
        key = steps.key(f)
        at, here = _at(home, f, key), f"{f.number}, page {f.plan.page} of {f.plan.file}"
        got = _read(steps, home, f, key, status)

        def out(why: str, where: str = here, waits: Path | None = None, f=f, key=key, at=at) -> _Looked:
            return _Looked(f, Storey(f.name, None, why, where), key, at, waits=waits)
        if got.failed:
            return out(f"It could not be read: {got.failed}")
        folder = home / "gate2" / f"{slug(f.name)}-{key}"
        known = got.scale is not None
        says = (gates.YES, gates.SCALE, gates.WRONG, gates.OUT) if known else (gates.SCALE, gates.OUT)
        if known:
            got = replace(got, seen={**got.seen, "stairs_off": saved(off(f.name, steps.reading(f, at))), "spaces": [{**x, "ask": _in_turn(x)} for x in got.seen.get("spaces", ())]})
        text = _right(got.seen.get("not_counted", ()), got.seen["spaces"], got.seen["stairs_off"]) if known else f"What is the scale of this drawing? {got.how}"
        text = " ".join(filter(None, (got.seen.get("scale_off"), text)))                 # it is measured at another scale than the sheet prints: said before the yes
        gates.ask(folder, {"gate": 2, "floor": f.name, "text": text, "scale": got.scale, "scale_how": _how(f, got), **got.seen, "says": list(says), **({"how_to_answer": SPACES} if known and got.seen.get("spaces") else {})}, lambda to, f=f, at=at, got=got: steps.show_floor(f, at, got, to))
        if (said_ := gates.answered(folder)) is None:
            return out("Nobody answered whether its scale and outline are right." if known else f"Nobody knows its scale: {got.how}", waits=folder)
        a = gates.look(said_, f.name, says, got.seen.get("spaces", ()))
        clock.add(GATES[1], f.name, folder.name, said_)
        if a.says == gates.OUT:
            return out("A person left this floor out at gate 2.")
        if a.says == gates.WRONG:
            return out("A person said at gate 2 that its outline is wrong, and nothing mends an outline yet.", f"{a.where} ({here})")
        if a.says == gates.YES:
            by = f"scale 1:{f.scale:g} given by a person at gate {f.scale_gate}" if f.scale else ""
            short = " Its stairs could not be read, and no stair is taken off this floor. Why: the sheet 'Not measured'." if got.no_stairs else ""
            f = replace(f, said=a.said)
            short += "".join(f" What was said there of the space of {x} is not used: no space that is left out lies there now." for x in a.lost)
            return _Looked(f, Storey(f.name, steps.reading(f, at), where=here, no_stairs=got.no_stairs, note=by), key, at, f"{f.name} ({here}): scale 1:{got.scale:g}, {_how(f, got)}. A person said at gate 2 that its scale and its outline are right.{short}")
        tried.add((f.scale, f.sure))
        f = f.at(a.scale, a.sure, 2)
        if (f.scale, f.sure) in tried:
            raise Refused(f"gate 2, {f.name}: 1:{f.scale:g} was given before, and another scale after it. Change one of the answers in {home / 'gate2'}")


# for the one who writes the answer file, never read out to a person
SPACES = ('First ask the text, and take its answer. Then of each space ask its "ask", one question after the other, and stop where the answer is no floor. '
          'With "yes" the answer may hold "spaces": by the "space" of each, not its letter, "floor": "none", "all" or a number of m2, and "ceiling": true or false.')


def _right(not_counted: Sequence[str], spaces: Sequence[Mapping], off: Sequence[Mapping] = ()) -> str:
    """`spaces`: those of them that a person may say more of, each with its letter on the picture. `off`: the stairs shaded on it."""
    out = ["Is the scale right, and does the outline follow the walls?"]
    if off:
        out.append(f"The stair shaded on the picture comes off this floor: {' and '.join(f'{x["m2"]:.2f} m2' for x in off)}.")
    if not_counted:
        out.append(f'Not counted on this floor: {"; ".join(not_counted)}. "yes" goes on without them, and the draft names them.')
        out += [f"{'Each grey space' if len(spaces) > 1 else 'The grey space'} with a letter is asked about apart, after this. What you do not speak of stays out."] if spaces else [ADD]
        out += [f"Of the others: {ADD[0].lower()}{ADD[1:]}"] if spaces and len(not_counted) > len(spaces) else []
    return " ".join(out)


def _in_turn(x: Mapping) -> list[str]:
    """What to ask of one grey space, one plain question after the other: the second and the third only where there is floor. How to write the answer down stands apart (`SPACES`)."""
    name, _, size = x["called"].rpartition(", ")
    less = f" At most {x['most_m2']:.2f} m2: another room or hole covers the rest." if f"{x['most_m2']:.2f} m2" != size else ""
    stair = f" The stair drawn in it is {x['stair_m2']:.2f} m2." if "stair_m2" in x else ""
    return [f"We did not count the grey space {x['letter']} ({name}). Is there floor to walk on?", f"How much of it is floor: all of its {size}, or how many m2?{less}{stair}", "Is there a ceiling over that floor?"]


def _how(f: Floor, got: Read) -> str:
    return f"given by a person at gate {f.scale_gate}; {got.how}" if f.scale and got.scale is not None else got.how


# ---- gate 3: the biggest doubts ----------------------------------------------------------------------------------------------------------------

def _doubts(steps: Steps, home: Path, storeys: Sequence[Storey], floors: Mapping[str, Floor], keys: Mapping[str, str], not_yours: Sequence[str], no_answer: bool,
            clock: Clock, job: jb.Job | None) -> Stop | tuple[list[an.Work], list[list[an.Answer]], list[str]]:
    """The list with every answer that still fits, or the next doubt to put to a person; and what the draft must say of them. `job`: what a person said it is, which answers whether all is new."""
    items, first, notes, n = work.kept(not_yours), [job.as_answer] if job else [], [], 0
    given = {p: c for a in first for p, c in a.spots.items()}
    works = listing.works(storeys, given)
    answers: list[list[an.Answer]] = [list(first) for _ in works]
    readings = {s.name: (floors[s.name], s.reading) for s in storeys if s.reading}
    for folder in sorted((home / "gate3").glob("*")):
        if (got := gates.answered(folder)) is None:
            continue
        q, n = json.loads((folder / gates.QUESTION).read_text()), n + 1
        choice = gates.doubt(got, q["places"], [c["key"] for c in q["choices"]])
        clock.add(GATES[2], ", ".join(q["stands_on"]), folder.name, got)
        if job and q["question"] == jb.STATUS:                # of a run begun before the job was asked first
            notes.append(f"An earlier answer at gate 3 to \"{q['text']}\" is not used: what was said the job is takes its place.")
            continue
        fits = all(keys.get(s) == k and s in readings for s, k in q["stands_on"].items())
        on = [{p: c for p, c in choice.items() if _offers(w, q["question"], p, c)} for w in works]
        if not fits or not any(on):
            notes.append(f"An answer at gate 3 was not used, as {'its floor was read again or is not measured' if not fits else 'nothing asks it any more'}: {q['text']} {', '.join(q['stands_on'])}".strip())
            continue
        for of, a in zip(answers, on, strict=True):
            of += [an.Answer(q["question"], a)] if a else []
        for of, more in zip(answers, money.follow(works, choice | given), strict=True):          # the same fact in other words
            of += [an.Answer("reader", more)] if more else []
            choice = choice | more
        given |= choice
        works = listing.works(storeys, given)
    left = money.doubts(works, items)
    notes += [*([] if job else money.not_all_new(works, given)), *money.to_confirm(works, items), *money.said_too(works, given)]
    if (x := money.to_ask(left, n)) and not no_answer:
        folder = next(p for p in (home / "gate3" / f"{k:02}" for k in range(1, money.MOST + 1)) if not (p / gates.ANSWER).exists())
        on = marks(x)
        gates.ask(folder, {"gate": 3, "text": x.text, "says": list(x.says), "size": x.size, "number": f"{n + 1} of {money.MOST} at most", "question": x.question, "places": list(x.places), "marks": saved(on),
                           "choices": [{"key": c.key, "words": c.words, "then": qs.THEN[c.does]} for c in x.choices], "stands_on": {s: keys[s] for s in x.storeys}}, lambda to: steps.show_doubt(on, readings, to))
        return Stop(3, (folder,))
    if more := sum(y.size != money.SMALL for y in left):
        notes.append(f"{more} big or medium doubt{'s were' if more > 1 else ' was'} not put to a person ({'the run was told not to wait' if no_answer else f'{money.MOST} a job is the most'}). They are marked on their lines.")
    if small := sum(y.size == money.SMALL for y in left):
        notes.append(f"{small} small doubt{'s are' if small > 1 else ' is'} marked, and never asked.")
    return works, answers, notes


def _offers(w: an.Work, question: str, place: str, choice: str) -> bool:
    """Whether this list asks the question of this place, with this choice."""
    of = w.offered.get(question, ("", {}))[1].get(place)
    return of is not None and choice in (qs.UNKNOWN, *(c.key for c in of))


__all__ = ["ONCE", "STATUS", "Done", "Read", "Steps", "Stop", "go", "slug"]
