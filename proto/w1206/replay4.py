"""W1.210 (scratch): one change against the W1.209 replay, outside-wall openings. Walls, parts and heights are the
replay's (replay3.run, unchanged numbers); the openings are openfind.py's answers. Plain code here, no AI call:
each opening gets its size (openings.size: printed and found in the sheet's text, else measured on the elevation's
drawn lines, else the AI's reading as ASSUMED), is checked (openings.check) and, if accepted, is taken off the face
area of its wall (openings.net). The BIM model has no add for windows and doors yet, so this deduction happens
beside the BIM model, on the per-wall face areas read from it.

Which lines are net: every outside-wall area line. The item list (method/dictionary.v2.json) gives these items the
face "ext_wall"; method/qty-map.v5.json says outside-wall areas are net of window and door openings, each facing
apart. Decided from that rule before scoring; the four length lines do not change.

    W1206_S=<root> W206_FIRST_SCORES=<first run's scores.json> W206_PARTS=<root>/w206/run2 \
    W206_REPLAY=<root>/w206/run3 W206_OUT=<openfind.py's folder> python proto/w1206/replay4.py F-007 F-008 ...
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
import openings as O, replay3 as R3

OUT = os.environ["W206_OUT"]; REPLAY = os.environ["W206_REPLAY"]; R3.W = REPLAY
BASE = json.load(open(f"{REPLAY}/scores3.json"))
# The sheet's true scale where it is not the one openfind.py drew the grid at: {"<job>": {"E1": 50}} (W1210_TRUE, a
# JSON file outside git). `scale_check` in the output shows each sheet's median box height over read height.
TRUE = json.load(open(os.environ["W1210_TRUE"])) if os.environ.get("W1210_TRUE") else {}
NET = "gross"            # replay3's name for the area lines: all of them are net of openings (see above)


def sheet_lines(pdf, m_per_pt):
    """The sheet's drawn straight lines as ((x, y), (x, y)) in grid metres (displayed page, top-left origin)."""
    import pymupdf
    pg = pymupdf.open(pdf)[0]; rot = pg.rotation_matrix; out = []
    def add(p, q):
        p, q = pymupdf.Point(p) * rot, pymupdf.Point(q) * rot
        out.append(((p.x * m_per_pt, p.y * m_per_pt), (q.x * m_per_pt, q.y * m_per_pt)))
    for d in pg.get_drawings():
        for it in d["items"]:
            if it[0] == "l": add(it[1], it[2])
            elif it[0] == "re":
                r = it[1]; c = [r.tl, r.tr, r.br, r.bl]
                for i in range(4): add(c[i], c[(i + 1) % 4])
            elif it[0] == "qu":
                q = it[1]; c = [q.ul, q.ur, q.lr, q.ll]
                for i in range(4): add(c[i], c[(i + 1) % 4])
    return out


def pdf_text(pdf):
    import pymupdf
    return "\n".join(pg.get_text() for pg in pymupdf.open(pdf))


def ratio(o):
    """Scale check for one opening: the height of the AI's box over the height it read (1.0 when the sheet's scale
    is the one the grid was drawn at). The height, because a view at an angle shortens only the width."""
    h = (o.get("printed") or {}).get("height_mm") or o.get("height_mm")
    return abs(o["box"][3] - o["box"][1]) * 1000 / h if h else None


def near(lines, box, pad=1.0):
    x0, y0, x1, y1 = min(box[0], box[2]) - pad, min(box[1], box[3]) - pad, max(box[0], box[2]) + pad, max(box[1], box[3]) + pad
    return [l for l in lines if x0 <= l[0][0] <= x1 and x0 <= l[1][0] <= x1 and y0 <= l[0][1] <= y1 and y0 <= l[1][1] <= y1]


def read_openings(job, n, cache):
    """The saved openings of one run, each with its size (openings.size) and its foot above the ground floor. Plain
    code. Returns (ops, the AI's answer, {sheet: scale ratios})."""
    rid = f"{job}-S{n}"
    ans = json.load(open(f"{OUT}/runs/{rid}/openings.json"))
    ops, ratios = [], {}
    for o in ans["openings"]:
        sid = o["sheet"]
        if sid not in cache:
            g = json.load(open(f"{OUT}/elev/{job}/{sid}.json")); f = TRUE.get(job, {}).get(sid, g["scale"]) / g["scale"]
            cache[sid] = sheet_lines(f"{OUT}/elev/{job}/{sid}.pdf", g["m_per_pt"] * f); cache[("f", sid)] = f
        f = cache[("f", sid)]                 # the pictures' grid was drawn at another scale than the sheet's: same points, true metres
        if f != 1: o = {**o, "box": [v * f for v in o["box"]], "ground_y": o["ground_y"] * f}
        ratios.setdefault(sid, []).append(ratio(o))
        pf = (o.get("printed") or {}).get("file")
        if pf and ("text", pf) not in cache:
            cache[("text", pf)] = pdf_text(f"{R3.S}/w193/inputs/{job}/plan.pdf" if pf == "plan" else f"{OUT}/elev/{job}/{pf}.pdf")
        w, h, basis, how = O.size(o, near(cache[sid], o["box"]), cache.get(("text", pf)))
        ops.append(dict(id=o["id"], kind=o["kind"], mark=o.get("mark"), wall=o["wall"], sheet=sid, width=w, height=h, basis=basis, how=how,
                        along=o.get("along_m"), base=round(o["ground_y"] - max(o["box"][1], o["box"][3]), 3)))
    return ops, ans, ratios


