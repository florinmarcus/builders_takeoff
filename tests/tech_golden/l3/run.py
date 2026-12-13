"""Technical golden set, level 3: the box house through the full route with Claude (tech-golden.md, L3).

draw (code) -> extract.pages -> extract.transcribe -> extract.keyset (build, freeze) -> extract.house8 -> extract.draft
v13 -> compare with KNOWN (plain code). Every step is the real command; the model runs (claude -p) in transcribe,
key set, house and draft. Costs a few dollars and a few minutes: opt-in, never in the push gate.

    python -m tests.tech_golden.l3.run OUT_DIR [--runs 2] [--rejudge]

Writes OUT_DIR/run-N/ (the job, the scan, the key set, the house, the draft) and OUT_DIR/l3-result.json.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tests.tech_golden.l3.draw import KNOWN, draw

ROOT = Path(__file__).resolve().parents[3]
JOB = "T-L3"
TOL = 0.05                      # m and m2: the pair check's tolerance (evals/score.py TOLERANCE); nr exact

# known item -> (node prefixes, unit) the house measures it on
ITEMS = {"wall_girth_m": (("fnd.",), "m"), "ext_wall_net_m2": (("ext_wall.",), "m2"),
         "windows_m2": (("ext_window.",), "m2"), "doors_nr": (("ext_door.",), "nr"),
         "floor_m2": (("low_floor.", "floor_finish."), "m2"), "roof_m2": (("roof_cover.",), "m2")}


def step(args: list[str], log: Path) -> int:
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"\n$ python -m {' '.join(args)}\n")
        f.flush()
        return subprocess.run([sys.executable, "-m", *args], stdout=f, stderr=subprocess.STDOUT, cwd=ROOT).returncode


def route(run: Path) -> dict:
    """One run of the whole route; the paths it wrote and each step's exit code."""
    t0, log = time.time(), run / "route.log"
    run.mkdir(parents=True, exist_ok=True)
    draw(run / "job")
    out, codes = run / "out", {}
    codes["pages"] = step(["extract.pages", str(run / "job"), "--out", str(out), "--render"], log)
    refs = [p["ref"] for p in json.loads((out / "pages.json").read_text(encoding="utf-8"))["pages"]]
    codes["transcribe"] = step(["extract.transcribe", str(out), "--refs", *refs, "--model", "opus", "--jobs", "4"], log)
    codes["keyset"] = step(["extract.keyset", str(out), "--job", JOB], log)
    ks = next((out / "keyset").glob("*/keyset.json"), None)
    codes["house"] = step(["extract.house8", str(out), "--keyset", str(ks)], log) if ks else None
    house = next((out / "house8").glob("*/house.json"), None) if ks else None
    codes["draft"] = step(["extract.draft", str(out), "--run", str(run / "drafts"), "--job", JOB, "--prompt",
                           str(ROOT / "extract" / "prompts" / "draft.v13.md"), "--keyset", str(ks), "--house",
                           str(house)], log) if house else None
    return {"run": str(run), "keyset": str(ks) if ks else None, "house": str(house) if house else None,
            "codes": codes, "seconds": round(time.time() - t0)}


def compare(house: dict, ks: dict) -> list[dict]:
    """Each known item against the house's quantities on its nodes, node by node: a layered element (brick, cavity
    insulation, block; slab, membrane, screed) carries the item's area on every layer, so each node's total must be
    within TOL (m, m2) or exact (nr). Summing the layers would count the area once per layer."""
    rows = []
    for item, (heads, unit) in ITEMS.items():
        by: dict[str, float] = {}
        for q in house.get("quantities") or []:
            if str(q.get("node") or "").startswith(heads) and q.get("unit") == unit and \
                    isinstance(q.get("value"), (int, float)):
                by[q["node"]] = by.get(q["node"], 0.0) + q["value"]
        want = KNOWN[item]
        got = {n: round(v, 3) for n, v in sorted(by.items())}
        ok = bool(got) and all(v == want if unit == "nr" else abs(v - want) <= TOL * want + 1e-9
                               for v in got.values())
        rows.append({"item": item, "unit": unit, "known": want, "got": got, "ok": ok, "nodes": sorted(got)})
    wins = [e for e in ks.get("entries") or [] if str(e.get("node")).startswith("ext_window.")]
    n = sum(e.get("expect_count") or len(e.get("rows") or []) for e in wins) if wins else None
    rows.append({"item": "windows_nr", "unit": "nr", "known": KNOWN["windows_nr"], "got": n,
                 "ok": n == KNOWN["windows_nr"], "nodes": sorted({e["node"] for e in wins}), "from": "key set rows"})
    return rows


def judge(r: dict) -> dict:
    house = json.loads(Path(r["house"]).read_text(encoding="utf-8")) if r.get("house") else {}
    ks = json.loads(Path(r["keyset"]).read_text(encoding="utf-8")) if r.get("keyset") else {}
    m = house.get("_meta") or {}
    rows = compare(house, ks) if house else []
    generic = [e["node"] for e in ks.get("entries") or [] if e.get("outcome") == "listed"
               and any(w in e["node"] for w in ("general", "unspecified"))]
    return r | {"items": rows, "right": sum(x["ok"] for x in rows), "of": len(rows),
                "house_problems": m.get("problems"), "ungrounded": m.get("ungrounded"), "uncited": m.get("uncited"),
                "generic_entries": generic, "draft_ok": r["codes"].get("draft") == 0}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tests.tech_golden.l3.run", description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--rejudge", action="store_true", help="score the saved runs in OUT again (no model)")
    a = ap.parse_args(argv)
    if a.rejudge:
        old = json.loads((a.out / "l3-result.json").read_text(encoding="utf-8"))
        keep = ("run", "keyset", "house", "codes", "seconds")
        res = {"known": KNOWN, "tolerance": TOL, "runs": [judge({k: r[k] for k in keep}) for r in old["runs"]]}
        (a.out / "l3-result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        return report(res)
    with ThreadPoolExecutor(max_workers=a.runs) as ex:
        runs = list(ex.map(route, [a.out / f"run-{i + 1}" for i in range(a.runs)]))
    res = {"known": KNOWN, "tolerance": TOL, "runs": [judge(r) for r in runs]}
    (a.out / "l3-result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return report(res)


def report(res: dict) -> int:
    for r in res["runs"]:
        print(f"{Path(r['run']).name}: {r['right']}/{r['of']} right, {r['seconds']} s, codes {r['codes']}, "
              f"generic {len(r['generic_entries'])}, problems {len(r['house_problems'] or [])}")
        for x in r["items"]:
            print(f"  {'ok ' if x['ok'] else 'BAD'} {x['item']:16} known {x['known']:>8} got {x['got']}")
    return 0 if all(r["right"] == r["of"] and r["draft_ok"] for r in res["runs"]) else 1


if __name__ == "__main__":
    sys.exit(main())
