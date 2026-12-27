"""Scratch (W1.254): one reading's inside doors against the frozen count and the frozen list of printed widths. The only step that opens either.

    python proto/w1254/score.py CONFIG.json RUN_DIR DOORS_DIR COUNTS_DIR SIZES_DIR PLAN_ID

Rules: requirements/briefs/W1.254.md, "Scoring rules". RUN_DIR: the reading of walls and rooms with its score.json (which counted room is which held
one). "within": widths read off a schedule only; "measured": those
measured on the plan, apart (W1.258). Reads DOORS_DIR/doors.json; writes DOORS_DIR/door_score.json; prints counts only.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from bim.bimmodel import geometry as g

MM = 25.4 / 72
AT_M, TIE_M, WITHIN = 0.3, 0.6, 0.10


def frozen(folder: Path, name: str) -> dict:
    file = folder / name
    if hashlib.sha256(file.read_bytes()).hexdigest() not in (folder / "SHA256SUMS").read_text():
        raise SystemExit(f"{name} is not the frozen one")
    return json.loads(file.read_text())


def pairs(near: list[tuple[float, str, str]], most: float) -> dict[str, str]:
    """One to one, nearest first."""
    out: dict[str, str] = {}
    for d, a, b in sorted(near):
        if d <= most and a not in out and b not in out.values():
            out[a] = b
    return out


def listed_width(x: dict) -> tuple[float | None, float | None]:
    """The leaf width printed (a pair: both leaves), and the hole's, metres; None: not listed, or one leaf or both not told."""
    of = {n: [w["mm"] / 1000 for w in x["widths"] if w["is"] == n] for n in ("leaf", "hole")}
    leaf = of["leaf"]
    if not leaf or (x["pair"] and x["leaf_is"] == "not told"):
        total = None
    elif x["pair"] and x["leaf_is"] == "one leaf":
        total = 2 * leaf[0] if len(leaf) == 1 else sum(leaf[:2])
    else:
        total = leaf[0]
    return total, (of["hole"] or [None])[0]


def score(config: Path, run: Path, new: Path, counts: Path, sizes: Path, plan_id: str) -> dict:
    cfg, a, d = json.loads(config.read_text()), json.loads((run / "answers.json").read_text()), json.loads((new / "doors.json").read_text())
    k = json.loads((run / "found.json").read_text())["scale"] / 1000
    home = {r["id"]: r.get("room") for r in json.loads((run / "score.json").read_text())["rows"]}
    page = pymupdf.open(cfg["plan"])[0].rect
    count = next(p for p in frozen(counts, f"{plan_id.split('_')[0]}.json")["plans"] if p["plan"] == plan_id)["doors"]
    listed = {f"L{i}": x for i, x in enumerate(frozen(sizes, f"{plan_id}.json")["doors"])}

    def at(c):
        return c[0] * page.width * MM * k, -c[1] * page.height * MM * k

    def key(t):
        return re.sub(r"[^a-z0-9]", "", (t or "").lower())
    mine = {c["id"]: c for c in count if not c["lift_door"]}
    lifts = [at(c["centre"]) for c in count if c["lift_door"]]
    row_of = {c: i for c, x in mine.items() for i, y in listed.items() if x["tag"] and key(x["tag"]) == key(y["tag"])}
    row_of |= pairs([(math.dist(at(x["centre"]), at(y["centre"])), c, i) for c, x in mine.items() if not x["tag"] for i, y in listed.items() if y["centre"]], TIE_M)

    def faces(room):
        return {(e["id"], e["face"]) for lp in a["rooms"][room]["loops"] for e in lp if e["kind"] == "wall"} if room else set()
    held = {x["opening"]: x for x in d["doors"] if x["kind"] == "door"}
    met = pairs([(math.dist(at(x["centre"]), y["at"]), c, i) for c, x in mine.items() for i, y in held.items()], AT_M)
    rows = []
    for c, x in mine.items():
        y = held.get(met.get(c))
        one, two = ([*map(home.get, x["between"]), None, None])[:2]
        both = {i for i, f in faces(one) if (i, "b" if f == "a" else "a") in faces(two)}
        r = {"id": c, "held": y and y["opening"], "place": bool(y), "found": bool(y) and y["wall"] in both, "sure": False, "size": "no size listed", "second_sheet": False}
        z = listed.get(row_of.get(c))
        leaf, hole = listed_width(z) if z else (None, None)
        want = leaf if leaf is not None else hole
        if z and want is None:
            r["size"] = "unclear, not scored"
        elif want is not None:
            part = y and (y["leaf_w"] if leaf is not None else y["hole_w"])
            printed = part and part[1] in ("schedule", "assumed")                                    # a doubtful printed size is held as assumed
            plan = y["hole_w"] if y and not printed and y["hole_w"][1] == "scaled" else None             # measured on the plan: counted apart
            r |= {"size": "none held" if not printed else "within 10%" if abs(part[0] / want - 1) <= WITHIN else "wrong", "of": "leaf" if leaf is not None else "hole",
                  "measured": None if plan is None else abs(plan[0] / want - 1) <= WITHIN}
            if y and y["mark"]:
                r |= {"second_sheet": y["second_sheet"], "tag_right": key(y["mark"]) == key(z["tag"])}
        if y:
            r["doubts"] = y["doubts"]
            r["sure"] = r["found"] and not y["doubts"] and (y["leaf_w"] or y["hole_w"])[1] == "schedule"
        else:
            p = at(x["centre"])
            near = min(((math.dist(p, q["at"]), i) for i, q in d["places"].items()), default=(9, None))
            r["why"] = ("the wall there is not held" if not any(g.point_in(p, [[*map(tuple, w["face_a"]), *map(tuple, w["face_b"][::-1])]]) or min(
                g.distance_to_segment(p, tuple(map(tuple, w[f]))) for f in ("face_a", "face_b")) <= AT_M for w in a["walls"].values())
                        else "no place marked by code" if near[0] > AT_M else f"the AI said {d['said'].get(near[1], 'nothing: taken for an outside door')}")
        rows.append(r)
    lone = [y for i, y in held.items() if i not in met.values()]
    lone = [y for y in lone if not any(math.dist(y["at"], p) <= 1.0 for p in lifts)]
    sized = [r for r in rows if r["size"] in ("within 10%", "wrong", "none held")]
    out = {"doors": len(rows), "lifts": len(lifts), "place": sum(r["place"] for r in rows), "found": sum(r["found"] for r in rows), "sure": sum(r["sure"] for r in rows),
           "sized": len(sized), "within": sum(r["size"] == "within 10%" for r in sized), "measured": sum(r["measured"] is not None for r in sized), "measured_within": sum(bool(r["measured"]) for r in sized),
           "none_held": sum(r["size"] == "none held" for r in sized),
           "wrong": sum(r["size"] == "wrong" for r in sized), "wrong_no_flag": sum(r["size"] == "wrong" and not r["doubts"] for r in sized),
           "hole_only": sum(r.get("of") == "hole" for r in sized), "false": len(lone), "false_no_flag": sum(not y["doubts"] for y in lone),
           "second_sheet": sum(r["second_sheet"] for r in rows), "wrong_tag": sum(r.get("tag_right") is False for r in rows),
           "wrong_tag_no_flag": sum(r.get("tag_right") is False and not r["doubts"] for r in rows), "ai_calls": d["ai_calls"], "rows": rows, "lone": lone}
    (new / "door_score.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    got = score(*map(Path, sys.argv[1:6]), sys.argv[6])
    print({n: v for n, v in got.items() if n not in ("rows", "lone")})
