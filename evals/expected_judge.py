"""The plain judge (W1.86, ADR 0085): our key set, measured quantities and draft against the approved expected set. Plain code,
no model, no words: a join on node + building + storey, then the ADR 0074 bands.

```
EXP/F-0xx/expected.json (approved: evals.expected_set.require)   lines: node, building, storey, unit, quantity, from
RUN/F-0xx/plain/keyset.json  ─► keyset     per expected line: found | not_found   (+ ours_only entries)
RUN/F-0xx/plain/house.json   ─► measured   per row: |ours / expected - 1| ─► b10 b25 b50 over50 | unit_mismatch |
RUN/F-0xx/plain/draft.json   ─► draft                 not_found   (+ ours_only rows)
   ─► expected-score.json + expected-score.md (default: in RUN)
```

The join, per (node, building): when either side holds it at building level (no storey, or `all`), both sides are
summed over storeys into one row (storey `all`); else one row per storey. A row's firm lines are its expected lines'
`from` refs; each gets the row's band. Ours in another unit than the expected line: unit_mismatch. The run's
buildings must be the expected set's (ids, `site` aside), else the job is refused.

A row that holds a line a person checked (`checked`, W4.14, ADR 0127) is joined the same way, then taken out of every
band and count and reported by itself, "same as the checked result" (within 10%) or "moved": it guards against change, it proves nothing.

    python -m evals.expected_judge [--expected EXP] --run RUN --job F-007 [--job F-012] [--out DIR] [--golden DRAWN]
    (no --expected: the calibrated take-offs in S3, evals.s3paths.CALIBRATED)

Everyday sessions leave out --golden: they hold only the approved calibrated take-offs, never the drawings-only set
(W1.196, design evals.md "Who reads what"). With --golden the set is also checked against the drawings-only take-off it
was built from (stale: refused); without it the report says that check was not made. A scope-basis job (ADR 0108)
always needs --golden.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from evals import answer_key as AK
from evals import expected_set as E
from evals import judge_flow as F
from evals import s3paths

OUT_JSON, OUT_MD = "expected-score.json", "expected-score.md"
SCHEMA = "expected-score.v2"            # v2 (W1.156): stages keyset, measured, draft
ALL = "all"
INV = ("found", "not_found")


class JudgeError(ValueError):
    """The inputs cannot be judged; the message says why."""



def _count_unit(u: str) -> str:
    """ADR 0110: an `item` line with a number scores as a count, so `item` and `nr` compare as one unit."""
    return "nr" if u in ("item", "nr") else u

def _read(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _storey(s) -> str | None:
    return None if s in (None, "", ALL) else s


# ---------------------------------------------------------------------------------------------------- our lines
def listed_entries(ks: dict) -> list[dict]:
    """Listed entries as (node, buildings, storeys); no buildings or no storeys: any."""
    out = []
    for e in ks.get("entries") or []:
        if e.get("outcome", "listed") != "listed" or not e.get("node"):
            continue
        out.append({"id": e.get("id"), "node": e["node"], "buildings": set(e.get("buildings") or []),
                    "storeys": {s for s in e.get("storeys") or [] if s != ALL}})
    return out


def measured_lines(measured: dict, ks: dict) -> list[dict]:
    """Our measured figures (check figures left out): node, building, storey, unit, value."""
    entries = {e.get("id"): e for e in ks.get("entries") or []}
    out = []
    for q in measured.get("quantities") or []:
        if q.get("check") is True or not _num(q.get("value")):
            continue
        e = entries.get(q.get("entry")) or {}
        node = q.get("node") or e.get("node")
        if node:
            out.append({"id": str(q.get("id")), "node": node, "building": q.get("building"),
                        "storey": _storey(q.get("storey")), "unit": E.unit(q.get("unit") or e.get("unit")),
                        "value": float(q["value"])})
    return out


def draft_lines(draft: dict) -> list[dict]:
    """Our draft lines with a quantity (total rows left out: their parts carry it)."""
    out = []
    for ln in draft.get("lines") or []:
        if ln.get("total") or not _num(ln.get("quantity")) or not ln.get("node"):
            continue
        k = ln.get("key") or {}
        out.append({"id": str(ln.get("line_id")), "node": ln["node"], "building": k.get("building"),
                    "storey": _storey(k.get("storey")), "unit": E.unit(ln.get("unit")), "value": float(ln["quantity"])})
    return out


# ----------------------------------------------------------------------------------------------------- the join
def _shares(counts: dict, n: int) -> dict:
    cum = {k: sum(counts.get(b, 0) for b in F.CUM_OF[k]) for k, _ in F.CUM}
    return {"cum": cum, "shares": {k: round(v / n, 4) if n else None for k, v in cum.items()}}


def _checked_ids(exp: dict) -> set:
    return {x["id"] for x in exp["lines"] if x.get("checked")}


def _against_checked(r: dict, checked: set) -> dict:
    """A joined row that holds a checked line: same as the checked result (within 10%), or moved from it (the rest: not
    found and another unit too)."""
    ours, want = r["ours"], r["expected"]
    return r | {"difference": None if ours is None or not want else round(ours / want - 1, 4),
                "result": "same" if r["band"] == "b10" else "moved",
                "with_unchecked": sorted(set(r["expected_ids"]) - checked)}


def keyset_found(exp: dict, ks: dict) -> dict:
    """Per expected line: found when a listed entry has its node, holds its building (or names none) and its storey
    (or names none, or the expected line is at building level)."""
    ents = listed_entries(ks)
    rows, used = [], set()
    for x in exp["lines"]:
        st = _storey(x.get("storey"))
        hit = [e for e in ents if e["node"] == x["node"]
               and (not e["buildings"] or x["building"] in e["buildings"])
               and (st is None or not e["storeys"] or st in e["storeys"])]
        used |= {e["id"] for e in hit}
        rows.append({"id": x["id"], "node": x["node"], "building": x["building"], "storey": x.get("storey"),
                     "from": x["from"], "status": "found" if hit else "not_found",
                     "entries": sorted(str(e["id"]) for e in hit)})
    exp_nodes = {x["node"] for x in exp["lines"]}
    ours_only = sorted(str(e["id"]) for e in ents if e["id"] not in used and e["node"] not in exp_nodes)
    ids = _checked_ids(exp)
    apart, rows = [r for r in rows if r["id"] in ids], [r for r in rows if r["id"] not in ids]
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in INV}
    lines = {ref: r["status"] for r in rows for ref in r["from"]}
    lc = {s: sum(1 for v in lines.values() if v == s) for s in INV}
    n = len(rows)
    return {"rows_n": n, "counts": counts, "found_share": round(counts["found"] / n, 4) if n else None,
            "firm_lines": len(lines), "line_counts": lc, "rows": rows, "ours_only": ours_only, "refs": lines,
            **({"checked": apart} if apart else {})}


def join(exp: dict, ours: list[dict]) -> dict:
    """Per (node, building): rows per storey, or one row at building level when either side has it there."""
    ex_by: dict[tuple, list[dict]] = defaultdict(list)
    for x in exp["lines"]:
        ex_by[(x["node"], x["building"])].append(x)
    our_by: dict[tuple, list[dict]] = defaultdict(list)
    for q in ours:
        our_by[(q["node"], q["building"])].append(q)
    rows, ours_only = [], []
    for k in sorted(set(ex_by) | set(our_by), key=lambda k: (str(k[0]), str(k[1]))):
        xs, qs = ex_by.get(k, []), our_by.get(k, [])
        coarse = any(_storey(x.get("storey")) is None for x in xs) or any(q["storey"] is None for q in qs)
        key_of = (lambda s: ALL) if coarse else (lambda s: _storey(s))
        cells: dict[str, dict] = {}
        for x in xs:
            c = cells.setdefault(key_of(x.get("storey")), {"x": [], "q": []})
            c["x"].append(x)
        for q in qs:
            c = cells.setdefault(key_of(q["storey"]), {"x": [], "q": []})
            c["q"].append(q)
        for st in sorted(cells):
            c = cells[st]
            r = {"node": k[0], "building": k[1], "storey": st, "ours_ids": sorted(q["id"] for q in c["q"])}
            if not c["x"]:
                ours_only.append(r | {"ours": round(sum(q["value"] for q in c["q"]), 3),
                                      "unit": c["q"][0]["unit"]})
                continue
            u = c["x"][0]["unit"]
            mine = [q for q in c["q"] if _count_unit(q["unit"]) == _count_unit(u)]
            ours = round(sum(q["value"] for q in mine), 3)
            want = round(sum(x["quantity"] for x in c["x"]), 3)
            if mine:
                band = F.band_of(ours, want)
            elif c["q"]:
                band = "unit_mismatch"
            else:
                band = "not_found"
            rows.append(r | {"unit": u, "expected": want, "ours": ours if mine else None, "band": band,
                             "expected_ids": sorted(x["id"] for x in c["x"]),
                             "from": sorted(ref for x in c["x"] for ref in x["from"])})
    ids = _checked_ids(exp)
    apart = [_against_checked(r, ids) for r in rows if ids & set(r["expected_ids"])]
    rows = [r for r in rows if not ids & set(r["expected_ids"])]
    counts = {b: sum(1 for r in rows if r["band"] == b) for b in F.BANDS}
    lines = {ref: r["band"] for r in rows for ref in r["from"]}
    lc = {b: sum(1 for v in lines.values() if v == b) for b in F.BANDS}
    return {"rows_n": len(rows), "counts": counts, **_shares(counts, len(rows)),
            "firm_lines": len(lines), "line_counts": lc, "lines": _shares(lc, len(lines)),
            "rows": rows, "ours_only": ours_only, "refs": lines, **({"checked": apart} if apart else {})}


# ------------------------------------------------------------------------------------------------------------ job
def check_buildings(exp: dict, ks: dict | None, job: str) -> None:
    if ks is None:
        return
    want = {b for b in exp.get("buildings") or [] if b != "site"}
    have = {b.get("id") for b in ks.get("buildings") or [] if b.get("id") and b.get("id") != "site"}
    if want and have != want:
        raise JudgeError(f"{job}: the run's buildings {sorted(have)} are not the expected set's {sorted(want)}; "
                         f"no join by guess")


def score_job(exp_root: Path, golden: Path | None, run: Path, job: str) -> dict:
    try:
        key = E.require(exp_root, golden, job)
    except E.NotExpectedSet as e:
        raise JudgeError(str(e)) from e
    plain = run / job / "plain"
    ks, hs = _read(plain / "keyset.json"), _read(plain / "house.json")
    dr = _read(plain / "draft.json") or _read(run / job / "draft.json")

    def one(exp: dict) -> dict:
        check_buildings(exp, ks, job)
        n = len(_checked_ids(exp))
        return {"job": job, "expected_lines": len(exp["lines"]), **({"checked_lines": n} if n else {}), "not_scored": len(exp.get("not_scored") or []),
                "keyset": keyset_found(exp, ks) if ks is not None else None,
                "measured": join(exp, measured_lines(hs, ks or {})) if hs is not None else None,
                "draft": join(exp, draft_lines(dr)) if dr is not None else None}
    res = one(AK.scored(key))                            # W1.199: unagreed our lines are gaps, not scored
    if key.get("schema") == AK.SCHEMA:                   # W1.200: every score also shown on the firm's lines alone
        res["firm_only"] = one(AK.scored(key, ours=False))
    return res


def score(exp_root: Path, golden: Path | None, run: Path, jobs: list[str]) -> dict:
    return {"schema": SCHEMA, "adr": E.ADR, "run": run.name, "expected": Path(exp_root).name,
            "stale_checked": golden is not None,             # W1.196: only with the drawings-only set
            "jobs": {j: score_job(exp_root, golden, run, j) for j in sorted(jobs)}}


def _checked_table(res: dict) -> list[str]:
    """The rows held against a line a person checked: the count, then one by one; nothing when there are none."""
    counts, rows = [], []
    for j, s in res["jobs"].items():
        for st in ("measured", "draft"):
            apart = (s.get(st) or {}).get("checked") or []
            same = sum(1 for r in apart if r["result"] == "same")
            if apart:
                counts.append(f"- {j}, {st}: {same} same as the checked result, {len(apart) - same} moved from the checked result")
            for r in apart:
                d = r["band"].replace("_", " ") if r["difference"] is None else f"{100 * r['difference']:+.1f}%"
                also = f" (also adds up lines nobody checked: {', '.join(r['with_unchecked'])})" if r["with_unchecked"] else ""
                rows.append(f"| {j} | {st} | {', '.join(r['expected_ids'])} | {r['expected']} | "
                            f"{'' if r['ours'] is None else r['ours']} | {d} | {r['result']}{also} |")
        ks = (s.get("keyset") or {}).get("checked") or []
        if ks:
            counts.append(f"- {j}, keyset: {sum(1 for r in ks if r['status'] == 'found')} of {len(ks)} checked lines found")
    if not counts:
        return []
    return ["", "## Against the checked results", "",
            "Lines of ours that a person checked on the drawing, in no band above (ADR 0127). Same: within 10%. This guards "
            "against change; it is no proof that we are right.", "", *counts, "",
            "| Job | Stage | Line | Checked | Ours | Difference | Result |", "|---|---|---|---|---|---|---|"] + rows


def to_markdown(res: dict) -> str:
    out = [f"# Expected-set score: {res['run']} (ADR 0085, plain join)", "",
           "| Job | Stage | Rows | Within 10% | Within 25% | Within 50% | Over 50% | Unit mismatch | Not found | "
           "Ours only |", "|---|---|---|---|---|---|---|---|---|---|"]
    for j, s0 in res["jobs"].items():
        # W1.200: on a v4 key every score is shown twice: the firm's lines plus ours, and the firm's lines alone
        for label, s in ((j, s0),) + (((f"{j} firm only", s0["firm_only"]),) if s0.get("firm_only") else ()):
            inv = s.get("keyset")
            if inv:
                out.append(f"| {label} | keyset | {inv['rows_n']} | found {inv['counts']['found']}/{inv['rows_n']} "
                           f"| | | | | {inv['counts']['not_found']} | {len(inv['ours_only'])} |")
            for st in ("measured", "draft"):
                v = s.get(st)
                if not v:
                    continue
                n, c, cum = v["rows_n"], v["counts"], v["cum"]
                pct = lambda k: f"{cum[k]}/{n} = {round(100 * cum[k] / n)}%" if n else "-"
                out.append(f"| {label} | {st} | {n} | {pct('le10')} | {pct('le25')} | {pct('le50')} | {c['over50']} | "
                           f"{c['unit_mismatch']} | {c['not_found']} | {len(v['ours_only'])} |")
    out += _checked_table(res)
    if not res.get("stale_checked", True):
        out += ["", "Not checked: whether the drawings-only take-off changed since these were built (no --golden)."]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.expected_judge", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", type=Path, help="answer-key builder only: the drawings-only set, for the staleness check")
    ap.add_argument("--expected", default=None,
                    help="the expected set folder: local or s3://; default: the calibrated take-offs "
                         "(evals.s3paths.CALIBRATED, data-map.md)")
    ap.add_argument("--run", required=True, type=Path)
    ap.add_argument("--job", action="append", required=True)
    ap.add_argument("--out", type=Path, help="folder for expected-score.json and .md (default: the run)")
    a = ap.parse_args(argv)
    try:
        res = score(s3paths.local_dir(a.expected), a.golden, a.run, a.job)   # copied once, then local
    except JudgeError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    out = a.out or a.run
    out.mkdir(parents=True, exist_ok=True)
    (out / OUT_JSON).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    md = to_markdown(res)
    (out / OUT_MD).write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
