"""W1.210 (scratch): the one new reading, outside-wall openings. Walls, parts and heights are held fixed (the W1.209
replay's saved files); one AI call per job-run finds the windows and outside doors on the elevations and names the
fixed wall each sits in (prompt_openings_v1.txt). Nothing is measured here: replay4.py does that in plain code.

Needs, outside git (firm file names stay there): W1210_CFG, a JSON file
    {"<job>": {"sheets": [{"file": "<elevation pdf>", "page": 1, "scale": 100}], "schedules": ["<pdf>", ...]}}
with paths under the fetched drawings (S3 takeoff/drawings/<job>/); the scale is the one printed on the sheet.
Reads W206_REPLAY/runs/<run>/{walls.json, parts.json, plan_walls.png} (the fixed walls, numbered) and the plan under
W1206_S. Writes under W206_OUT: elev/<job>/ (each sheet as E<n>.pdf, grid pictures E<n>_t<k>.png, E<n>.json; schedules
S<n>.pdf), runs/<run>/{openings.json, result.json}, trace.jsonl.

    W1206_S=<root> W1210_CFG=<cfg.json> W206_REPLAY=<root>/w206/run3 W206_OUT=<new folder> \
        python proto/w1206/openfind.py 4 F-007 F-008 F-009 F-012 F-013
"""
import json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import prog, pdflog

REPLAY = os.environ["W206_REPLAY"]; CFG = json.load(open(os.environ["W1210_CFG"]))
P = open(f"{HERE}/prompt_openings_v1.txt").read(); prog.PROMPT_ID = "openings-v1 (walls, parts, heights fixed: W1.209 replay)"
TILE, LAPPX, PX_M = 2000, 250, float(os.environ.get("W1210_PX_M", 43.3))  # picture size limit, overlap of two pictures, pixels per metre aimed at (W1.226: raised where a sheet is drawn at 1:50)


def call(run, job, fl, step, prompt, cwd, files, resume=None):
    """prog.call with a longer limit: a block of flats has many openings."""
    t0 = time.time()
    cmd = ["claude", "-p", prompt, "--model", "opus", "--tools", "Read", "--allowedTools", "Read", "--output-format", "json"]
    if resume: cmd[1:1] = ["--resume", resume]
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=3600)
        out = json.loads(r.stdout) if r.stdout.strip() else {}; code = r.returncode
    except Exception as e:
        out, code = {"error": str(e)}, -1
    rec = {"run": run, "job": job, "flavour": fl, "step": step, "prompt": prog.PROMPT_ID, "inputs": {f: prog.h(f) for f in files},
           "session_id": out.get("session_id"), "start": round(t0, 1), "end": round(time.time(), 1), "exit": code,
           "is_error": out.get("is_error"), "turns": out.get("num_turns"), "tools": "Read only (--tools Read)"}
    x = pdflog.pdf_read(out.get("session_id")) if out.get("session_id") else None
    rec["pdf_read"] = x and x["pdf_read"]; rec["other_tools"] = x and x["refused_or_other"]
    with open(f"{cwd}/raw_{step}.txt", "w") as f: f.write(str(out.get("result") or out))     # the answer as given, kept beside the run
    return out, rec
prog.call = call


