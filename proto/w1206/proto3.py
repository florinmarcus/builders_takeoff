"""W1.193: proto.py plus fix 2 (a wall measured under 50% of the AI length is not measured). W1.188 scratch prototype, any job: render a 1 m grid; after the AI names outside walls, code measures them from the
page's vector lines. Paper mm throughout; real metres = paper mm * scale / 1000. Not product."""
import json, math, sys
from collections import Counter
sys.path.insert(0, __import__("os").path.abspath(__import__("os").path.join(__import__("os").path.dirname(__file__), "..", "..")))
import pymupdf
from bim.reader.sheet_vectors import read_vectors

S = __import__("os").environ.get("W1206_S", "/tmp/claude-0/s/488757438815/scratchpad")
OUT = f"{S}/w188"
MM = 72 / 25.4
SCALES = {"F-009": 100, "F-005": 50, "F-007": 50, "F-008": 50, "F-011": 50, "F-012": 50, "F-013": 50, "B-002": 100, "B-004": 100}
ANG = 3.0

def pdf(job): return f"{S}/w186/pages/{job}.pdf"
def m_per_mm(job): return SCALES[job] / 1000

def all_lines(v):
    """(a, b, kind): kind = segment/outline width rounded, or 'fill' for an edge of a filled shape."""
    out = [(s.a, s.b, round(s.width, 3)) for s in v.segments]
    for o in v.outlines:
        k = "fill" if o.fill is not None and o.fill != (1.0, 1.0, 1.0) else round(o.width, 3)
        out += [(p, q, k) for p, q in zip(o.corners, o.corners[1:] + o.corners[:1])]
    return [(a, b, k) for a, b, k in out if math.dist(a, b) > 0.05]

def region(job, v):
    """The plan's box: area-weighted 2..98 percentile of filled shapes (walls are filled on these sheets)."""
    pts = []
    for o in v.outlines:
        if o.fill is not None and o.fill != (1.0, 1.0, 1.0):
            xs = [p[0] for p in o.corners]; ys = [p[1] for p in o.corners]
            w = (max(xs) - min(xs)) + (max(ys) - min(ys))
            pts.append((sum(xs) / len(xs), sum(ys) / len(ys), w))
    def pct(vals, q):
        vals = sorted(vals); tot = sum(w for _, w in vals); acc = 0
        for x, w in vals:
            acc += w
            if acc >= q * tot: return x
        return vals[-1][0]
    xs = [(x, w) for x, y, w in pts]; ys = [(y, w) for x, y, w in pts]
    mg = 3.0 / m_per_mm(job)
    return pct(xs, .02) - mg, pct(ys, .02) - mg, pct(xs, .98) + mg, pct(ys, .98) + mg

CROPS = {"F-007": (0, 0, 15, 16), "F-008": (0, 4, 35, 29), "F-011": (0, 0, 26, 29), "F-013": (3, 0, 36, 28),
         "B-004": (0, 0, 39, 17)}

def recrop(job):
    """Narrow an already-rendered grid to CROPS[job] (grid metres of the first render), keeping the scale."""
    from PIL import Image
    G = json.load(open(f"{OUT}/{job}_grid.json")); gx0, gy0, gx1, gy1 = CROPS[job]
    f = 72 / G["dpi"] * G["px_m"]
    c = G["clip"]; new = [c[0] + gx0 * f, c[1] + gy0 * f, min(c[2], c[0] + gx1 * f), min(c[3], c[1] + gy1 * f)]
    pg = pymupdf.open(pdf(job))[0]
    return _draw(job, pg, pymupdf.Rect(*new), G["dpi"])

def render(job):
    from PIL import Image, ImageDraw, ImageFont
    v = read_vectors(pdf(job)); pg = pymupdf.open(pdf(job))[0]
    x0, y0, x1, y1 = region(job, v)
    r = pymupdf.Rect(x0 * MM, y0 * MM, x1 * MM, y1 * MM) * pg.rotation_matrix; r.normalize()
    dpi = 200 if SCALES[job] == 100 else 110
    return _draw(job, pg, r, dpi)

