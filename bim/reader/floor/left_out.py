"""A wall our code cannot finish costs that wall and not its floor (W1.558; design: architecture/design/reader-left-out.md).
The whole step is done again from the same files with fewer walls, till the few are found that it has to do without. They are told as not held."""
from __future__ import annotations

import hashlib
import inspect
import json
import math
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from bim import faults
from bim.reader.floor.fewest import fewest
from bim.reader.floor.lines import rough
from bim.reader.floor.words import by_place
from bim.step import OF

ROOT = Path(__file__).resolve().parents[3]
RECORD = "left_out.json"                  # in the floor's run folder, and only where something is left out
WORDS = ("Our code could not finish the walls here, so it is read without this one, {:.2f} m long as read. "
         "Left out may be a neighbour of the one at fault.")
MOST = 12                                 # tries: then the floor is lost, as without any search (the architect)
WALLS = {"outside wall": True, "inside wall": False}          # the AI's words for a strip that is one: is it outside?

Step = Callable[[Path, Path, frozenset[str]], None]


@dataclass(frozen=True)
class Piece:
    """A strip, a trace or a boxed piece, as read."""
    id: str
    length: float                         # metres, as read
    outside: bool
    line: tuple[tuple[float, float], tuple[float, float]]     # along its middle, metres, y up


def build(step: Step, config: Path, run: Path) -> None:
    """The step, with everything first. Where a fault of ours ends it, again without the fewest walls that it can do without. A stop by plan goes
    through, and so does the first fault where no search helps or too much would be lost."""
    mark, had = _mark(step, config, run), _record(run)
    out = frozenset(x["id"] for x in had["left_out"]) if had and had["of"] == mark else frozenset()
    told = had if out else None
    try:
        step(config, run, out)
    except Exception as e:
        if faults.told(e).kind != faults.OURS:
            raise
        why = _log(e)
        pieces = {x.id: x for x in _pieces(run)}
        got, tries = _search(step, config, run, pieces, out, [i for _, i in faults.things(e)])
        if got is None or got != out and _too_much(run, any(pieces[i].outside for i in got)):
            raise                                             # a record of before stays: the AI's words may stand on it
        if got != out:                                        # else the fault did not come back: all is as it was
            told = {"of": mark, "tries": tries, "fault": why.record(), "left_out": [
                {"id": x.id, "outside": x.outside, "line": x.line, "length_m": x.length} for x in pieces.values() if x.id in got]}
    if told:
        _tell(run, told)
    if told or had:                                           # the record first and off last: ended in between, the words still go by their places
        _words(run)
    if not told:
        (run / RECORD).unlink(missing_ok=True)


def is_moved(run: Path, out: frozenset[str]) -> bool:
    """Whether the ids of gaps and spaces may be others than those the AI was asked about: a wall is left out now, or was then."""
    return bool(out) or (run / RECORD).exists()


def without(out: frozenset[str], found: dict, trace: dict) -> dict:
    """Takes them out of what the step has read, before it uses any of it. Gives the trace."""
    found["strips"] = [x for x in found["strips"] if x["id"] not in out]
    for of in ("walls", "piers"):
        trace[of] = [x for x in trace[of] if x["id"] not in out]
    return trace


def fact(run: Path) -> dict:
    """What the status file says of it: no word of the sheet."""
    had = _record(run)
    return {"left_out": [x["id"] for x in had["left_out"]], "tries": had["tries"], "fault": had["fault"]} if had else {}


def _search(step: Step, config: Path, run: Path, pieces: dict[str, Piece], as_was: frozenset[str],
            in_hand: list[str]) -> tuple[frozenset[str] | None, int]:
    """The fewest to leave out, and how many times the step was done for it. First `as_was` once more, as a fault may not come back. The last time
    is with just these, so that what it wrote is the answer."""
    tried: list[frozenset[str]] = []

    def ends(out: frozenset[str]) -> bool:
        if len(tried) == MOST:
            raise TimeoutError
        tried.append(out)
        try:
            step(config, run, out)
        except (Exception, SystemExit) as e:  # noqa: BLE001  any fault of ours may come at any try; or an answer of the AI fits no more
            if faults.told(e).kind == faults.HEAVY:
                raise
            return False
        return True
    try:
        if ends(as_was):
            return as_was, 1
        got = fewest(list(pieces), ends, in_hand)
        return got if got and (tried[-1] == got or ends(got)) else None, len(tried)
    except (MemoryError, faults.TooHeavy, TimeoutError):      # the first fault is the one that is told
        return None, len(tried)


