"""W1.191 scratch program: stage 1 (building) and stage 2 (trace) as headless `claude -p` calls; code measures.
Flavour S: stage 2 is a new session given building.json. Flavour C: stage 2 resumes stage 1's session.
Inputs are Run A's (w190a). Measuring: proto.measure, unchanged."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import pdflog
import hashlib, json, math, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
S = __import__("os").environ.get("W1206_S", "/tmp/claude-0/s/488757438815/scratchpad"); W = os.environ.get("W206_OUT", f"{S}/w206/run"); A = f"{S}/w193/inputs"; SEC = f"{S}/w206/inputs"
TRACE = f"{W}/trace.jsonl"
CARDS = json.load(open(f"{S}/w194/cards.json"))["cards"]   # W1.197: the job card is the first input
CARD_LINE = "Read job_card.json ({card}) first: what this job is, from its drawings (kind of work, building, drawings, outside_walls). "
def in_scope(job):
    c = CARDS.get(job) or {}
    return c.get("outside_walls") == "new" and c.get("outside_walls_scope") == "whole building"
KIND = {"F-005": "vector", "F-007": "vector", "F-008": "vector", "F-009": "vector", "F-011": "vector", "F-012": "mixed",
        "F-013": "mixed", "B-002": "vector", "B-004": "vector", "F-002": "picture"}
KINDS_TXT = ('One of: vector: drawn as lines with real text; printed numbers and words are exact, trust them. mixed: part '
             'lines and text, part pasted picture; text in the lines part is exact, anything inside the picture is pixels, '
             'read it carefully and say if unsure. picture: a scan or image only; all text is pixels, read carefully, and '
             'put anything doubtful in "unsure".')
P1 = """Role and job. You work for a small UK building firm. We are preparing a draft quantity take-off from the architect's drawings; an estimator will check it. This is stage 1 of 2: understand the building. Nothing is measured in this stage.

Input. Two files: plan.pdf ({pdf}), the ground floor plan page as the architect issued it. This page is: {kind}. {kinds} section.pdf ({sec}): a section (or a sheet holding a section) of the same building; use it for heights.

Task. 1. The building: its type, number of storeys, which floor this plan shows. 2. The outside wall types: for each, its build-up and total thickness in mm, and where you read it (wall key, note, dimension chain). If not printed: "not printed", plus your judgement, marked as a judgement. 3. The outside wall heights, from section.pdf: for each storey, from that storey's floor level to the next floor level; for the top storey, from its floor level to the top of the outside wall at the eaves (or the parapet top). Give each in mm with where you read it (printed dimension, printed levels, or scaled), marked as a judgement if not printed. 4. What you are unsure of.

Output. One JSON object, nothing else: {{"building": {{"type": "...", "storeys": 2, "this_floor": "ground"}}, "wall_types": [{{"id": "T1", "build_up": "...", "thickness_mm": 300, "source": "wall key | note | dimension chain | not printed", "judgement": false}}], "heights": [{{"storey": "ground", "height_mm": 2700, "to": "next floor level | eaves | parapet top", "source": "printed dimension | printed levels | scaled", "judgement": false}}], "unsure": ["..."]}}

Rules. A thickness and a height come with their source. Anything you cannot see is in "unsure", not guessed."""
P2 = """Role and job. You work for a small UK building firm. We are preparing a draft quantity take-off from the architect's drawings; an estimator will check it. This is stage 2 of 2: trace the building's outside face so code can measure it. You do not measure.

Input. {first} plan.pdf ({pdf}): the same page; use it to read. This page is: {kind}. plan_grid.png ({png}): the same page as a picture, cropped to the plan, with a light blue grid; use it to point. The grid lines are 1 m apart at the drawing's scale, bold every 5 m, labelled in metres on all four edges. x runs left to right from 0, y top to bottom from 0. Name points by grid position, for example x 12.5, y 7.0. Read numbers from the PDF, not from this picture.

Task. Trace the outside face of the building once round, clockwise, starting at its top-left corner. Start a new wall at every change of direction of the outside face, however short: a 100 mm step, a return, a pier face, a chimney breast face, a bay face are each a wall. The outside face is the face of walls that enclose the building. Leave out what is not a wall enclosing it: free-standing posts or piers, canopies, fences, garden walls, steps and ramps, porches without walls. Each wall starts where the previous one ended; the last ends where the first started. For each wall: start and end of its outside face as grid points, what it is (wall, return, pier, step, bay, chimney), and its wall type id from stage 1.

Output. One JSON object, nothing else: {{"walls": [{{"what": "wall|return|pier|step|bay|chimney", "type": "T1", "start": [x, y], "end": [x, y]}}], "unsure": ["..."]}}

