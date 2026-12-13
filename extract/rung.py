"""Run a rung: every job and run at once, each step as soon as the steps it needs are done (W1.34).

A plan (JSON) lists tasks: {"id", "cmd": [argv], "needs": [ids], "lock": name or null, "log": path or null}.
- A task starts when all its needs are done and no running task holds its lock. Tasks that share a lock run one at
  a time, in plan order: the two judges of one job share its memo (flow-memo.json), so d1 then d2, as before.
- One limit for every model call of the rung: children get BT_CALL_SLOTS=N and their own BT_CALL_SLOTS_DIR, so
  `extract.slots` holds the whole rung to N calls at once, whatever process makes them, and waits on rate limits.
- A failed task skips the tasks that need it; the rest go on. `rung-log.json` keeps each task's start, end and exit.
- `--mock`: each task's "mock" {"phases": [[seconds, ...], ...]} is played instead of its command (one phase
  after another; the calls of a phase at once, each in a slot), times multiplied by --scale. A dry run of the
  plan's order and the limit, with no model and no files touched.

    python -m extract.rung PLAN.json --out DIR [--limit 24] [--mock --scale 0.005]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from extract import slots

LIMIT = 24          # model calls at once for a whole rung: 12 transcribe sessions at once ran clean (extract.route)


def check(tasks: list[dict]) -> list[str]:
    """Plan problems: duplicate ids, unknown needs, a need that comes later in the plan (so no cycle)."""
    seen, probs = set(), []
    for t in tasks:
        if t["id"] in seen:
            probs.append(f"{t['id']}: twice")
        for n in t.get("needs") or []:
            if n not in seen:
                probs.append(f"{t['id']}: needs {n}, which is not before it")
        seen.add(t["id"])
    return probs


def _play(mock: dict, scale: float, where: Path, n: int) -> int:
    for phase in mock.get("phases") or []:
        def one(secs):
            with slots.slot(n, where, poll=0.01):
                time.sleep(max(0.0, secs) * scale)
        with ThreadPoolExecutor(max_workers=max(1, len(phase))) as ex:
            list(ex.map(one, phase))
    return 0


def _exec(t: dict, env: dict) -> int:
    log = open(t["log"], "a", encoding="utf-8") if t.get("log") else subprocess.DEVNULL
    try:
        return subprocess.run(t["cmd"], env=env, stdout=log, stderr=subprocess.STDOUT).returncode
    finally:
        if log is not subprocess.DEVNULL:
            log.close()


def run(tasks: list[dict], out: Path, limit: int = LIMIT, mock: bool = False, scale: float = 1.0,
        procs: int = 64) -> dict:
    """Run the plan; {"tasks": {id: {"start", "end", "exit"}}, "wall"} with seconds from the rung's start
    (unscaled back to plan seconds in a mock)."""
    probs = check(tasks)
    if probs:
        raise SystemExit("plan problems:\n" + "\n".join(probs))
    out.mkdir(parents=True, exist_ok=True)
    where = out / "call-slots"
    env = os.environ | {slots.ENV_N: str(limit), slots.ENV_DIR: str(where)}
    state = {t["id"]: "waiting" for t in tasks}
    times: dict[str, dict] = {}
    held: set[str] = set()
    cv = threading.Condition()
    t0 = time.monotonic()
    k = 1.0 / scale if mock else 1.0

    def ready(t):
        if state[t["id"]] != "waiting" or (t.get("lock") and t["lock"] in held):
            return False
        if t.get("lock") and any(state[u["id"]] == "waiting" for u in tasks[:tasks.index(t)]
                                  if u.get("lock") == t["lock"]):
            return False                                   # a lock is taken in plan order
        return all(state[n] == "done" for n in t.get("needs") or [])

    def go(t):
        start = time.monotonic()
        try:
            code = _play(t.get("mock") or {}, scale, where, limit) if mock else _exec(t, env)
        except Exception as e:                             # noqa: BLE001 - one task's crash is its failure
            print(f"{t['id']}: {e}", file=sys.stderr)
            code = 1
        with cv:
            times[t["id"]] = {"start": round((start - t0) * k, 1), "end": round((time.monotonic() - t0) * k, 1),
                              "exit": code}
            state[t["id"]] = "done" if code == 0 else "failed"
            held.discard(t.get("lock"))
            cv.notify_all()

    with ThreadPoolExecutor(max_workers=procs) as ex:
        with cv:
            while True:
                for t in tasks:                            # skip what needs a failed or skipped task
                    if state[t["id"]] == "waiting" and any(state[n] in ("failed", "skipped")
                                                           for n in t.get("needs") or []):
                        state[t["id"]] = "skipped"
                started = False
                for t in tasks:
                    if ready(t):
                        state[t["id"]] = "running"
                        if t.get("lock"):
                            held.add(t["lock"])
                        ex.submit(go, t)
                        started = True
                if not started:
                    if not any(s in ("waiting", "running") for s in state.values()):
                        break
                    if not any(s == "running" for s in state.values()):
                        break                              # nothing runs and nothing can start
                    cv.wait()
    rep = {"tasks": {t["id"]: times.get(t["id"], {"exit": None, "state": state[t["id"]]}) for t in tasks},
           "wall": round((time.monotonic() - t0) * k, 1), "limit": limit, "mock": mock}
    (out / "rung-log.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.rung", description=__doc__.split("\n")[0])
    ap.add_argument("plan", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=LIMIT, help="model calls at once, the whole rung")
    ap.add_argument("--mock", action="store_true", help="play the plan's recorded call times; run nothing")
    ap.add_argument("--scale", type=float, default=1.0, help="with --mock: seconds played per recorded second")
    a = ap.parse_args(argv)
    plan = json.loads(a.plan.read_text(encoding="utf-8"))
    rep = run(plan["tasks"], a.out, a.limit, a.mock, a.scale)
    bad = [i for i, t in rep["tasks"].items() if t.get("exit") != 0]
    print(f"wall {rep['wall'] / 60:.1f} min, {len(rep['tasks']) - len(bad)} done, {len(bad)} failed or skipped"
          + (f": {', '.join(bad)}" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
