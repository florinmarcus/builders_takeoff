"""How often two verdict rules are fooled, on made-up changes to the drawing reader (W1.271; design: architecture/design/evals.md,
"Comparing two versions of the drawing reader"). It decides nothing: which rule we use is Florin's.

    python -m evals.reader_rules_sim [--runs N]

today:  the rule of evals/reader_compare.py, by its own code: McNemar over items, the margin over jobs, two jobs won on.
count:  a count of jobs. Better: 3 or more jobs up and none down. Worse: 3 or more down and none up. Else not proven.

A made-up change, on the rooms of the known floors (evals/reader_floors.json):
- each job is touched or not, by a coin with the chance named (a third, half, all);
- on a touched job one floor moves, a clump of 1 to 7 rooms all the same way, since one wall takes its rooms with it;
- which way: `nothing` up or down alike; `good` up 9 times in 10; `bad` down 9 times in 10;
- before, 72% of rooms pass, as on the known floors;
- noise, two ways. `saved`: the AI's saved answers are used on both sides, so nothing else moves. `fresh`: the AI is asked again, and
  10% of rooms are shaky and fall either way in each reading. Half of those then differ between two readings, 5%: the fresh runs
  had 4 of 85 (W1.249) and 8 of 98 (W1.264).
Silent errors are left out: both rules call a new one worse.
"""
from __future__ import annotations

import argparse
import random
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor

from evals import reader_compare as C
from evals.reader_scores import Record

SEED, RUNS = 20261227, 500
TOUCHED = {"a third": 1 / 3, "half": 1 / 2, "all": 1.0}
UP = {"nothing": 0.5, "good": 0.9, "bad": 0.1}
NOISE = {"saved": 0.0, "fresh": 0.10}
PASS, CLUMP = 0.72, 7
JOBS_NEEDED = 3


def by_count(by_job: Mapping[str, C.Tally]) -> str:
    """The rule that waits for Florin."""
    u = C.units(list(by_job.values()))
    if u.better >= JOBS_NEEDED and not u.worse:
        return C.BETTER
    return C.WORSE if u.worse >= JOBS_NEEDED and not u.better else C.NOT_PROVEN


def change(rng: random.Random, jobs: Mapping[str, Sequence[int]], touched: float, up: float, noise: float) -> list[C.Item]:
    """One made-up change: every room with its two readings before and after."""
    items = []
    for job, floors in jobs.items():
        where = rng.choices(range(len(floors)), weights=floors)[0] if rng.random() < touched else None
        for f, rooms in enumerate(floors):
            old = [rng.random() < PASS for _ in range(rooms)]
            new = list(old)
            if f == where:
                rises = rng.random() < up
                can = [n for n in range(rooms) if old[n] != rises]
                for n in rng.sample(can, min(len(can), rng.randint(1, CLUMP))):
                    new[n] = rises
            for n in range(rooms):
                shaky = rng.random() < noise
                a, b = ([rng.random() < 0.5 if shaky else p[n] for _ in range(2)] for p in (old, new))
                items.append(C.Item("rooms", job, str(f), f"R{n}", *(tuple(Record("rooms", job, str(f), f"R{n}", p) for p in side)
                                                                      for side in (a, b))))
    return items


def verdicts(items: Sequence[C.Item]) -> tuple[str, str]:
    """(today's rule, the count of jobs)."""
    by_job = {j: C.tally([i for i in items if i.job == j]) for j in sorted({i.job for i in items})}
    return C.judge(C.tally(items), by_job, C.gain(items)[1])[0], by_count(by_job)


def row(kind: str, share: str, noise: str, runs: int) -> tuple[Counter, Counter]:
    """The verdicts of today's rule, and of the count, over `runs` changes of one sort. Its seed is its own, so the order of the rows
    changes nothing."""
    rng, jobs = random.Random(f"{SEED} {kind} {share} {noise}"), C.known_floors()["rooms"]
    pairs = [verdicts(change(rng, jobs, TOUCHED[share], UP[kind], NOISE[noise])) for _ in range(runs)]
    return Counter(a for a, _ in pairs), Counter(b for _, b in pairs)


def simulate(runs: int) -> dict[tuple[str, str, str], tuple[Counter, Counter]]:
    """Every row, on all the machine's cores."""
    keys = [(kind, share, noise) for kind in UP for share in TOUCHED for noise in NOISE]
    with ProcessPoolExecutor() as pool:
        return dict(zip(keys, pool.map(row, *zip(*keys), [runs] * len(keys))))


def to_text(results: Mapping[tuple[str, str, str], tuple[Counter, Counter]], runs: int) -> str:
    asked = [("nothing", C.BETTER, "false better"), ("nothing", C.WORSE, "false worse"), ("good", C.BETTER, "good change found"),
             ("good", C.WORSE, "good change called worse"), ("bad", C.WORSE, "bad change caught"), ("bad", C.BETTER, "bad change called better")]
    out = [f"{runs} made-up changes a cell, seed {SEED}. Luck: up to {100 * 1.96 * (0.25 / runs) ** 0.5:.0f} points either way, "
           f"{100 * 1.96 * (0.05 * 0.95 / runs) ** 0.5:.0f} near 5%.", "",
           "| | Jobs touched | " + " | ".join(f"{rule}, {noise}" for noise in NOISE for rule in ("Today", "Count of jobs")) + " |",
           "|" + "---|" * (2 + 2 * len(NOISE))]
    for kind, verdict, name in asked:
        for share in TOUCHED:
            cells = [f"{100 * c[verdict] / runs:.0f}%" for noise in NOISE for c in results[kind, share, noise]]
            out.append(f"| {name} | {share} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.reader_rules_sim", description=__doc__.split("\n")[0])
    ap.add_argument("--runs", type=int, default=RUNS, help=f"made-up changes a cell (default {RUNS}, about a minute)")
    a = ap.parse_args(argv)
    print(to_text(simulate(a.runs), a.runs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
