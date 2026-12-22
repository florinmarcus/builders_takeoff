"""W1.215 (scratch): one change against W1.213, the heights. The parts' storey heights are heightfind.py's answers
(every elevation and section in view), checked by plain code (levels.confirm): a height whose printed numbers code
finds in the sheet's text is PRINTED; else the AI's reading is ASSUMED with a question; a height no sheet shows is
MISSING. No stand-in: a wall whose part or storey has no height takes none from the building or another part; it
has no area and is listed as not measured, with its length. Everything else is W1.213's, unchanged: the traced walls
of every storey, the wall-to-part links, the openings and how they hang (replay5.run, plain code).

Scores the same 13 lines the same way. Also prints the heights table (before, now, basis, sheet) and the side check.

    <replay5.py's environment> W1215_OUT=<heightfind.py's folder> [W1215_SIDE=<side.json>] \
        python proto/w1206/replay6.py F-007 F-008 ...
"""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
import levels as L, replay3 as R3, replay4 as R4, replay5 as R5

OUT = os.environ["W1215_OUT"]
BASE = json.load(open(f"{R5.UP}/scores5.json"))
SIDE = json.load(open(os.environ["W1215_SIDE"])) if os.environ.get("W1215_SIDE") else {}


def read(job, n):
    """One run's parts with the new heights: (parts for the model, table rows, the AI's answer, the saved parts)."""
    rid = f"{job}-S{n}"
    saved = (json.load(open(f"{R3.PARTS}/runs/{rid}/result.json")).get("stage1") or {}).get("parts", [])
    ans = json.load(open(f"{OUT}/runs/{rid}/heights.json"))
    texts = {os.path.basename(f)[:-4]: open(f).read() for f in glob.glob(f"{OUT}/sheets/{job}/X*.txt")}
    parts, rows = L.parts_for_model(saved, ans, texts)
    old = {p.get("id"): [h for h in p.get("heights", []) if isinstance(h.get("height_mm"), (int, float))] for p in saved}
    seen = {}
    for r in rows:                                   # the earlier reading's height of the same part and storey, beside it
        k = seen[r["part"]] = seen.get(r["part"], -1) + 1
        o = old.get(r["part"], [])
        r["before_mm"] = o[k]["height_mm"] if k < len(o) else None
        r["before_judged"] = bool(o[k].get("judgement")) if k < len(o) else None
    return parts, rows, ans, saved


def run(job, n, cache):
    parts, rows, ans, _ = read(job, n)
    r = R5.run(job, n, cache, parts=parts, stand_in=False)
    r.pop("same_as_replay", None); r.pop("ground_alone_gross", None); r.pop("replay_gross", None)   # W1.213's own check
    r.update(heights=rows, heights_tally=L.tally(rows), new_parts=ans.get("new_parts", []), unsure=ans.get("unsure", []))
    return r


if __name__ == "__main__":
    out, tot = {}, {"w1213": {}, "now": {}}
    for job in sys.argv[1:]:
        cache = {}; rs = [run(job, n, cache) for n in (1, 2)]
        print(f"\n=== {job}")
        for r in rs:
            print("  run", {k: v for k, v in r.items() if k not in ("refused_list", "questions", "heights", "unsure", "not_measured", "above_not_measured")})
            for h in r["heights"]:
                print("    height", r["run"], h["part"], h["storey"], "before", h["before_mm"], "judged" if h["before_judged"] else "",
                      "now", h["height_mm"], h["basis"], h["sheet"], "|", h["why"], "" if h["used"] or h["basis"] == L.MISSING else "(not used: above a missing storey)")
            print("    not measured:", len(r["not_measured"]), "walls,", r["not_measured_m"], "m; wall above not measured:",
                  r["above_not_measured_m"], "m;", "new parts:", r["new_parts"])
        lines = []
        for b in BASE[job]["lines"]:
            ids = b["ids"]; kq = b["key"]; what = next(w for i, w, _ in R3.S2.MAP[job] if (i if isinstance(i, list) else [i]) == ids)
            ours = [r["net"] if what == R4.NET else r[what] for r in rs]
            row = dict(ids=ids, unit=b["unit"], key=kq, net_of_openings=what == R4.NET, w1213=b["now"], w1213_bands=b["now_bands"], w1213_pct=b["pct"],
                       now=ours, now_bands=[R5.band(o, kq) for o in ours], pct=[round(100 * (o - kq) / kq, 1) for o in ours])
            for c, bs in (("w1213", row["w1213_bands"]), ("now", row["now_bands"])):
                for v in bs: tot[c][v] = tot[c].get(v, 0) + 1
            lines.append(row); print("  ", row)
        side = None
        if job in SIDE:                                              # a side check, never scored
            side = dict(other=SIDE[job], ours_gross=[r["gross"] for r in rs], ours_net=[r["net"] for r in rs],
                        w1213_gross=[r["gross"] for r in BASE[job]["runs"]], w1213_net=[r["net"] for r in BASE[job]["runs"]])
            print("  side check", side)
        out[job] = {"runs": rs, "lines": lines, "side_check": side}
    print("\ntotals per band (per run):", json.dumps(tot, indent=1))
    out["totals"] = tot
    json.dump(out, open(f"{OUT}/scores6.json", "w"), indent=1, default=str)
