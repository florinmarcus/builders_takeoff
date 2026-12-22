"""W1.209 (scratch): rebuild the first runs' inputs under a scratch root, from files fetched from S3 by hand.

The first runs saved their results in S3 but not their inputs. This script makes them again, and checks each grid
picture against the hash in the first run's trace, so a rerun changes only what it means to change.

Fetch first (read only; README, "Second run"), into a folder D outside the repo:
    D/jobs.json            S3 takeoff/bt-cloud/real-run-w1.168/jobs.json (job: the plan PDF and its page)
    D/cards.json           S3 takeoff/bt-cloud/job-cards/cards.json
    D/drawings/<job>/      S3 takeoff/drawings/<job>/
    D/first/               S3 takeoff/bt-cloud/proto-w1.206/ (run/trace.jsonl is read here)
Then:  W1206_S=<root> uv run --group bim --with pillow python proto/w1206/rebuild_inputs.py D F-007 F-008 ...

Writes <root>/w186/pages/<job>.pdf (the plan page alone), <root>/w193/inputs/<job>/{plan.pdf, plan_grid.png,
grid.json}, <root>/w193/inputs/<job>_grid.json, <root>/w206/inputs/<job>/section.pdf, <root>/w194/cards.json.
The answer keys (<root>/w206/key-<job>.json) are a separate step (README, "Answer keys").
"""
import glob, hashlib, json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
assert "W1206_S" in os.environ, "set W1206_S to the scratch root"
import pymupdf, proto3

S = os.environ["W1206_S"]; I = f"{S}/w193/inputs"
# The crop of each job's grid picture, in metres of proto3.render's own picture (x0, y0, x1, y1); None: the render
# as it is. These are the first session's crops (proto3.CROPS, then recrop.py's NEW) as one box. F-009 is not here:
# its crop is the committed grid.json (page points).
CROP = {"F-007": (0, 0, 18, 17.5), "F-008": (0, 4, 35, 30.5), "F-012": None, "F-013": (3, 0, 36, 28)}


def h(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def first_hashes(d):
    """From the first run's trace: job -> {file name: hash} for plan_grid.png and section.pdf."""
    out = {}
    for line in open(f"{d}/first/run/trace.jsonl"):
        r = json.loads(line)
        for p, x in (r.get("inputs") or {}).items():
            out.setdefault(r["job"], {})[os.path.basename(p)] = x
    return out


def main(d, jobs):
    names = json.load(open(f"{d}/jobs.json")); names = names.get("jobs", names); want = first_hashes(d)
    for x in (f"{S}/w186/pages", f"{S}/w188", f"{S}/w194", I): os.makedirs(x, exist_ok=True)
    shutil.copy(f"{d}/cards.json", f"{S}/w194/cards.json")
    proto3.OUT = f"{S}/w188"
    for job in jobs:
        v = names[job]; src = pymupdf.open(f"{d}/drawings/{job}/" + os.path.basename(v["pdf"]))
        one = pymupdf.open(); one.insert_pdf(src, from_page=v["page"] - 1, to_page=v["page"] - 1); one.save(proto3.pdf(job))
        pg = pymupdf.open(proto3.pdf(job))[0]
        if job == "F-009":
            g = json.load(open(f"{HERE}/grid.json")); r = pymupdf.Rect(*g["clip_displayed_pt"]); dpi = g["dpi"]
        else:
            proto3.render(job); g = json.load(open(f"{proto3.OUT}/{job}_grid.json")); c = g["clip"]; dpi = g["dpi"]
            if CROP[job] is None: r = pymupdf.Rect(*c)
            else:
                f = 72 / dpi * g["px_m"]; x0, y0, x1, y1 = CROP[job]
                r = pymupdf.Rect(c[0] + x0 * f, c[1] + y0 * f, min(pg.rect.x1, c[0] + x1 * f), min(pg.rect.y1, c[1] + y1 * f))
        proto3._draw(job, pg, r, dpi)
        os.makedirs(f"{I}/{job}", exist_ok=True); os.makedirs(f"{S}/w206/inputs/{job}", exist_ok=True)
        shutil.copy(f"{proto3.OUT}/{job}_grid.png", f"{I}/{job}/plan_grid.png")
        for to in (f"{I}/{job}/grid.json", f"{I}/{job}_grid.json"): shutil.copy(f"{proto3.OUT}/{job}_grid.json", to)
        shutil.copy(proto3.pdf(job), f"{I}/{job}/plan.pdf")       # the plan page alone: not the first run's bytes
        w = want.get(job, {}); sec = [p for p in glob.glob(f"{d}/drawings/{job}/*") if h(p) == w.get("section.pdf")]
        if sec: shutil.copy(sec[0], f"{S}/w206/inputs/{job}/section.pdf")
        print(job, "grid picture", "same as the first run" if h(f"{I}/{job}/plan_grid.png") == w.get("plan_grid.png") else "DIFFERS from the first run",
              "| section", "found by hash" if sec else "NOT FOUND: put it there by hand", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
