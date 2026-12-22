"""W1.209 step 2 (scratch): the walls are held fixed (the first run's saved traces); one small AI call per job-run
says only which part of the building each numbered wall belongs to (prompt_wallpart_v1.txt). It cannot move a wall:
the answer is a list of (wall number, part id), with at most one split point on a wall that runs along two parts
(code puts that point on the fixed wall; the wall's line and length do not change). Nothing else is read from it.

Reads: the first run's `walls.json` per run (W206_FIRST, the copy of S3 takeoff/bt-cloud/proto-w1.206/run), the second
run's stage 1 parts per run (W206_PARTS, a prog2.py run folder), the plan and grid picture under W1206_S.
Writes, per run, under W206_OUT/runs/<run>/: walls.json (the fixed walls, numbered), parts.json, plan_walls.png (the
grid picture with the fixed walls drawn and numbered), wallparts.json (the answer), result.json; and trace.jsonl.

    W1206_S=<root> W206_FIRST=<first run> W206_PARTS=<root>/w206/run2 W206_OUT=<root>/w206/run3 \
        python proto/w1206/wallpart.py 4 F-007 F-008 F-009 F-012 F-013
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import prog

FIRST, PARTS = os.environ["W206_FIRST"], os.environ["W206_PARTS"]
P = open(f"{HERE}/prompt_wallpart_v1.txt").read(); prog.PROMPT_ID = "wallpart-v1 (walls fixed: first run's trace)"


def overlay(job, walls, out):
    """The grid picture with the fixed walls in red and their numbers. Grid point (metres) x px_m = pixel."""
    from PIL import Image, ImageDraw, ImageFont
    G = json.load(open(f"{prog.A}/{job}_grid.json")); k = G["px_m"]
    im = Image.open(f"{prog.A}/{job}/plan_grid.png").convert("RGB"); d = ImageDraw.Draw(im)
    assert list(im.size) == list(G["size"]), "the grid picture is the one the grid spec describes"
    try: font = ImageFont.truetype("DejaVuSans-Bold.ttf", 26)
    except OSError: font = ImageFont.load_default()
    for n, w in enumerate(walls, 1):
        a, b = [(p[0] * k, p[1] * k) for p in (w["start"], w["end"])]
        d.line([a, b], fill=(220, 0, 0), width=4)
        d.ellipse([a[0] - 6, a[1] - 6, a[0] + 6, a[1] + 6], fill=(220, 0, 0))
    for n, w in enumerate(walls, 1):
        a, b = [(p[0] * k, p[1] * k) for p in (w["start"], w["end"])]
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); t = str(n); box = d.textbbox(m, t, font=font, anchor="mm")
        d.rectangle([box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4], fill="white", outline=(220, 0, 0), width=2)
        d.text(m, t, fill=(220, 0, 0), font=font, anchor="mm")
    im.save(out)


def one(job, n):
    run = f"{job}-S{n}"; cwd = f"{prog.W}/runs/{run}"; os.makedirs(cwd, exist_ok=True)
    first = json.load(open(f"{FIRST}/runs/{run}/walls.json"))["walls"]
    s1 = json.load(open(f"{PARTS}/runs/{run}/result.json")).get("stage1") or {}
    parts = [{k: p.get(k) for k in ("id", "name", "where", "storeys")} for p in s1.get("parts", [])]
    ids = {p["id"] for p in parts}
    json.dump({"walls": [{"n": i, "what": w.get("what"), "start": w["start"], "end": w["end"]} for i, w in enumerate(first, 1)]},
              open(f"{cwd}/walls.json", "w"), indent=1)
    json.dump({"parts": parts}, open(f"{cwd}/parts.json", "w"), indent=1)
    overlay(job, first, f"{cwd}/plan_walls.png")
    pdf = f"{prog.A}/{job}/plan.pdf"

    def shape(d):
        try:
            assert [w["n"] for w in d["walls"]] == list(range(1, len(first) + 1)) and isinstance(d["unsure"], list)
            assert all(w["part"] is None or w["part"] in ids for w in d["walls"])
            for w in d["walls"]:
                if w.get("split_at") is not None:
                    assert len(w["split_at"]) == 2 and all(isinstance(x, (int, float)) for x in w["split_at"]) and w.get("part_after") in ids
            return None
        except Exception:
            return f"walls: every number 1 to {len(first)} once, in order, each with part (an id from parts.json, or null), and for a split split_at [x, y] and part_after; unsure"
    p = P.format(parts=f"{cwd}/parts.json", walls=f"{cwd}/walls.json", png=f"{cwd}/plan_walls.png", pdf=pdf, kind=prog.KIND[job])
    d, _, recs, reasks = prog.stage(run, job, "S", "wallpart", p, cwd, [pdf, f"{cwd}/plan_walls.png", f"{cwd}/walls.json", f"{cwd}/parts.json"], shape)
    for r in recs: r["answer_file"] = cwd
    with open(prog.TRACE, "a") as f:
        for r in recs: f.write(json.dumps(r) + "\n")
    if d: json.dump(d, open(f"{cwd}/wallparts.json", "w"), indent=1)
    json.dump({"run": run, "wallparts": d, "reasks": reasks, "walls": len(first), "parts": len(parts)}, open(f"{cwd}/result.json", "w"), indent=1)
    return run, bool(d), reasks


if __name__ == "__main__":
    assert "W206_OUT" in os.environ, "set W206_OUT to a new run folder"
    tasks = [(j, n) for j in sys.argv[2:] for n in (1, 2)]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(int(sys.argv[1])) as ex:
        for r in ex.map(lambda t: one(*t), tasks): print(r, flush=True)
