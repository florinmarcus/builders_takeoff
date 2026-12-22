"""Fix 1: extend a job's grid crop (grid metres of the W1.191 picture, same origin unless it must move), same dpi.

A record of the first session only: it ignores W1206_S, hard-codes that session's scratchpad and reads a w190a
folder that no script here creates. It cannot rebuild inputs elsewhere as it stands (see README, "Rerun"; rebuild_inputs.py does that job)."""
import json, shutil, sys, os
sys.path.insert(0, "/tmp/claude-0/s/488757438815/scratchpad/w187")
import proto, pymupdf
S = "/tmp/claude-0/s/488757438815/scratchpad"; I = f"{S}/w193/inputs"
NEW = {"F-007": (0, 0, 18, 17.5), "F-008": (0, 4 - 4, 35, 26.5), "B-004": (0, 0, 48, 21)}   # x0, y0, x1, y1 in old grid metres
os.makedirs(I, exist_ok=True)
for job in "F-005 F-007 F-008 F-009 F-011 F-012 F-013 B-002 B-004".split():
    os.makedirs(f"{I}/{job}", exist_ok=True)
    shutil.copy(f"{S}/w190a/{job}/plan.pdf", f"{I}/{job}/plan.pdf")
    if job not in NEW:
        shutil.copy(f"{S}/w190a/{job}/plan_grid.png", f"{I}/{job}/plan_grid.png")
        shutil.copy(f"{S}/w190a/{job}/grid.json", f"{I}/{job}/grid.json"); shutil.copy(f"{S}/w190a/{job}/grid.json", f"{I}/{job}_grid.json")
        continue
    G = json.load(open(f"{S}/w190a/{job}/grid.json")); f = 72 / G["dpi"] * G["px_m"]; c = G["clip"]
    gx0, gy0, gx1, gy1 = NEW[job]
    pg = pymupdf.open(proto.pdf(job))[0]
    pr = pg.rect
    r = pymupdf.Rect(c[0] + gx0 * f, c[1] + gy0 * f, min(pr.x1, c[0] + gx1 * f), min(pr.y1, c[1] + gy1 * f))
    proto.OUT = I
    print(job, proto._draw(job, pg, r, G["dpi"]), "old size", G["size"])
    shutil.move(f"{I}/{job}_grid.png", f"{I}/{job}/plan_grid.png"); shutil.copy(f"{I}/{job}_grid.json", f"{I}/{job}/grid.json")
