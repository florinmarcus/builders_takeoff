"""W1.215 (scratch): the one new reading, the height of the outside wall of every part, storey by storey, with every
elevation and every section of the job in view (prompt_heights_v1.txt). One AI call per job-run. The walls, the
parts (ids, names), the wall-to-part links and the openings are the saved readings; nothing is measured here:
replay6.py checks the printed numbers (levels.py) and runs the plain code downstream.

Needs, outside git (firm file names stay there): W1215_CFG, a JSON file
    {"<job>": {"sheets": [{"file": "<pdf>", "page": 1, "kind": "elevation" | "section", "true_scale": 50}]}}
with paths under the fetched drawings (S3 takeoff/drawings/<job>/); `true_scale` only where the PDF is drawn at
another scale than the sheet says (W1.210's scale check). Reads W206_REPLAY/runs/<run>/{parts.json, plan_walls.png}
and the plan under W1206_S. Writes under W1215_OUT: sheets/<job>/ (each sheet as X<n>.pdf, its text X<n>.txt, larger
pictures X<n>_t<k>.png, sheets.json), runs/<run>/{heights.json, result.json}, trace.jsonl.

    W1206_S=<root> W206_REPLAY=<root>/w206/run3 W1215_CFG=<cfg.json> W1215_OUT=<new folder> \
        python proto/w1206/heightfind.py 4 F-007 F-008 F-009 F-012 F-013
"""
import json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ["W206_OUT"] = os.environ["W1215_OUT"]
import prog, pdflog

REPLAY = os.environ["W206_REPLAY"]; CFG = json.load(open(os.environ["W1215_CFG"]))
P = open(f"{HERE}/prompt_heights_v1.txt").read()
DPI, TILE, LAP = 150, 2000, 250            # larger pictures: small level text must be readable
READS = ("printed dimension", "printed levels", "scaled", "not shown")


def call(run, job, fl, step, prompt, cwd, files, resume=None):
    """prog.call with a longer limit (many sheets to look at); the answer as given is kept beside the run."""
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
    with open(f"{cwd}/raw_{step}.txt", "w") as f: f.write(str(out.get("result") or out))
    return out, rec
prog.call = call


def sheet_files(job):
    """Each sheet as a one-page PDF, its own text, and larger pictures cut from it."""
    import pymupdf
    from PIL import Image
    d = f"{prog.W}/sheets/{job}"; os.makedirs(d, exist_ok=True); out = []
    for n, s in enumerate(CFG[job]["sheets"], 1):
        sid = f"X{n}"; src = pymupdf.open(s["file"]); one = pymupdf.open(); one.insert_pdf(src, from_page=s["page"] - 1, to_page=s["page"] - 1)
        one.save(f"{d}/{sid}.pdf"); pg = pymupdf.open(f"{d}/{sid}.pdf")[0]
        text = pg.get_text(); open(f"{d}/{sid}.txt", "w").write(text)
        pm = pg.get_pixmap(dpi=DPI); im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples); W, H = im.size
        def cuts(L):
            if L <= TILE: return [0]
            k = -(-(L - LAP) // (TILE - LAP)); step = (L - TILE) / (k - 1)
            return [round(i * step) for i in range(k)]
        tiles = []
        for ty in cuts(H):
            for tx in cuts(W):
                f = f"{d}/{sid}_t{len(tiles) + 1}.png"; im.crop((tx, ty, min(W, tx + TILE), min(H, ty + TILE))).save(f); tiles.append(f)
        out.append(dict(id=sid, kind=s["kind"], pdf=f"{d}/{sid}.pdf", tiles=tiles, has_text=len(text.strip()) >= 20, true_scale=s.get("true_scale")))
    json.dump(out, open(f"{d}/sheets.json", "w"), indent=1)
    return out


def one(job, n, sheets):
    run = f"{job}-S{n}"; cwd = f"{prog.W}/runs/{run}"; os.makedirs(cwd, exist_ok=True)
    saved = json.load(open(f"{REPLAY}/runs/{run}/parts.json"))["parts"]
    parts = [{k: p.get(k) for k in ("id", "name", "where")} for p in saved]          # no earlier height or storey count
    json.dump({"parts": parts}, open(f"{cwd}/parts.json", "w"), indent=1)
    shutil.copy(f"{REPLAY}/runs/{run}/plan_walls.png", f"{cwd}/plan_walls.png")
    pdf = f"{prog.A}/{job}/plan.pdf"; ids = [p["id"] for p in parts]; sids = {s["id"] for s in sheets}
    st = "\n".join(f"- sheet {s['id']} ({s['kind']}): {s['pdf']}" +
                   ("" if s["has_text"] else " (no real text in this PDF: read the numbers in the pictures)") +
                   (f" (this PDF is drawn at 1:{s['true_scale']}, whatever scale the sheet says)" if s.get("true_scale") else "") +
                   "; pictures: " + "; ".join(s["tiles"]) for s in sheets)

    def shape(d):
        try:
            assert isinstance(d["unsure"], list) and isinstance(d.get("new_parts", []), list)
            assert sorted(p["id"] for p in d["parts"]) == sorted(ids)
            for p in d["parts"]:
                for h in p["heights"]:
                    assert isinstance(h["storey"], str) and h["read"] in READS
                    assert h["height_mm"] is None or isinstance(h["height_mm"], (int, float))
                    assert (h["height_mm"] is None) == (h["read"] == "not shown")
                    pr = h.get("printed")
                    if h["read"] in READS[:2]:
                        assert pr["sheet"] in sids and pr["texts"] and all(isinstance(t, str) for t in pr["texts"])
                    else:
                        assert pr is None
            return None
        except Exception:
            return (f"parts: each id of {ids} once, each with heights (storey, floor_level_mm, height_mm or null, to, read one of {list(READS)}, "
                    f"printed null or sheet (one of {sorted(sids)}) and texts (strings), note); new_parts; unsure")
    prog.PROMPT_ID = "heights-v1 (walls, parts, wall-to-part links, openings fixed)"
    p = P.format(parts=f"{cwd}/parts.json", png=f"{cwd}/plan_walls.png", pdf=pdf, sheets=st)
    ins = [pdf, f"{cwd}/plan_walls.png", f"{cwd}/parts.json"] + [s["pdf"] for s in sheets] + [t for s in sheets for t in s["tiles"]]
    d, _, recs, reasks = prog.stage(run, job, "S", "heights", p, cwd, ins, shape)
    for r in recs: r["answer_file"] = cwd
    with open(prog.TRACE, "a") as f:
        for r in recs: f.write(json.dumps(r) + "\n")
    if d: json.dump(d, open(f"{cwd}/heights.json", "w"), indent=1)
    json.dump({"run": run, "ok": bool(d), "reasks": reasks}, open(f"{cwd}/result.json", "w"), indent=1)
    return run, bool(d), reasks


if __name__ == "__main__":
    os.makedirs(prog.W, exist_ok=True)
    files = {j: sheet_files(j) for j in sys.argv[2:]}
    if os.environ.get("W1215_SHEETS_ONLY"): sys.exit(0)
    tasks = [(j, n) for j in sys.argv[2:] for n in (1, 2)]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(int(sys.argv[1])) as ex:
        for r in ex.map(lambda t: one(t[0], t[1], files[t[0]]), tasks): print(r, flush=True)
