"""Replay (W1.486, issue 438 step 1a): two versions of our code run on the same saved answers of the AI, and every room that moved named,
and beside the rooms the outside walls and the doors by floor. Design: architecture/design/evals.md, "Replay".

    uv run python -m evals.replay ID=SAVED_RUN [ID=SAVED_RUN ...] --out FOLDER [--new HEAD] [--against origin/main] [--baseline dcd6f546] [--read-with COMMIT]
    uv run python -m evals.replay --parts FOLDER FOLDER          # one page of what two machines played

Broken off, the same command goes on with what is missing (`evals/replay_parts.py`).

SAVED_RUN: a folder as `proto/w1451/run.py` leaves it (`gate1/`, `gate2/`, `floors/`); it is only read. --out: outside this repo, as its files hold the layout of real
drawings (--drawn: houses drawn by code may stand anywhere). Each version runs by its own command and its own steps, in a checkout and a folder of its own, from the
first step to the list. No AI is asked: `evals/replay_ai.py` stands in its place. What is printed holds ids, floors, counts and m2 only.
Says what changed, never what is right. Ends with 0 only where every room is the same."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from evals import replay_outside as outer
from evals import replay_parts as parts
from evals.replay_ai import WHO

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "dcd6f546"
MOVED_M2 = 0.05                           # less is no move
HALF = 0.5                                # two outlines are one room, or a part of it, where they share so much of the smaller
NEAR_M = 0.3                              # a room this near a thing the AI was never shown may have been settled by it
SAME, MOVED, NOT = "same", "moved", "not comparable"
SHOWN = re.compile(r"(?:(?:lower|upper|raised) )?(?:ground|first|second|third|fourth|basement|cellar|loft|attic|mezzanine)(?: floor)?", re.IGNORECASE)
TIMES = {"shown": "2026-01-01T09:00:00+00:00", "answered": "2026-01-01T09:01:00+00:00", "pauses": []}


@dataclass(frozen=True)
class Room:
    """One room as the list holds it. `outline`: its loops, metres. `m2`: inside its outline; `listed_m2` and `ceiling_m2`: on its floor and its ceiling line. `name`: a hash, never the word."""
    id: str
    outline: list
    m2: float
    listed_m2: float | None
    ceiling_m2: float | None
    listed: bool
    name: str
    sure: bool
    questions: list
    apart: list = field(default_factory=list)                 # which of its two lines are listed, and in no total


@dataclass
class Floor:
    name: str
    rooms: list[Room] = field(default_factory=list)
    stop: str = ""                        # where its reading stopped, if it did
    asked: str = ""                       # the AI was called there, and could not be answered
    changed: list[str] = field(default_factory=list)                 # the calls whose question itself is another one now
    never_shown: list = field(default_factory=list)                  # the places of what the AI was never shown
    nowhere: list[str] = field(default_factory=list)                 # the calls with such a thing whose place nobody knows: it may touch any room
    unfit: str = ""                       # the call that failed in the first replay: its answers do not fit the very code they were given to
    unsaid: int = 0                       # what a person said of so many spaces at stop 2 fits none that is asked about now
    pictures: int = 0                     # calls whose pictures differ from those the AI saw
    scale: float | None = None
    strips: int | None = None
    outside: outer.Outside | None = None                             # its outside walls and doors, where it is on the list
    told: outer.Told | None = None        # the doubts on its totals, and what of it is not measured
    never_shown_of: list[str] = field(default_factory=list)          # of each of the places in `never_shown`, the kind of call


@dataclass
class Replay:
    house: str
    version: str
    answers: str                          # a hash of the saved answers it was played from
    seconds: float
    floors: dict[str, Floor]
    fault: str = ""
    whole_house: outer.Told | None = None
    of_job: int = 0                       # questions to the AI that are of no floor: what the job is


# ---- the saved run --------------------------------------------------------------------------------------------------------------------------------

def slug(name: str) -> str:
    """As `bim/run/run.py` names a floor's folder."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "floor"


def saved_floors(run: Path) -> dict[str, Path]:
    """By the floor's folder name, the reading that was listed: named by the list, else the only one that asked the AI."""
    named = {p for f in (run / "list").rglob("house.json") for p in re.findall(r"floors/([^/\"\\]+/[^/\"\\]+)/", f.read_text().replace("\\\\", "/"))}
    out = {}
    for f in sorted(p for p in (run / "floors").glob("*") if p.is_dir()):
        asked = [k for k in sorted(f.glob("*")) if list(k.rglob("*_raw.json"))]
        some = [k for k in asked if f"{f.name}/{k.name}" in named] or asked
        if len(some) == 1:
            out[f.name] = some[0]
    return out


def answers_hash(floors: Mapping[str, Path]) -> str:
    h = hashlib.sha256()
    for name, at in sorted(floors.items()):
        for p in sorted(at.rglob("*_raw.json")):
            h.update(f"{name}/{p.relative_to(at).as_posix()}".encode() + p.read_bytes())
    return h.hexdigest()[:16]


