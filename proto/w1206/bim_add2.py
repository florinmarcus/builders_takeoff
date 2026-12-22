"""W1.206 step 2 (scratch): the traced outside walls go into the BIM model with storeys and a height per wall
(heights.py); wall areas are read back from the BIM model (bim/bimmodel/quantities.py). Uses a run's saved answers;
no AI call. The outline geometry is bim_add.py's, with two changes: each wall keeps its part, and two walls in line
are joined only when they are of the same part (a wing wall in line with a main wall keeps its own height).

    W1206_S=<root> W206_OUT=<root>/w206/run2 python proto/w1206/bim_add2.py F-007 F-008 F-009 F-012 F-013

Option W206_PIER_T=1 (off by default, a separate change): a wall the AI calls a pier takes the thickness code
measured from its own two drawn faces, when code measured one, in place of the building's thickness.
"""
import glob, json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
import heights as H

S = os.environ.get("W1206_S", "/tmp/claude-0/s/488757438815/scratchpad"); W = os.environ.get("W206_OUT", f"{S}/w206/run2")
PIER_T = os.environ.get("W206_PIER_T") == "1"


def inter(l1, l2):
    (p, d), (q, e) = l1, l2
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-9: return None
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + d[0] * t, p[1] + d[1] * t)


def collinear(s1, s2):
    (a, b), (c, d) = s1, s2
    u = (b[0] - a[0], b[1] - a[1]); v = (d[0] - c[0], d[1] - c[1])
    sin = abs(u[0] * v[1] - u[1] * v[0]) / (math.hypot(*u) * math.hypot(*v) + 1e-9)
    if sin > 0.02: return False
    L = math.hypot(*u) or 1e-9; off = abs((c[0] - a[0]) * u[1] - (c[1] - a[1]) * u[0]) / L
    return off < 0.05


def outline(segs, basis, parts, thick):
    """bim_add.py's outline: drop unmeasured kinks under 0.5 m, join walls in line (same part only), outer corners
    at the crossings, inner corners from each wall's line moved in by its thickness. Plain numbers, metres."""
    keep = [i for i in range(len(segs)) if not (basis[i] == "ai_point" and math.dist(*segs[i]) < 0.5)]
    dropped = len(segs) - len(keep)
    segs, basis, parts, thick = ([x[i] for i in keep] for x in (segs, basis, parts, thick))
    i = 0
    while i < len(segs) and len(segs) > 3:
        j = (i + 1) % len(segs)
        if parts[i] == parts[j] and thick[i] == thick[j] and collinear(segs[i], segs[j]):
            segs[i] = [segs[i][0], segs[j][1]]; basis[i] = "ai_point" if "ai_point" in (basis[i], basis[j]) else "measured"
            for x in (segs, basis, parts, thick): del x[j]
            if j < i: i -= 1
            continue
        i += 1
    n = len(segs); area2 = sum(segs[i][0][0] * segs[(i + 1) % n][0][1] - segs[(i + 1) % n][0][0] * segs[i][0][1] for i in range(n))
    ccw = area2 > 0
    lines, inner = [], []
    for (a, b), t in zip(segs, thick):
        L = math.dist(a, b) or 1e-9; d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        nrm = (-d[1], d[0]) if ccw else (d[1], -d[0])         # inward normal
        lines.append((a, d)); inner.append(((a[0] + nrm[0] * t, a[1] + nrm[1] * t), d))
    def corners(ls):
        out = []
        for i in range(n):
            p = inter(ls[i - 1], ls[i])
            if p is None: p = segs[i - 1][1] if basis[i - 1] == "measured" else ls[i][0]
            out.append(p)
        return out
    return corners(lines), corners(inner), basis, parts, dropped


def run(job, rdir, t_m, t_judged, parts):
    import proto3, pymupdf
    proto3.S = S; proto3.OUT = f"{S}/w193/inputs"
    G = json.load(open(f"{proto3.OUT}/{job}_grid.json")); der = pymupdf.Matrix(*G["derot"])
    def g2mm(p):
        pt = pymupdf.Point(G["clip"][0] + p[0] * G["px_m"] * 72 / G["dpi"], G["clip"][1] + p[1] * G["px_m"] * 72 / G["dpi"]) * der
        return (pt.x / proto3.MM, pt.y / proto3.MM)
    walls = json.load(open(f"{rdir}/walls.json"))["walls"]
    m = proto3.measure(job, walls); k = proto3.m_per_mm(job)
    segs, basis, thick = [], [], []
    for w, s, own in zip(walls, m["segs"], m["thicknesses"]):
        if s: segs.append([(x * k, -y * k) for x, y in s]); basis.append("measured")
        else:
            a, b = g2mm(w["start"]), g2mm(w["end"]); segs.append([(a[0] * k, -a[1] * k), (b[0] * k, -b[1] * k)]); basis.append("ai_point")
        thick.append(own if (PIER_T and w.get("what") == "pier" and own) else t_m)
    oc, ic, basis, wall_parts, dropped = outline(segs, basis, [w.get("part") for w in walls], thick)
    x = H.to_model(oc, ic, basis, wall_parts, parts, t_judged)
    x.update(dropped_kinks=dropped, assumed=sum(b == "ai_point" for b in basis), outer_from_corners=round(sum(math.dist(oc[i], oc[(i + 1) % len(oc)]) for i in range(len(oc))), 2))
    return x


if __name__ == "__main__":
    out = {}
    for job in sys.argv[1:]:
        for f in sorted(glob.glob(f"{W}/runs/{job}-*/result.json")):
            r = json.load(open(f)); s1 = r.get("stage1") or {}
            if not r.get("stage2"): out[r["run"]] = {"no_answer": True}; continue
            printed = [t["thickness_mm"] for t in s1.get("wall_types", []) if t.get("thickness_mm") and not t.get("judgement")]
            anyt = [t["thickness_mm"] for t in s1.get("wall_types", []) if t.get("thickness_mm")]
            t = (printed or anyt or [None])[0]
            if t is None: out[r["run"]] = {"no_thickness": "a question: no wall thickness read"}; continue
            x = run(job, os.path.dirname(f), t / 1000, not printed, s1.get("parts", [])); x["t"] = t / 1000
            out[r["run"]] = x; print(r["run"], x, flush=True)
    json.dump(out, open(f"{W}/bim_add2.json", "w"), indent=1)