def sheet_pictures(job):
    """Each elevation sheet as a one-page PDF and as grid pictures. Grid metres = displayed page points / 72 * 25.4
    * scale / 1000 from the page's top-left corner; E<n>.json keeps what replay4.py needs to go back."""
    import pymupdf
    from PIL import Image, ImageDraw, ImageFont
    d = f"{prog.W}/elev/{job}"; os.makedirs(d, exist_ok=True); out = []
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
    for n, s in enumerate(CFG[job]["sheets"], 1):
        src = pymupdf.open(s["file"]); one = pymupdf.open(); one.insert_pdf(src, from_page=s["page"] - 1, to_page=s["page"] - 1)
        one.save(f"{d}/E{n}.pdf"); pg = pymupdf.open(f"{d}/E{n}.pdf")[0]
        m_pt = 25.4 / 72 * s["scale"] / 1000                 # metres per displayed point
        dpi = round(PX_M * 72 * m_pt); px_m = dpi / 72 / m_pt
        pm = pg.get_pixmap(dpi=dpi); im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples).convert("RGBA")
        ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(ov); W, H = im.size
        for i in range(int(W / px_m) + 1):
            x = i * px_m; b = i % 5 == 0; dr.line([(x, 0), (x, H)], fill=(0, 120, 255, 150 if b else 60), width=2 if b else 1)
        for j in range(int(H / px_m) + 1):
            y = j * px_m; b = j % 5 == 0; dr.line([(0, y), (W, y)], fill=(0, 120, 255, 150 if b else 60), width=2 if b else 1)
        im = Image.alpha_composite(im, ov).convert("RGB")
        def cuts(L):
            if L <= TILE: return [0]
            k = -(-(L - LAPPX) // (TILE - LAPPX)); step = (L - TILE) / (k - 1)
            return [round(i * step) for i in range(k)]
        tiles = []
        for ty in cuts(H):
            for tx in cuts(W):
                t = im.crop((tx, ty, min(W, tx + TILE), min(H, ty + TILE))); dt = ImageDraw.Draw(t); w, h = t.size
                for i in range(int(tx / px_m), int((tx + w) / px_m) + 1):
                    x = i * px_m - tx
                    if 0 <= x < w - 20:
                        for y in (2, h - 18): dt.text((x + 2, y), str(i), fill=(0, 70, 210), font=font)
                for j in range(int(ty / px_m), int((ty + h) / px_m) + 1):
                    y = j * px_m - ty
                    if 0 <= y < h - 16:
                        for x in (2, w - 30): dt.text((x, y + 1), str(j), fill=(0, 70, 210), font=font)
                f = f"{d}/E{n}_t{len(tiles) + 1}.png"; t.save(f)
                tiles.append({"file": f, "x_m": [round(tx / px_m, 1), round((tx + w) / px_m, 1)], "y_m": [round(ty / px_m, 1), round((ty + h) / px_m, 1)]})
        json.dump({"id": f"E{n}", "scale": s["scale"], "dpi": dpi, "px_m": px_m, "m_per_pt": m_pt, "tiles": tiles}, open(f"{d}/E{n}.json", "w"), indent=1)
        out.append({"id": f"E{n}", "pdf": f"{d}/E{n}.pdf", "scale": s["scale"], "tiles": tiles})
    sch = []
    for n, f in enumerate(CFG[job].get("schedules", []), 1):
        shutil.copy(f, f"{d}/S{n}.pdf"); sch.append({"id": f"S{n}", "pdf": f"{d}/S{n}.pdf"})
    return out, sch


def one(job, n, sheets, sch):
    run = f"{job}-S{n}"; cwd = f"{prog.W}/runs/{run}"; os.makedirs(cwd, exist_ok=True)
    for f in ("walls.json", "parts.json", "plan_walls.png"): shutil.copy(f"{REPLAY}/runs/{run}/{f}", f"{cwd}/{f}")
    nw = len(json.load(open(f"{cwd}/walls.json"))["walls"]); pdf = f"{prog.A}/{job}/plan.pdf"
    ids = {s["id"] for s in sheets}; files = {s["id"] for s in sheets} | {s["id"] for s in sch} | {"plan"}   # a schedule can be on the plan sheet
    st = "\n".join(f"- sheet {s['id']} (scale 1:{s['scale']}): {s['pdf']}; pictures: " +
                   "; ".join(f"{t['file']} (x {t['x_m'][0]} to {t['x_m'][1]}, y {t['y_m'][0]} to {t['y_m'][1]})" for t in s["tiles"]) for s in sheets)
    sc = ("\nSchedules (window and door sizes as printed):\n" + "\n".join(f"- {s['id']}: {s['pdf']}" for s in sch)) if sch else ""

    def shape(d):
        try:
            assert isinstance(d["openings"], list) and isinstance(d["unsure"], list) and isinstance(d.get("left_out", []), list)
            seen = set()
            for o in d["openings"]:
                assert o["id"] not in seen and o["kind"] in ("window", "door"); seen.add(o["id"])
                assert o["wall"] is None or (isinstance(o["wall"], int) and 1 <= o["wall"] <= nw)
                assert o["sheet"] in ids and len(o["box"]) == 4 and all(isinstance(x, (int, float)) for x in o["box"])
                assert isinstance(o["ground_y"], (int, float)) and (o["wall"] is None or isinstance(o["along_m"], (int, float)))
                assert all(o.get(k) is None or isinstance(o[k], (int, float)) for k in ("width_mm", "height_mm"))
                p = o.get("printed")
                assert p is None or (p["file"] in files and all(isinstance(p[k], (int, float)) for k in ("width_mm", "height_mm")))
            return None
        except Exception:
            return (f"openings: each with a unique id, kind window or door, wall (1 to {nw}, or null), along_m, sheet (one of {sorted(ids)}), "
                    "box [x0, y0, x1, y1], ground_y, width_mm, height_mm, printed (null, or file, width_mm, height_mm, text); left_out; unsure")
    p = P.format(walls=f"{cwd}/walls.json", png=f"{cwd}/plan_walls.png", pdf=pdf, parts=f"{cwd}/parts.json", sheets=st, schedules=sc)
    ins = [pdf, f"{cwd}/plan_walls.png", f"{cwd}/walls.json", f"{cwd}/parts.json"] + [s["pdf"] for s in sheets + sch] + [t["file"] for s in sheets for t in s["tiles"]]
    d, _, recs, reasks = prog.stage(run, job, "S", "openings", p, cwd, ins, shape)
    for r in recs: r["answer_file"] = cwd
    with open(prog.TRACE, "a") as f:
        for r in recs: f.write(json.dumps(r) + "\n")
    if d: json.dump(d, open(f"{cwd}/openings.json", "w"), indent=1)
    json.dump({"run": run, "ok": bool(d), "reasks": reasks, "openings": d and len(d["openings"])}, open(f"{cwd}/result.json", "w"), indent=1)
    return run, bool(d), reasks, d and len(d["openings"])


if __name__ == "__main__":
    assert "W206_OUT" in os.environ, "set W206_OUT to a new run folder"
    os.makedirs(prog.W, exist_ok=True)
    pics = {j: sheet_pictures(j) for j in sys.argv[2:]}
    if os.environ.get("W1210_PICTURES_ONLY"): sys.exit(0)
    tasks = [(j, n) for j in sys.argv[2:] for n in (1, 2)]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(int(sys.argv[1])) as ex:
        for r in ex.map(lambda t: one(t[0], t[1], *pics[t[0]]), tasks): print(r, flush=True)