def job(house: str, run: Path, floors: Mapping[str, Path], to: Path) -> dict:
    """The job's sheets as files of one page each, and gate 1's answer that names them. Returns that answer."""
    to.mkdir(parents=True)
    given = json.loads((run / "gate1" / "answer.json").read_text())
    folder: dict[str, int] = {}
    for n, f in enumerate(given["floors"], 1):
        if (other := folder.setdefault(slug(f["name"]), n)) != n:
            raise SystemExit(f"{house}: floor {other} and floor {n} have names that give one folder, so one of them would not be compared")
    out = []
    for n, f in enumerate(given["floors"], 1):
        at = floors.get(slug(f["name"]))
        if at is None:                                        # its reading stopped before the AI was asked, or it was never read: it stays in the list and stops again where its sheet is here
            some = sorted((run / "floors" / slug(f["name"])).glob("*/plan.pdf"))
            if not some:
                continue
            at = some[-1].parent
        # a scale only where a person gave one, at gate 1 or, as the reading's own settings keep it, at gate 2: what code read off the sheet each version has to read again
        cfg = json.loads((at / "config.json").read_text()) if (at / "config.json").exists() else {}
        told = {"scale": f["scale"], "sure": f.get("sure", False)} if f.get("scale") else {"scale": cfg["scale"], "sure": cfg.get("scale_sure", False)} if cfg.get("scale") else {}
        here = {k: v for k, v in f.items() if k not in ("file", "page", "ceilings", "schedules", "plans", "scale", "sure")}

        def put(name: str, at: Path = at, floor: str = slug(f["name"]), called: str = shown(f["name"], n)) -> dict:
            if not (at / name).exists():
                raise SystemExit(f"{house}, {called}: the saved run holds no {name}, and its reading used it")
            shutil.copy(at / name, to / f"{floor} {name}")
            return {"file": f"{floor} {name}", "page": 1}
        here |= {**put("plan.pdf"), **told, **({"ceilings": put("ceilings.pdf")} if f.get("ceilings") else {})}
        here |= {"old": {**f["old"], **put("old plan.pdf")}} if f.get("old") else {}
        here |= {k: [put(f"{k} {n}.pdf") for n in range(1, len(f[k]) + 1)] for k in ("schedules", "plans") if f.get(k)}
        out.append(here)
    return {**{k: v for k, v in given.items() if k != "floors"}, "floors": out}


# ---- one version, one house -----------------------------------------------------------------------------------------------------------------------

@contextlib.contextmanager
def tree(version: str) -> Iterator[Path]:
    """The code of a commit in a checkout of its own; or a folder that holds one already."""
    if Path(version).is_dir():
        yield Path(version).resolve()
        return
    at = Path(tempfile.mkdtemp(prefix="bt-replay-")) / "code"
    subprocess.run(["git", "worktree", "add", "--detach", "--quiet", str(at), version], cwd=ROOT, check=True)
    try:
        yield at
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(at)], cwd=ROOT, check=False)
        shutil.rmtree(at.parent, ignore_errors=True)


def replay(house: str, run: Path, code: Path, version: str, first: Path | None, work: Path) -> Replay:
    """Every step of this version, from the first to the list, on the saved answers. `first`: the calls of the version the answers were given to; None: this is that one."""
    began, floors = time.monotonic(), saved_floors(run)
    work.mkdir(parents=True)                                  # never into one that is there: every run is kept
    given = job(house, run, floors, work / "in")
    home, log = work / "run", work / "calls"
    (home / "gate1").mkdir(parents=True)
    (home / "gate1" / "answer.json").write_text(json.dumps(given))
    keep = work / "saved"                                     # a copy, so that nothing can touch the saved run; and read-only, so that no step can touch the copy
    kept = {}
    for name, at in floors.items():
        shutil.copytree(at, keep / name, ignore=shutil.ignore_patterns("*.pdf", "*.png", "log *"))
        kept[name] = str(keep / name)
    for p in keep.rglob("*_raw.json") if keep.exists() else ():
        p.chmod(0o444)
    env = _stand_in(work, {"saved": kept, "home": str(home), "first": str(first) if first else None, "log": str(log)}, code)

    def go(*more: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(code / "proto" / "w1451" / "run.py"), str(work / "in"), str(home), *more], cwd=code, env=env, capture_output=True, text=True, check=False)
    r = go("--no-answer")                                     # as far as stop 2: what a saved run was never asked before it, as what the job is, stays unanswered
    unsaid: dict[str, int] = {}
    if r.returncode == 0:
        unsaid = _gate2(run, home, floors)
        r = go("--no-answer")
    (work / "said.txt").write_text(r.stdout + "\n--ERR--\n" + r.stderr)
    calls = [json.loads(p.read_text()) for p in sorted(log.glob("*.json"))]
    (work / "calls.json").write_text(json.dumps({f"{c['floor']}|{c['call']}": c for c in calls}))
    names = {slug(f["name"]): f["name"] for f in json.loads((run / "gate1" / "answer.json").read_text())["floors"]}
    out = {s: _floor(n, home, s, calls, s in floors) for s, n in names.items()}
    for s, n in names.items():
        out[s].unsaid = unsaid.get(n, 0)
    fault = _unheard(out, calls) if r.returncode == 0 else "the run itself broke off"
    return Replay(house, version, answers_hash(floors), round(time.monotonic() - began, 1), out, fault, of_job=sum(not c["floor"] for c in calls), whole_house=told_of_house(home))


