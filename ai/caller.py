"""The one place where the product starts the AI (design: architecture/design/model-calls.md, "The one caller"). It puts one question in a fresh
session, waits when the AI is busy, and says what came back and how long it took. It knows no drawing and imports nothing of `bim/`; what a good
answer is, is the asker's business."""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ai import slots

TIME_S = 1700                             # how long one call may take; the waits come on top
VERSION_S = 20                            # and how long the program may take to say its version
IN = ("inputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")


@dataclass(frozen=True)
class Call:
    """`printed`: all that the call printed; `ended`: 0 is well; `seconds`: the AI's own time, without the waits; `waits`: each of them, in seconds;
    `fault`: why nothing came; `program`: the version of the `claude` program that carried the question, "" where it does not say."""
    printed: str
    ended: int
    seconds: float
    waits: tuple[float, ...] = ()
    busy: bool = False                    # it was so after the last wait too
    fault: str = ""
    program: str = ""

    @property
    def tokens_in(self) -> int | None:
        """All that went in, read afresh or kept from before by the service, as the answer itself says. None: it does not."""
        try:
            return sum(int(of[k]) for of in json.loads(self.printed)["modelUsage"].values() for k in IN) or None
        except (ValueError, KeyError, TypeError, AttributeError):
            return None

    @property
    def was_busy(self) -> str:
        n = max(1, round(sum(self.waits) / 60))
        return f"the AI was busy for about {n} minute{'s' if n > 1 else ''}"


def command(question: str, version: str, tools: str = "Read") -> list[str]:
    """No hooks, no settings of this machine, no tool but `tools`, and no record under ~/.claude: nobody can turn that on. The question is the last word:
    `evals/keep.py` reads it there."""
    return ["claude", "-p", "--settings", '{"disableAllHooks": true}', "--setting-sources", "", "--tools", tools,
            "--no-session-persistence", "--model", version, "--output-format", "json", question]


def program() -> str:
    """The version of the `claude` program, as it says itself; "" where it does not. It asks no AI, and stops nothing."""
    try:
        r = subprocess.run(["claude", "--version"], capture_output=True, text=True, encoding="utf-8", timeout=VERSION_S, check=False, stdin=subprocess.DEVNULL)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return ""
    said = re.match(r"\s*(\d+(?:\.\d+)+[\w.+-]*)", r.stdout or "")
    return said[1] if said and not r.returncode else ""


def call(folder: Path, question: str, version: str, tools: str = "Read", time_s: float = TIME_S) -> Call:
    """`folder`: where the session stands, and all it may look at by a short name."""
    waits: list[float] = []
    worked: list[float] = []
    by = [""]                                                 # the last stands: it may change itself while a question waits
    try:
        r = slots.run(command(question, version, tools), None, time_s, folder, waited=waits.append, worked=worked.append,
                      before=lambda: by.append(program()))
    except subprocess.TimeoutExpired:
        return Call("", 1, round(sum(worked), 1), tuple(waits), fault=f"no answer in {time_s:g} seconds", program=by[-1])
    except OSError as x:
        return Call("", 1, round(sum(worked), 1), tuple(waits), fault=f"it did not start ({type(x).__name__})", program=by[-1])
    return Call(r.stdout, r.returncode, round(sum(worked), 1), tuple(waits), busy=slots.limited(r), program=by[-1])


__all__ = ["TIME_S", "Call", "call", "command", "program"]
