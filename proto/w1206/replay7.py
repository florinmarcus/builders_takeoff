"""W1.217 (scratch): one change against W1.215, the openings go through the BIM model. Walls of every storey, parts,
heights, wall-to-part links and the openings reading are W1.215's saved files, nothing is read again, no AI call.

Each saved opening that names a wall is put on its storey's wall by the same plain code as before (storeys.hang) and
then ADDED to the BIM model (modelopen.add -> BimModel.add_opening) before the floor closes. The BIM model validator
accepts or refuses it; a refusal is listed with its rule and reason and takes nothing off. Net wall areas, opening
areas and the length round the openings are read back from bim/bimmodel/quantities.py (modelopen.read_back). The
earlier scratch check and deduction (openings.check, openings.net) still run beside it, only to show what moved.

Scored area: the sum of each wall's net area on its OUTER face (face a), as W1.215 summed outer-face areas. The BIM
model's own total (every wall on its mean face) is printed beside it; it does not hold which face is the outside
one (parking lot P249), so it cannot give the outer-face total itself.

Openings with no wall named in the reading cannot go into the BIM model (an opening sits in a wall held). They stay
what W1.213 made them: taken off their storey's set-back walls as a group, a marked guess, counted apart.

    <replay6.py's environment> W1217_OUT=<folder for scores7.json> [W1217_SIDE=<side.json>] \
        python proto/w1206/replay7.py F-007 F-008 ...
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
import heights as H, modelopen as MO, replay3 as R3, replay4 as R4, replay5 as R5, replay6 as R6, storeys as ST

OUT = os.environ["W1217_OUT"]
BASE = json.load(open(f"{R6.OUT}/scores6.json"))
SIDE = json.load(open(os.environ["W1217_SIDE"])) if os.environ.get("W1217_SIDE") else {}


def hook(bm, faces, ground, check_walls, uppers, by_id, parts, job, n, cache):
    """Before the floor closes: every saved opening onto its wall (storeys.hang), then into the BIM model."""
    ops, _, _ = R4.read_openings(job, n, cache)
    placed, group, ref = ST.hang(ops, ground, uppers, by_id, H.main_part(parts))
    results = []
    for o in placed:
        key = o["wall"]
        if key[0] == "g":
            g = ground[key[1]]; ids = [faces[f]["id"] for f in g["faces"]]; a, b = g["a"], g["b"]
        else:
            u = uppers[key[1]][key[2]]; f = faces.get((key[1], key[2])); ids = [f["id"]] if f else []; a, b = u["a"], u["b"]
        if o.get("along") is None or o.get("base") is None:
            results.append(dict(id=o["id"], accepted=False, wall=None, rule="no-place", numbers={},
                                reason="the reading holds no place in the wall for it; not offered to the BIM model"))
            continue
        results.append({**MO.add(bm, o, ids, a, b), "key": list(key), "area": round(o["width"] * o["height"], 3), "basis": o["basis"],
                        "kind": o["kind"]})
    return dict(results=results, group=group, hang_refused=[list(r) for r in ref], found=len(ops))


def run(job, n, cache):
    parts, rows, ans, _ = R6.read(job, n)
    r = R5.run(job, n, cache, parts=parts, stand_in=False, hook=hook)
    w = r.pop("w1217"); bm, x, faces, uppers = w["model"], w["extra"], w["faces"], w["uppers"]
    back = MO.read_back(bm)
    id_of = {k: f["id"] for k, f in faces.items()}
    # the openings with no wall named: off their storey's set-back walls as a group, from what the BIM model leaves there
    left = {s: sum(min(back["per_wall"].get(id_of.get((s, i)), {}).get("net", 0.0), ST.free(u) * (u["height"] or 0))
                   for i, u in uppers[s].items() if u["in_model"] and ST.free(u) >= ST.FREE) for s in uppers}
    goff, gref = ST.group_net(left, x["group"])
    gkept = [o for o in x["group"] if o["id"] not in {g[0] for g in gref}]
    acc = [a for a in x["results"] if a["accepted"]]; ref = [a for a in x["results"] if not a["accepted"]]
    rules = {}
    for a in ref: rules[a["rule"]] = rules.get(a["rule"], 0) + 1
    for _, rule, _ in x["hang_refused"] + [list(g) for g in gref]: rules[rule] = rules.get(rule, 0) + 1
    # what moved against the scratch deduction of W1.215, opening by opening
    old = {o["id"]: round(o["width"] * o["height"], 3) for o in w["scratch_accepted"]}; new = {a["id"]: a["area"] for a in acc}
    lost = sorted(set(old) - set(new)); gained = sorted(set(new) - set(old))
    ground_ids = [f["id"] for k, f in faces.items() if k[0] == 0]
    per_storey = {s: MO.read_back(bm, [f["id"] for k, f in faces.items() if k[0] == s]) for s in sorted({k[0] for k in faces})}
    return dict(
        run=f"S{n}", gross=back["outer_gross"], net=round(back["outer_net"] - goff, 2), net_basis=back["basis"],
        openings_off=round(back["outer_deducted"] + goff, 2), model_openings_area=back["openings_area"],
        mean_gross=back["mean_gross"], mean_net=round(back["mean_net"] - goff, 2), mean_deducted=back["mean_deducted"],
        w1215_gross=r["gross"], w1215_net=r["net"], w1215_openings_off=r["openings_off"], w1215_accepted=r["accepted"],
        found=x["found"], offered=len(x["results"]), accepted=len(acc), refused_by_model=len(ref),
        assumed_size=sum(a["basis"] == "assumed" for a in acc), printed_size=sum(a["basis"] == "printed" for a in acc),
        scaled_size=sum(a["basis"] == "scaled" for a in acc),
        group=len(gkept), group_m2=goff, group_perimeter=round(sum(2 * (o["width"] + o["height"]) for o in gkept), 2),
        not_placed=len(x["hang_refused"]) + len(gref), refused_rules=rules,
        refused_list=[dict(id=a["id"], rule=a["rule"], reason=a["reason"], numbers=a["numbers"], area=a.get("area"), miss=a.get("miss")) for a in ref]
                     + [dict(id=i, rule=rule, reason=why) for i, rule, why in x["hang_refused"] + [list(g) for g in gref]],
        move=dict(net=round(back["outer_net"] - goff - r["net"], 2),
                  scratch_took_model_refused=dict(nr=len(lost), m2=round(sum(old[i] for i in lost), 2), ids=lost),
                  model_took_scratch_refused=dict(nr=len(gained), m2=round(sum(new[i] for i in gained), 2), ids=gained),
                  same_openings_m2_scratch=round(sum(old[i] for i in old if i in new), 2),
                  same_openings_m2_whole=round(sum(new[i] for i in new if i in old), 2),
                  group_m2_before=r["on_setback_group_m2"], group_m2_now=goff,
                  mean_face_less_outer_face_net=round(back["mean_net"] - back["outer_net"], 2)),
        opening_count=back["count"], opening_area_by_kind=back["area_by_kind"], perimeter=back["perimeter"],
        perimeter_by_storey={s: v["perimeter"] for s, v in per_storey.items()},
        openings_by_storey={s: sum(v["count"].values()) for s, v in per_storey.items()},
        walls_without_area=back["walls_without_area"], closed=r["closed"], close_reason=r["close_reason"],
        centre_from_model=r["centre_from_model"], girth_from_model=r["girth_from_model"], walls_refused=r["walls_refused"],
        centre=r["centre"], outer=r["outer"], questions=[(c.cause, c.storey, len(c.elements)) for c in bm.questions.values()])


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    out, tot = {}, {"w1215": {}, "now": {}}
    for job in sys.argv[1:]:
        cache = {}; rs = [run(job, n, cache) for n in (1, 2)]
        print(f"\n=== {job}")
        for r in rs: print("  run", {k: v for k, v in r.items() if k not in ("refused_list", "questions")})
        for r in rs:
            for a in r["refused_list"]: print("    refused", r["run"], a)
        lines = []
        for b in BASE[job]["lines"]:
            ids = b["ids"]; kq = b["key"]; what = next(w for i, w, _ in R3.S2.MAP[job] if (i if isinstance(i, list) else [i]) == ids)
            ours = [r["net"] if what == R4.NET else r[what] for r in rs]
            row = dict(ids=ids, unit=b["unit"], key=kq, net_of_openings=what == R4.NET, w1215=b["now"], w1215_bands=b["now_bands"], w1215_pct=b["pct"],
                       now=ours, now_bands=[R5.band(o, kq) for o in ours], pct=[round(100 * (o - kq) / kq, 1) for o in ours])
            for c, bs in (("w1215", row["w1215_bands"]), ("now", row["now_bands"])):
                for v in bs: tot[c][v] = tot[c].get(v, 0) + 1
            lines.append(row); print("  ", row)
        side = None
        if job in SIDE:                                              # a side check, never scored
            side = dict(other=SIDE[job], ours_gross=[r["gross"] for r in rs], ours_net=[r["net"] for r in rs],
                        w1215_gross=[r["w1215_gross"] for r in rs], w1215_net=[r["w1215_net"] for r in rs])
            print("  side check", side)
        out[job] = {"runs": rs, "lines": lines, "side_check": side}
    print("\ntotals per band (per run):", json.dumps(tot, indent=1))
    out["totals"] = tot
    json.dump(out, open(f"{OUT}/scores7.json", "w"), indent=1, default=str)