def _stand_in(work: Path, settings: Mapping, code: Path) -> dict[str, str]:
    """The surroundings of a replay, with the stand-in as its `claude`. Were it not the one that is found, or could it not be run, the next on the PATH
    would be: the AI itself. So it is asked first who it is."""
    (work / "settings.json").write_text(json.dumps(settings))
    (work / "bin").mkdir()
    at = work / "bin" / "claude"
    at.write_text(f"#!{sys.executable}\nimport sys\nsys.path.insert(0, {str(ROOT)!r})\nfrom evals.replay_ai import main\nmain()\n")
    at.chmod(0o755)
    path = f"{at.parent}{os.pathsep}{os.environ['PATH']}"
    env = {**os.environ, "PATH": path, "BT_REPLAY": str(work / "settings.json"), "PYTHONPATH": str(code)}
    said = ""
    if shutil.which("claude", path=path) == str(at):
        with contextlib.suppress(OSError):
            said = subprocess.run([str(at), "--who"], env=env, capture_output=True, text=True, check=False).stdout.strip()
    if said != WHO:
        raise SystemExit("Stopped: the stand-in for the AI cannot be run from --out, and the AI itself would be asked. Take another folder.")
    return env


def _unheard(floors: Mapping[str, Floor], calls: Sequence[Mapping]) -> str:
    """The fault of a replay whose rooms stand on answers that did not come from the stand-in: every reading asks the AI at least once."""
    quiet = [s for s, f in floors.items() if f.rooms and s not in {c["floor"] for c in calls}]
    return f"{len(quiet)} floors have rooms, and no call to the AI was written down: who answered is not known" if quiet else ""


def _said_at_gate2(run: Path, floors: Mapping[str, Path]) -> tuple[dict[str, dict], dict[str, int]]:
    """By floor, what a person said of the reading that was listed. An answer on another reading of it is not used; and by floor with only such an
    answer, how many spaces it spoke of."""
    said, other = {}, {}
    for f in sorted((run / "gate2").glob("*/answer.json")):
        name, got = json.loads((f.parent / "question.json").read_text())["floor"], json.loads(f.read_text())
        at = floors.get(slug(name))
        if at and f.parent.name == f"{slug(name)}-{at.name}":
            said[name] = got
        else:
            other[name] = max(other.get(name, 0), len(got.get("spaces") or {}))
    return said, {k: n for k, n in other.items() if k not in said}


def _gate2(run: Path, home: Path, floors: Mapping[str, Path]) -> dict[str, int]:
    """What a person said of each floor when it was read: leaving it out, that its outline is wrong, or how much of a space is floor. Else yes, as the reading was listed.
    A space goes by the size and place it is asked about with. Returns, by floor, how many answers on spaces fit none that is asked about now."""
    said, lost = _said_at_gate2(run, floors)
    for q in sorted((home / "gate2").glob("*/question.json")):
        asked = json.loads(q.read_text())
        if asked["scale"] is not None:                        # nobody knows its scale: nobody answers, and it stops there
            was = said.get(asked["floor"], {})
            here = {x["space"] for x in asked.get("spaces", ())}
            spaces = {k: v for k, v in (was.get("spaces") or {}).items() if k in here}
            lost[asked["floor"]] = lost.get(asked["floor"], 0) + len(was.get("spaces") or {}) - len(spaces)
            times = {k: was.get(k, v) for k, v in TIMES.items()}
            (q.parent / "answer.json").write_text(json.dumps({**times, **(_word(was, spaces, asked.get("says", ())))}))
    return lost


def _word(was: Mapping, spaces: Mapping, says: Collection[str]) -> dict:
    """What a person said of the outline. Nearly right, the floor is measured, so what was said of its spaces counts as with a yes.
    Where the version that is played does not know that word yet (`says`: what it takes), it is a yes."""
    its = {k: v for k, v in was.items() if k in ("says", "where")}
    if was.get("says") in ("outline wrong", "leave it out"):
        return its
    return {**(its if was.get("says") == "nearly" and "nearly" in says else {"says": "yes"}), **({"spaces": spaces} if spaces else {})}