def _too_much(run: Path, outside: bool) -> bool:
    """No room is held; or an outside wall is left out, and the ring does not close without it."""
    a = json.loads((run / "answers.json").read_text(encoding="utf-8"))
    return not a["rooms"] or outside and not a["outside"]["closed"]


def _tell(run: Path, told: dict) -> None:
    """Into the floor's answers, as walls not held, and into the record, for the next time and for the status file."""
    at = run / "answers.json"
    a = json.loads(at.read_text(encoding="utf-8"))
    a["not_held"] += [{"id": x["id"], "what": "wall", "rule": "left out", "message": WORDS.format(x["length_m"]), "external": x["outside"],
                       "at": [sum(v) / 2 for v in zip(*x["line"], strict=True)], "line": x["line"], "length_m": x["length_m"]} for x in told["left_out"]]
    at.write_text(json.dumps(a, indent=1), encoding="utf-8")
    (run / RECORD).write_text(json.dumps(told, indent=1), encoding="utf-8")
    print("left out, as our code could not finish with them:", ", ".join(x["id"] for x in told["left_out"]))


def _words(run: Path) -> None:
    """The AI's words as they stand on this build's gaps and spaces, for the steps that read them by their ids; none is lost."""
    if (at := run / "words.json").exists():
        had, now = (json.loads((run / f"{n}.json").read_text(encoding="utf-8")) for n in ("words", "gaps"))
        new = {of: by_place(had, of, now[x]) for of, x in (("G", "gaps"), ("RG", "regions"))}
        at.write_text(json.dumps({**had, **{of: x for of, (x, _) in new.items()}, "apart": {of: x for of, (_, x) in new.items()}}, indent=1), encoding="utf-8")


def _pieces(run: Path) -> list[Piece]:
    """All that may be left out, the shortest first."""
    found, trace = (json.loads((run / f"{n}.json").read_text(encoding="utf-8")) for n in ("found", "trace"))
    k = found["scale"] / 1000

    def piece(i: str, outside: bool, a: tuple, b: tuple) -> Piece:
        line = tuple(tuple((p[n] + q[n]) / 2 * v for n, v in ((0, k), (1, -k))) for p, q in zip(a, b, strict=True))
        return Piece(i, max(math.dist(*a), math.dist(*b)) * k, outside, line)
    out = [piece(s["id"], WALLS[word], s["face_a"], s["face_b"]) for s in found["strips"] if (word := trace["H"].get(s["id"])) in WALLS]
    out += [piece(t["id"], t.get("side") == "outside", *rough(t)) for t in trace["walls"]]
    for p in trace["piers"]:                                  # along its longer side
        x0, y0, x1, y1 = (v / 10 for v in p["box"])
        flat = abs(x1 - x0) >= abs(y1 - y0)
        out.append(piece(p["id"], False, ((x0, y0), (x1, y0)) if flat else ((x0, y0), (x0, y1)), ((x0, y1), (x1, y1)) if flat else ((x1, y0), (x1, y1))))
    return sorted(out, key=lambda x: x.length)


def _mark(step: Step, config: Path, run: Path) -> str:
    """Of the walls as read, the sheet and our code: with another one of these, all is tried again. The AI's words on gaps and spaces are not in it, as
    they come after the first build and stand on what that one held."""
    of = hashlib.sha256()
    code = sorted((*(ROOT / "bim").rglob("*.py"), Path(inspect.getfile(step))))
    for p in (run / "found.json", run / "trace.json", Path(json.loads(config.read_text(encoding="utf-8"))["plan"]), *code):
        of.update(hashlib.sha256(p.read_bytes()).digest())
    return of.hexdigest()


def _record(run: Path) -> dict | None:
    at = run / RECORD
    return json.loads(at.read_text(encoding="utf-8")) if at.exists() else None


def _log(e: Exception) -> faults.Told:
    """The first fault into the run's log before the search, which may be ended from outside."""
    floor, _, step = os.environ.get(OF, "").partition("\t")
    return faults.log(e, faults.STEP, floor, step, recovered="the step is done again without some of the walls, to find the ones it can do without")


__all__ = ["RECORD", "WORDS", "Piece", "build", "fact", "is_moved", "without"]
