"""The one place where the product starts the AI (design: architecture/design/model-calls.md, "The one caller"). It puts one question in a fresh
session, waits when the AI is busy, and says what came back and how long it took. It knows no drawing and imports nothing of `bim/`; what a good
answer is, is the asker's business."""
from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from ai import slots

TIME_S = 1700                             # how long one call may take; the waits come on top


@dataclass(frozen=True)
class Call:
    """`printed`: all that the call printed; `ended`: 0 is well; `seconds`: the AI's own time, without the waits; `waits`: each of them, in seconds;
    `fault`: why nothing came."""
    printed: str
    ended: int
    seconds: float
    waits: tuple[float, ...] = ()
    busy: bool = False                    # it was so after the last wait too
    fault: str = ""

    @property
    def was_busy(self) -> str:
        n = max(1, round(sum(self.waits) / 60))
        return f"the AI was busy for about {n} minute{'s' if n > 1 else ''}"


def command(question: str, version: str, tools: str = "Read") -> list[str]:
    """No hooks, no settings of this machine, no tool but `tools`, and no record under ~/.claude: nobody can turn that on. The question is the last word:
    `evals/keep.py` reads it there."""
    return ["claude", "-p", "--settings", '{"disableAllHooks": true}', "--setting-sources", "", "--tools", tools,
            "--no-session-persistence", "--model", version, "--output-format", "json", question]


def call(folder: Path, question: str, version: str, tools: str = "Read", time_s: float = TIME_S) -> Call:
    """`folder`: where the session stands, and all it may look at by a short name."""
    waits: list[float] = []
    began = time.monotonic()

    def took() -> float:
        return round(time.monotonic() - began - sum(waits), 1)
    try:
        r = slots.run(command(question, version, tools), None, time_s, folder, waited=waits.append)
    except subprocess.TimeoutExpired:
        return Call("", 1, took(), tuple(waits), fault=f"no answer in {time_s:g} seconds")
    except OSError as x:
        return Call("", 1, took(), tuple(waits), fault=f"it did not start ({type(x).__name__})")
    return Call(r.stdout, r.returncode, took(), tuple(waits), busy=slots.limited(r))


__all__ = ["TIME_S", "Call", "call", "command"]
