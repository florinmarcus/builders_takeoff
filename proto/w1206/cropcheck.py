import json, glob
S = "/tmp/claude-0/s/488757438815/scratchpad"
for job in "F-005 F-007 F-008 F-009 F-011 F-012 F-013 B-002 B-004".split():
    G = json.load(open(f"{S}/w190a/{job}/grid.json")); Wm, Hm = G["size"][0] / G["px_m"], G["size"][1] / G["px_m"]
    best = None
    for f in glob.glob(f"{S}/w191/runs/{job}-S*/walls.json"):
        w = json.load(open(f))["walls"]; P = [p for x in w for p in (x["start"], x["end"])]
        b = (min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P))
        a = (b[2] - b[0]) * (b[3] - b[1])
        if best is None or a > best[0]: best = (a, b, f.split("/")[-2])
    _, b, run = best
    cut = [s for s, ok in (("left", b[0] - 1 >= 0), ("top", b[1] - 1 >= 0), ("right", b[2] + 1 <= Wm), ("bottom", b[3] + 1 <= Hm)) if not ok]
    print(job, f"image {Wm:.1f} x {Hm:.1f} m", "best", run, "box", [round(x, 2) for x in b], "CUT" if cut else "ok", cut)
