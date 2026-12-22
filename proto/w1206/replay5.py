"""W1.213 (scratch): one change against W1.210, outside walls per storey. The ground-floor walls are the first run's
fixed traces (replay3.fixed, unchanged); each upper storey with a floor plan brings its own traced walls
(uppertrace.py's answers, measured here by the same code); all go into ONE BIM model with a stack of storeys per part
(storeys.to_storey_model). Parts, storey heights and openings are the saved readings: only plain code runs here.
The saved openings are put on the storey they belong to (storeys.hang), checked and taken off (openings.check, net).

Scores the same 13 lines as W1.210, the same way: area lines net of openings, length lines the first run's.

    W1206_S=<ground root> W206_FIRST_SCORES=<first run's scores.json> W206_PARTS=<root>/w206/run2 \
    W206_REPLAY=<root>/w206/run3 W206_OUT=<openfind.py's folder> W1210_TRUE=<true_scale.json> \
    W1213_S=<upper root> W1213_CFG=<cfg.json> W1213_OUT=<uppertrace.py's folder> [W1213_SIDE=<side.json>] \
        python proto/w1206/replay5.py F-007 F-008 ...

W1213_SIDE (optional, outside git): {"<job>": {"gross": [lo, hi], "net": [lo, hi]}}, other measures of the same
walls, shown beside ours as a side check, never scored.
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
import heights as H, openings as O, replay3 as R3, replay4 as R4, storeys as ST, upper_inputs

U = os.environ["W1213_S"]; UP = os.environ["W1213_OUT"]; CFG = json.load(open(os.environ["W1213_CFG"]))
BASE = json.load(open(f"{R4.OUT}/scores4.json")); REPLAY3 = json.load(open(f"{R4.REPLAY}/scores3.json"))
SIDE = json.load(open(os.environ["W1213_SIDE"])) if os.environ.get("W1213_SIDE") else {}
upper_inputs.load(CFG)


def upper(job, s, n, t):
    """One upper storey's traced walls as an outline in its own page's frame, or None when there is no answer."""
    import proto3
    d = f"{UP}/runs/{job}-S{n}/s{s}"
    if not (os.path.exists(f"{d}/walls.json") and os.path.exists(f"{d}/wallparts.json")):
        return None
    proto3.S = U; proto3.OUT = f"{U}/w193/inputs"
    walls = json.load(open(f"{d}/walls.json"))["walls"]; wp = json.load(open(f"{d}/wallparts.json"))["walls"]
    return dict(R3.outline_of(f"{job}.{s}", walls, wp, t), traced=len(walls))


def tables(g, floors, faces, on, by_id):
    """The walls as the saved openings name them: the fixed ground-floor walls by their number (`ground`), the upper
    storeys' walls (`uppers`), and what openings.check needs of each (`check_walls`). `faces` is what the BIM model
    holds (storeys.to_storey_model). Each ground entry lists every BIM model wall on that fixed wall (`faces`)."""
    ground, check_walls = {}, {}
    for i, seg in enumerate(g["segs"], 1):
        idx = [k for k in R3.on_outline(seg, g["outer"]) if (0, k) in faces]
        fs = [faces[(0, k)] for k in idx]; hs = [f["height"] for f in fs if f["height"] is not None]
        best = max(idx, key=lambda k: faces[(0, k)]["area"] or 0, default=None)
        pid = faces[(0, best)]["part"] if best is not None else None
        top = not any(s in floors and ST.reaches(by_id[pid], s) for s in floors if s > 0) if pid in by_id else True
        ground[i] = dict(key=("g", i), a=seg[0], b=seg[1], part=pid, height=max(hs) if hs else None, in_model=bool(fs), top=top,
                         face=(0, best), faces=[(0, k) for k in idx])
        check_walls[("g", i)] = dict(length=round(math.dist(*seg), 3), height=max(hs) if hs else None, in_model=bool(fs))
    uppers = {}
    for s in floors:
        if s == 0: continue
        outer = floors[s]["outer"]; uppers[s] = {}
        for i in range(len(outer)):
            a, b = outer[i], outer[(i + 1) % len(outer)]
            if math.dist(a, b) < 0.05: continue
            f = faces.get((s, i))
            uppers[s][i] = dict(key=("u", s, i), a=a, b=b, height=f and f["height"], in_model=f is not None, on=on[s].get(i, (None, 0.0))[1])
            check_walls[("u", s, i)] = dict(length=round(math.dist(a, b), 3), height=f and f["height"], in_model=f is not None)
    return ground, check_walls, uppers


def run(job, n, cache, parts=None, stand_in=True, hook=None):
    """`parts` (W1.215): the parts with another height reading, in place of the saved one; `stand_in` False: no
    height is borrowed from the building or another part. `hook` (W1.217): called before the BIM model's floor
    closes with (bm, faces, ground, check_walls, uppers, by_id, parts, job, n, cache); with a hook the result also
    holds `w1217`: the BIM model, the hook's answer, the walls, and the openings this scratch check accepted."""
    g = R3.fixed(job, n); fr = g["fr"]; parts = g["parts_read"] if parts is None else parts; by_id = {p.get("id"): p for p in parts}
    t_judged = fr["t_src"] != "printed"; fallback = (fr["height_total"] or None) if stand_in else None
    floors = {0: dict(outer=g["outer"], inner=g["inner"], basis=g["basis"], parts=g["parts"])}
    # the BIM model with the ground floor alone, every wall stretched as before: must give the replay's area
    same = ST.to_storey_model(parts, floors, fallback, t_judged, stand_in)
    replay_gross = REPLAY3[job]["runs"][n - 1]["gross"]
    reg, on, traced = {}, {}, {}
    for s in sorted(int(k) for k in CFG.get(job, {})):
        o = upper(job, s, n, fr["t"])
        if o is None: continue
        shift, share = ST.register(o["outer"], g["outer"])
        floors[s] = dict(outer=ST.shifted(o["outer"], shift), inner=ST.shifted(o["inner"], shift), basis=o["basis"], parts=o["parts"])
        reg[s] = dict(shift=shift, share_on_ground_walls=share); on[s] = ST.stands_on(floors[s]["outer"], g["outer"])
        traced[s] = dict(traced=o["traced"], not_measured=o["m"]["not_measured"], dropped_kinks=o["dropped"], splits=o["splits"],
                         measured_m=o["m"]["total_m"])
    def before_close(bm, faces):                      # W1.217: the openings go into the BIM model before the floor closes
        return hook(bm, faces, *tables(g, floors, faces, on, by_id), by_id, parts, job, n, cache) if hook else None
    x = ST.to_storey_model(parts, floors, fallback, t_judged, stand_in, before_close); faces = x["faces"]
    ground, check_walls, uppers = tables(g, floors, faces, on, by_id)
    ops, ans, ratios = R4.read_openings(job, n, cache)
    placed, group, ref = ST.hang(ops, ground, uppers, by_id, H.main_part(parts))
    acc, ref2 = O.check(placed, check_walls)
    face_of = lambda key: ground[key[1]]["face"] if key[0] == "g" else (key[1], key[2])
    areas = {k: f["area"] for k, f in faces.items()}
    res = O.net(areas, [{**o, "wall": face_of(o["wall"])} for o in acc])
    back = {s: sum(min(res["per_wall"].get((s, i), 0.0), ST.free(u) * (u["height"] or 0)) for i, u in uppers[s].items()
                   if u["in_model"] and ST.free(u) >= ST.FREE) for s in uppers}
    goff, ref3 = ST.group_net(back, group)
    refused = [list(r) for r in ref + ref2 + ref3]; rules = {}
    for _, rule, _ in refused: rules[rule] = rules.get(rule, 0) + 1
    up_acc = [o for o in acc if o["wall"][0] == "u"]
    def tot(sel): return round(sum(o["width"] * o["height"] for o in sel), 2)
    setback = {s: dict(walls=sum(1 for u in uppers[s].values() if u["in_model"] and ST.free(u) >= ST.FREE),
                       length=round(sum(ST.free(u) for u in uppers[s].values() if u["in_model"] and ST.free(u) >= ST.FREE), 2),
                       area=round(sum(ST.free(u) * (u["height"] or 0) for u in uppers[s].values() if u["in_model"] and ST.free(u) >= ST.FREE), 2))
               for s in uppers}
    return dict(run=f"S{n}", gross=x["gross"], net=round(res["net"] - goff, 2), openings_off=round(res["openings"] + goff, 2), over=res["over"],
                ground_alone_gross=same["gross"], replay_gross=replay_gross, same_as_replay=abs(same["gross"] - replay_gross) < 0.05,
                per_storey=x["per_storey"], setback=setback, register=reg, traced=traced, storeys=x["storeys"],
                walls_refused=x["refused"], ai_point_walls=x["ai_point_walls"], fallback_walls=x["fallback_walls"], fallback_area=x["fallback_area"],
                walls_without_area=x["walls_without_area"], not_measured=x["not_measured"], not_measured_m=x["not_measured_m"],
                above_not_measured=x["above_not_measured"], above_not_measured_m=x["above_not_measured_m"],
                closed=x["closed"], close_reason=x["close_reason"],
                centre_from_model=x["centre_from_model"], girth_from_model=x["girth_from_model"],
                found=len(ops), accepted=len(acc) + len(group) - len(ref3), on_upper_walls=len(up_acc), on_upper_m2=tot(up_acc),
                on_setback_group=len(group) - len(ref3), on_setback_group_m2=goff, refused=len(refused), refused_rules=rules, refused_list=refused,
                centre=fr["centre"], outer=fr["outer"], questions=x["questions"],
                **(dict(w1217=dict(model=x["model"], extra=x["extra"], faces=faces, uppers=uppers, scratch_accepted=acc)) if hook else {}))