Rules. Give no lengths and no thickness. Anything you cannot see is in "unsure"."""
PROMPT_ID = "v5-card-heights"
REASK = "Your answer did not fit the required JSON shape ({why}). Answer again with one JSON object only, in the shape asked."

def h(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16] if os.path.exists(p) else None

def call(run, job, fl, step, prompt, cwd, files, resume=None):
    t0 = time.time()
    cmd = ["claude", "-p", prompt, "--model", "opus", "--tools", "Read", "--allowedTools", "Read", "--output-format", "json"]
    if resume: cmd[1:1] = ["--resume", resume]
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=1200)
        out = json.loads(r.stdout) if r.stdout.strip() else {}; code = r.returncode
    except Exception as e:
        out, code = {"error": str(e)}, -1
    rec = {"run": run, "job": job, "flavour": fl, "step": step, "prompt": PROMPT_ID, "inputs": {f: h(f) for f in files},
           "session_id": out.get("session_id"), "start": round(t0, 1), "end": round(time.time(), 1), "exit": code,
           "is_error": out.get("is_error"), "turns": out.get("num_turns"), "tools": "Read only (--tools Read)"}
    x = pdflog.pdf_read(out.get("session_id")) if out.get("session_id") else None
    rec["pdf_read"] = x and x["pdf_read"]; rec["other_tools"] = x and x["refused_or_other"]
    return out, rec

def parse(text):
    if not isinstance(text, str): return None
    m = re.search(r"\{.*\}", text, re.S)
    try: return json.loads(m.group(0)) if m else None
    except Exception: return None

def shape1(d):
    try:
        assert isinstance(d["building"], dict) and isinstance(d["unsure"], list)
        for t in d["wall_types"]: assert {"id", "thickness_mm", "source"} <= set(t)
        for h in d["heights"]: assert {"storey", "height_mm", "source"} <= set(h)
        return None
    except Exception as e: return "stage 1 shape: building, wall_types (id, thickness_mm, source), heights (storey, height_mm, source), unsure"
def shape2(d):
    try:
        assert d["walls"] and isinstance(d["unsure"], list)
        for w in d["walls"]: assert len(w["start"]) == 2 and len(w["end"]) == 2 and all(isinstance(x, (int, float)) for x in w["start"] + w["end"])
        return None
    except Exception: return "stage 2 shape: walls with start [x, y], end [x, y], what, type; unsure"

def stage(run, job, fl, step, prompt, cwd, files, shape, resume=None):
    recs, reasks = [], 0
    out, rec = call(run, job, fl, step, prompt, cwd, files, resume); d = parse(out.get("result")); why = shape(d) if d else "not JSON"
    rec["answer_ok"] = why is None; recs.append(rec)
    if why and out.get("session_id"):
        reasks = 1
        out, rec = call(run, job, fl, step + "-reask", REASK.format(why=why), cwd, files, out["session_id"])
        d = parse(out.get("result")); why = shape(d) if d else "not JSON"; rec["answer_ok"] = why is None; recs.append(rec)
    return (d if why is None else None), out.get("session_id"), recs, reasks

def one(job, fl, n):
    run = f"{job}-{fl}{n}"; cwd = f"{W}/runs/{run}"; os.makedirs(cwd, exist_ok=True)
    pdf = f"{A}/{job}/plan.pdf" if job != "F-002" else f"{S}/w186/pages/F-002.pdf"; png = f"{A}/{job}/plan_grid.png"
    card = f"{cwd}/job_card.json"; json.dump(CARDS[job], open(card, "w"), indent=1)
    if not in_scope(job):                       # W1.197: out of scope = no AI call at all, the reason recorded
        res = {"run": run, "card": CARDS[job].get("outside_walls"), "stage1": None, "stage2": None, "reasks": 0,
               "not_in_scope": f"outside_walls {CARDS[job].get('outside_walls')}, {CARDS[job].get('outside_walls_scope')}: no AI call"}
        json.dump(res, open(f"{cwd}/result.json", "w"), indent=1)
        with open(TRACE, "a") as f: f.write(json.dumps({"run": run, "job": job, "step": "none", "not_in_scope": res["not_in_scope"]}) + "\n")
        return run, False, False, 0
    sec = f"{SEC}/{job}/section.pdf"
    p1 = CARD_LINE.format(card=card) + P1.format(pdf=pdf, kind=KIND[job], kinds=KINDS_TXT, sec=sec)
    d1, sid, recs, re1 = stage(run, job, fl, "stage1", p1, cwd, [card, pdf, sec], shape1)
    res = {"run": run, "stage1": d1, "reasks": re1, "card": CARDS[job].get("outside_walls")}
    if d1: json.dump(d1, open(f"{cwd}/building.json", "w"), indent=1)
    if d1:
        if fl == "S":
            first = f"building.json ({cwd}/building.json): what stage 1 found (building, wall types)."
            p2 = P2.format(first=first, pdf=pdf, kind=KIND[job], png=png)
            d2, _, r2, re2 = stage(run, job, fl, "stage2", p2, cwd, [pdf, png, f"{cwd}/building.json"], shape2)
        else:
            p2 = P2.format(first="You described the building in stage 1 above.", pdf=pdf, kind=KIND[job], png=png)
            d2, _, r2, re2 = stage(run, job, fl, "stage2", p2, cwd, [pdf, png], shape2, resume=sid)
        recs += r2; res["reasks"] += re2; res["stage2"] = d2
        if d2: json.dump(d2, open(f"{cwd}/walls.json", "w"), indent=1)
    for r in recs: r["answer_file"] = cwd
    with open(TRACE, "a") as f:
        for r in recs: f.write(json.dumps(r) + "\n")
    json.dump(res, open(f"{cwd}/result.json", "w"), indent=1)
    return run, bool(d1), bool(res.get("stage2")), res["reasks"]

if __name__ == "__main__":
    jobs = sys.argv[2:]; par = int(sys.argv[1])
    tasks = [(j, fl, n) for j in jobs for fl in ("S",) for n in range(1, int(os.environ.get("W206_N", "2")) + 1)]
    if "F-002" in jobs: tasks = [t for t in tasks if not (t[0] == "F-002" and t[1] == "C")]   # stage 1 only: one flavour
    t0 = time.time()
    with ThreadPoolExecutor(par) as ex:
        for r in ex.map(lambda t: one(*t), tasks): print(r, flush=True)
    print("wall time s", round(time.time() - t0))
