"""Scratch (W1.228): offer what was found to the BIM model, look again once when refused, and write its answers.

    python proto/w1228/build.py CONFIG.json RUN_DIR

Every length and area in answers.json is read from the BIM model (`partitions_by_type`, `wall_areas`), never from the
readings. A refused run is listed with its rule and is in no total.
"""
from __future__ import annotations

import copy
import json
import math
import sys
from collections import Counter
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from bim.bimmodel import (
    Basis,
    BimModel,
    Refused,
    Source,
    StoreyIn,
    Value,
    WallIn,
    WallTypeIn,
)
from bim.bimmodel import quantities as qty
from bim.reader.floor.texts import displayed
from bim.reader.sheet_vectors import read_vectors

SNAP_MM = 1.0                   # a traced face snaps to a drawn line this close on paper
NO_HEIGHT = "partition height not printed for this run: does it run from floor to structure, as the runs the sections cut do?"


def runs_of(c, gaps, label):
    """A strip's runs: a door does not end one, anything else does. Each run keeps the doors inside it."""
    out = [{"from": c["pieces_mm"][0][0], "to": c["pieces_mm"][0][1], "gaps": [], "ended_by": None}]
    for g, piece in zip([g for g in gaps if g["in"] == c["id"]], c["pieces_mm"][1:], strict=True):
        if label["G"][g["id"]] == "door":
            out[-1]["to"] = piece[1]
            out[-1]["gaps"].append(g["id"])
        else:
            out[-1]["ended_by"] = f"{g['id']} {label['G'][g['id']]}"
            out.append({"from": piece[0], "to": piece[1], "gaps": [], "ended_by": None})
    return out


def height_of(c, run, n_runs, label, chains):
    """The printed height, when a section cuts this very run: the chain's parts added up (to the structure), or its
    lowest part (to the ceiling). Else none."""
    lb = label["C"][c["id"]]
    if lb["section"] == "none" or lb["reaches"] == "not shown" or lb["height"] not in chains:
        return None, None
    if n_runs > 1 and lb["at_gap"] not in run["gaps"]:
        return None, None
    parts = chains[lb["height"]]["parts_mm_top_down"]
    use = parts if lb["reaches"] == "soffit" else parts[-1:]
    how = f"section {lb['section']}: " + " + ".join(map(str, reversed(use))) + " mm printed, floor to " + (
        "underside of structure" if lb["reaches"] == "soffit" else "ceiling")
    return Value(sum(use) / 1000.0, Basis.CALCULATED if len(use) > 1 else Basis.DIMENSIONED), how


def snapped(face_px, lines, flat):
    """The traced face moved onto the page's nearest drawn line that runs along it; None when there is none."""
    x0, y0, x1, y1 = (v / 10 for v in face_px)
    at, lo, hi = ((y0 + y1) / 2, *sorted((x0, x1))) if flat else ((x0 + x1) / 2, *sorted((y0, y1)))
    best = None
    for ax, ay, bx, by in lines:
        if flat != (abs(bx - ax) >= abs(by - ay)):
            continue
        s0, s1 = sorted((ax, bx)) if flat else sorted((ay, by))
        pos = (ay + by) / 2 if flat else (ax + bx) / 2
        if min(s1, hi) - max(s0, lo) > (hi - lo) / 2 and abs(pos - at) <= SNAP_MM and (
                best is None or abs(pos - at) < abs(best[0] - at)):
            best = (pos, max(lo, s0), min(hi, s1))
    return best


