"""The prompt bench's expected-set unit (W1.86, ADR 0085): the rewriter (expected_rewrite.v1) on a small synthetic
job. Invented lines in our own words: no firm data.

```
LINES (an invented take-off: split carpet lines, a strip light, a slab in m3 with and without a printed thickness,
       skirting, a provisional sum)  +  the nodes of their elements  ─►  rewrite run 1, run 2 (--live: claude -p)
   record: tests/fixtures/prompt-bench/expected_rewrite.v1/T-EX01.run-{1,2}.json (prompt sha256, answer text)
TRUTH per line (node or no_node, storey) ─► score: node right, storey right; then diff and sum as the real job
```

    python -m evals.bench_expected                    # replay the records, print the score
    python -m evals.bench_expected --live --runs 2    # record two runs (opus)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import expected_set as E

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "prompt-bench"
JOB = "T-EX01"
BUILDINGS = [{"id": "B1", "aliases": ["house"]}, {"id": "site", "aliases": []}]
STOREYS = ["lg", "gf", "ff", "sf", "tf", "4f", "roof", "all"]
ELEMENTS = ("1.1.3", "2.4.2", "3.2.1", "5.8.3", "8.2.1")      # the elements the bench's nodes come from
# ref, section, text, unit, qty; all invented
LINES = [
    {"ref": "R2", "section": "Floor finishes - first floor", "description": "Carpet and underlay to bedroom 1",
     "unit": "m2", "quantity": 14.2},
    {"ref": "R3", "section": "Floor finishes - first floor", "description": "Carpet and underlay to bedroom 2",
     "unit": "m2", "quantity": 11.8},
    {"ref": "R4", "section": "Floor finishes - first floor", "description": "Softwood skirting 18 x 119 mm, painted",
     "unit": "m", "quantity": 42.0},
    {"ref": "R6", "section": "Electrical - ground floor", "description": "Twin fluorescent strip light to garage",
     "unit": "nr", "quantity": 2},
    {"ref": "R8", "section": "Ground floor", "description": "Concrete ground bearing slab 150mm thick",
     "unit": "m3", "quantity": 9.0},
    {"ref": "R9", "section": "Ground floor", "description": "Concrete to make up levels in hall",
     "unit": "m3", "quantity": 0.6},
    {"ref": "R11", "section": "Provisional sums", "description": "Provisional sum for kitchen units supply",
     "unit": "item", "quantity": 1},
]
TRUTH = {"R2": ("floor_finish.carpet_finish", "ff"), "R3": ("floor_finish.carpet_finish", "ff"),
         "R4": ("floor_finish.timber_skirting_m", "ff"), "R6": ("lighting.batten_nr", "gf"),
         "R8": ("low_floor.concrete_slab_m2", "gf"), "R9": ("low_floor.concrete_slab_m2", "gf"),
         "R11": (None, None)}


def nodes() -> dict[str, dict]:
    from extract import dictionary as DI
    return {k: n for k, n in E.node_table(DI.load()).items() if n.get("element") in ELEMENTS}


def prompt(run: int) -> str:
    return E.render_rewrite(LINES, nodes(), BUILDINGS, STOREYS, JOB, run)


def record_path(run: int, prompt_file: Path = E.REWRITE) -> Path:
    return FIXTURES / prompt_file.stem / f"{JOB}.run-{run}.json"


class Replay:
    """A Model that answers from a record; refuses a prompt whose sha256 the record does not hold."""
    store = None

    def __init__(self, rec: dict):
        self.rec = rec

    def ask(self, p: str):
        from extract.tasks import Reply
        if E._sha_text(p) != self.rec["prompt_sha256"]:
            raise AssertionError(f"{JOB} run {self.rec['run']}: prompt changed: record again (--live)")
        return Reply(self.rec["text"], 0.0, 0.0, None, p)

    def fix(self, reply, message):
        raise AssertionError(f"the recorded answer failed its checks: {message}")


class Recorder:
    def __init__(self, model):
        self.model, self.store, self.seen = model, None, {}

    def ask(self, p: str):
        r = self.model.ask(p)
        self.seen = {"prompt_sha256": E._sha_text(p), "text": r.text, "cost_usd": r.cost, "seconds": r.seconds}
        return r

    def fix(self, reply, message):
        raise AssertionError(f"a live answer failed its checks (no fix turns are recorded): {message}")


def run_one(model, run: int) -> dict:
    return E.rewrite(model, LINES, nodes(), BUILDINGS, STOREYS, JOB, run, workers=1)


def score(res: dict) -> dict:
    out = {}
    for ref, (node, storey) in TRUTH.items():
        a = res["answers"].get(ref) or {}
        out[ref] = {"node_right": (a.get("node") if a.get("outcome") == "node" else None) == node,
                    "storey_right": node is None or a.get("storey") == storey}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.bench_expected", description=__doc__.splitlines()[0])
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--model", default="opus")
    a = ap.parse_args(argv)
    res = {}
    for run in range(1, a.runs + 1):
        p = record_path(run)
        if a.live:
            from extract import llm
            m = Recorder(llm.claude_model(a.model, 5.0, 1800))
            res[run] = run_one(m, run)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"job": JOB, "run": run, "prompt": E.REWRITE.name, "model": a.model} | m.seen,
                                    indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        elif p.exists():
            res[run] = run_one(Replay(json.loads(p.read_text(encoding="utf-8"))), run)
        else:
            print(f"no record {p}")
    print("| run | line | node right | storey right |\n|---|---|---|---|")
    for run, r in res.items():
        for ref, s in score(r).items():
            print(f"| {run} | {ref} | {'yes' if s['node_right'] else 'no'} | {'yes' if s['storey_right'] else 'no'} |")
    if len(res) == 2:
        print(f"diff: {E.diff(res[1], res[2])['counts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