def _draw(job, pg, r, dpi):
    from PIL import Image, ImageDraw, ImageFont
    pm = pg.get_pixmap(dpi=dpi, clip=r)
    im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples).convert("RGBA")
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    px_m = dpi / 25.4 / m_per_mm(job)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    W, H = im.size
    for i in range(int(W / px_m) + 1):
        x = i * px_m; b = i % 5 == 0
        d.line([(x, 0), (x, H)], fill=(0, 120, 255, 150 if b else 70), width=3 if b else 1)
        for y in (4, H - 30): d.text((x + 3, y), str(i), fill=(0, 80, 220, 255), font=font)
    for j in range(int(H / px_m) + 1):
        y = j * px_m; b = j % 5 == 0
        d.line([(0, y), (W, y)], fill=(0, 120, 255, 150 if b else 70), width=3 if b else 1)
        for x in (4, W - 50): d.text((x, y + 3), str(j), fill=(0, 80, 220, 255), font=font)
    Image.alpha_composite(im, ov).convert("RGB").save(f"{OUT}/{job}_grid.png")
    json.dump({"clip": [r.x0, r.y0, r.x1, r.y1], "px_m": px_m, "dpi": dpi, "derot": list(pg.derotation_matrix),
               "size": [W, H]}, open(f"{OUT}/{job}_grid.json", "w"))
    return W, H, round(px_m, 1)

def ang(a, b): return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180
def adiff(x, y): d = abs(x - y) % 180; return min(d, 180 - d)
def frame(p, q):
    L = math.dist(p, q); u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L); return u, (-u[1], u[0])
def proj(o, u, n, pt): d = (pt[0] - o[0], pt[1] - o[1]); return d[0] * u[0] + d[1] * u[1], d[0] * n[0] + d[1] * n[1]
def inside(pt, poly):
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > pt[1]) != (y2 > pt[1]) and pt[0] < (x2 - x1) * (pt[1] - y1) / (y2 - y1) + x1: c = not c
    return c
def union(iv):
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1] + 0.2: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return out