def main(config: Path, run_dir: Path) -> None:
    cfg = json.loads(config.read_text())
    m = json.loads((run_dir / "measured.json").read_text())
    label = json.loads((run_dir / "labels.json").read_text())
    k = m["scale"] / 1000.0
    page_n = cfg.get("plan_page", 1)
    src = cfg["plan_number"]
    rows = {r["id"]: r for r in m["rows"]}
    chains = {v["id"]: v for v in m["heights"]}
    storey = cfg["storey"]
    model = BimModel()

    def ask(cause, *ids):
        return model.ask(cause, storey, ids).id
    q_storey = ask("storey height and floor level not printed on the plan", storey)
    model.add_storey(StoreyIn(storey, Value(None, Basis.MISSING, q_storey), Value(None, Basis.MISSING, q_storey),
                              Source(src, page_n, "the plan's title")))
    kinds = {c["id"]: label["C"][c["id"]] for c in m["candidates"]}
    types = {}
    for r in m["rows"]:
        t = None if not r["thickness_mm"] else Value(r["thickness_mm"] / 1000.0, Basis.CALCULATED)
        got = model.add_wall_type(WallTypeIn(
            mark=r["mark"], use="partition", frame=label["Y"][r["mark"]]["frame"], thickness=t,
            source=Source(src, page_n, "wall types legend; layers added up: " + " + ".join(map(str, r["layers_mm"])))))
        types[r["id"]] = got.id

    def wall(flat, faces, lo, hi, **more):
        def pt(s, f):
            x, y = (s, f) if flat else (f, s)
            return (x * k, -y * k)
        return WallIn(storey=storey, face_a=(pt(lo, faces[0]), pt(hi, faces[0])),
                      face_b=(pt(lo, faces[1]), pt(hi, faces[1])), external=False, **more)

    log, held, not_held = [], {}, []
    # the existing walls that new runs lie beside: traced by the AI, measured on the page's own lines
    page = pymupdf.open(cfg["plan"])[page_n - 1]
    show, vec = displayed(page), read_vectors(Path(cfg["plan"]), page_n - 1)
    lines = [(*show(s.a), *show(s.b)) for s in vec.segments] + [
        (*show(p), *show(q)) for o in vec.outlines for p, q in zip(o.corners, o.corners[1:] + o.corners[:1],
                                                                    strict=False)]
    flat_of = {c["id"]: c["flat"] for c in m["candidates"]}
    for i, b in enumerate(label["beside"]):
        flat, hid = flat_of[b["C"]], f"E{i + 1}"
        f = [snapped(b[key], lines, flat) for key in ("face_a_px", "face_b_px")]
        if None in f:
            not_held.append({"id": hid, "what": f"existing wall beside {b['C']}", "rule": "no drawn line to measure"})
            continue
        q = ask("existing wall's height not printed", hid)
        w = wall(flat, [f[0][0], f[1][0]], max(f[0][1], f[1][1]), min(f[0][2], f[1][2]), status="existing",
                 basis=Basis.SCALED, height=Value(None, Basis.MISSING, q),
                 source=Source(src, page_n, f"existing wall traced by the AI beside {b['C']}, both faces measured on "
                                            f"drawn lines at 1:{m['scale']}"))
        r = model.add_wall(w)
        log.append({"id": hid, "round": 1, "answer": r.id if r.accepted else r.rule})
        if r.accepted:
            held[r.id] = {"id": hid, "how_found": "traced, measured on drawn lines", "existing": True}
        else:
            not_held.append({"id": hid, "what": "existing wall", "rule": r.rule, "message": r.message})

    for c in m["candidates"]:
        lb = kinds[c["id"]]
        if lb["kind"] == "not a wall" or lb["status"] == "existing":
            not_held.append({"id": c["id"], "what": lb["kind"], "rule": "labelled by the AI", "message": lb["why"]})
            continue
        runs = runs_of(c, m["gaps"], label)
        for n, run in enumerate(runs):
            rid = c["id"] + ("abcdefgh"[n] if len(runs) > 1 else "")
            h, h_how = height_of(c, run, len(runs), label, chains)
            if h is None:
                h = Value(None, Basis.MISSING, ask(NO_HEIGHT, rid))
            how = (f"strip {rid} found by the drawing reader's fill finder ({', '.join(c['finder_ids'])}); type by its "
                   f"legend colour; ends where the paint stops; scaled at 1:{m['scale']}")
            if run["gaps"]:
                how += "; runs on through " + ", ".join(
                    f"a door opening {next(g['width_m'] for g in m['gaps'] if g['id'] == x):.2f} m wide"
                    for x in run["gaps"])
            if h_how:
                how += f"; height from {cfg['sections_number']}, {h_how}"
            status_q = ask("new or existing not told", rid) if lb["status"] == "cannot tell" else None
            refusal, faces = None, c["faces_mm"]
            for rnd in (1, 2):
                w = wall(c["flat"], faces, run["from"], run["to"], status=None if status_q else "new",
                         status_question=status_q, type=types[c["row"]], basis=Basis.SCALED, height=h,
                         source=Source(src, page_n, how))
                target = model if lb["kind"] == "inside wall" else copy.deepcopy(model)
                r = target.add_wall(w)
                log.append({"id": rid, "round": rnd, "answer": r.id if r.accepted else r.rule})
                if r.accepted or r.rule != "type-thickness" or faces == c["wide_mm"]:
                    break
                refusal, faces = r, c["wide_mm"]         # look again: the board strips that touch the stud strip
            what = {"id": rid, "type": rows[c["row"]]["mark"], "drawn_length_m": round((run["to"] - run["from"]) * k, 3)}
            if isinstance(r, Refused):
                not_held.append({**what, "what": lb["kind"], "rule": r.rule, "message": r.message,
                                 "numbers": dict(r.numbers), "ai": lb["why"]})
            elif lb["kind"] != "inside wall":
                not_held.append({**what, "what": lb["kind"], "rule": "labelled a lining by the AI", "message": lb["why"]})
            else:
                held[r.id] = {"id": rid, "how_found": "found", "rounds": rnd, "existing": False,
                              "first_refused": refusal.rule if refusal else None,
                              "doors": [next(g["width_m"] for g in m["gaps"] if g["id"] == x) for x in run["gaps"]],
                              "ended_by": run["ended_by"], "why": lb["why"], "height_how": h_how}
    for i, t in enumerate(label["missed"]):
        raise SystemExit(f"missed run {i + 1} ({t['type']}): tracing a new run is not written, none was missed so far")

    walls = {}
    for wid, info in held.items():
        w, a = model.walls[wid], qty.wall_areas(model, wid)
        g = (a.gross[0].number + a.gross[1].number) / 2 if a.gross[0].number is not None else None
        walls[wid] = {**info, "type": model.wall_types[w.type].mark if w.type else None, "status": w.status,
                      "length_m": w.length, "thickness_m": w.thickness, "height_m": w.height.number,
                      "height_basis": w.height.basis.value, "gross_m2": g, "source": w.source.how,
                      "axis": [w.start, w.end]}
    totals = [{"storey": p.storey, "type": model.wall_types[p.type].mark if p.type else None, "status": p.status,
               "walls": p.walls, "length_m": p.length.total.number, "length_whole": p.length.is_whole,
               "gross_m2": p.gross.total.number, "gross_whole": p.gross.is_whole, "gross_covers": p.gross.covered,
               "gross_left_out": [o.id for o in p.gross.left_out]} for p in qty.partitions_by_type(model)]
    new = [w for w in walls.values() if not w["existing"]]
    out = {"types": {t.mark: {"frame": t.frame, "thickness_m": t.thickness.number if t.thickness else None,
                              "legend": next(r["text"] for r in m["rows"] if r["mark"] == t.mark)}
                     for t in model.wall_types.values()},
           "walls": walls, "totals": totals, "not_held": not_held, "log": log,
           "refusals_by_rule": dict(Counter(x["answer"] for x in log if not x["answer"].startswith("W"))),
           "share": {s: round(math.fsum(w["length_m"] for w in new if w["how_found"] == s), 3)
                     for s in ("found", "traced, measured on drawn lines", "assumed")},
           "questions": [{"id": q.id, "cause": q.cause, "elements": q.elements} for q in model.questions.values()],
           "ai_doubts": label["doubts"]}
    (run_dir / "answers.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({"refusals": out["refusals_by_rule"], "share_m": out["share"]}))
    for t in totals:
        print(t["type"], t["status"], len(t["walls"]), round(t["length_m"], 3), t["gross_m2"], t["gross_left_out"])
    for x in not_held:
        print("not held:", x["id"], x["rule"], x.get("message"))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