def told_of_house(home: Path) -> outer.Told | None:
    """What the lists say of the whole house; a house in blocks has one for each."""
    out = None
    for f in sorted((home / "list").rglob("list.json")):
        out = outer.read_told(json.loads(f.read_text()), None, out, "" if f.parent.name == "list" else f.parent.name)
    return out


def _floor(name: str, home: Path, folder: str, calls: Sequence[dict], was_read: bool) -> Floor:
    out, mine = Floor(name), [c for c in calls if c["floor"] == folder]
    for f in sorted((home / "list").rglob("list.json")):
        got = json.loads(f.read_text())
        floor, ceiling = (_by_room(got["lines"], name, item) for item in ("Floor area", "Ceiling area"))
        apart = {(x["elements"][0], x["item"]) for x in got["lines"] if x.get("apart") and x["storey"] == name and x["elements"]}
        mark = "" if f.parent.name == "list" else f"{f.parent.name}/"
        if any(x["storey"] == name for x in got["lines"]):
            out.outside = outer.read(got, name, out.outside)
        if any(x["storey"] == name for x in (*got["lines"], *got.get("not_measured", ()))):
            out.told = outer.read_told(got, name, out.told, mark.rstrip("/"))
        for i, r in got["rooms"].items():
            if r["storey"] == name:
                out.rooms.append(Room(mark + i, r["loops"], round(_area(r["loops"]), 3), floor.get(i), ceiling.get(i), r["listed"], hashlib.sha256(r["name"].encode()).hexdigest()[:12], r["clear"],
                                      sorted({q for x in got["lines"] if i in x["elements"] and x["storey"] == name and x["what"] != "All rooms listed"
                                              and x["item"] in ("Floor area", "Ceiling area") for q in x["asked"]}),
                                      [k for k in ("floor", "ceiling") if (i, f"{k.capitalize()} area") in apart]))
    steps = [json.loads(p.read_text()) for p in sorted((home / "floors" / folder).glob("*/steps.json"))]
    if steps:
        out.scale = steps[-1]["scale"]
        found = sorted((home / "floors" / folder).glob("*/run/found.json"))
        out.strips = len(json.loads(found[-1].read_text())["strips"]) if found else None
        if steps[-1]["scale"] is None:
            out.stop = "the scale"
        elif steps[-1]["failed"]:
            out.stop = re.match(r"step (\d+ \w+)", steps[-1]["failed"])[1]
    elif not was_read:
        out.stop = "never read"
    if not out.rooms and not out.stop:
        out.stop = "not on the list"
    if failed := next((c for c in mine if c["failed"]), None):
        out.asked = failed["call"].rsplit("/", 1)[-1]
    out.changed = sorted({c["call"].rsplit("/", 1)[-1] for c in mine if c.get("changed")})
    out.pictures = sum(bool(c.get("other_pictures")) for c in mine)
    nowhere = [c for c in mine if c.get("new_heights") or any(not _places(c["items"][i]) for i in c.get("never_shown", ()))]
    out.nowhere = sorted({c["call"].rsplit("/", 1)[-1] for c in nowhere})
    unsure = [(c["call"].rsplit("/", 1)[-1], p) for c in mine for i in c.get("never_shown", ()) for p in _places(c["items"][i])]
    out.never_shown_of, out.never_shown = [k for k, _ in unsure], [p for _, p in unsure]
    return out


def _by_room(lines: Sequence[Mapping], storey: str, item: str) -> dict[str, float]:
    """What the list holds of this item, by room: all of a room's lines together."""
    out: dict[str, float] = {}
    for x in lines:
        if x["item"] == item and x["storey"] == storey and x["elements"] and x["what"] != "All rooms listed":
            out[x["elements"][0]] = round(out.get(x["elements"][0], 0) + x["quantity"], 3)
    return out


def _places(x: Mapping) -> list:
    """Where a thing stands: points along its whole length, as a room may lie beside its middle alone. Two points are a line, four the two faces of a strip."""
    p = x["points"]
    sides = [(a, b) for loop in x.get("shape", ()) for a, b in zip(loop, [*loop[1:], loop[0]], strict=True)]
    out = [*p]
    for a, b in sides or zip(p[::2], p[1::2], strict=False):
        n = max(1, math.ceil(math.dist(a, b) / (NEAR_M / 2)))
        out += [[a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n] for t in range(n + 1)]
    return out


def _area(loops: Sequence) -> float:
    """The outer loop less those in it."""
    each = sorted((abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(x, [*x[1:], x[0]], strict=True))) / 2 for x in loops), reverse=True)
    return each[0] - sum(each[1:]) if each else 0.0


def unlike_saved(run: Path, work: Path) -> list[str]:
    """Where the version that is said to have asked the AI put things elsewhere than the saved run did: then the answers are not its own, and prove nothing."""
    out = []
    for name, at in saved_floors(run).items():
        now = next(iter(sorted((work / "run" / "floors" / name).glob("*/steps.json"))), None)
        if now is None:
            out.append(name)
            continue
        for part in ("run/found.json", "run/words.json", "run/again/words.json", "run/again/glass/words.json", "run/doors/doors.json"):
            old, new = at / part, now.parent / part
            if old.exists() and (not new.exists() or _spots(old) != _spots(new)):
                out.append(name)
                break
    return out


