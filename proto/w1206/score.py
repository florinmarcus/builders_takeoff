"""W1.206 scorer: our outline (proto3 on the w193 inputs) + stage-1 heights and thickness, against the v6 key lines."""
import glob, json, math, sys
S = "/tmp/claude-0/s/488757438815/scratchpad"; W = f"{S}/w206"
sys.path.insert(0, f"{S}/w193"); sys.path.insert(0, f"{S}/w187"); sys.path.insert(0, f"{S}/w190a")
import proto3, evaluate as E
proto3.OUT = f"{S}/w193/inputs"
def band(o, k):
    if o is None: return "not found"
    e = abs(o - k) / k
    return "within 10%" if e <= .10 else "within 25%" if e <= .25 else "within 50%" if e <= .50 else ">50%"
# key line id -> (what of ours, label)
MAP = {
 "F-007": [("TR10", "centre", None), (["X8", "X9"], "gross", "facings brick+render"), ("X17", None, "below DPC: no height measured")],
 "F-008": [(["X8", "X9", "X10"], "gross", "facings brick+render+planted (B1+B2)"), ("X7", None, "inner-leaf part only")],
 "F-009": [("X11", "gross", "blockwork"), ("X15", "gross", "render finish")],
 "F-012": [("X16", "gross", "cavity masonry"), ("TR29.B1.gf", "centre", None), ("X17", "outer", "cavity tray vs outer girth"),
           ("TR10.B1.gf", "outer", "cavity barrier = wall heads + opening perimeters; convention differs"), ("X34", None, "below DPC")],
 "F-013": [("X40", "gross", "blockwork, both leaves?"), ("X49", "gross", "render"), ("X43", "gross", "cavity insulation"),
           ("TR81", "gross", "wall ties (net of openings)"), ("X64", None, "below DPC")],
}
OPEN = {"F-009": ["TR30"], "F-012": ["TR84.B1.gf", "TR84.B1.ff", "TR84.B1.sf"], "F-013": ["TR88"]}
rows = {}
for f in sorted(glob.glob(f"{W}/run/runs/*/result.json")):
    r = json.load(open(f)); job, fn = r["run"].rsplit("-", 1); s1 = r.get("stage1") or {}; s2 = r.get("stage2")
    x = {"run": fn}
    if s2:
        w = s2["walls"]; m = proto3.measure(job, w)
        gaps = [math.dist(w[i]["end"], w[(i + 1) % len(w)]["start"]) for i in range(len(w))]
        printed = [t["thickness_mm"] for t in s1.get("wall_types", []) if t.get("thickness_mm") and not t.get("judgement")]
        anyt = [t["thickness_mm"] for t in s1.get("wall_types", []) if t.get("thickness_mm")]
        t = (printed or anyt or [None])[0]; t = t / 1000 if t else m["thickness_m"]
        H = [h for h in s1.get("heights", []) if isinstance(h.get("height_mm"), (int, float))]
        hs_naive = sum(h["height_mm"] for h in H) / 1000
        seen, main = set(), []                       # main stack: the first row per storey level (ground, first, second...)
        for h in H:
            lv = next((k for k in ("ground", "first", "second", "third", "fourth") if k in h["storey"].lower()), h["storey"])
            if lv not in seen: seen.add(lv); main.append(h)
        hs = sum(h["height_mm"] for h in main) / 1000
        L = m["total_m"]
        x.update(walls=len(w), not_measured=m["not_measured"], max_gap=round(max(gaps), 2), outer=L, ai_sum=round(sum(math.dist(a["start"], a["end"]) for a in w), 2),
                 t=t, t_src="printed" if printed else ("judgement" if anyt else "code"), heights=[(h["storey"], h["height_mm"], h.get("source"), h.get("judgement")) for h in H],
                 height_total=hs, height_naive_sum=hs_naive, gross_naive=round(L * hs_naive, 1), centre=round(L - 4 * t, 2) if t else None, gross=round(L * hs, 1))
        if job == "F-009": x["f009"] = E.f009(m["segs"])
    rows.setdefault(job, []).append(x)
out = {}
for job, rs in rows.items():
    key = {l["id"]: l for l in json.load(open(f"{W}/key-{job}.json"))["lines"]}
    opening = sum(key[i]["quantity"] for i in OPEN.get(job, []) if i in key)
    print(f"\n=== {job}  (key window area for diagnostic: {opening or 'none'})")
    for r in rs: print("  run", r["run"], {k: r.get(k) for k in ("walls", "not_measured", "max_gap", "outer", "ai_sum", "t", "t_src", "heights", "height_total", "height_naive_sum", "centre", "gross", "gross_naive", "f009")})
    lines = []
    for ids, what, note in MAP[job]:
        ids = ids if isinstance(ids, list) else [ids]; kq = sum(key[i]["quantity"] for i in ids); unit = key[ids[0]]["unit"]
        nodes = "+".join(key[i]["node"] for i in ids)
        ours = [r.get(what) if what else None for r in rs]
        bands = [band(o, kq) if what else "not measured" for o in ours]
        diag = [band(o - opening, kq) if (what == "gross" and opening and o) else "" for o in ours]
        noise = round(100 * abs(ours[0] - ours[1]) / ((ours[0] + ours[1]) / 2), 1) if what and len(ours) == 2 and all(ours) else None
        row = dict(ids=ids, node=nodes, unit=unit, key=round(kq, 3), ours=ours, bands=bands, diag_gross_less_windows=diag, noise_pct=noise, note=note)
        lines.append(row); print("  ", row)
    out[job] = {"runs": rs, "lines": lines, "opening_area": opening}
json.dump(out, open(f"{W}/scores.json", "w"), indent=1)
