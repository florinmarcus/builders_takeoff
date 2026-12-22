"""W1.189: check each answer's shape, measure with the W1.188 code (proto.measure, unchanged rules), report."""
import json, math, shutil, sys
sys.path.insert(0, "/tmp/claude-0/s/488757438815/scratchpad/w187")
import proto, measure as M
O = "/tmp/claude-0/s/488757438815/scratchpad/w190a"
proto.OUT = O

def shape_ok(d):
    try:
        assert isinstance(d["building"], dict) and isinstance(d["unsure"], list)
        for t in d["wall_types"]:
            assert {"id", "thickness_mm", "source"} <= set(t)
        assert d["walls"]
        for w in d["walls"]:
            assert len(w["start"]) == 2 and len(w["end"]) == 2 and all(isinstance(x, (int, float)) for x in w["start"] + w["end"])
        return True
    except Exception as e:
        return False

def f009(segs):
    sides = M.key_sides(); rows = []
    for k, side in enumerate(sides, 1):
        L = math.dist(*side) * 0.1
        best = None
        for s in segs:
            if not s: continue
            c = M.matches(s, side, 1.0)
            if c > 0 and (best is None or c > best[0]): best = (c, math.dist(*s) * 0.1)
        rows.append((k, best is not None and best[0] >= 0.5, best and abs(best[1] - L) / L <= 0.10))
    return sum(r[1] for r in rows), sum(1 for r in rows if r[1] and r[2])

for job in sys.argv[1:]:
    shutil.copy(f"{O}/{job}/grid.json", f"{O}/{job}_grid.json")
    for run in ("r1", "r2"):
        try: d = json.load(open(f"{O}/{job}/{run}.json"))
        except Exception as e: print(job, run, "no answer / not JSON", e); continue
        ok = shape_ok(d)
        if not ok: print(job, run, "SHAPE REFUSED"); continue
        m = proto.measure(job, d["walls"])
        types = [(t["id"], t["thickness_mm"], t["source"], t.get("judgement")) for t in d["wall_types"]]
        out = {"walls": m["walls"], "not_measured": m["not_measured"], "total_m": m["total_m"], "box_m": m["box_m"],
               "code_thickness_m": m["thickness_m"], "ai_types": types, "building": d["building"], "unsure_n": len(d["unsure"])}
        if job == "F-009":
            out["f009_found"], out["f009_len_ok"] = f009(m["segs"])
        json.dump({**out, "unsure": d["unsure"]}, open(f"{O}/{job}/{run}_eval.json", "w"), indent=1)
        print(job, run, out)
