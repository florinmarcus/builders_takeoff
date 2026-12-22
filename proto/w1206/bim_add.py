"""W1.206 step 1: the traced outside walls go into the BIM model through its add API (origin/main bim/bimmodel);
quantities are read back from the BIM model. Uses the W1.206 runs' saved answers; no AI call."""
import glob, json, math, sys
S = "/tmp/claude-0/s/488757438815/scratchpad"; W = f"{S}/w206"
sys.path.insert(0, f"{W}/main"); sys.path.insert(0, f"{S}/w193"); sys.path.insert(0, f"{S}/w187")
from bim.bimmodel.bimmodel import BimModel          # origin/main's BIM model, imported first so it is the one used
from bim.bimmodel.elements import WallIn, Source, Basis
import bim.bimmodel.bimmodel as _bm; assert "/w206/main/" in _bm.__file__, _bm.__file__
import proto3, pymupdf
proto3.OUT = f"{S}/w193/inputs"

def g2mm_of(job):
    G = json.load(open(f"{proto3.OUT}/{job}_grid.json")); der = pymupdf.Matrix(*G["derot"])
    def g2mm(p):
        pt = pymupdf.Point(G["clip"][0] + p[0] * G["px_m"] * 72 / G["dpi"], G["clip"][1] + p[1] * G["px_m"] * 72 / G["dpi"]) * der
        return (pt.x / proto3.MM, pt.y / proto3.MM)
    return g2mm

def inter(l1, l2):
    (p, d), (q, e) = l1, l2
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-9: return None
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + d[0] * t, p[1] + d[1] * t)

def run(job, rdir, t_m, t_judged=False):
    walls = json.load(open(f"{rdir}/walls.json"))["walls"]
    m = proto3.measure(job, walls); k = proto3.m_per_mm(job); g2mm = g2mm_of(job)
    segs, basis = [], []
    for w, s in zip(walls, m["segs"]):
        if s: segs.append([(x * k, -y * k) for x, y in s]); basis.append("measured")
        else:
            a, b = g2mm(w["start"]), g2mm(w["end"]); segs.append([(a[0] * k, -a[1] * k), (b[0] * k, -b[1] * k)]); basis.append("ai_point")
    # fix 2b: an unmeasured kink shorter than 0.5 m (AI points only) is dropped; its neighbours meet directly
    dropped = 0
    keep = [i for i in range(len(segs)) if not (basis[i] == "ai_point" and math.dist(*segs[i]) < 0.5)]
    dropped = len(segs) - len(keep); segs = [segs[i] for i in keep]; basis = [basis[i] for i in keep]
    # fix 1 (W1.206): join consecutive faces that are collinear (a straight run split in two) into one wall
    def collinear(s1, s2):
        (a, b), (c, d) = s1, s2
        u = (b[0] - a[0], b[1] - a[1]); v = (d[0] - c[0], d[1] - c[1])
        sin = abs(u[0] * v[1] - u[1] * v[0]) / (math.hypot(*u) * math.hypot(*v) + 1e-9)
        if sin > 0.02: return False
        L = math.hypot(*u) or 1e-9; off = abs((c[0] - a[0]) * u[1] - (c[1] - a[1]) * u[0]) / L
        return off < 0.05
    i = 0
    while i < len(segs) and len(segs) > 3:
        j = (i + 1) % len(segs)
        if collinear(segs[i], segs[j]):
            segs[i] = [segs[i][0], segs[j][1]]; basis[i] = "ai_point" if "ai_point" in (basis[i], basis[j]) else "measured"
            del segs[j]; del basis[j]
            if j < i: i -= 1
            continue
        i += 1
    # outer face lines, outer corners at consecutive crossings; inward offset by t gives the inner corners
    n = len(segs); area2 = sum(segs[i][0][0] * segs[(i + 1) % n][0][1] - segs[(i + 1) % n][0][0] * segs[i][0][1] for i in range(n))
    ccw = area2 > 0
    lines, inner = [], []
    for (a, b) in segs:
        L = math.dist(a, b) or 1e-9; d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        nrm = (-d[1], d[0]) if ccw else (d[1], -d[0])         # inward normal
        lines.append((a, d)); inner.append(((a[0] + nrm[0] * t_m, a[1] + nrm[1] * t_m), d))
    def corners(ls):
        out = []
        for i in range(n):
            p = inter(ls[i - 1], ls[i])
            if p is None:                                   # fix 2: no crossing; take the measured side's end
                p = segs[i - 1][1] if basis[i - 1] == "measured" else ls[i][0]
            out.append(p)
        return out
    oc, ic = corners(lines), corners(inner)
    bm = BimModel(); res = []
    q = None
    for i in range(n):
        if math.dist(oc[i], oc[(i + 1) % n]) < 0.01: res.append(("skip", "zero length (a step folded into a corner)")); continue
        b = Basis.SCALED
        if t_judged:
            tq = bm.ask("wall thickness not printed: judged", "GF", (f"cand{i}",)).id
            b = Basis.ASSUMED
        if basis[i] == "ai_point":
            if q is None: q = bm.ask("outside wall not measured by code: its face is the AI's grid point", "GF", (f"cand{i}",)).id
            else: bm.ask("outside wall not measured by code: its face is the AI's grid point", "GF", (f"cand{i}",))
            b = Basis.ASSUMED
        wi = WallIn("GF", (oc[i], oc[(i + 1) % n]), (ic[i], ic[(i + 1) % n]), True,
                    Source("ground floor plan (plan.pdf)", 1, "outer face traced by the AI on the grid, measured by code from the vector lines; inner face = outer face offset by the wall thickness"),
                    b, None, (q if basis[i] == "ai_point" else tq) if b is Basis.ASSUMED else None)
        r = bm.add_wall(wi)
        res.append(("accepted", r.id) if r.accepted else ("refused", f"{r.rule}: {r.message}"))
    close = bm.close_storey("GF")
    ws = [w for w in bm.walls.values() if w.storey == "GF"]
    centre = sum(w.length for w in ws)
    outer = sum(math.dist(oc[i], oc[(i + 1) % n]) for i in range(n))
    return dict(dropped_kinks=dropped, offered=len([r for r in res if r[0] != "skip"]), accepted=sum(r[0] == "accepted" for r in res),
                refused=[r[1] for r in res if r[0] == "refused"], skipped=sum(r[0] == "skip" for r in res),
                assumed=sum(b == "ai_point" for b in basis), closed=close.accepted,
                close_reason=None if close.accepted else f"{close.rule}: {close.message}",
                centre_from_model=round(centre, 2), outer_from_corners=round(outer, 2),
                footprint=round(bm.footprint_area("GF"), 1) if close.accepted else None, questions=len(bm.questions))

if __name__ == "__main__":
    sc = json.load(open(f"{W}/scores.json")); out = {}
    for job in ["F-007", "F-008", "F-009", "F-012", "F-013"]:
        for r in sc[job]["runs"]:
            x = run(job, f"{W}/run/runs/{job}-{r['run']}", r["t"], r["t_src"] != "printed"); x["t"] = r["t"]; x["old_outer"] = r["outer"]; x["old_centre"] = r["centre"]
            out[f"{job}-{r['run']}"] = x; print(job, r["run"], x)
    json.dump(out, open(f"{W}/bim_add_fix.json", "w"), indent=1)
