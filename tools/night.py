"""Night run (ADR 0039): a plain-code loop around a manager session that decides alone, and the workers it briefs.

The loop never thinks. It starts the manager, starts each worker the manager briefs, wakes the manager when a worker
leaves a question or ends, reruns a brief after a usage limit (at most twice), writes any other worker exit as
blocked for the manager to decide. It runs until Florin's STOP file (or --until, if he gives one); the manager
cannot end the run (ADR 0040).

    python tools/night.py [--state DIR] [--until HH:MM] [--permission-mode bypassPermissions]

State folder (default ~/bt-night/<date>, outside the repo, so nothing in it reaches git):
    decisions.md          the manager's decisions, one line each
    questions/NAME.md     a worker's question; NAME.answer.md is the manager's answer
    next-brief.md         the manager's brief for the next worker (the loop starts it, then moves it)
    worker/brief-N.md     briefs already started;  worker/log.txt  the running worker's output
    worker/result.md      the worker's result;     loop.log  the loop's own heartbeat
    STOP                  Florin's stop (the only early end)
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = Path(__file__).resolve().parent / "night"
TICK = 60                     # seconds between checks
QUESTION_EVERY = 600          # wake the manager for open questions at most this often (10 min)
MANAGER_TIMEOUT = 45 * 60
WORKER_HOURS = 4.0            # a worker running longer is stopped and reported blocked
LIMIT_WAIT = 15 * 60          # a usage limit: wait this long, then try again
LIMIT_RERUNS = 2              # a brief rerun at most this often for a limit, then reported blocked
LIMIT_TAIL_LINES = 5          # only the last lines of a failed log are read for a limit message
LIMIT_RE = re.compile(r"usage limit|rate limit|limit reached|\b429\b|overloaded", re.I)


def open_questions(state: Path) -> list[Path]:
    """Question files with no answer beside them."""
    q = state / "questions"
    if not q.is_dir():
        return []
    return sorted(p for p in q.glob("*.md")
                  if not p.name.endswith(".answer.md") and not p.with_name(p.stem + ".answer.md").exists())


def limited(text: str) -> bool:
    """True when the last lines of the output say a usage or rate limit stopped the session. Only the end is read,
    so a worker that merely read code about rate limits is not taken for one."""
    tail = "\n".join((text or "").strip().splitlines()[-LIMIT_TAIL_LINES:])
    return bool(LIMIT_RE.search(tail))


def until_time(hhmm: str, now: dt.datetime) -> dt.datetime:
    """The next time the clock shows hhmm (tomorrow if it has passed today)."""
    h, m = (int(x) for x in hhmm.split(":"))
    t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return t if t > now else t + dt.timedelta(days=1)


def claude_cmd(system: str, mode: str) -> list[str]:
    exe = shutil.which("claude") or "claude"
    return [exe, "-p", "--permission-mode", mode, "--append-system-prompt", system, "--output-format", "text"]


def run_manager(state: Path, mode: str, reason: str) -> tuple[int, str]:
    """One manager turn, blocking. The prompt goes in on stdin (no command-line length limit on Windows)."""
    system = (PROMPTS / "manager.v3.md").read_text(encoding="utf-8")
    prompt = f"State folder: {state}\nRepo: {ROOT}\nWhy you were woken: {reason}\nDo this turn's actions now."
    try:
        r = subprocess.run(claude_cmd(system, mode), input=prompt, cwd=ROOT, capture_output=True, text=True,
                           timeout=MANAGER_TIMEOUT, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "manager timed out"
    except OSError as e:
        return 127, f"could not start claude: {e}"


def start_worker(state: Path, brief: Path, mode: str):
    """Start one worker in the background; its output goes to worker/log.txt."""
    system = (PROMPTS / "worker.v1.md").read_text(encoding="utf-8").replace("<state>", str(state))
    log = (state / "worker" / "log.txt").open("w", encoding="utf-8")
    p = subprocess.Popen(claude_cmd(system, mode), stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
                         cwd=ROOT, text=True, encoding="utf-8", errors="replace")
    p.stdin.write(f"State folder: {state}\n\n" + brief.read_text(encoding="utf-8"))
    p.stdin.close()
    return p


class Night:
    """The loop's state between ticks. Runner and spawner are swappable so tests need no claude."""

    def __init__(self, state: Path, mode: str, until: Optional[dt.datetime],
                 manager: Callable[[Path, str, str], tuple[int, str]] = run_manager,
                 spawn: Callable = start_worker, clock: Callable[[], float] = time.time,
                 now: Callable[[], dt.datetime] = dt.datetime.now):
        self.state, self.mode, self.until = state, mode, until
        self.manager, self.spawn, self.clock, self.now = manager, spawn, clock, now
        self.worker = None
        self.worker_started = 0.0
        self.last_question_wake = -1e9
        self.last_idle_wake = -1e9
        self.paused_until = 0.0
        self.limit_reruns = 0
        self.n = len(list((state / "worker").glob("brief-*.md")))
        for d in (state, state / "questions", state / "worker"):
            d.mkdir(parents=True, exist_ok=True)

    def log(self, msg: str) -> None:
        with (self.state / "loop.log").open("a", encoding="utf-8") as f:
            f.write(f"{self.now():%H:%M:%S} {msg}\n")

    def done(self) -> Optional[str]:
        if (self.state / "STOP").exists():
            return "STOP file"
        if self.until is not None and self.now() >= self.until:
            return "until time"
        return None

    def wake(self, reason: str) -> None:
        self.log(f"manager: {reason}")
        rc, out = self.manager(self.state, self.mode, reason)
        if rc != 0 and limited(out):
            self.paused_until = self.clock() + LIMIT_WAIT
            self.log("usage limit: waiting")
        elif rc != 0:
            self.log(f"manager exit {rc}: {out.strip()[-200:]}")

    def tick(self) -> None:
        """One check. Order: a finished worker, open questions, a new brief, an idle manager."""
        if self.clock() < self.paused_until:
            return
        w = self.worker
        if w is not None and w.poll() is not None:
            res = self.state / "worker" / "result.md"
            logf = self.state / "worker" / "log.txt"
            tail = logf.read_text(encoding="utf-8", errors="replace")[-2000:] if logf.exists() else ""
            if w.returncode != 0 and limited(tail) and self.limit_reruns < LIMIT_RERUNS:
                self.limit_reruns += 1
                self.log(f"worker hit a usage limit: rerun its brief after the wait ({self.limit_reruns})")
                shutil.copy(self.state / "worker" / f"brief-{self.n}.md", self.state / "next-brief.md")
                self.paused_until = self.clock() + LIMIT_WAIT
                self.worker = None
                return
            self.limit_reruns = 0
            if not res.exists():
                res.write_text(f"blocked: worker exited {w.returncode} with no result.md\n\n{tail}", encoding="utf-8")
            self.worker = None
            self.log(f"worker {self.n} finished, exit {w.returncode}")
            self.wake(f"worker {self.n} finished: read worker/result.md")
            return
        if w is not None and self.clock() - self.worker_started > WORKER_HOURS * 3600:
            w.kill()
            self.log(f"worker {self.n} stopped after {WORKER_HOURS} h")
            return                    # next tick sees it finished and writes a blocked result
        qs = open_questions(self.state)
        if qs and self.clock() - self.last_question_wake >= QUESTION_EVERY:
            self.last_question_wake = self.clock()
            self.wake(f"{len(qs)} open question(s): " + ", ".join(p.name for p in qs))
            return
        brief = self.state / "next-brief.md"
        if self.worker is None and brief.exists():
            self.n += 1
            started = self.state / "worker" / f"brief-{self.n}.md"
            brief.replace(started)
            res = self.state / "worker" / "result.md"
            if res.exists():
                res.replace(self.state / "worker" / f"result-{self.n - 1}.md")
            try:
                self.worker = self.spawn(self.state, started, self.mode)
            except (OSError, ValueError) as e:      # BrokenPipeError is an OSError
                self.worker = None
                res.write_text(f"blocked: could not start worker {self.n}: {e}\n", encoding="utf-8")
                self.log(f"worker {self.n} did not start: {e}")
                self.wake(f"worker {self.n} could not start: read worker/result.md")
                return
            self.worker_started = self.clock()
            self.log(f"worker {self.n} started")
            return
        if self.worker is None and self.clock() - self.last_idle_wake >= QUESTION_EVERY:
            self.last_idle_wake = self.clock()   # a manager that wrote nothing is woken again in 10 min, not each tick
            self.wake("no worker running and no brief: brief the next task (only Florin ends the run)")

    def run(self, sleep: Callable[[float], None] = time.sleep) -> str:
        self.log("night run start, until " + (f"{self.until:%Y-%m-%d %H:%M}" if self.until else "Florin's STOP"))
        while True:
            why = self.done()
            if why:
                if self.worker is not None and self.worker.poll() is None:
                    self.log("worker still running: left to finish on its own")
                self.log(f"stop: {why}")
                return why
            try:
                self.tick()
            except Exception as e:                   # one bad tick is logged; the night goes on
                self.log(f"tick failed: {type(e).__name__}: {e}")
            sleep(TICK)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--state", help="state folder (default ~/bt-night/<date>)")
    ap.add_argument("--until", help="stop at this local time (HH:MM); default: run until the STOP file")
    ap.add_argument("--permission-mode", default="bypassPermissions",
                    help="claude permission mode for the sessions (hooks and gates stay on)")
    a = ap.parse_args(argv)
    now = dt.datetime.now()
    state = Path(a.state) if a.state else Path.home() / "bt-night" / f"{now:%Y-%m-%d}"
    if not shutil.which("claude"):
        print("claude CLI not found on PATH", file=sys.stderr)
        return 2
    night = Night(state, a.permission_mode, until_time(a.until, now) if a.until else None)
    print(f"night run: state {state}. Runs until you create {state / 'STOP'}"
          + (f" or {night.until:%H:%M}" if night.until else ""))
    print(night.run())
    return 0


if __name__ == "__main__":
    sys.exit(main())
