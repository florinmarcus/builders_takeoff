"""W1.220 (scratch): one change against W1.217, every opening is placed on its wall from the floor plan. Walls of
every storey, parts, heights and the saved opening sizes are W1.217's saved files; the one new reading is
planfind.py's (each opening's wall and jamb points on its floor plan). Only plain code runs here.

Each plan opening is put on its wall and measured there (planopen.wall_of, place), matched to its saved size and
sill (planopen.match), and ADDED to the BIM model before the floor closes (modelopen.add). The BIM model validator
accepts or refuses it. Net areas and the length round the openings come from bim/bimmodel/quantities.py.

Two nets per run:
- net (a): the BIM model's alone, accepted openings only (each wall's net on its outer face, as W1.217 summed);
- net (b): (a) less the read area of every opening that was found but is not held in the BIM model (refused by the
  validator, or matched to no plan opening). An opening the validator refuses is still a hole in the real wall.
  That deduction is ASSUMED. Openings whose own wall is not in the BIM model are counted apart and not taken off:
  their wall's area is not in the gross either. Net (b) is the scored area.
W1.217's saved run (scores7.json) is scored again the same way, for the before column.

Scored against fresh calibrated take-offs (W1220_NEWKEY/key-<job>.json, each loaded through
evals.expected_set.require before this runs), with score7b's RELINE: where a calibrated line was split, the
outside-wall line takes its place. Nothing is doubled or halved to fit.

    <replay7.py's environment> W1220_OUT=<planfind.py's folder> W1220_NEWKEY=<fresh keys> [W1220_SIDE=<side.json>] \
        python proto/w1206/replay8.py F-007 F-008 ...
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
OUT = os.environ["W1220_OUT"]; NEW = os.environ["W1220_NEWKEY"]
os.environ.setdefault("W1217_NEWKEY", NEW)                   # score7b reads it when imported; only its table and bands are used
import heights as H, modelopen as MO, planopen as PO, replay3 as R3, replay4 as R4, replay5 as R5, replay6 as R6, storeys as ST
from score7b import RELINE, band

BASE = json.load(open(f"{os.environ['W1217_OUT']}/scores7.json"))
SIDE = json.load(open(os.environ["W1220_SIDE"])) if os.environ.get("W1220_SIDE") else {}
APART = ("wall-unknown", "opening-no-wall-on-storey", "opening-wall-refused")     # its own wall is not in the BIM model
JAMB = 0.80                # a drawn line longer than this is not a jamb line (kept out before the search)


def fixed(job, n, cache):
    if ("fixed", n) not in cache: cache[("fixed", n)] = R3.fixed(job, n)
    return cache[("fixed", n)]


def frame(key, root, shift=(0.0, 0.0)):
    """(grid point -> plan frame, the plan's short drawn lines in that frame) for one plan key. The plan frame is
    outline_of's: paper mm x scale, y up; an upper plan is moved by its registration shift."""
    import proto3, pymupdf
    from bim.reader.sheet_vectors import read_vectors
    G = json.load(open(f"{root}/w193/inputs/{key}_grid.json")); der = pymupdf.Matrix(*G["derot"]); k = proto3.m_per_mm(key)

    def to(p):
        pt = pymupdf.Point(G["clip"][0] + p[0] * G["px_m"] * 72 / G["dpi"], G["clip"][1] + p[1] * G["px_m"] * 72 / G["dpi"]) * der
        return (pt.x / proto3.MM * k + shift[0], -pt.y / proto3.MM * k + shift[1])
    lines = [((a[0] * k + shift[0], -a[1] * k + shift[1]), (b[0] * k + shift[0], -b[1] * k + shift[1]))
             for a, b, _ in proto3.all_lines(read_vectors(f"{root}/w186/pages/{key}.pdf")) if math.dist(a, b) * k <= JAMB]
    return to, lines


def plan_openings(job, n, ground, uppers, t, cache):
    """Every opening of the plan reading on its wall: (placed, not placed). Placed: dict(id, kind, mark, storey,
    key, along, width, measured, how); not placed: (id, why)."""
    g = fixed(job, n, cache)
    placed, lost, per = [], [], {}
    for s in [0] + sorted(uppers):
        f = f"{OUT}/runs/{job}-S{n}/s{s}"
        if not os.path.exists(f"{f}/planopen.json"):
            continue
        ans = json.load(open(f"{f}/planopen.json")); raw = json.load(open(f"{f}/walls.json"))["walls"]
        if s == 0:
            if ("frame", 0) not in cache: cache[("frame", 0)] = frame(job, R3.S)
            to, lines = cache[("frame", 0)]
            walls = {("g", i): (v["a"], v["b"]) for i, v in ground.items()}
            named = {w["n"]: ("g", w["n"]) for w in raw}
        else:
            o = R5.upper(job, s, n, g["fr"]["t"]); shift, _ = ST.register(o["outer"], g["outer"])
            to, lines = frame(f"{job}.{s}", R5.U, shift)
            walls = {("u", s, i): (v["a"], v["b"]) for i, v in uppers[s].items()}
            named = {}
            for w in raw:                                  # the traced wall's number -> the storey's wall it lies on
                a, b = to(w["start"]), to(w["end"])
                q = [(a[0] + (b[0] - a[0]) * x, a[1] + (b[1] - a[1]) * x) for x in (0.3, 0.7)]
                named[w["n"]] = PO.wall_of(q, None, walls)[0]
        per[s] = dict(found=len(ans["openings"]), on_wall=0, left_out=len(ans.get("left_out", [])), unsure=len(ans.get("unsure", [])))
        for x in ans["openings"]:
            pid = f"s{s}.{x['id']}"; jambs = [to(p) for p in x["jambs"]]
            key, how = PO.wall_of(jambs, named.get(x["wall"]), walls)
            if key is None:
                lost.append((pid, how)); continue
            pl = PO.place(jambs, *walls[key], t, lines)
            if pl is None:
                lost.append((pid, "the two jamb points are at one place")); continue
            per[s]["on_wall"] += 1
            placed.append(dict(id=pid, kind=x["kind"], mark=x.get("mark"), storey=s, key=key, how=how, **pl))
    return placed, lost, per


def hook(bm, faces, ground, check_walls, uppers, by_id, parts, job, n, cache):
    """Before the floor closes: plan openings onto their walls, matched to the saved sizes, into the BIM model."""
    ops, _, _ = R4.read_openings(job, n, cache); by = {o["id"]: o for o in ops}
    main = H.main_part(parts)
    hung, group, ref = ST.hang(ops, ground, uppers, by_id, main)
    saved, no_size = [], []
    def guess(o, key, al, s): saved.append(dict(id=o["id"], mark=o.get("mark"), kind=o["kind"], width=o["width"], key=key, along=al, storey=s))
    for o in hung: guess(by[o["id"]], tuple(o["wall"]), o.get("along"), 0 if o["wall"][0] == "g" else o["wall"][1])
    for o in group: guess(by[o["id"]], None, None, o["storey"])
    hang_rule = {}
    for i, rule, why in ref:
        o = by[i]
        if rule == "opening-no-size": no_size.append(i); continue
        hang_rule[i] = rule
        guess(o, None, None, ST.storey_of(main, o["base"] + o["height"] / 2) if o.get("base") is not None else 0)
    t = fixed(job, n, cache)["fr"]["t"]
    plan, lost, per = plan_openings(job, n, ground, uppers, t, cache)
    pairs, s_left, p_left = PO.match(saved, plan)
    P = {p["id"]: p for p in plan}; results = []
    for sid, pid, how in pairs:
        o, p = by[sid], P[pid]; key, s = p["key"], p["storey"]
        if key[0] == "g":
            gw = ground[key[1]]; ids = [faces[f]["id"] for f in gw["faces"]]; a, b = gw["a"], gw["b"]; base = o["base"]
        else:
            f = faces.get((s, key[2])); ids = [f["id"]] if f else []; a, b = uppers[s][key[2]]["a"], uppers[s][key[2]]["b"]
            base = round(o["base"] - (ST.level(by_id.get(f["part"]) if f else main, s) or 0.0), 3)
        width, wb, differs = PO.width_for(o["width"], o["basis"], p["width"], p["measured"])
        o2 = dict(id=sid, kind=o["kind"], width=width, height=o["height"], basis=o["basis"], width_basis=wb, along=p["along"], base=base,
                  place_measured=p["measured"], width_differs=differs, how=f"place on the floor plan ({'measured by code' if p['measured'] else 'the AI points'}); {o['how']}",
                  source=f"floor plan of storey {s + 1}; elevation {o.get('sheet') or ''}".strip())
        r = MO.add(bm, o2, ids, a, b)
        results.append({**r, "plan": pid, "matched": how, "key": list(key), "storey": s, "area": round(o["width"] * o["height"], 3),
                        "held_area": round(width * o["height"], 3), "basis": o["basis"], "width_basis": wb, "kind": o["kind"],
                        "place_measured": p["measured"], "wall_how": p["how"], "plan_width": p["width"], "saved_width": o["width"],
                        "width_differs": differs, "moved": saved_key(saved, sid) != key})
    left = []
    for sid in s_left:                                 # found on the elevation, on no plan: not held
        o = by[sid]; s = next(x for x in saved if x["id"] == sid)
        apart = hang_rule.get(sid) in APART or (s["key"] is not None and not check_walls[s["key"]]["in_model"])
        left.append(dict(id=sid, area=round(o["width"] * o["height"], 3), kind=o["kind"], mark=o.get("mark"), storey=s["storey"],
                         wall_named=s["key"] is not None, apart=apart))
    return dict(results=results, saved_left=left, plan_left=[dict(id=i, kind=P[i]["kind"], mark=P[i].get("mark"), storey=P[i]["storey"],
                width=P[i]["width"], measured=P[i]["measured"]) for i in p_left], plan_lost=lost, per_storey=per, no_size=no_size,
                found=len(ops), plan_placed=len(plan))


def agree(rows):
    """How close the plan width (from the jamb points) is to the printed width, where one is printed: how good the
    AI's points are. Evidence only; it changes no basis."""
    d = sorted(abs(a["plan_width"] - a["saved_width"]) for a in rows)
    return dict(nr=len(d), within_50mm=sum(x <= 0.05 for x in d), within_100mm=sum(x <= 0.10 for x in d),
                median_mm=round(1000 * d[len(d) // 2]) if d else None, worst_mm=round(1000 * d[-1]) if d else None)


def saved_key(saved, sid):
    return next(s["key"] for s in saved if s["id"] == sid)


def run(job, n, cache):
    parts, _, _, _ = R6.read(job, n)
    r = R5.run(job, n, cache, parts=parts, stand_in=False, hook=hook)
    w = r.pop("w1217"); bm, x, faces = w["model"], w["extra"], w["faces"]
    back = MO.read_back(bm)
    acc = [a for a in x["results"] if a["accepted"]]; ref = [a for a in x["results"] if not a["accepted"]]
    rules = {}
    for a in ref: rules[a["rule"]] = rules.get(a["rule"], 0) + 1
    not_held = [dict(id=a["id"], area=a["area"], why=a["rule"]) for a in ref if a["rule"] not in APART] + \
               [dict(id=a["id"], area=a["area"], why="on no plan opening") for a in x["saved_left"] if not a["apart"]]
    apart = [dict(id=a["id"], area=a["area"], why=a["rule"]) for a in ref if a["rule"] in APART] + \
            [dict(id=a["id"], area=a["area"], why="its own wall is not in the BIM model") for a in x["saved_left"] if a["apart"]]
    off = round(sum(a["area"] for a in not_held), 2)
    per_storey = {s: MO.read_back(bm, [f["id"] for k, f in faces.items() if k[0] == s]) for s in sorted({k[0] for k in faces})}
    how = {}
    for a in x["results"]: how[a["matched"]] = how.get(a["matched"], 0) + 1
    return dict(
        run=f"S{n}", gross=back["outer_gross"], net_a=back["outer_net"], not_held_nr=len(not_held), not_held_m2=off,
        net_b=round(back["outer_net"] - off, 2), net=round(back["outer_net"] - off, 2), net_basis="assumed",
        apart_nr=len(apart), apart_m2=round(sum(a["area"] for a in apart), 2),
        mean_net=back["mean_net"], model_openings_area=back["openings_area"], model_deducted=back["outer_deducted"],
        found=x["found"], no_size=len(x["no_size"]), plan=x["per_storey"], plan_found=sum(v["found"] for v in x["per_storey"].values()),
        plan_on_wall=x["plan_placed"], plan_not_on_wall=len(x["plan_lost"]), matched=len(x["results"]), matched_how=how,
        wall_changed=sum(a["moved"] for a in x["results"]), wall_by_place=sum(a["wall_how"] != "named" for a in x["results"]),
        held=len(acc), refused_by_model=len(ref), refused_rules=rules,
        place_measured=sum(a["place_measured"] for a in x["results"]), place_assumed=sum(not a["place_measured"] for a in x["results"]),
        held_place_measured=sum(a["place_measured"] for a in acc),
        width_basis={b: sum(a["width_basis"] == b for a in x["results"]) for b in ("printed", "scaled", "assumed")},
        width_from_plan=sum(a["width_basis"] == "scaled" and a["basis"] == "assumed" for a in x["results"]),
        width_differs=[dict(id=a["id"], printed=a["saved_width"], plan=a["plan_width"]) for a in x["results"] if a["width_differs"]],
        plan_width_against_printed=agree([a for a in x["results"] if a["basis"] == "printed"]),
        saved_left=x["saved_left"], saved_left_no_wall=sum(not a["wall_named"] for a in x["saved_left"]),
        plan_left=x["plan_left"], plan_lost=x["plan_lost"], not_held=not_held, apart=apart,
        refused_list=[dict(id=a["id"], plan=a["plan"], rule=a["rule"], reason=a["reason"], numbers=a["numbers"], area=a["area"],
                           miss=a.get("miss"), place_measured=a["place_measured"]) for a in ref],
        opening_count=back["count"], opening_area_by_kind=back["area_by_kind"], perimeter=back["perimeter"],
        perimeter_by_storey={s: v["perimeter"] for s, v in per_storey.items()},
        openings_by_storey={s: sum(v["count"].values()) for s, v in per_storey.items()},
        walls_without_area=back["walls_without_area"], closed=r["closed"], close_reason=r["close_reason"],
        centre_from_model=r["centre_from_model"], girth_from_model=r["girth_from_model"], walls_refused=r["walls_refused"],
        centre=r["centre"], outer=r["outer"])


def before(job):
    """W1.217's saved run, the two nets worked out the same way from its own record: (a) is its BIM model's net
    with no group deduction; (b) is (a) less every opening it found and did not hold (refused by the validator, or
    left as a group with no wall named), but not those whose own wall is not in the BIM model."""
    out = []
    for r in BASE[job]["runs"]:
        a = round(r["net"] + r["group_m2"], 2)
        ref = [x for x in r["refused_list"] if x.get("area") is not None and x["rule"] not in APART]
        off = round(sum(x["area"] for x in ref) + r["group_m2"], 2)
        out.append(dict(gross=r["gross"], net_a=a, not_held_nr=len(ref) + r["group"], not_held_m2=off, net_b=round(a - off, 2),
                        net=round(a - off, 2), centre=r["centre"], outer=r["outer"], held=r["accepted"], found=r["found"],
                        perimeter_by_storey=r["perimeter_by_storey"], w1217_scored_net=r["net"]))
    return out


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    out, tot = {}, {"w1217": {}, "now": {}, "w1217_as_scored_then": {}, "now_net_a": {}}
    for job in sys.argv[1:]:
        cache = {}; rs = [run(job, n, cache) for n in (1, 2)]; bs = before(job)
        key = {l["id"]: l for l in json.load(open(f"{NEW}/key-{job}.json"))["lines"]}
        print(f"\n=== {job}")
        for r in rs:
            print("  run", {k: v for k, v in r.items() if k not in ("refused_list", "saved_left", "plan_left", "plan_lost", "not_held", "apart")})
            for a in r["refused_list"]: print("    refused", r["run"], a)
            for a in r["saved_left"]: print("    saved, on no plan opening", r["run"], a)
            for a in r["plan_left"]: print("    plan, no saved size", r["run"], a)
            for a in r["plan_lost"]: print("    plan, not on a wall", r["run"], a)
        for b in bs: print("  before", b)
        lines = []
        for l in BASE[job]["lines"]:
            what = next(w for i, w, _ in R3.S2.MAP[job] if (i if isinstance(i, list) else [i]) == l["ids"])
            ids = [x for i in l["ids"] for x in RELINE.get(job, {}).get(i, [i])]
            missing = [i for i in ids if i not in key]
            assert not missing, f"{job}: {missing} not in the fresh calibrated take-off"
            k = round(sum(key[i]["quantity"] for i in ids), 3); area = what == R4.NET
            def col(runs, name): return [r[name] if area else r[what] for r in runs]
            cols = dict(w1217=col(bs, "net_b"), now=col(rs, "net_b"), w1217_as_scored_then=col(bs, "w1217_scored_net"), now_net_a=col(rs, "net_a"))
            row = dict(ids=l["ids"], fresh_ids=ids, unit=l["unit"], key=k, net_of_openings=area)
            for c, v in cols.items():
                row[c] = v; row[c + "_pct"] = [round(100 * (o - k) / k, 1) for o in v]; row[c + "_bands"] = [band(o, k) for o in v]
                for x in row[c + "_bands"]: tot[c][x] = tot[c].get(x, 0) + 1
            lines.append(row); print("  ", row)
        side = None
        if job in SIDE:                                              # side checks, never scored
            side = dict(other=SIDE[job], ours_gross=[r["gross"] for r in rs], ours_net_a=[r["net_a"] for r in rs], ours_net_b=[r["net_b"] for r in rs],
                        w1217_net_a=[b["net_a"] for b in bs], w1217_net_b=[b["net_b"] for b in bs],
                        openings_found_elevations=[r["found"] for r in rs], openings_found_plans=[r["plan_found"] for r in rs],
                        perimeter_ground=[r["perimeter_by_storey"].get(0) for r in rs],
                        w1217_perimeter_ground=[b["perimeter_by_storey"].get("0") for b in bs])
            print("  side check", side)
        out[job] = {"runs": rs, "before": bs, "lines": lines, "side_check": side}
    print("\ntotals per band (per run):", json.dumps(tot, indent=1))
    out["totals"] = tot
    json.dump(out, open(f"{OUT}/scores8.json", "w"), indent=1, default=str)