def run(job, n, cache):
    x = R3.run(job, n)
    faces = {int(k): v for k, v in x["wall_faces"].items()}
    walls = {}
    for i, idx in enumerate(x["fixed_to_outline"], 1):
        fs = [faces[k] for k in idx if k in faces]
        hs = [f["height"] for f in fs if f["height"] is not None]
        walls[i] = dict(length=x["fixed_len"][i - 1], height=max(hs) if hs else None, in_model=bool(fs),
                        outline=max((k for k in idx if k in faces), key=lambda k: faces[k]["area"] or 0, default=None))
    ops, ans, ratios = read_openings(job, n, cache)
    acc, ref = O.check(ops, walls)
    areas = {k: f["area"] for k, f in faces.items()}
    res = O.net(areas, [{**o, "wall": walls[o["wall"]]["outline"]} for o in acc])
    def tot(sel): return round(sum(o["width"] * o["height"] for o in sel), 2)
    by = {b: {"nr": sum(o["basis"] == b for o in acc), "m2": tot([o for o in acc if o["basis"] == b])} for b in ("printed", "scaled", "assumed")}
    sized = [o for o in ops if o["width"] and o["height"]]       # every found opening with a size, also one with no fixed wall
    rules = {}
    for _, rule, _ in ref: rules[rule] = rules.get(rule, 0) + 1
    return dict(run=f"S{n}", gross=x["gross"], net=res["net"], openings_off=res["openings"], over=res["over"], found=len(ops),
                accepted=len(acc), by_basis=by, refused=len(ref), refused_rules=rules, refused_list=ref,
                found_area=tot(sized), found_window_area=tot([o for o in sized if o["kind"] == "window"]),
                accepted_window_area=tot([o for o in acc if o["kind"] == "window"]),
                scale_check={k: round(sorted(v)[len(v) // 2], 2) for k, v in ((k, [x for x in v if x]) for k, v in ratios.items()) if v},
                left_out=len(ans.get("left_out", [])), unsure=len(ans.get("unsure", [])), centre=x["centre"], outer=x["outer"],
                openings=ops)


def band(o, k): return R3.S2.band(o, k).replace(">50%", "over 50%")


if __name__ == "__main__":
    out, tot = {}, {"replay": {}, "now": {}}
    for job in sys.argv[1:]:
        cache = {}; rs = [run(job, n, cache) for n in (1, 2)]
        klines = json.load(open(f"{R3.S}/w206/key-{job}.json"))["lines"]; key = {l["id"]: l for l in klines}
        print(f"\n=== {job}")
        for r in rs: print("  run", {k: v for k, v in r.items() if k not in ("openings", "refused_list")})
        lines = []
        for b in BASE[job]["lines"]:
            ids = b["ids"]; kq = b["key"]; what = next(w for i, w, _ in R3.S2.MAP[job] if (i if isinstance(i, list) else [i]) == ids)
            ours = [r["net"] if what == NET else r[what] for r in rs]
            row = dict(ids=ids, unit=b["unit"], key=kq, net_of_openings=what == NET, replay=b["replay"], replay_bands=b["replay_bands"],
                       now=ours, now_bands=[band(o, kq) for o in ours], pct=[round(100 * (o - kq) / kq, 1) for o in ours])
            for c, bs in (("replay", row["replay_bands"]), ("now", row["now_bands"])):
                for x in bs: tot[c][x] = tot[c].get(x, 0) + 1
            lines.append(row); print("  ", row)
        # the separate check: our opening area against the calibrated take-off's window and outside-door area lines
        kw = [l for l in klines if l["unit"] == "m2" and l["node"].startswith("ext_window.")]
        kd = [l for l in klines if l["unit"] == "m2" and l["node"].startswith("ext_door.")]
        chk = dict(key_window_m2=round(sum(l["quantity"] for l in kw), 2) if kw else None, key_window_ids=[l["id"] for l in kw],
                   key_door_m2=round(sum(l["quantity"] for l in kd), 2) if kd else None, key_door_ids=[l["id"] for l in kd],
                   ours_window_found=[r["found_window_area"] for r in rs], ours_all_found=[r["found_area"] for r in rs],
                   ours_all_accepted=[r["openings_off"] for r in rs])
        if kw: chk["window_bands"] = [band(o, chk["key_window_m2"]) for o in chk["ours_window_found"]]
        print("  opening check", chk)
        out[job] = {"runs": rs, "lines": lines, "opening_check": chk}
    print("\ntotals per band (per run):", json.dumps(tot, indent=1))
    out["totals"] = tot
    json.dump(out, open(f"{OUT}/scores4.json", "w"), indent=1)
