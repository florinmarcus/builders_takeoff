"""A step of the run in a process of its own, and why it stopped (design: architecture/design/faults.md)."""
from __future__ import annotations

import json
import signal
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from bim import faults
from bim.faults import OURS, Told
from bim.step import HAND, OF, STACK

KILLED, BROKE_OFF = "the machine ended it, often for lack of memory", "it broke off inside a library"


@dataclass(frozen=True)
class Ended:
    """A step that is over. `printed`, `wrong`: its two outputs. `stopped`: why it did not end well."""
    printed: str
    wrong: str
    stopped: Told | None


def run(step: Sequence[str], to: Path, env: Mapping[str, str], python: str, floor: str = "", name: str = "") -> Ended:
    """One step through `bim/step.py`, which writes into `to` what stopped it. `floor`, `name`: for the run's log."""
    beside = [to, to.with_suffix(HAND), to.with_suffix(STACK)]
    for p in beside:
        p.unlink(missing_ok=True)
    r = subprocess.run([python, "-P", "-m", "bim.step", str(to), *step], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       check=False, env={**env, "PYTHONIOENCODING": "utf-8", OF: f"{floor}\t{name}"})
    stopped = _stopped(r.returncode, to, r.stderr, floor, name) if r.returncode else None
    for p in beside:                                          # a fault's words may hold a path: the run's log and the step's have them, and no file more
        p.unlink(missing_ok=True)
    return Ended(r.stdout, r.stderr, stopped)


def _stopped(ended: int, to: Path, wrong: str, floor: str, name: str) -> Told:
    """By what it wrote down. One that wrote nothing was ended from outside, or broke off in a library, or was never begun: it is logged here."""
    last = (wrong.strip().splitlines() or ["it gave no reason"])[-1]
    try:
        of = json.loads(to.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        how = KILLED if ended == -getattr(signal, "SIGKILL", 9) else BROKE_OFF if ended < 0 else "it ended and wrote no reason down"
        got = Told(OURS, how, f"it ended with {ended}: {last}", faults.last_in(to.with_suffix(HAND)))
        stack = to.with_suffix(STACK)
        left = stack.read_text(encoding="utf-8", errors="replace") if stack.exists() else ""
        faults.log_told(got, faults.STEP, floor, name, printed=f"{left}\n{wrong[-5 * faults.MOST:]}".strip())
        return got
    faults.missed.extend(of.pop("missed"))                    # what that process could not write into the log: the draft says so
    got = Told(**{**of, "things": tuple(map(tuple, of["things"]))})
    if got.text or got.is_ours:
        return got
    return Told(got.kind, got.error, last, got.things, got.line)                       # a bare number, as for an argument it does not know


__all__ = ["Ended", "run"]
