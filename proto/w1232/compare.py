"""Scratch (W1.232): the rooms held against the frozen AI count of named rooms. Reads both, changes neither.

    python proto/w1232/compare.py COUNT_DIR RUN_DIR [OTHER_RUN_DIR]
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from bim.bimmodel import geometry as g

PX_PER_MM, MM_PER_M = 10, 20.0                     # the count's picture; 1:50


def counted(count_dir: Path) -> list[dict]:
    raw = count_dir / "raw_count.json"
    if hashlib.sha256(raw.read_bytes()).hexdigest() not in (count_dir / "FROZEN.sha256").read_text(encoding="utf-8"):
        raise SystemExit("the count is not the frozen one")
    text = json.loads(raw.read_text(encoding="utf-8"))["result"]
    return json.loads(text[text.index("{"):text.rindex("}") + 1])["named_rooms"]


def main(count_dir: Path, run: Path, other: Path | None) -> None:
    named, a = counted(count_dir), json.loads((run / "answers.json").read_text(encoding="utf-8"))
    good = close = 0
    rows = []
    for c in named:
        x, y = c["label_px"][0]
        p = (x / PX_PER_MM / MM_PER_M, -y / PX_PER_MM / MM_PER_M)
        home = [(i, r) for i, r in a["rooms"].items() if g.point_in(p, [[e["from"] for e in lp] for lp in r["loops"]])
                and r["names"] == [c["name"]]]
        row = {"name": c["name"], "printed_m2": c["printed_area_m2"], "room": None}
        if len(home) == 1:
            i, r = home[0]
            off = r["outline_m2"] / c["printed_area_m2"] - 1
            row |= {"room": i, "outline_m2": r["outline_m2"], "off_percent": 100 * off, "basis": r["outline_basis"]}
            held = r["outline_basis"] not in ("assumed", "missing")
            good, close = good + held, close + (held and abs(off) <= 0.10)
        rows.append(row)
        print(row)
    print(f"mark 1: {good} of {len(named)} held, not assumed; mark 2: {close} of {good} within 10%")
    (run / "against_count.json").write_text(json.dumps({"rows": rows, "held": good, "within_10": close}, indent=1), encoding="utf-8")
    if other:
        b = json.loads((other / "answers.json").read_text(encoding="utf-8"))
        for i, r in a["rooms"].items():
            at = g.area_where([[[e["from"] for e in lp] for lp in r["loops"]]], all)[1]
            same = [q for q in b["rooms"].values() if g.point_in(at, [[e["from"] for e in lp] for lp in q["loops"]])]
            print("repeat", i, r["names"], round(r["outline_m2"], 2), [round(q["outline_m2"], 2) for q in same],
                  [q["outline_basis"] for q in same], [q["names"] for q in same])


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
