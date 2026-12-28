"""How the money of the practice jobs is spread over the kinds of work, roughly (W4.11, architecture/results/money.md).

`weights.json` holds points for one unit of each kind of line: one session's round guesses of size, not prices, checked against two published
estimates by building stage only. They rank our own work. Never use one in a take-off, a question or a draft.

    python -m proto.w411.weigh FOLDER      # FOLDER/<job>.json: our calibrated take-offs, outside git
"""
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

WEIGHTS = json.loads(Path(__file__).with_name("weights.json").read_text(encoding="utf-8"))
WHOLE = ("F-005", "F-009", "F-011", "F-012", "F-013")          # the lists that hold every main trade
STEPS = {                                                       # what each step of work gives a number for
    "rooms and inside doors": "ceiling false_ceiling floor_finish int_door",
    "inside wall areas": "int_wall",
    "wall finishes": "wall_finish",
    "outside wall areas": "ext_wall",
    "floor build-ups": "low_floor upper_floor",
    "windows, outside doors": "ext_window ext_door",
    "roof": "roof_cover roof_struct rooflight rwg soffit",
    "foundations": "fnd fnd_wall specialist_foundations",
    "kitchens, bathrooms, fittings": "kitchen sanitary san_anc fittings",
    "heating, water, waste, electrics": "heating heat_source local_vent local_heat aircon lift cold_water hot_water foul_ag gas lighting power "
                                        "mains_dist comms security bwic commission services_test",
    "drains, outside works, alterations": "elec_main telecom water_main ext_bwic drain drain_plant paving bnd_wall ret_wall fence planting seed_turf "
                                          "site_clear site_clear_8_1_1 site_furn prep hazmat demolish ancillary alter",
}
STEP = {family: step for step, families in STEPS.items() for family in families.split()}
REST = "the rest: stairs, steel, trims"
ONE_LINE = {"heating.wet_ufh_m2": "floor build-ups", "alter.make_good_wall_m2": "wall finishes", "floor_finish.decking_finish": REST}


def points(node: str, unit: str) -> float:
    """The points of one unit of this kind of line; its own, else its family's. A kind with none is an error, never 0."""
    family, part = node.split(".", 1)
    found = WEIGHTS[family]
    return found[f"{part} {unit}"] if f"{part} {unit}" in found else found[f"* {unit}"]


def step(node: str, unit: str) -> str:
    """The step of work that gives this line its number. Metre and count items of a wall wait for the windows or the rest."""
    if node in ONE_LINE:
        return ONE_LINE[node]
    family, part = node.split(".", 1)
    if family == "ext_wall" and unit != "m2":
        return "windows, outside doors" if part.startswith(("lintel", "cavity", "cast_stone")) else REST
    if family in ("int_wall", "wall_finish", "ceiling", "false_ceiling", "upper_floor") and unit != "m2":
        return REST
    if family == "floor_finish" and unit != "m2" and "skirting" not in part:
        return REST
    return "foundations" if family == "low_floor" and unit not in ("m2", "m3") else STEP.get(family, REST)


def shares(jobs: dict[str, list[dict]], times=lambda node: 1.0) -> dict[str, float]:
    """Each step's share of a job's points, the mean over the jobs: a big job counts no more than a small one."""
    each = []
    for lines in jobs.values():
        c = Counter()
        for x in lines:
            c[step(x["node"], x["unit"])] += x["quantity"] * points(x["node"], x["unit"]) * times(x["node"])
        each.append({k: v / c.total() for k, v in c.items()})
    return {s: mean(e.get(s, 0.0) for e in each) for s in (*STEPS, REST)}


def shaken(jobs: dict[str, list[dict]], runs: int = 1000, seed: int = 1) -> dict[str, tuple[float, float]]:
    """The middle 90% of each share when every family's points are up to twice or half as big, and every line's half as much again or less."""
    rnd, seen = random.Random(seed), []
    nodes = sorted({x["node"] for lines in jobs.values() for x in lines})
    for _ in range(runs):
        family = {n.split(".")[0]: 0.0 for n in nodes}
        family = {f: math.exp(rnd.uniform(-math.log(2), math.log(2))) for f in family}
        own = {n: family[n.split(".")[0]] * math.exp(rnd.uniform(-math.log(1.5), math.log(1.5))) for n in nodes}
        seen.append(shares(jobs, own.__getitem__))
    return {s: (sorted(x[s] for x in seen)[runs // 20], sorted(x[s] for x in seen)[-runs // 20]) for s in seen[0]}


def main(folder: str) -> None:
    jobs = {p.stem: json.loads(p.read_text(encoding="utf-8"))["lines"] for p in sorted(Path(folder).glob("*.json"))}
    whole = {j: jobs[j] for j in WHOLE}
    total = sum(map(len, jobs.values()))
    count = Counter(step(x["node"], x["unit"]) for lines in jobs.values() for x in lines)
    every, five, spread = shares(jobs), shares(whole), shaken(whole)
    print(f"{'step':36}{'5 whole':>8}{'shaken':>10}{'all':>6}{'lines':>7}   (%)")
    for s in sorted(five, key=five.get, reverse=True):
        print(f"{s:36}{100 * five[s]:8.0f}{100 * spread[s][0]:6.0f}-{100 * spread[s][1]:<3.0f}{100 * every[s]:6.0f}{100 * count[s] / total:7.0f}")


if __name__ == "__main__":
    main(sys.argv[1])
