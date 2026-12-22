"""W1.209 step 2 (scratch): the height-per-part idea alone. The walls are the first run's saved traces, measured by
the same code (same lengths, same thickness); the parts and their storey heights are the second run's stage 1
reading; the wall-to-part link is wallpart.py's answer. Each part goes into its own BIM model
(heights.to_part_models); areas are summed over the parts. Then the 13 lines are scored, three columns: the first
run (one height), the second run, this replay. No AI call here.

    W1206_S=<root> W206_FIRST_SCORES=<first run's scores.json> W206_PARTS=<root>/w206/run2 W206_OUT=<root>/w206/run3 \
        python proto/w1206/replay3.py F-007 F-008 F-009 F-012 F-013
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
import heights as H, bim_add2 as B


class S2:   # score2.py's table and bands, copied: score2 scores a run when imported
    MAP = {
     "F-007": [("TR10", "centre", None), (["X8", "X9"], "gross", "facings brick+render"), ("X17", None, "below DPC: no height measured")],
     "F-008": [(["X8", "X9", "X10"], "gross", "facings brick+render+planted (B1+B2)"), ("X7", None, "inner-leaf part only")],
     "F-009": [("X11", "gross", "blockwork"), ("X15", "gross", "render finish")],
     "F-012": [("X16", "gross", "cavity masonry"), ("TR29.B1.gf", "centre", None), ("X17", "outer", "cavity tray vs outer girth"),
               ("TR10.B1.gf", "outer", "cavity barrier = wall heads + opening perimeters; convention differs"), ("X34", None, "below DPC")],
     "F-013": [("X40", "gross", "blockwork, both leaves?"), ("X49", "gross", "render"), ("X43", "gross", "cavity insulation"),
               ("TR81", "gross", "wall ties (net of openings)"), ("X64", None, "below DPC")],
    }

    @staticmethod
    def band(o, k):
        if o is None: return "not found"
        e = abs(o - k) / k
        return "within 10%" if e <= .10 else "within 25%" if e <= .25 else "within 50%" if e <= .50 else ">50%"

S = os.environ["W1206_S"]; W = os.environ["W206_OUT"]; PARTS = os.environ["W206_PARTS"]
FIRST = json.load(open(os.environ["W206_FIRST_SCORES"])); RUN2 = json.load(open(f"{PARTS}/scores2.json"))
OPEN = {"F-009": ["TR30"], "F-012": ["TR84.B1.gf", "TR84.B1.ff", "TR84.B1.sf"], "F-013": ["TR88"]}   # score.py's diagnostic


def frac(w, p):
    """Where grid point p falls along the fixed wall, 0 to 1 (the point is put on the wall's line)."""
    a, b = w["start"], w["end"]; L2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 or 1e-9
    return ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / L2


def on_outline(seg, outer):
    """The outline walls (corner i to i + 1) that a fixed wall's measured face lies on: its middle, or either
    quarter point, is on the wall's line and inside its span, within 0.05 m. A split wall gives two."""
    out = []
    for f in (0.25, 0.5, 0.75):
        m = (seg[0][0] + (seg[1][0] - seg[0][0]) * f, seg[0][1] + (seg[1][1] - seg[0][1]) * f)
        for i in range(len(outer)):
            a, b = outer[i], outer[(i + 1) % len(outer)]; L = math.dist(a, b)
            if L < 0.01: continue
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); d = (m[0] - a[0], m[1] - a[1])
            if abs(d[0] * u[1] - d[1] * u[0]) < 0.05 and -0.05 < d[0] * u[0] + d[1] * u[1] < L + 0.05 and i not in out:
                out.append(i); break
    return out


def outline_of(key, walls, wp, t):
    """Traced walls (grid points) with their wall-to-part answers into an outline: measured by proto3 on the plan
    `key` (proto3.S and proto3.OUT say where it is), walls in line joined within a part, a split wall as two walls on
    the same line. Returns dict(outer, inner, basis, parts, segs, splits, dropped, m)."""
    import proto3, pymupdf
    m = proto3.measure(key, walls); k = proto3.m_per_mm(key)
    G = json.load(open(f"{proto3.OUT}/{key}_grid.json")); der = pymupdf.Matrix(*G["derot"])
    def g2mm(p):
        pt = pymupdf.Point(G["clip"][0] + p[0] * G["px_m"] * 72 / G["dpi"], G["clip"][1] + p[1] * G["px_m"] * 72 / G["dpi"]) * der
        return (pt.x / proto3.MM, pt.y / proto3.MM)
    segs, basis, label = [], [], []
    for w, s, a in zip(walls, m["segs"], wp):
        if s: segs.append([(x * k, -y * k) for x, y in s]); basis.append("measured")
        else:
            p, q = g2mm(w["start"]), g2mm(w["end"]); segs.append([(p[0] * k, -p[1] * k), (q[0] * k, -q[1] * k)]); basis.append("ai_point")
        f = frac(w, a["split_at"]) if a.get("split_at") else None
        label.append((a["part"], round(f, 4), a["part_after"]) if f is not None and 0.02 < f < 0.98 and a["part_after"] != a["part"] else (a["part"],))
    t = t if t is not None else m["thickness_m"]
    oc, ic, basis, label, dropped = B.outline([list(s) for s in segs], list(basis), label, [t] * len(segs))
    outer, inner, fb, wparts, splits = [], [], [], [], 0
    for i, lab in enumerate(label):                                  # a split wall becomes two walls on the same line
        j = (i + 1) % len(oc)
        outer.append(oc[i]); inner.append(ic[i]); fb.append(basis[i]); wparts.append(lab[0])
        if len(lab) == 3:
            f = lab[1]; splits += 1
            outer.append((oc[i][0] + (oc[j][0] - oc[i][0]) * f, oc[i][1] + (oc[j][1] - oc[i][1]) * f))
            inner.append((ic[i][0] + (ic[j][0] - ic[i][0]) * f, ic[i][1] + (ic[j][1] - ic[i][1]) * f))
            fb.append(basis[i]); wparts.append(lab[2])
    return dict(outer=outer, inner=inner, basis=fb, parts=wparts, segs=segs, splits=splits, dropped=dropped, m=m)


