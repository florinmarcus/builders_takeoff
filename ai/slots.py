"""Model calls at once, across every process of a run, and a wait when the service says "too many" (W1.34).

Every headless `claude -p` call (ai.caller, ai.llm, evals.judge) goes through `run`. With
BT_CALL_SLOTS=N set (the rung runner sets it for its children), a call first takes one of N slot files under
BT_CALL_SLOTS_DIR, held by an operating-system file lock while it runs, so N is a limit for the whole run, not per
process; a process that dies lets go of its lock. Unset: no limit, as before. A call refused for a rate limit or an
overload is asked again after 30, 60, 120, 240 s (outside its slot; BT_CALL_WAITS, such as "0,0", says others: for tests); any other answer comes back as it is.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

ENV_N, ENV_DIR, ENV_WAITS = "BT_CALL_SLOTS", "BT_CALL_SLOTS_DIR", "BT_CALL_WAITS"
BACKOFF = (30, 60, 120, 240)
_LIMITED = re.compile(r"rate.?limit|too many requests|\b429\b|overloaded|\b529\b", re.I)

if os.name == "nt":
    import msvcrt

    def _lock(f) -> bool:
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False

    def _unlock(f) -> None:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _lock(f) -> bool:
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    def _unlock(f) -> None:
        fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def limit() -> int:
    try:
        return max(0, int(os.environ.get(ENV_N) or 0))
    except ValueError:
        return 0


def waits() -> tuple[float, ...]:
    said = os.environ.get(ENV_WAITS)
    return tuple(float(x) for x in said.split(",") if x) if said is not None else BACKOFF


def folder() -> Path:
    return Path(os.environ.get(ENV_DIR) or Path(tempfile.gettempdir()) / "bt-call-slots")


@contextmanager
def slot(n: int | None = None, where: Path | None = None, poll: float = 0.5):
    """Hold one of n slots (BT_CALL_SLOTS) while the block runs; yields its number, or None with no limit."""
    n = limit() if n is None else n
    if n <= 0:
        yield None
        return
    where = Path(where or folder())
    where.mkdir(parents=True, exist_ok=True)
    while True:
        for i in range(n):
            f = open(where / f"slot-{i}", "a+b")
            if _lock(f):
                try:
                    yield i
                finally:
                    _unlock(f)
                    f.close()
                return
            f.close()
        time.sleep(poll)


def limited(p: subprocess.CompletedProcess) -> bool:
    """Did the service refuse the call for a rate limit or an overload? Only an error answer is read: a good
    answer may well hold "429" (a size)."""
    try:
        o = json.loads(p.stdout)
    except (json.JSONDecodeError, TypeError):
        return bool(_LIMITED.search(f"{p.stdout or ''}\n{p.stderr or ''}"))
    if not isinstance(o, dict) or not o.get("is_error"):
        return False
    return bool(_LIMITED.search(f"{o.get('result') or ''} {o.get('subtype') or ''}\n{p.stderr or ''}"))


def run(cmd: list[str], prompt: str | None, timeout: float, cwd: Path | None = None,
        backoff: tuple[float, ...] | None = None, sleep=time.sleep, waited=lambda _: None,
        worked=lambda _: None, before=lambda: None) -> subprocess.CompletedProcess:
    """subprocess.run for one headless call: in a slot, asked again after a rate limit. Raises TimeoutExpired as
    subprocess.run does. `prompt`: for standard input; None: it is the last word of `cmd`. `waited`: told each wait, before it;
    `worked`: told the seconds of each call, without the time it stood in line for a slot; `before`: called just before each
    call, its slot taken."""
    backoff = waits() if backoff is None else backoff
    give = {"stdin": subprocess.DEVNULL} if prompt is None else {"input": prompt}
    for k in range(len(backoff) + 1):
        with slot():
            before()
            began = time.monotonic()
            try:
                p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=timeout, check=False, **give)
            finally:
                worked(time.monotonic() - began)
        if k == len(backoff) or not limited(p):
            return p
        print(f"rate limited: asking again in {backoff[k]:.0f} s", file=sys.stderr)
        waited(backoff[k])
        sleep(backoff[k])
    return p
