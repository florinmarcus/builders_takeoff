"""W1.213 (scratch): the one new reading, an upper storey's outside wall. For each storey that has a floor plan
(W1213_CFG, see upper_inputs.py) and each run, one AI call traces that floor's outside face on its own plan
(prompt_stage2_v3.txt: the ground floor's stage 2 prompt, naming the floor). Where more than one part of the building
reaches that storey, a second call says which part each traced wall belongs to (prompt_wallpart_v1.txt, unchanged);
where only one part does, code gives every wall that part. Nothing is measured here; the ground floor is not traced
again.

Reads: the first run's building.json per run (W206_FIRST), the second run's stage 1 parts (W206_PARTS), the upper
plans under W1213_S. Writes under W1213_OUT/runs/<run>/s<storey>/: walls.json (the trace), parts.json, wallparts.json,
plan_walls.png, result.json; and W1213_OUT/trace.jsonl.

    W1206_S=<ground root> W206_FIRST=<first run> W206_PARTS=<root>/w206/run2 W1213_S=<upper root> W1213_CFG=<cfg.json> \
    W1213_OUT=<new folder> python proto/w1206/uppertrace.py 4 F-007 F-008 F-009 F-012 F-013
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
os.environ["W206_OUT"] = os.environ["W1213_OUT"]
import prog, wallpart, storeys

CFG = json.load(open(os.environ["W1213_CFG"])); U = os.environ["W1213_S"]
FIRST, PARTS = os.environ["W206_FIRST"], os.environ["W206_PARTS"]
prog.A = f"{U}/w193/inputs"                                   # the upper plans' pictures and grid specs
P2 = open(f"{HERE}/prompt_stage2_v3.txt").read()
FLOOR = {1: "first", 2: "second", 3: "third"}


def one(job, s, n):
    run = f"{job}-S{n}"; key = f"{job}.{s}"; cwd = f"{prog.W}/runs/{run}/s{s}"; os.makedirs(cwd, exist_ok=True)
    pdf = f"{prog.A}/{key}/plan.pdf"; png = f"{prog.A}/{key}/plan_grid.png"; kind = CFG[job][str(s)]["kind"]
    b = f"{FIRST}/runs/{run}/building.json"
    prog.PROMPT_ID = "stage2-v3 (an upper storey's outside wall)"
    first = f"building.json ({b}): what stage 1 found (building, wall types)."
    d, _, recs, reasks = prog.stage(run, key, "S", f"stage2-s{s}", P2.format(first=first, pdf=pdf, kind=kind, png=png, floor=FLOOR[s]),
                                    cwd, [pdf, png, b], prog.shape2)
    res = {"run": run, "storey": s, "trace": bool(d), "reasks": reasks, "wallparts": None}
    if d:
        json.dump(d, open(f"{cwd}/walls.json", "w"), indent=1)
        parts = json.load(open(f"{PARTS}/runs/{run}/result.json")).get("stage1", {}).get("parts", [])
        reach = [p for p in parts if storeys.reaches(p, s)]
        ids = {p["id"] for p in reach}; walls = d["walls"]
        if len(reach) <= 1:                                    # one part reaches this storey: no reading needed
            wp = {"walls": [{"n": i, "part": reach[0]["id"] if reach else None} for i in range(1, len(walls) + 1)], "unsure": [],
                  "by": "code: one part of the building reaches this storey"}
        else:
            json.dump({"walls": [{"n": i, "what": w.get("what"), "start": w["start"], "end": w["end"]} for i, w in enumerate(walls, 1)]},
                      open(f"{cwd}/walls_numbered.json", "w"), indent=1)
            json.dump({"parts": [{k: p.get(k) for k in ("id", "name", "where", "storeys")} for p in reach]}, open(f"{cwd}/parts.json", "w"), indent=1)
            wallpart.overlay(key, walls, f"{cwd}/plan_walls.png")

            def shape(a):
                try:
                    assert [w["n"] for w in a["walls"]] == list(range(1, len(walls) + 1)) and isinstance(a["unsure"], list)
                    assert all(w["part"] is None or w["part"] in ids for w in a["walls"])
                    for w in a["walls"]:
                        if w.get("split_at") is not None:
                            assert len(w["split_at"]) == 2 and all(isinstance(x, (int, float)) for x in w["split_at"]) and w.get("part_after") in ids
                    return None
                except Exception:
                    return f"walls: every number 1 to {len(walls)} once, in order, each with part (an id from parts.json, or null), and for a split split_at [x, y] and part_after; unsure"
            prog.PROMPT_ID = "wallpart-v1 (an upper storey's traced walls)"
            p = wallpart.P.format(parts=f"{cwd}/parts.json", walls=f"{cwd}/walls_numbered.json", png=f"{cwd}/plan_walls.png", pdf=pdf, kind=kind)
            wp, _, r2, re2 = prog.stage(run, key, "S", f"wallpart-s{s}", p, cwd, [pdf, f"{cwd}/plan_walls.png", f"{cwd}/walls_numbered.json", f"{cwd}/parts.json"], shape)
            recs += r2; res["reasks"] += re2
        if wp: json.dump(wp, open(f"{cwd}/wallparts.json", "w"), indent=1)
        res["wallparts"] = bool(wp); res["walls"] = len(walls); res["parts_reaching"] = len(reach)
    for r in recs: r["answer_file"] = cwd
    with open(prog.TRACE, "a") as f:
        for r in recs: f.write(json.dumps(r) + "\n")
    json.dump(res, open(f"{cwd}/result.json", "w"), indent=1)
    return run, s, res


if __name__ == "__main__":
    import upper_inputs
    upper_inputs.load(CFG)
    tasks = [(j, int(s), n) for j in sys.argv[2:] for s in sorted(CFG.get(j, {})) for n in (1, 2)]
    for j in CFG:
        for s, v in CFG[j].items(): prog.KIND[f"{j}.{s}"] = v["kind"]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(int(sys.argv[1])) as ex:
        for r in ex.map(lambda t: one(*t), tasks): print(r, flush=True)
