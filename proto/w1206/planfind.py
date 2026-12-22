"""W1.220 (scratch): the one new reading, each opening's place on its floor plan. Walls, parts, heights and the saved
opening sizes are held fixed; for each storey that has a traced plan and each run, one AI call marks every window and
outside door on that plan: the numbered wall it sits in and the two points where its jambs meet the wall
(prompt_planopen_v1.txt). Nothing is measured here: replay8.py does that in plain code (planopen.py).

The walls shown and numbered are the fixed traces as they are: the first run's ground-floor walls (W206_REPLAY, the
copy wallpart.py numbered) and each upper storey's traced walls (W1213_OUT, uppertrace.py's answers).

Writes under W1220_OUT/runs/<run>/s<storey>/: walls.json (the fixed walls, numbered), plan_walls.png, planopen.json
(the answer), result.json; and W1220_OUT/trace.jsonl.

    <replay5.py's environment> W1220_OUT=<new folder> python proto/w1206/planfind.py 5 F-007 F-008 F-009 F-012 F-013
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
REPLAY = os.environ["W206_REPLAY"]; UP = os.environ["W1213_OUT"]; U = os.environ["W1213_S"]
os.environ["W206_OUT"] = os.environ["W1220_OUT"]             # prog writes its trace under W206_OUT
import prog, wallpart

CFG = json.load(open(os.environ["W1213_CFG"]))
GROUND = prog.A                                               # the ground plans' pictures and grid specs
P = open(f"{HERE}/prompt_planopen_v1.txt").read()
FLOOR = {0: "ground", 1: "first", 2: "second", 3: "third"}


def shape_for(nw):
    def shape(d):
        try:
            assert isinstance(d["openings"], list) and isinstance(d["unsure"], list) and isinstance(d.get("left_out", []), list)
            seen = set()
            for o in d["openings"]:
                assert o["id"] not in seen and o["kind"] in ("window", "door"); seen.add(o["id"])
                assert o["wall"] is None or (isinstance(o["wall"], int) and 1 <= o["wall"] <= nw)
                assert o.get("mark") is None or isinstance(o["mark"], str)
                j = o["jambs"]
                assert len(j) == 2 and all(len(p) == 2 and all(isinstance(x, (int, float)) for x in p) for p in j)
            return None
        except Exception:
            return (f"openings: each with a unique id, kind window or door, mark (text or null), wall (1 to {nw}, or null), "
                    "jambs [[x, y], [x, y]]; left_out; unsure")
    return shape


def prepare(job, s, n):
    """One storey's fixed walls, numbered, and the picture with them drawn on. Run in turn: wallpart.overlay reads
    prog.A, a module global. Returns what `ask` needs, or None when this run holds no trace of the storey."""
    run = f"{job}-S{n}"; cwd = f"{prog.W}/runs/{run}/s{s}"; os.makedirs(cwd, exist_ok=True)
    if s == 0:
        key, kind, inputs, src = job, prog.KIND[job], GROUND, f"{REPLAY}/runs/{run}/walls.json"
    else:
        key, kind, inputs, src = f"{job}.{s}", CFG[job][str(s)]["kind"], f"{U}/w193/inputs", f"{UP}/runs/{run}/s{s}/walls.json"
    if not os.path.exists(src):
        json.dump({"run": run, "storey": s, "ok": False, "why": "no traced walls of this storey"}, open(f"{cwd}/result.json", "w"))
        return None
    walls = [{"n": i, "what": w.get("what"), "start": w["start"], "end": w["end"]} for i, w in enumerate(json.load(open(src))["walls"], 1)]
    json.dump({"walls": walls}, open(f"{cwd}/walls.json", "w"), indent=1)
    prog.A = inputs; wallpart.overlay(key, walls, f"{cwd}/plan_walls.png"); prog.A = GROUND
    return dict(run=run, key=key, kind=kind, s=s, cwd=cwd, pdf=f"{inputs}/{key}/plan.pdf", nw=len(walls))


def ask(t):
    """The AI call for one storey of one run."""
    run, s, cwd = t["run"], t["s"], t["cwd"]
    p = P.format(walls=f"{cwd}/walls.json", png=f"{cwd}/plan_walls.png", pdf=t["pdf"], kind=t["kind"], floor=FLOOR[s])
    d, _, recs, reasks = prog.stage(run, t["key"], "S", f"planopen-s{s}", p, cwd, [t["pdf"], f"{cwd}/plan_walls.png", f"{cwd}/walls.json"], shape_for(t["nw"]))
    for r in recs: r["answer_file"] = cwd
    with open(prog.TRACE, "a") as f:
        for r in recs: f.write(json.dumps(r) + "\n")
    if d: json.dump(d, open(f"{cwd}/planopen.json", "w"), indent=1)
    json.dump({"run": run, "storey": s, "ok": bool(d), "reasks": reasks, "openings": d and len(d["openings"])}, open(f"{cwd}/result.json", "w"), indent=1)
    return run, s, bool(d), reasks, d and len(d["openings"])


if __name__ == "__main__":
    os.makedirs(prog.W, exist_ok=True)
    prog.PROMPT_ID = "planopen-v1 (walls, parts, heights and saved sizes fixed: W1.217)"
    tasks = [prepare(j, s, n) for j in sys.argv[2:] for s in [0] + sorted(int(k) for k in CFG.get(j, {})) for n in (1, 2)]
    if os.environ.get("W1220_PICTURES_ONLY"): sys.exit(0)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(int(sys.argv[1])) as ex:
        for r in ex.map(ask, [t for t in tasks if t]): print(r, flush=True)
