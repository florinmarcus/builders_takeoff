"""What can stop a piece of work, in three kinds told apart by type and never by words, where it was, and the one log of it
(design: architecture/design/faults.md).

    python -m bim.faults RUN/faults.jsonl          # what may be copied out of a job: kinds, types, code lines and how often, and no word more

`Unreadable`: the drawing is not one we can read. `Refused`: the model, an answer or a check said no. Both stop by plan. Everything else is a fault of ours,
and so is `TooHeavy`. This file imports nothing of ours, so that every part may use it.
"""
from __future__ import annotations

import json
import mmap
import os
import re
import subprocess
import sys
import time
import traceback
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNREADABLE, REFUSED, HEAVY, OURS = "not a drawing we can read", "refused", "too heavy", "a fault of ours"
FAULT = "a fault in the program, not an answer of the AI, so doing it again will not mend it: "
TOO_MUCH = "this floor is more than our tool can work with, so it was not read"
LOG, NAME = "BT_FAULTS", "faults.jsonl"   # where the log of this run is, for every process of it; its name in the run's folder
STEP, FLOOR, RUN = "step", "floor", "run"                     # the three tops: what each catches, it logs first
MOST = 4000                               # letters of one error's words that are kept
PATH = re.compile(r"[A-Za-z]:[\\/]|\\\\|(?<!\w)[/~]\S")                 # a folder of Linux, a Mac or Windows, or what may be one
missed: list[str] = []                   # the errors that this process could not write into the log: a full disk, or a folder in its place
HAND = 512                                # bytes: the last things in hand, where whoever started this process can read them


class Stopped(Exception):
    """A stop by plan, with its reason in plain words."""


class Unreadable(Stopped):
    """The drawing is not one we can read."""


class Refused(Stopped):
    """The model, an answer or a check said no."""


class BadAnswer(Refused, ValueError):
    """An answer of a person that cannot be used: theirs to mend, so it stops the run and never costs a floor."""


class TooHeavy(Exception):
    """A piece of work that wants more memory or time than we give it: a fault of ours, with words of its own."""


class at:  # noqa: N801  read as a word: `with at("wall", "T12"):`
    """The thing in hand. Whatever trips inside carries it on; nothing is caught here. `id`: an id of ours, never a word of a sheet."""

    def __init__(self, what: str, id: str) -> None:
        self.thing = (what, id)

    def __enter__(self) -> None:
        if _shown is not None:
            _now.append(self.thing)
            _show()

    def __exit__(self, _: object, e: BaseException | None, __: object) -> None:
        if e is not None:
            e.things = (*getattr(e, "things", ()), self.thing)  # type: ignore[attr-defined]
        if _shown is not None:
            _now.pop()
            _show()


class command:  # noqa: N801  read as a word: `with command():`
    """Round a command's own work, for who starts it by hand: a stop by plan ends it with its reason in a line, and no list of lines of code."""

    def __enter__(self) -> None:
        pass

    def __exit__(self, _: object, e: BaseException | None, __: object) -> None:
        if isinstance(e, Stopped):
            raise SystemExit(str(e)) from e


_shown: mmap.mmap | None = None           # a small file held in memory: what is in it stays, however this process ends
_now: list[tuple[str, str]] = []


def show_in(file: Path) -> None:
    """From now on `at` leaves what is in hand in this file too: of a step that is killed nothing else can tell it."""
    global _shown
    file.write_bytes(bytes(HAND))
    with file.open("r+b") as f:
        _shown = mmap.mmap(f.fileno(), HAND)


def _show() -> None:
    words = "\n".join(f"{what} {id}" for what, id in reversed(_now)).encode("utf-8")[:HAND]
    _shown[:] = words.ljust(HAND, b"\0")  # type: ignore[index]


def last_in(file: Path) -> tuple[tuple[str, str], ...]:
    """What a process that is gone had in hand, the nearest first."""
    words = file.read_bytes().rstrip(b"\0").decode("utf-8", errors="replace") if file.exists() else ""
    return tuple((what, id) for what, _, id in (x.partition(" ") for x in words.splitlines()))


def things(e: BaseException | None) -> tuple[tuple[str, str], ...]:
    """What was in hand when this tripped, the nearest first; what caused it comes before it."""
    return (*things(e.__cause__), *getattr(e, "things", ())) if e is not None else ()


@dataclass(frozen=True)
class Told:
    """One stop as data, as it goes from one process to the next and into the record. `text` may hold a path or a word of a sheet: `shared` leaves it
    out of a fault of ours."""
    kind: str
    error: str = ""                                           # the name of its type
    text: str = ""
    things: tuple[tuple[str, str], ...] = ()
    line: str = ""                                            # our own last line of code: file, number, function

    @property
    def is_ours(self) -> bool:
        return self.kind in (OURS, HEAVY)

    @property
    def where(self) -> str:
        return "".join(f", at {what} {id}" for what, id in dict.fromkeys(self.things))

    def whole(self) -> str:
        """For the terminal, which the person who runs it alone sees."""
        return self._said(": ".join(x for x in (self.error, self.text) if x)) + self.where

    def shared(self) -> str:
        """For the draft and the status file, which are passed on: a path may hold a person's name."""
        why = self._said(self.error or "the terminal says which") + self.where
        return "the terminal says why" if PATH.search(why) else why

    def _said(self, fault: str) -> str:
        if self.kind == HEAVY:
            return f"{TOO_MUCH} ({self.text})" if self.text else TOO_MUCH
        return FAULT + fault if self.kind == OURS else self.text

    def record(self) -> dict[str, object]:
        """What the status file holds of it beside its words."""
        return {"kind": self.kind, **{k: v for k, v in (("error", self.error), ("line", self.line)) if v},
                **({"things": [" ".join(x) for x in self.things]} if self.things else {})}