def _spots(path: Path) -> object:
    got = json.loads(path.read_text())

    def near(x):
        return [near(v) for v in x] if isinstance(x, list) else round(x, 2) if isinstance(x, float | int) else x
    if path.name == "found.json":
        return got["scale"], [(s["id"], near([*s["face_a"], *s["face_b"]])) for s in got["strips"]]
    if path.name == "words.json":
        return {i: near(x["at"]) for part in ("G", "RG") for i, x in got.get(part, {}).items() if "at" in x}
    return {i: near(x["at"]) for i, x in got.get("places", {}).items()}


# ---- what moved -----------------------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Change:
    house: str
    floor: str
    result: str                           # same, moved, not comparable
    what: str                             # in words of ours: "gone", "new", "m2 on the list", "a warning less: stair_in"
    before: str                           # the rooms by id
    after: str
    m2_before: float
    m2_after: float


def compare(house: str, old: Replay, new: Replay) -> list[Change]:
    out = []
    for folder in dict.fromkeys((*old.floors, *new.floors)):
        a, b = old.floors.get(folder), new.floors.get(folder)
        if a and b:
            out += _of_floor(house, a, b)
    return out


def beside(house: str, old: Replay, new: Replay) -> list[outer.Beside]:
    """Of each floor that either version lists: its outside walls, its doors, the doubts on its totals and what is not measured; these two of the whole house too."""
    out, whole = [], ""
    for folder in dict.fromkeys((*old.floors, *new.floors)):
        a, b = old.floors.get(folder), new.floors.get(folder)
        if a and b and (a.outside or b.outside):
            unsure = [x for f in (a, b) for x in zip(f.never_shown_of, f.never_shown, strict=True)]
            out += outer.compare(house, a.name, a.outside or outer.Outside(), b.outside or outer.Outside(), _whole(a, b), unsure)
        if a and b and (a.told or b.told):
            out += outer.compare_told(house, a.name, a.told or outer.Told(), b.told or outer.Told(), _whole(a, b))
        whole = whole or (_whole(a, b) if a and b else "")
    if old.whole_house or new.whole_house:
        out += outer.compare_told(house, outer.WHOLE, old.whole_house or outer.Told(), new.whole_house or outer.Told(), whole)
    return out


def _whole(a: Floor, b: Floor) -> str:
    """Why nothing of a floor can be compared, if so."""
    return f"a call failed in the version its answers were given to ({a.unfit})" if a.unfit else \
        "the AI was called" if a.asked or b.asked else "the question to the AI is another one" if a.changed or b.changed else \
        "the AI was never shown a thing whose place is not known" if a.nowhere or b.nowhere else "what a person said of a space fits none now" if a.unsaid or b.unsaid else ""


def _of_floor(house: str, a: Floor, b: Floor) -> list[Change]:
    from bim.bimmodel import geometry as g
    shapes = [[[tuple(p) for p in loop] for loop in r.outline] for r in (*a.rooms, *b.rooms)]
    n, out = len(a.rooms), []
    size = [g.shared_area(x, x) for x in shapes]
    pairs = [(i, j) for i in range(n) for j in range(n, len(shapes)) if g.shared_area(shapes[i], shapes[j]) >= HALF * min(size[i], size[j]) > 0]
    whole = _whole(a, b)
    unsure = [*a.never_shown, *b.never_shown]
    for old, new in _groups(n, len(shapes), pairs):
        was, now = [a.rooms[i] for i in old], [b.rooms[j - n] for j in new]
        what = _moved(was, now)
        why = whole or ("the AI was never shown a thing beside it" if any(_near(p, x.outline) for p in unsure for x in (*was, *now)) else "")
        out.append(Change(house, a.name, NOT if why else MOVED if what else SAME, "; ".join(x for x in (why, *what) if x), ", ".join(x.id for x in was), ", ".join(x.id for x in now),
                          round(sum(map(_in_total, was)), 2), round(sum(map(_in_total, now)), 2)))
    return out


def _groups(n: int, total: int, pairs: Iterable[tuple[int, int]]) -> list[tuple[list[int], list[int]]]:
    """The rooms that lie over one another, before and after, as one group each."""
    root = list(range(total))

    def top(i: int) -> int:
        while root[i] != i:
            i = root[i]
        return i
    for i, j in pairs:
        root[top(j)] = top(i)
    by = defaultdict(list)
    for i in range(total):
        by[top(i)].append(i)
    return [([i for i in x if i < n], [i for i in x if i >= n]) for x in by.values()]


