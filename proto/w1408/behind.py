"""Scratch (W1.408): what is behind each stretch of the outside walls of a floor that may stand inside the roof (design: architecture/design/roof-space.md). Code cuts
the walls held into stretches and marks them; two fresh AI sessions, neither of which sees the other, say a word for each id; `bim/joblist/behind.py` holds what both say.

    python proto/w1408/behind.py HOUSE.json OUT_DIR [--model opus] [--saved]

HOUSE.json as `proto/w1272/house.py` reads it. The stretches are the first reading's; the second finds them by place. For each such floor N (0 the lowest):
OUT_DIR/N/look1 and look2 (the pictures and each answer) and OUT_DIR/N/behind.json. Writes OUT_DIR/HOUSE.json too, the same house with "behind" on those storeys; it changes
nothing that was there. `--saved`: the answers that are there already, no AI call. A floor with no sign of a roof is not looked at, and costs nothing.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parent / "w1272"), str(HERE.parent / "w1232")]
import house as hs
from find import tiles
from trace_walls import ask, wrong

from bim.joblist import behind as bh
from bim.joblist import held

PROMPT = HERE / "prompts" / "behind.v1.md"
RED = (0.9, 0, 0)


def floors(house: dict) -> dict[int, dict[str, dict]]:
    """The storeys that may stand inside the roof, by either reading, each with the first reading's stretches."""
    signs = [held.hold(x, hs.questions(house, {})) for x in hs.pair({**house, "storeys": [{k: v for k, v in s.items() if k != "behind"} for s in house["storeys"]]})]
    on = {d.storey for h in signs for d in h.doubts if d.kind == "roof_behind"}
    return {n: bh.to_look_at(signs[0].model, s["name"]) for n, s in enumerate(house["storeys"]) if s["name"] in on}


def draw(house: dict, s: dict, places: dict[str, dict], dest: Path) -> None:
    """The plan in pictures, once clean and once with every stretch marked."""
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    k = s["scale"] / 1000
    lines, spots = [], []
    for n, (i, x) in enumerate(places.items()):
        p, q = ((c[0] / k, -c[1] / k) for c in (x["from"], x["to"]))
        far = math.dist(p, q)
        u = (q[0] - p[0]) / far, (q[1] - p[1]) / far
        by = min(0.8, far / 4)                                # two stretches of one wall do not run into each other
        p, q = (p[0] + u[0] * by, p[1] + u[1] * by), (q[0] - u[0] * by, q[1] - u[1] * by)
        lines += [([p, q], RED), *(([(e[0] - u[1] * 1.5, e[1] + u[0] * 1.5), (e[0] + u[1] * 1.5, e[1] - u[0] * 1.5)], RED) for e in (p, q))]
        off = 4 + 3 * (n % 2)
        spots.append((((p[0] + q[0]) / 2 - u[1] * off - 1.5, (p[1] + q[1]) / 2 + u[0] * off + 1), i))
    page = hs.sheet(house, s)[1] - 1                          # a floor may stand on a later page of its PDF
    tiles(Path(s["plan"]), s["box_mm"], [], dest, "clean", page=page)
    tiles(Path(s["plan"]), s["box_mm"], [], dest, "marked", lines, places=spots, page=page)


def refused(places: dict) -> object:
    return lambda got: wrong({i: x.get("what") for i, x in got["B"].items()}, places, bh.WORDS)


def look(house: dict, s: dict, places: dict[str, dict], dest: Path, model: str) -> int:
    """One look by a session of its own; gives the calls it took."""
    draw(house, s, places, dest)
    k = s["scale"] / 1000
    listed = [f"- {i}: from ({x['from'][0] / k * 10:.0f}, {-x['from'][1] / k * 10:.0f}) to ({x['to'][0] / k * 10:.0f}, {-x['to'][1] / k * 10:.0f})" for i, x in places.items()]
    got = ask(dest, PROMPT.read_text() + "\n".join(listed), model, "behind_said", refused(places))
    (dest / "behind_said.json").write_text(json.dumps(got, indent=1))
    return 1 + (dest / "behind_said_refused.json").exists()


def main(path: Path, out: Path, model: str = "opus", saved: bool = False) -> int:
    house, calls = json.loads(path.read_text()), 0
    (out / "HOUSE.json").unlink(missing_ok=True)              # of an earlier run: one that stops half way leaves none
    for n, places in floors(house).items():
        s, said = house["storeys"][n], []
        for name in ("look1", "look2"):
            dest = (out / str(n) / name).resolve()
            calls += 0 if saved else look(house, s, places, dest, model)
            got = json.loads((dest / "behind_said.json").read_text())
            if why := refused(places)(got):
                raise SystemExit(f"{dest}: the answer is refused: {why}")
            said.append({i: x["what"] for i, x in got["B"].items()})
        done = out / str(n) / "behind.json"
        done.write_text(json.dumps({"prompt": PROMPT.stem, "stretches": {i: {**x, "looks": [y[i] for y in said]} for i, x in places.items()}}, indent=1))
        s["behind"] = str(done.resolve())
        print(f"storey {n}: {len(places)} stretches, {sum(said[0][i] == said[1][i] != bh.UNSURE for i in places)} with one word from both looks")
    out.mkdir(parents=True, exist_ok=True)
    (out / "HOUSE.json").write_text(json.dumps(house, indent=1))
    print(f"calls: {calls}")
    return calls


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("house", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--saved", action="store_true")
    a = ap.parse_args()
    if a.house.resolve() == (a.out / "HOUSE.json").resolve():
        raise SystemExit("OUT_DIR holds the house given: name another folder")
    main(a.house, a.out, a.model, a.saved)