def band(o, k): return R3.S2.band(o, k).replace(">50%", "over 50%")


if __name__ == "__main__":
    out, tot = {}, {"w1210": {}, "now": {}}
    for job in sys.argv[1:]:
        cache = {}; rs = [run(job, n, cache) for n in (1, 2)]
        print(f"\n=== {job}")
        for r in rs: print("  run", {k: v for k, v in r.items() if k not in ("refused_list", "questions")})
        lines = []
        for b in BASE[job]["lines"]:
            ids = b["ids"]; kq = b["key"]; what = next(w for i, w, _ in R3.S2.MAP[job] if (i if isinstance(i, list) else [i]) == ids)
            ours = [r["net"] if what == R4.NET else r[what] for r in rs]
            row = dict(ids=ids, unit=b["unit"], key=kq, net_of_openings=what == R4.NET, w1210=b["now"], w1210_bands=b["now_bands"], w1210_pct=b["pct"],
                       now=ours, now_bands=[band(o, kq) for o in ours], pct=[round(100 * (o - kq) / kq, 1) for o in ours])
            for c, bs in (("w1210", row["w1210_bands"]), ("now", row["now_bands"])):
                for v in bs: tot[c][v] = tot[c].get(v, 0) + 1
            lines.append(row); print("  ", row)
        side = None
        if job in SIDE:                                              # a side check, never scored
            side = dict(other=SIDE[job], ours_gross=[r["gross"] for r in rs], ours_net=[r["net"] for r in rs],
                        w1210_gross=[r["gross"] for r in BASE[job]["runs"]], w1210_net=[r["net"] for r in BASE[job]["runs"]])
            print("  side check", side)
        out[job] = {"runs": rs, "lines": lines, "side_check": side}
    print("\ntotals per band (per run):", json.dumps(tot, indent=1))
    out["totals"] = tot
    json.dump(out, open(f"{UP}/scores5.json", "w"), indent=1, default=str)