def measure(job, walls):
    G = json.load(open(f"{OUT}/{job}_grid.json")); der = pymupdf.Matrix(*G["derot"]); k = m_per_mm(job)
    def g2mm(p):
        pt = pymupdf.Point(G["clip"][0] + p[0] * G["px_m"] * 72 / G["dpi"], G["clip"][1] + p[1] * G["px_m"] * 72 / G["dpi"]) * der
        return (pt.x / MM, pt.y / MM)
    NEAR, TIN, TOUT = 0.5 / k, 0.1 / k, 0.6 / k
    v = read_vectors(pdf(job)); L = all_lines(v)
    segs = [(g2mm(w["start"]), g2mm(w["end"])) for w in walls]
    poly = [s[0] for s in segs]
    # pass 1: the wall weight = the kind most often nearest under the AI's walls (filled edges always count)
    votes = Counter()
    for p, q in segs:
        if math.dist(p, q) * k < 0.3: continue
        u, n = frame(p, q); best = None
        for a, b, kd in L:
            if adiff(ang(a, b), ang(p, q)) > ANG: continue
            sa, oa = proj(p, u, n, a); sb, ob = proj(p, u, n, b)
            if max(sa, sb) <= 0 or min(sa, sb) >= math.dist(p, q) or abs((oa + ob) / 2) > NEAR: continue
            c = (abs((oa + ob) / 2), str(kd))
            if best is None or c < best: best = c
        if best: votes[best[1]] += 1
    weights = {w for w, _ in votes.most_common(2) if w != "fill"} | {"fill"}
    WL = [(a, b) for a, b, kd in L if str(kd) in weights]
    res = []
    for (p, q), w in zip(segs, walls):
        span = math.dist(p, q)
        if span * k < 0.05: res.append(None); continue
        u, n = frame(p, q); m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        sgn = 1 if inside((m[0] + n[0] * TIN * 2, m[1] + n[1] * TIN * 2), poly) else -1
        par = []
        for a, b in WL:
            if adiff(ang(a, b), ang(p, q)) > ANG: continue
            sa, oa = proj(p, u, n, a); sb, ob = proj(p, u, n, b)
            par.append((min(sa, sb), max(sa, sb), (oa + ob) / 2 * sgn))
        cand = [(abs(o), o) for s0, s1, o in par if abs(o) <= NEAR and s1 > 0 and s0 < span]
        if not cand: res.append(None); continue
        o_out = min(cand)[1]
        face = union([(s0, s1) for s0, s1, o in par if abs(o - o_out) <= 0.15 and s1 > -NEAR and s0 < span + NEAR])
        face = [iv for iv in face if iv[1] > 0 and iv[0] < span] or face
        f0, f1 = min(iv[0] for iv in face), max(iv[1] for iv in face)
        flen = sum(b - a for a, b in face)
        qual = []
        for off in sorted({round(o, 2) for s0, s1, o in par if 0.02 / k <= o - o_out <= TOUT}):
            ov = union([(max(s0, f0), min(s1, f1)) for s0, s1, o in par if abs(o - off) <= 0.15 and s1 > f0 and s0 < f1])
            if sum(b - a for a, b in ov) >= 0.5 * flen: qual.append(off)
        cur = o_out                                     # layered walls: follow the stack while gaps <= 0.2 m
        for off in qual:
            if off - cur <= 0.2 / k: cur = off
            else: break
        inner = cur if cur - o_out >= TIN else next((q for q in qual if q - o_out >= TIN), None)
        res.append({"o": o_out * sgn, "u": u, "n": n, "p": p, "f": (f0, f1),
                    "t": None if inner is None else round((inner - o_out) * k, 3)})
    def line_of(r): return (r["p"][0] + r["n"][0] * r["o"], r["p"][1] + r["n"][1] * r["o"]), r["u"]
    def cross(r, s):
        (o1, u1), (o2, u2) = line_of(r), line_of(s); den = u1[0] * u2[1] - u1[1] * u2[0]
        if abs(den) < 0.05: return None
        return ((o2[0] - o1[0]) * u2[1] - (o2[1] - o1[1]) * u2[0]) / den
    for i, r in enumerate(res):
        if r is None: continue
        a, b = r["f"]; pr, nx = res[i - 1], res[(i + 1) % len(res)]
        ta = cross(r, pr) if pr else None; tb = cross(r, nx) if nx else None
        span = math.dist(*segs[i])                     # the AI's corners say which crossing is meant
        a = ta if ta is not None and abs(ta) < NEAR * 2 else max(a, 0)
        b = tb if tb is not None and abs(tb - span) < NEAR * 2 else min(b, span)
        r["len"] = round(abs(b - a) * k, 3)
        if abs(b - a) < 0.5 * span: res[i] = None; continue      # W1.193 fix 2: measured under half the AI length = a question
        o, u = line_of(r); r["seg"] = [(o[0] + u[0] * a, o[1] + u[1] * a), (o[0] + u[0] * b, o[1] + u[1] * b)]
    ts = [r["t"] for r in res if r and r.get("t")]
    bt = None
    if ts:
        best = max(ts, key=lambda t: sum(1 for x in ts if abs(x - t) <= 0.010))
        grp = [x for x in ts if abs(x - best) <= 0.010]; bt = round(sum(grp) / len(grp), 3)
    total = round(sum(r["len"] for r in res if r), 2)
    P = [pt for r in res if r for pt in r["seg"]]
    box = sorted([round((max(x for x, y in P) - min(x for x, y in P)) * k, 2), round((max(y for x, y in P) - min(y for x, y in P)) * k, 2)]) if P else None
    nm = sum(1 for r in res if r is None)
    return {"walls": len(walls), "measured": len(walls) - nm, "not_measured": nm, "invented": nm,
            "thickness_m": bt, "thick_sides": len(ts), "total_m": total, "box_m": box, "weights": sorted(map(str, weights)),
            "lengths": [r and r["len"] for r in res], "segs": [r and r.get("seg") for r in res], "thicknesses": [r and r["t"] for r in res]}

if __name__ == "__main__":
    if sys.argv[1] == "recrop":
        for j in sys.argv[2:]: print(j, recrop(j))
    elif sys.argv[1] == "render":
        for j in sys.argv[2:]: print(j, render(j))
    else:
        for j in sys.argv[2:]:
            for run in ("r1", "r2"):
                f = f"{OUT}/{j}_{run}.json"
                try: w = json.load(open(f))["walls"]
                except FileNotFoundError: continue
                r = measure(j, w); json.dump(r, open(f"{OUT}/{j}_{run}_m.json", "w"))
                print(j, run, {k: r[k] for k in ("walls", "measured", "not_measured", "thickness_m", "thick_sides", "total_m", "box_m", "weights")})
