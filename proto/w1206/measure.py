"""W1.187 prototype (scratch, not product): the AI names outside walls on a grid; code measures them from the PDF's
vector lines; scored against F-009's 30-side key. All geometry in paper mm (1:100, so 1 mm = 0.1 m)."""
import json, math, sys
from collections import Counter
sys.path.insert(0, "/home/user/builders_takeoff")
import pymupdf
from bim.reader.sheet_vectors import read_vectors

S = "/tmp/claude-0/s/488757438815/scratchpad"
PDF = f"{S}/w184/r1/F-009/page.pdf"
G = json.load(open(f"{S}/w187/grid.json"))
MM = 72 / 25.4
WALL_W, ANG, NEAR, TIN, TOUT, KEY_T = 0.508, 3.0, 5.0, 1.0, 6.0, 0.516

der = pymupdf.Matrix(*G["derot"])
def grid_to_mm(p):
    x0, y0 = G["clip_displayed_pt"][:2]
    pt = pymupdf.Point(x0 + p[0] * G["px_m"] * 72 / G["dpi"], y0 + p[1] * G["px_m"] * 72 / G["dpi"]) * der
    return (pt.x / MM, pt.y / MM)

def lines():
    v = read_vectors(PDF)
    out = [(s.a, s.b) for s in v.segments if abs(s.width - WALL_W) <= 0.05]
    for o in v.outlines:
        if abs(o.width - WALL_W) <= 0.05:
            out += list(zip(o.corners, o.corners[1:] + o.corners[:1]))
    return [(a, b) for a, b in out if math.dist(a, b) > 0.05]

def ang(a, b): return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180
def adiff(x, y): d = abs(x - y) % 180; return min(d, 180 - d)

def frame(p, q):
    L = math.dist(p, q); u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L); n = (-u[1], u[0])
    return u, n
def proj(o, u, n, pt): d = (pt[0] - o[0], pt[1] - o[1]); return d[0] * u[0] + d[1] * u[1], d[0] * n[0] + d[1] * n[1]

def inside(pt, poly):
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > pt[1]) != (y2 > pt[1]) and pt[0] < (x2 - x1) * (pt[1] - y1) / (y2 - y1) + x1: c = not c
    return c

def union(iv):
    iv = sorted(iv); out = []
    for a, b in iv:
        if out and a <= out[-1][1] + 0.2: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return out

def measure(walls, L):
    poly = [grid_to_mm(w["start"]) for w in walls]
    res = []
    for w in walls:
        p, q = grid_to_mm(w["start"]), grid_to_mm(w["end"])
        if math.dist(p, q) < 0.3: res.append(None); continue
        u, n = frame(p, q); m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        sgn = 1 if inside((m[0] + n[0] * 8, m[1] + n[1] * 8), poly) else -1     # inward normal = sgn * n
        span = math.dist(p, q); A = ang(p, q)
        par = []
        for a, b in L:
            if adiff(ang(a, b), A) > ANG: continue
            sa, oa = proj(p, u, n, a); sb, ob = proj(p, u, n, b)
            par.append((min(sa, sb), max(sa, sb), (oa + ob) / 2 * sgn))     # along, along, offset inward
        # outer face: nearest offset within NEAR that overlaps the AI span
        cand = [(abs(o), o) for s0, s1, o in par if abs(o) <= NEAR and s1 > 0 and s0 < span]
        if not cand: res.append(None); continue
        o_out = min(cand)[1]
        face = union([(s0, s1) for s0, s1, o in par if abs(o - o_out) <= 0.15 and s1 > -NEAR and s0 < span + NEAR])
        face = [iv for iv in face if iv[1] > 0 and iv[0] < span] or face
        f0, f1 = min(iv[0] for iv in face), max(iv[1] for iv in face)
        flen = sum(b - a for a, b in face)
        # inner face: nearest parallel inward 1..6 mm overlapping at least half the outer face
        inner = None
        for off in sorted({round(o, 2) for s0, s1, o in par if TIN <= o - o_out <= TOUT}):
            ov = union([(max(s0, f0), min(s1, f1)) for s0, s1, o in par if abs(o - off) <= 0.15 and s1 > f0 and s0 < f1])
            if sum(b - a for a, b in ov) >= 0.5 * flen: inner = off; break
        res.append({"o": o_out * sgn, "u": u, "n": n, "p": p, "sgn": sgn, "f": (f0, f1),
                    "t_m": None if inner is None else round((inner - o_out) * 0.1, 3)})
    # length: outer face clipped at the neighbours' outer face lines (else the face's own ends)
    def line_of(r): o = (r["p"][0] + r["n"][0] * r["o"], r["p"][1] + r["n"][1] * r["o"]); return o, r["u"]
    def cross(r, s):
        (o1, u1), (o2, u2) = line_of(r), line_of(s)
        den = u1[0] * u2[1] - u1[1] * u2[0]
        if abs(den) < 0.05: return None
        t = ((o2[0] - o1[0]) * u2[1] - (o2[1] - o1[1]) * u2[0]) / den
        return t
    k = len(res)
    for i, r in enumerate(res):
        if r is None: continue
        a, b = r["f"]
        pr, nx = res[i - 1], res[(i + 1) % k]
        ta = cross(r, pr) if pr else None; tb = cross(r, nx) if nx else None
        a = ta if ta is not None and abs(ta - a) < NEAR * 2 else a
        b = tb if tb is not None and abs(tb - b) < NEAR * 2 else b
        r["len_m"] = round(abs(b - a) * 0.1, 3)
        o, u = line_of(r)
        r["seg"] = ((o[0] + u[0] * a, o[1] + u[1] * a), (o[0] + u[0] * b, o[1] + u[1] * b))
    return res