def told(e: BaseException) -> Told:
    """A program's own exit counts as what caused it, or as a refusal: it says why in a line, by plan."""
    by = e.__cause__ if isinstance(e, SystemExit) and isinstance(e.__cause__, Stopped) else e
    if isinstance(by, MemoryError):
        return Told(HEAVY, type(by).__name__, "one piece of it asked for more memory than there is", things(e), line(e))
    if isinstance(by, TooHeavy):
        return Told(HEAVY, type(by).__name__, str(by), things(e), line(e))
    kind = UNREADABLE if isinstance(by, Unreadable) else REFUSED if isinstance(by, (Stopped, SystemExit)) else OURS
    return Told(kind, type(by).__name__, "" if isinstance(e, SystemExit) and not isinstance(e.code, str) else str(e), things(e), line(e))


def line(e: BaseException) -> str:
    """The last line of ours that it went through; none of ours: nothing."""
    return next((x for x in reversed(_lines(e)) if not x.startswith("/")), "")


def _lines(e: BaseException) -> list[str]:
    """Every line it went through, the nearest last; one that is not ours by its whole path."""
    out = []
    for f in traceback.extract_tb(e.__traceback__):
        file = Path(f.filename)
        ours = file.is_relative_to(ROOT) and "site-packages" not in file.parts
        out.append(f"{file.relative_to(ROOT).as_posix() if ours else '/' + file.as_posix().lstrip('/')}:{f.lineno} {f.name}")
    return out


# ---- the log -----------------------------------------------------------------------------------------------------------------------------------------

@contextmanager
def log_to(home: Path) -> Iterator[None]:
    """The log of the run in `home` is open, for every process that begins in here too. What trips and no top has logged, is logged as the run's."""
    was = os.environ.get(LOG)
    os.environ[LOG] = str(home / NAME)
    if was is None:
        missed.clear()
    try:
        yield
    except Exception as e:
        if not getattr(e, "is_logged", False):
            log(e, RUN)
        raise
    finally:
        if was is None:
            os.environ.pop(LOG)
        else:
            os.environ[LOG] = was


def log(e: BaseException, top: str, floor: str = "", step: str = "", recovered: str = "") -> Told:
    """One fault into the run's log, the whole chain of its causes with it, before anything else is done about it. `recovered`: how it goes on, of a
    layer that has another right way."""
    got, chain, by = told(e), [], e
    e.is_logged = True  # type: ignore[attr-defined]
    while by is not None and len(chain) < 20:                 # also a cause that `from None` hides
        chain.append({"error": type(by).__name__, "text": str(by)[:MOST], "lines": _lines(by),
                      "things": [" ".join(x) for x in getattr(by, "things", ())]})
        by = by.__cause__ or by.__context__
    log_told(got, top, floor, step, recovered=recovered, chain=chain, printed="".join(traceback.format_exception(e))[-5 * MOST:])
    return got


def log_told(got: Told, top: str, floor: str = "", step: str = "", **more: object) -> None:
    """One that is known as data: of a process that is gone, by the one who started it. Never stops the run: what cannot be written is said on the
    terminal."""
    try:
        put({"time": datetime.now(UTC).isoformat(timespec="seconds"), "top": top, "floor": floor, "step": step, **asdict(got), **more,
             "code": _version(), "mb": _most_mb(), "seconds": round(time.process_time(), 2)})
    except Exception as no:  # noqa: BLE001  the log is the last place: nothing is above it that could tell
        missed.append(type(no).__name__)
        print(f"The log of faults could not be written ({type(no).__name__}: {no}). What it would have said: {got.whole()}, {got.line}",
              file=sys.stderr, flush=True)


def put(entry: dict) -> None:
    """One line, added whole and at once, by whichever process of the run."""
    if not (to := os.environ.get(LOG)):                       # a step that is run by hand: the terminal has it all
        return
    Path(to).parent.mkdir(parents=True, exist_ok=True)        # what trips first may trip before the run has its folder
    with Path(to).open("ab", buffering=0) as f:
        f.write((json.dumps(entry) + "\n").encode("utf-8"))
        os.fsync(f.fileno())


def _version() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, encoding="utf-8", timeout=5, check=False).stdout.strip()
    except (OSError, subprocess.SubprocessError):             # no git there
        return ""


def _most_mb() -> float | None:
    """The most memory this process had; None: Windows does not tell."""
    try:
        import resource
    except ImportError:
        return None
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1e6 if sys.platform == "darwin" else 1e3))


def short(log_: Path) -> Counter[tuple[str, str, str]]:
    """What may leave the job: kind, type and code line, and how often. The rest may hold a word of a drawing."""
    return Counter((x["kind"], x["error"], x["line"]) for x in map(json.loads, log_.read_text(encoding="utf-8").splitlines()))


__all__ = ["FAULT", "FLOOR", "HEAVY", "LOG", "NAME", "OURS", "REFUSED", "RUN", "STEP", "TOO_MUCH", "UNREADABLE", "BadAnswer", "Refused", "Stopped",
           "Told", "TooHeavy", "Unreadable", "at", "command", "last_in", "line", "log", "log_to", "log_told", "missed", "short", "show_in", "things", "told"]


if __name__ == "__main__":
    for (kind, error, where), n in short(Path(sys.argv[1])).most_common():
        print(f"{n} x {kind}: {error}, {where}")
