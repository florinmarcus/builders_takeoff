"""W1.226 (scratch): the saved readings of one job into the BIM model, handed to draftlist.py. Plain code, no AI call.

The same steps as replay8.py (walls of every storey, parts, heights, openings placed from the floor plans, all through
the BIM model validator), without its scoring: nothing here reads a calibrated take-off or an earlier score.

replay3.py to replay8.py each open the score file of the step before when they are imported. On a job read again from
its drawings those files do not exist, so `prepare` writes what the later steps need of them: the first run's own
measures (thickness, one height, outer length), worked out from its saved answers the way score.py did, and empty
files for the rest. No score is made up: an empty file holds no number.

    <env: W1206_S W206_FIRST W206_PARTS W206_REPLAY W1213_S W1213_CFG W1213_OUT W1215_OUT W1220_OUT, and
     W206_OUT=<openfind.py's folder> W1226_OUT=<new folder> W1226_CFG=<list.json, see draftlist.build>> \
        uv run --group bim --with pillow --with openpyxl python proto/w1206/replay9.py F-0xx

Writes W1226_OUT/run<n>/{facts.json, review.v1.json, take-off-list.xlsx} for each run.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
LEVELS = ("ground", "first", "second", "third", "fourth")


def first_run(job, n):
    """The first run's own measures of one job-run, as score.py worked them out (no calibrated number)."""
    import proto3
    proto3.S = os.environ["W1206_S"]; proto3.OUT = f"{proto3.S}/w193/inputs"
    d = f"{os.environ['W206_FIRST']}/runs/{job}-S{n}"
    s1 = json.load(open(f"{d}/building.json")); m = proto3.measure(job, json.load(open(f"{d}/walls.json"))["walls"])
    ts = [t for t in s1.get("wall_types", []) if t.get("thickness_mm")]
    printed = [t["thickness_mm"] for t in ts if not t.get("judgement")]
    t = printed[0] if printed else ts[0]["thickness_mm"] if ts else None
    t = t / 1000 if t else m["thickness_m"]
    main = {}
    for h in s1.get("heights", []):
        if isinstance(h.get("height_mm"), (int, float)):
            main.setdefault(next((k for k in LEVELS if k in h["storey"].lower()), h["storey"]), h["height_mm"])
    H = sum(main.values()) / 1000
    return dict(run=f"S{n}", t=t, t_src="printed" if printed else "judgement" if ts else "code", outer=m["total_m"],
                height_total=H, centre=round(m["total_m"] - 4 * t, 2) if t else None, gross=round(m["total_m"] * H, 1),
                not_measured=m["not_measured"])


def prepare(job):
    env = os.environ; out = env["W1226_OUT"]; os.makedirs(f"{out}/not-scores", exist_ok=True)
    env["W206_FIRST_SCORES"] = f"{out}/not-scores/first.json"
    json.dump({job: {"runs": [first_run(job, n) for n in (1, 2)], "lines": []}}, open(env["W206_FIRST_SCORES"], "w"), indent=1)
    empty = {job: {"runs": [{"gross": 0.0}, {"gross": 0.0}], "lines": []}}
    env["W1217_OUT"] = env["W1220_NEWKEY"] = f"{out}/not-scores"
    for f in (f"{env['W206_PARTS']}/scores2.json", f"{env['W206_REPLAY']}/scores3.json", f"{env['W206_OUT']}/scores4.json",
              f"{env['W1213_OUT']}/scores5.json", f"{env['W1215_OUT']}/scores6.json", f"{out}/not-scores/scores7.json"):
        assert not os.path.exists(f) or json.load(open(f)) == empty, f"{f} is a real score file: this script must not run beside it"
        json.dump(empty, open(f, "w"))


def facts(job, n):
    """(BIM model, facts): everything draftlist.build needs that is not in the BIM model itself."""
    import heights as H, storeys as ST, replay4 as R4, replay5 as R5, replay6 as R6, replay8 as R8
    parts, rows, ans, _ = R6.read(job, n)
    r = R5.run(job, n, cache := {}, parts=parts, stand_in=False, hook=R8.hook)
    w = r["w1217"]; x, faces = w["extra"], w["faces"]
    by = {o["id"]: o for o in R4.read_openings(job, n, cache)[0]}
    openings = []
    for a in x["results"]:
        o = by[a["id"]]
        openings.append(dict(id=a["id"], mark=o.get("mark"), kind=o["kind"], storey=a["storey"], width=o["width"], height=o["height"],
                             size=o["basis"], held=a["accepted"], model_id=a.get("model_id"), why=None if a["accepted"] else a["reason"],
                             wall=a.get("wall"), wall_held=a["accepted"] or a["rule"] not in R8.APART, place_measured=a["place_measured"]))
    tops = [h["height_mm"] / 1000 for h in ST.heights_of(H.main_part(parts))]
    for a in x["saved_left"]:                    # found on an elevation, on no traced plan
        o = by[a["id"]]; s = a["storey"]
        if o.get("base") is not None and o["base"] + o["height"] / 2 >= sum(tops): s = len(tops)      # above the last measured wall
        openings.append(dict(id=a["id"], mark=o.get("mark"), kind=o["kind"], storey=s, width=o["width"], height=o["height"], size=o["basis"],
                             held=False, model_id=None, why="found on an elevation, on no traced floor plan", wall=None, wall_held=False, place_measured=False))
    walls = {f["id"]: dict(storey=k[0], part=f["part"], ai_point=f["ai_point"]) for k, f in faces.items()}
    return w["model"], dict(
        job=job, run=n, walls=walls, openings=openings, parts=[dict(id=p["id"], name=p.get("name"), where=p.get("where")) for p in parts],
        heights=rows, plan_only=x["plan_left"], plan_lost=x["plan_lost"], no_size=x["no_size"], walls_refused=r["walls_refused"],
        walls_not_measured=r["not_measured"], above_not_measured=r["above_not_measured"], closed=r["closed"], close_reason=r["close_reason"],
        thickness=R8.fixed(job, n, cache)["fr"]["t"], thickness_printed=R8.fixed(job, n, cache)["fr"]["t_src"] == "printed",
        left_out=json.load(open(f"{R4.OUT}/runs/{job}-S{n}/openings.json")).get("left_out", []),
        new_parts=ans.get("new_parts", []), unsure=ans.get("unsure", []))


if __name__ == "__main__":
    job = sys.argv[1]; prepare(job)
    import draftlist as D
    cfg = json.load(open(os.environ["W1226_CFG"]))
    for n in (1, 2):
        d = f"{os.environ['W1226_OUT']}/run{n}"; os.makedirs(d, exist_ok=True)
        bm, f = facts(job, n); json.dump(f, open(f"{d}/facts.json", "w"), indent=1, default=str)
        doc = D.build(bm, f, cfg); D.save(doc, f"{d}/review.v1.json"); D.write_xlsx(doc, f"{d}/take-off-list.xlsx", cfg)
        for l in D.rows(doc): print(n, l["ref"], l["quantity"], l["unit"], "|", l["description"], "|", l["sure"])