def _moved(was: Sequence[Room], now: Sequence[Room]) -> list[str]:
    if not now:
        return ["gone"]
    if not was:
        return ["new"]
    if len(was) > 1 or len(now) > 1:
        return ["joined" if len(now) == 1 else "split" if len(was) == 1 else "parted another way"]
    x, y = was[0], now[0]
    out = []
    if abs(x.m2 - y.m2) > MOVED_M2:
        out.append(f"outline {x.m2:.2f} to {y.m2:.2f} m2")
    elif (off := max(x.m2, y.m2) - _shared(x, y)) > MOVED_M2:
        out.append(f"{off:.2f} m2 of its outline elsewhere")
    if x.listed != y.listed or (x.listed_m2 is None) != (y.listed_m2 is None):
        out.append("counted now" if y.listed and y.listed_m2 is not None else "counted no more")
    elif x.listed_m2 is not None and abs(x.listed_m2 - y.listed_m2) > MOVED_M2:
        out.append(f"on the list {x.listed_m2:.2f} to {y.listed_m2:.2f} m2")
    if (x.ceiling_m2 is None) != (y.ceiling_m2 is None):
        out.append("no ceiling line now" if y.ceiling_m2 is None else "a ceiling line now")
    elif x.ceiling_m2 is not None and abs(x.ceiling_m2 - y.ceiling_m2) > MOVED_M2:
        out.append(f"its ceiling {x.ceiling_m2:.2f} to {y.ceiling_m2:.2f} m2")
    out += [f"its {k} in {'no' if k in y.apart else 'the'} total now" for k in ("floor", "ceiling") if (k in x.apart) != (k in y.apart)]
    if x.name != y.name:
        out.append("another name")
    if x.sure != y.sure:
        out.append("in doubt no more" if y.sure else "in doubt now")
    less, more = (sorted(set(p.questions) - set(q.questions)) for p, q in ((x, y), (y, x)))
    return out + [f"a warning less: {q}" for q in less] + [f"a warning more: {q}" for q in more]


def _in_total(x: Room) -> float:
    return 0 if "floor" in x.apart else x.listed_m2 or 0


def _shared(x: Room, y: Room) -> float:
    from bim.bimmodel import geometry as g
    return g.shared_area(*([[tuple(p) for p in loop] for loop in r.outline] for r in (x, y)))


def _near(p: Sequence[float], loops: Sequence) -> bool:
    """In the outline, or this near a side of it."""
    inside = False
    for loop in loops:
        for a, b in zip(loop, [*loop[1:], loop[0]], strict=True):
            if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
                inside = not inside
            if outer.to_side(p, a, b) <= NEAR_M:
                return True
    return inside


# ---- what is said ---------------------------------------------------------------------------------------------------------------------------------

def shown(name: str, n: int) -> str:
    """A floor by its name where that is a plain one; a person may have typed anything."""
    return name if SHOWN.fullmatch(name.strip()) else f"floor {n}"


def report(known: int, title: str, houses: Sequence[tuple[str, Replay | None, Replay | None, list[Change]]]) -> list[str]:
    """Ids, floors, counts and m2: no place, no room's name, nothing off a sheet."""
    sound = [x for x in houses if x[1] and x[2] and not x[1].fault and not x[2].fault]
    done = [x for x in sound if x[3]]                         # where every floor stops, nothing is compared
    out = [f"{len(done)} of {known} known houses compared: rooms, outside walls, the count of doors, the doubts on totals and what is not measured. It shows what changed. It says nothing of new houses.", "", f"**{title}**", "",
           "| House | Rooms before | after | Same | Moved | Not comparable | m2 up | m2 down | Seconds |", "|---|---|---|---|---|---|---|---|---|"]
    for house, old, new, found in houses:
        if not old or not new or old.fault or new.fault:
            out.append(f"| {house} | {(old and old.fault) or (new and new.fault) or 'no replay'} | | | | | | | |")
            continue
        if not found:
            out.append(f"| {house} | stopped, no room compared | | | | | | | |")
            continue
        n, move = Counter(x.result for x in found), [x.m2_after - x.m2_before for x in found if x.result == MOVED]
        out.append(f"| {house} | {_count(old)} | {_count(new)} | {n[SAME]} | {n[MOVED]} | {n[NOT]} | {sum(x for x in move if x > 0):.2f} | {-sum(x for x in move if x < 0):.2f} | {new.seconds:.0f} |")
    every = [x for *_, found in done for x in found if x.result != SAME]            # of a house with a fault nothing was compared: its row above says why
    number = {(h, f.name): n for h, old, *_ in sound for n, f in enumerate(old.floors.values(), 1)}
    none = "No room moved." if len(done) == len(houses) else "No room moved in the houses compared." if done else "No house was compared."
    out += ["", "| House | Floor | Before | After | m2 before | after | What |", "|---|---|---|---|---|---|---|"] if every else ["", none]
    for x in sorted(every, key=lambda x: (x.result == NOT, -abs(x.m2_after - x.m2_before))):
        out.append(f"| {x.house} | {shown(x.floor, number[x.house, x.floor])} | {x.before or '-'} | {x.after or '-'} | {x.m2_before:.2f} | {x.m2_after:.2f} | {x.result}: {x.what} |")
    out += outer.report([(shown(x.floor, number[x.house, x.floor]) if (x.house, x.floor) in number else x.floor, x) for house, old, new, _ in sound for x in beside(house, old, new)])
    also = []
    for house, old, new, _ in sound:
        also += [f"- {house}: {new.of_job} questions to the AI on the whole job were not answered"] if new.of_job else []
        for n, (folder, a) in enumerate(old.floors.items(), 1):
            b = new.floors[folder]
            at = f"{house}, {shown(a.name, n)}"
            also += [f"- {at}: stops at {x.stop} {when}{f'; the AI was called there ({x.asked})' if x.asked else ''}" for x, when in ((a, "before"), (b, "after")) if x.stop]
            also += [f"- {at}: the scale 1:{a.scale:g} is 1:{b.scale:g} now"] if a.scale and b.scale and a.scale != b.scale else []
            also += [f"- {at}: {a.strips} wall strips found before, {b.strips} now"] if None not in (a.strips, b.strips) and a.strips != b.strips else []
            also += [f"- {at}: another question to the AI: {', '.join(b.changed)}"] if b.changed else []
            also += [f"- {at}: a thing the AI was never shown, and nobody knows where: {', '.join(b.nowhere)}"] if b.nowhere else []
            also += [f"- {at}: what a person said of {b.unsaid} spaces at stop 2 fits none now"] if b.unsaid else []
            also += [f"- {at}: the pictures of {b.pictures} calls are not those the AI saw"] if b.pictures else []
    return out + (["", "Beside these:", *also] if also else [])