def fixed(job, n):
    """The first run's ground-floor walls as an outline (checked against the first run's length), with the parts."""
    import proto3
    proto3.S = S; proto3.OUT = f"{S}/w193/inputs"
    rid = f"{job}-S{n}"; cwd = f"{W}/runs/{rid}"; fr = FIRST[job]["runs"][n - 1]
    walls = json.load(open(f"{cwd}/walls.json"))["walls"]            # the first run's walls, numbered
    wp = json.load(open(f"{cwd}/wallparts.json"))["walls"]
    parts = (json.load(open(f"{PARTS}/runs/{rid}/result.json")).get("stage1") or {}).get("parts", [])
    o = outline_of(job, walls, wp, fr["t"])
    assert abs(o["m"]["total_m"] - fr["outer"]) < 0.011, f"{rid}: the fixed walls measure {o['m']['total_m']} m, the first run {fr['outer']} m"
    return dict(o, walls=walls, parts_read=parts, fr=fr)


def run(job, n):
    o = fixed(job, n); fr, outer, segs = o["fr"], o["outer"], o["segs"]
    x = H.to_part_models(outer, o["inner"], o["basis"], o["parts"], o["parts_read"], fr["t_src"] != "printed", fr["height_total"] or None)
    x["fixed_to_outline"] = [on_outline(s, outer) for s in segs]     # W1.210: fixed wall number - 1 -> outline walls
    x["fixed_len"] = [round(math.dist(*s), 3) for s in segs]
    x.update(run=f"S{n}", walls=len(o["walls"]), dropped_kinks=o["dropped"], splits=o["splits"], outer=fr["outer"], centre=fr["centre"], t=fr["t"],
             one_height=fr["height_total"], gross=x["gross_from_model"], first_gross=fr["gross"],
             outer_from_corners=round(sum(math.dist(outer[i], outer[(i + 1) % len(outer)]) for i in range(len(outer))), 2))
    return x


if __name__ == "__main__":
    out, tot = {}, {c: {} for c in ("first", "run2", "replay")}
    for job in sys.argv[1:]:
        rs = [run(job, n) for n in (1, 2)]
        key = {l["id"]: l for l in json.load(open(f"{S}/w206/key-{job}.json"))["lines"]}
        opening = sum(key[i]["quantity"] for i in OPEN.get(job, []) if i in key)
        print(f"\n=== {job}")
        for r in rs: print("  run", {k: v for k, v in r.items() if k != "questions"}); print("   questions", r["questions"])
        lines = []
        for li, (ids, what, note) in enumerate(S2.MAP[job]):
            ids = ids if isinstance(ids, list) else [ids]; kq = sum(key[i]["quantity"] for i in ids)
            if not what: continue
            ours = [r[what] for r in rs]; f1 = FIRST[job]["lines"][li]; r2 = RUN2[job]["lines"][li]
            assert f1["ids"] == ids == r2["ids"]
            row = dict(ids=ids, unit=key[ids[0]]["unit"], key=round(kq, 3), first=f1["ours"], first_bands=f1["bands"], run2=r2["ours"],
                       run2_bands=[b.replace(">50%", "over 50%") for b in r2["bands"]], replay=ours, replay_bands=[S2.band(o, kq) for o in ours],
                       pct=[round(100 * (o - kq) / kq, 1) for o in ours], note=note)
            row["first_bands"] = [b.replace(">50%", "over 50%") for b in row["first_bands"]]; row["replay_bands"] = [b.replace(">50%", "over 50%") for b in row["replay_bands"]]
            if what == "gross":
                row.update(less_openings=[round(o - opening, 2) for o in ours] if opening else None,
                           less_openings_bands=[S2.band(o - opening, kq).replace(">50%", "over 50%") for o in ours] if opening else None,
                           height_effect_pct=[round(100 * (r["gross"] - r["first_gross"]) / kq, 1) for r in rs])
            for c, bs in (("first", row["first_bands"]), ("run2", row["run2_bands"]), ("replay", row["replay_bands"])):
                for b in bs: tot[c][b] = tot[c].get(b, 0) + 1
            lines.append(row); print("  ", row)
        out[job] = {"runs": rs, "lines": lines}
    print("\ntotals per band (per run):", json.dumps(tot, indent=1))
    out["totals"] = tot
    json.dump(out, open(f"{W}/scores3.json", "w"), indent=1)