def key_sides():
    pts = json.load(open(f"{S}/w184/in/F-009_outline.json"))["points"]
    mm = [(x * 10, -y * 10) for x, y in pts]
    return [(mm[i], mm[(i + 1) % len(mm)]) for i in range(len(mm))]

def matches(seg, side, tol):
    a, b = side; L = math.dist(a, b)
    if adiff(ang(*seg), ang(a, b)) > ANG: return 0
    u, n = frame(a, b)
    s0, o0 = proj(a, u, n, seg[0]); s1, o1 = proj(a, u, n, seg[1])
    if abs((o0 + o1) / 2) > tol: return 0
    ov = min(max(s0, s1), L) - max(min(s0, s1), 0)
    return max(ov, 0) / L

def run(name):
    walls = json.load(open(f"{S}/w187/{name}.json"))["walls"]
    res = measure(walls, lines())
    sides = key_sides()
    rows, used = [], set()
    for k, side in enumerate(sides, 1):
        L = math.dist(*side) * 0.1
        best = None
        for i, w in enumerate(walls):
            raw = (grid_to_mm(w["start"]), grid_to_mm(w["end"]))
            cov = matches(raw, side, NEAR)
            if cov >= 0.5 or (cov > 0 and L < 0.6):
                r = res[i]
                exact = r and "seg" in r and matches(r["seg"], side, 1.0) > 0
                cand = (exact, cov, i)
                if best is None or cand > best: best = cand
        if best is None: rows.append((k, round(L, 3), "not found", None, None)); continue
        i = best[2]; used.add(i); r = res[i]
        if r is None: rows.append((k, round(L, 3), "found, not measured", None, None)); continue
        lr = abs(r["len_m"] - L) / L <= 0.10
        tr = r["t_m"] is not None and abs(r["t_m"] - KEY_T) / KEY_T <= 0.10
        rows.append((k, round(L, 3), f"wall {i + 1}" + (" (merged)" if not best[0] else ""), r["len_m"], r["t_m"], lr, tr))
    invented = [i + 1 for i in range(len(walls)) if i not in used and not any(
        matches((grid_to_mm(walls[i]["start"]), grid_to_mm(walls[i]["end"])), s, NEAR) > 0 for s in sides)]
    nm = sum(1 for r in res if r is None)
    found = sum(1 for r in rows if r[2] != "not found")
    from collections import Counter as _C
    ts = [r["t_m"] for r in res if r and r.get("t_m")]
    bt = None
    if ts:
        best = max(ts, key=lambda t: sum(1 for x in ts if abs(x - t) <= 0.010))
        bt = round(sum(x for x in ts if abs(x - best) <= 0.010) / sum(1 for x in ts if abs(x - best) <= 0.010), 3)
    bok = bt is not None and abs(bt - KEY_T) / KEY_T <= 0.10
    rows = [r if len(r) <= 5 else r[:6] + (bok,) for r in rows]
    print(f"   building thickness {bt} m from {len(ts)} measured sides (key {KEY_T})")
    lok = sum(1 for r in rows if len(r) > 5 and r[5]); tok = sum(1 for r in rows if len(r) > 5 and r[6])
    both = sum(1 for r in rows if len(r) > 5 and r[5] and r[6])
    print(f"{name}: AI walls {len(walls)}; sides found {found}/30; length ok {lok}; thickness ok {tok}; both {both}; "
          f"invented {len(invented)} {invented}; AI walls not measured {nm}")
    for r in rows: print("  ", r)
    json.dump({"rows": rows, "invented": invented, "not_measured": nm}, open(f"{S}/w187/{name}_score.json", "w"))

if __name__ == "__main__":
    if sys.argv[1] == "check":          # mapping check: key vertices in grid metres
        inv = ~der
        x0, y0 = G["clip_displayed_pt"][:2]
        for k, (a, b) in enumerate(key_sides()[:6], 1):
            pt = pymupdf.Point(a[0] * MM, a[1] * MM) * pymupdf.Matrix(inv)
            print(k, round((pt.x - x0) * G["dpi"] / 72 / G["px_m"], 2), round((pt.y - y0) * G["dpi"] / 72 / G["px_m"], 2))
    else:
        for nm in sys.argv[1:]: run(nm)