def _count(x: Replay) -> int:
    return sum(len(f.rooms) for f in x.floors.values())


# ---- the command ----------------------------------------------------------------------------------------------------------------------------------

def main(argv: Sequence[str] | None = None) -> int:
    if sys.platform == "win32":
        raise SystemExit("Stopped: a replay does not run on Windows. The stand-in for the AI would not be found there, and the AI itself would be asked.")
    ap = argparse.ArgumentParser(description="Which rooms move between two versions of the code, on the same saved answers of the AI.")
    ap.add_argument("houses", nargs="*", metavar="ID=SAVED_RUN")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--parts", nargs="+", type=Path, metavar="FOLDER", help="what other machines played: their folders, for one page; nothing is played")
    ap.add_argument("--new", default="HEAD")
    ap.add_argument("--against", default="origin/main")
    ap.add_argument("--baseline", default=BASELINE)
    ap.add_argument("--read-with", help="the version whose questions the AI answered; the baseline, where nothing is said")
    ap.add_argument("--known", type=int, default=21)
    ap.add_argument("--at-once", type=int, default=2, help="houses replayed side by side; each reads two floors at a time")
    ap.add_argument("--drawn", action="store_true", help="houses drawn by code: their rows may stand in this repo")
    ap.add_argument("--may-begin", action="store_true", help="only say whether this may be played into --out")
    a = ap.parse_args(argv)
    if a.parts:
        if a.houses or a.out:
            raise SystemExit("Stopped: --parts only reads what was played. It takes no house and no --out.")
        return _page(a.known, *parts.joined(a.parts, _work, _back))
    if not a.houses or not a.out:
        ap.error("give the houses and --out")
    out = a.out.resolve()
    if not a.drawn and any(p == ROOT or (p / ".git").exists() for p in (out, *out.parents)):          # any checkout, not this one alone
        raise SystemExit("Stopped: --out must be outside this repo. Its files hold the layout of real drawings.")
    houses = dict(x.split("=", 1) for x in a.houses)
    if bad := [h for h in houses if not re.fullmatch(r"[A-Z]-\d{3}", h)]:
        raise SystemExit(f"Stopped: {len(bad)} houses have no id like P-014. An id is printed, so it is never a name.")
    names = {k: _commit(v) for k, v in (("first", a.read_with or a.baseline), ("baseline", a.baseline), ("against", a.against), ("new", a.new))}
    _all_committed(names["new"])
    # first the version the AI answered, with its own numbers, to see that the answers are its own; then every version alike, by place. The new one is always played by itself,
    # also where it is the same code as another: what then moves is the replay's own fault
    plays = [("first", names["first"]), *dict.fromkeys((BY_PLACE + names[k], names[k]) for k in ("baseline", "against")), ("new", names["new"])]
    if len({_work(out, "", r, names["new"]) for r, _ in plays}) < len(plays):
        raise SystemExit("Stopped: two versions are given as folders of the same name, and their plays would stand in one place. Rename one.")
    by, n = parts.made_by(names), itertools.count(1)
    parts.may_begin(out, by, list(houses))
    if a.may_begin:
        return 0
    runs = {h: Path(x).resolve() for h, x in houses.items()}
    saved = {h: parts.saved_mark(x) for h, x in runs.items()}

    def mark(house: str, role: str) -> dict:
        return parts.mark(house, role, by, saved[house], out / house / "first")
    with parts.alone(out), contextlib.ExitStack() as trees, ThreadPoolExecutor(a.at_once) as pool:
        parts.begin(out, by, names, list(houses), [r for r, _ in plays])
        parts.put_aside(out, [(_work(out, h, r, names["new"]), lambda h=h, r=r: mark(h, r)) for h in houses for r, _ in plays])
        code = {v: trees.enter_context(tree(v)) for v in dict.fromkeys(names.values())}

        def played(house: str) -> dict[tuple[str, str], Replay]:
            """All versions of one house, `first` before the others, as they need its calls."""
            began, its = time.monotonic(), {}
            for role, version in plays:
                its[house, role] = parts.once(_work(out, house, role, names["new"]), lambda role=role: mark(house, role),
                                              lambda role=role, version=version: _once(house, runs[house], code[version], version, role, out), _back)
            print(f"{house}: done in {time.monotonic() - began:.0f} s, {next(n)} of {len(houses)} houses", file=sys.stderr, flush=True)
            return its
        got = {k: x for its in pool.map(played, houses) for k, x in its.items()}
    return _page(a.known, names, list(houses), got)


