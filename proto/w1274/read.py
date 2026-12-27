"""Scratch (W1.274): the rough reader on every floor `start.py` wrote settings for, step after step, nothing done by hand, each step timed.

    python proto/w1274/read.py OUT [--model opus]

One reading. A step that asks the AI is run once more, unchanged, when its answer is refused; refused again, that floor stops there and says so.
Writes OUT/reading/FLOOR (the first look; its last reading is in again/glass, its doors in doors) and OUT/reading.json.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROTO = Path(__file__).resolve().parents[1] / "w1232"
ASKS = {"trace_walls", "label", "look_again", "glass", "doors"}


def steps(cfg: Path, run: Path, model: str) -> list[list[str]]:
    c, m = str(cfg / "config.json"), ["--model", model]

    def rounds(r, before=()):
        b = ["--before", str(before)] if before else []
        return [["build", c, str(r)], ["label", c, str(r), "gaps", *b, *m], ["build", c, str(r)], ["label", c, str(r), "rooms", *b, *m], ["build", c, str(r)]]
    again, glass = run / "again", run / "again" / "glass"
    return [["find", c, str(run)], ["trace_walls", str(run), *m], *rounds(run), ["look_again", c, str(run), *m], *rounds(again, run),
            ["glass", c, str(again), *m], ["build", c, str(glass)], ["label", c, str(glass), "rooms", "--before", str(again), *m], ["build", c, str(glass)],
            ["doors", c, str(glass), str(cfg / "sheets.json"), str(run / "doors"), *m]]


def floor(cfg: Path, out: Path, model: str) -> dict:
    run, log = out / "reading" / cfg.name, []
    run.mkdir(parents=True)
    for i, (name, *args) in enumerate(steps(cfg, run, model), 1):
        for go in (1, 2):
            t = time.time()
            r = subprocess.run([sys.executable, str(PROTO / f"{name}.py"), *args], capture_output=True, text=True, check=False)
            (run / f"log_{i:02}_{name}_{go}.txt").write_text(r.stdout + "\n--ERR--\n" + r.stderr)
            log.append({"step": name, "try": go, "seconds": round(time.time() - t, 1), "ok": r.returncode == 0})
            print(f"{cfg.name}: {i} {name} {'ok' if not r.returncode else 'FAILED'} {time.time() - t:.0f} s", flush=True)
            if not r.returncode or name not in ASKS:
                break
        if r.returncode:
            return {"floor": cfg.name, "stopped_at": name, "why": (r.stderr.strip().splitlines() or ["no message"])[-1], "steps": log}
    return {"floor": cfg.name, "stopped_at": None, "steps": log}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--model", default="opus")
    a = ap.parse_args()
    started = time.time()
    floors = [a.out / "settings" / Path(f["settings"]).name for f in json.loads((a.out / "record.json").read_text())["floors"]]
    with ThreadPoolExecutor(2) as pool:
        got = list(pool.map(lambda c: floor(c, a.out, a.model), floors))
    (a.out / "reading.json").write_text(json.dumps({"floors": got, "seconds": round(time.time() - started, 1)}, indent=1))
    print(f"{len(got)} floors, {time.time() - started:.0f} s")
