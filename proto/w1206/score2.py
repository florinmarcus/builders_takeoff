"""W1.206 step 2 scorer (scratch): score.py's table with one change: the gross wall area comes from the BIM model
(bim_add2.json: every wall's own height) and the old figure (the whole outline x the main part's heights) is kept
beside it as `gross_one_height`, so each line shows its change. Centre line and outer girth: as score.py (code
measure), with the BIM model's own figures printed beside them. Keys: {S}/w206/key-<job>.json, exported once from
the calibrated take-offs through evals.expected_set.require (README, "Answer keys").

    W1206_S=<root> W206_OUT=<root>/w206/run2 python proto/w1206/score2.py
"""
import glob, json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
import heights as H, proto3
S = os.environ.get("W1206_S", "/tmp/claude-0/s/488757438815/scratchpad"); W = os.environ.get("W206_OUT", f"{S}/w206/run2")
proto3.S = S; proto3.OUT = f"{S}/w193/inputs"
def band(o, k):
    if o is None: return "not found"
    e = abs(o - k) / k
    return "within 10%" if e <= .10 else "within 25%" if e <= .25 else "within 50%" if e <= .50 else ">50%"
MAP = {   # as score.py: key line id -> (what of ours, note)
 "F-007": [("TR10", "centre", None), (["X8", "X9"], "gross", "facings brick+render"), ("X17", None, "below DPC: no height measured")],
 "F-008": [(["X8", "X9", "X10"], "gross", "facings brick+render+planted (B1+B2)"), ("X7", None, "inner-leaf part only")],
 "F-009": [("X11", "gross", "blockwork"), ("X15", "gross", "render finish")],
 "F-012": [("X16", "gross", "cavity masonry"), ("TR29.B1.gf", "centre", None), ("X17", "outer", "cavity tray vs outer girth"),
           ("TR10.B1.gf", "outer", "cavity barrier = wall heads + opening perimeters; convention differs"), ("X34", None, "below DPC")],
 "F-013": [("X40", "gross", "blockwork, both leaves?"), ("X49", "gross", "render"), ("X43", "gross", "cavity insulation"),
           ("TR81", "gross", "wall ties (net of openings)"), ("X64", None, "below DPC")],
}
BIM = json.load(open(f"{W}/bim_add2.json"))
rows = {}
for f in sorted(glob.glob(f"{W}/runs/*/result.json")):
    r = json.load(open(f)); job, fn = r["run"].rsplit("-", 1); s1 = r.get("stage1") or {}; s2 = r.get("stage2"); b = BIM.get(r["run"]) or {}
    x = {"run": fn}
    if s2:
        m = proto3.measure(job, s2["walls"]); L = m["total_m"]; t = b.get("t")
        main = H.main_part(s1.get("parts", [])); ph = H.part_height(main) if main else None
        x.update(walls=len(s2["walls"]), not_measured=m["not_measured"], outer=L, t=t, centre=round(L - 4 * t, 2) if t else None,
                 gross=b.get("gross_from_model"), gross_basis=b.get("gross_basis"), gross_by_part=b.get("gross_by_part"),
                 walls_without_area=b.get("walls_without_area"), gross_one_height=round(L * ph[0], 1) if ph else None,
                 bim_closed=b.get("closed"), bim_centre=b.get("centre_from_model"), bim_girth=b.get("girth_from_model"),
                 bim_refused=b.get("refused"), storeys=b.get("storeys"), questions=b.get("questions"))
    rows.setdefault(job, []).append(x)
out = {}
for job, rs in rows.items():
    key = {l["id"]: l for l in json.load(open(f"{S}/w206/key-{job}.json"))["lines"]}
    print(f"\n=== {job}")
    for r in rs: print("  run", r)
    lines = []
    for ids, what, note in MAP[job]:
        ids = ids if isinstance(ids, list) else [ids]; kq = sum(key[i]["quantity"] for i in ids)
        ours = [r.get(what) if what else None for r in rs]
        row = dict(ids=ids, unit=key[ids[0]]["unit"], key=round(kq, 3), ours=ours,
                   bands=[band(o, kq) if what else "not measured" for o in ours], note=note)
        if what == "gross":
            before = [r.get("gross_one_height") for r in rs]
            row.update(before=before, bands_before=[band(o, kq) for o in before], basis=[r.get("gross_basis") for r in rs])
        if what and len(ours) == 2 and all(ours): row["noise_pct"] = round(100 * abs(ours[0] - ours[1]) / ((ours[0] + ours[1]) / 2), 1)
        lines.append(row); print("  ", row)
    out[job] = {"runs": rs, "lines": lines}
json.dump(out, open(f"{W}/scores2.json", "w"), indent=1)