def _page(known: int, names: Mapping[str, str], houses: Sequence[str], got: Mapping[tuple[str, str], Replay]) -> int:
    """Both comparisons, printed. 1 where something moved, or was not compared, between the new version and the one that decides."""
    moved = False
    for title, was in ((f"{_short(names['new'])} against {_short(names['against'])}, which decides", "against"), (f"{_short(names['new'])} against the fixed baseline {_short(names['baseline'])}", "baseline")):
        rows = [(h, x := _fit(got[h, BY_PLACE + names[was]], got[h, "first"]), y := got[h, "new"], compare(h, x, y)) for h in houses]
        print("\n".join(report(known, title, rows)), end="\n\n")
        if was == "against":
            moved = any(x.result != SAME for h, x, y, found in rows for x in (*found, *beside(h, x, y))) or any(x.fault or y.fault or any(f.stop for f in (*x.floors.values(), *y.floors.values())) for _, x, y, _ in rows)
    return int(moved)


def _all_committed(new: str) -> None:
    """A commit is played as it was committed: a change that only stands in the files here would be missed, and nothing said."""
    if Path(new).is_dir() or new != _commit("HEAD"):
        return
    if subprocess.run(["git", "status", "--porcelain", "--", "ai", "bim", "proto", "takeoff"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip():
        raise SystemExit("Stopped: changes in ai/, bim/, proto/ or takeoff/ are not committed, so a replay of HEAD would not see them. Commit them, or "
                         "give --new FOLDER.")


def _fit(x: Replay, first: Replay) -> Replay:
    """Nothing is compared on answers that were not given to the code they are said to be of."""
    if first.fault:
        x.fault = first.fault
    for s, f in first.floors.items():
        x.floors[s].unfit = f.asked
    return x


def _short(version: str) -> str:
    return Path(version).name if "/" in version or "\\" in version else version[:8]


BY_PLACE = "by place "


def _work(out: Path, house: str, role: str, new: str) -> Path:
    """The folder of one play. `new`: the new version, for its role says only "new"."""
    return out / house / ("first" if role == "first" else f"new {_short(new)}" if role == "new" else f"was {_short(role.removeprefix(BY_PLACE))}")


def _once(house: str, run: Path, code: Path, version: str, role: str, out: Path) -> Replay:
    """One replay; its working folder is kept under --out."""
    work = _work(out, house, role, version)
    x = replay(house, run, code, version, None if role == "first" else out / house / "first" / "calls.json", work)
    if role == "first" and not x.fault and (unlike := unlike_saved(run, work)):
        x.fault = f"the answers were not given to {_short(version)}: {len(unlike)} floors stand elsewhere in the saved run"
    return x


def _back(got: dict) -> Replay:
    """A replay as it was put away."""
    def told(x: dict | None) -> outer.Told | None:
        return outer.Told(**x) if x else None
    floors = {k: Floor(**{**f, "rooms": [Room(**r) for r in f["rooms"]], "outside": outer.Outside(**f["outside"]) if f["outside"] else None, "told": told(f["told"])})
              for k, f in got["floors"].items()}
    return Replay(**{**got, "floors": floors, "whole_house": told(got["whole_house"])})


def _commit(version: str) -> str:
    if Path(version).is_dir():
        return str(Path(version).resolve())
    return subprocess.run(["git", "rev-parse", "--verify", f"{version}^{{commit}}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


if __name__ == "__main__":
    sys.exit(main())
