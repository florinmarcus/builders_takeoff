"""Final sums (P116): the take-off's totals against the ideal set's, top down, in plain code. No model.

NRM 1 counts the final sum most; how a person splits lines (per room, per storey, per face) does not change it.
So both take-offs are summed by unit at three levels and compared:
  job      - the whole job, per unit (all m2 together, all m together ...);
  group    - per NRM 1 group (first two levels of the code, "2.5") and unit;
  element  - per NRM 1 code ("2.5.1") and unit;
  size     - per NRM 1 code and unit, the element's size: lines whose quantities are equal (within LAYER, rounding) are
             layers of one area (brick, insulation, block on one wall) and count once; the rest (rooms, storeys,
             walls) are added. With --once (off by default, ADR 0052): the one counting rule (evals/count_once.py)
             instead, keyed lines (ours: measures; the firm's: area tags) each faces and storey once.
Firm lines get their code from the cached tags (nrm-tags.json beside the ideal set, made once by evals.judge_nrm);
ours from the section column. Lines in "item" or with no unit or quantity are left out (a sum of items says nothing).

For each firm bucket (key, unit): within tolerance (score.TOLERANCE on the sums), within 25%, and closeness
min(ours, firm) / max(ours, firm) (0 when we have nothing there). Buckets only we have are counted as "extra".
Rows go to evals/totals.csv (ids and numbers only); deterministic, so one row per job per level per label.

    python -m evals.totals --golden FOLDER --runs RUN_DIR [RUN_DIR ...] [--label TEXT]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

from evals import count_once as CO
from evals import judge as J
from evals import judge_nrm as N
from evals import run as R
from evals.score import TOLERANCE

LEDGER = Path(__file__).with_name("totals.csv")
LEVELS = ("job", "group", "element", "size")
LAYER = 0.005     # layers of one area come from one measure, so they carry the same number (rounding only);
                  # at 5% two different walls merged (F-008 firm brick 385 and render 378, P119 fix C)
UNITS = ("m", "m2", "m3", "t", "nr")
FIELDS = ["when", "label", "commit", "set", "job", "level", "golden_sha", "tag_sha", "draft_sha", "buckets",
          "within_tol", "within_25", "closeness", "extra", "firm_uncoded", "ours_uncoded"]


def key(code: str | None, level: str) -> str:
    if level == "job":
        return "all"
    if not code or not N.CODE_RE.match(code):
        return "?"
    return N.group(code) if level == "group" else N.CODE_RE.match(code).group(1)


def size(qs: list[float], layer: float = LAYER) -> float:
    """Add the distinct quantities; a quantity within `layer` of one already counted is another layer of it
    (the un-keyed part of the one counting rule, evals/count_once.py)."""
    return CO.distinct(qs, layer)


def sums(lines: list[dict], level: str, once: bool = False) -> dict[tuple[str, str], float]:
    """Per bucket and unit. At size level equal quantities count once; with once (ADR 0052) the one counting rule:
    keyed lines by faces and storey, once whatever their layers; the rest by equal areas."""
    got: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for ln in lines:
        q, u = ln.get("quantity"), ln.get("unit")
        if u in UNITS and isinstance(q, (int, float)) and q:
            got[(key(ln.get("code"), "element" if level == "size" else level), u)].append(ln)
    if level == "size" and once:
        return {k: CO.count_once(v)[k[1]] for k, v in got.items()}
    if level == "size":
        return {k: size([float(ln["quantity"]) for ln in v]) for k, v in got.items()}
    return {k: sum(float(ln["quantity"]) for ln in v) for k, v in got.items()}


def ok(ours: float, firm: float, unit: str) -> bool:
    return abs(ours - firm) <= TOLERANCE.get(unit, 0.0) * abs(firm) + 1e-9


def closeness(ours: float, firm: float) -> float:
    return min(ours, firm) / max(ours, firm) if ours > 0 and firm > 0 else 0.0


def compare(firm: list[dict], ours: list[dict], level: str, once: bool = False) -> dict:
    """One level: per firm bucket, how near our sum is. Unknown codes ("?") are left out above job level."""
    f, o = sums(firm, level, once), sums(ours, level, once)
    keys = [k for k in f if k[0] != "?"]
    rows = [{"key": k[0], "unit": k[1], "firm": round(f[k], 3), "ours": round(o.get(k, 0.0), 3)} for k in sorted(keys)]
    for r in rows:
        r["ok"] = ok(r["ours"], r["firm"], r["unit"])
        r["closeness"] = round(closeness(r["ours"], r["firm"]), 4)
        r["within_25"] = r["firm"] > 0 and 0.8 <= r["ours"] / r["firm"] <= 1.25
    return {"level": level, "buckets": len(rows), "within_tol": sum(r["ok"] for r in rows),
            "within_25": sum(r["within_25"] for r in rows),
            "closeness": round(statistics.mean(r["closeness"] for r in rows), 4) if rows else None,
            "extra": sum(1 for k in o if k[0] != "?" and k not in f), "rows": rows}


def coded(golden: Path, run: Path, job: str, once: bool = False) -> tuple[list[dict], list[dict]]:
    """Both take-offs with an NRM 1 code on each line. The firm's tags must already be cached."""
    firm = J.firm_lines(golden, job)
    tags_p = golden / job / "nrm-tags.json"
    if not tags_p.exists():
        raise SystemExit(f"{job}: no nrm-tags.json yet; run evals.judge_nrm once to tag the ideal set")
    tags = json.loads(tags_p.read_text(encoding="utf-8"))
    for ln in firm:
        ln["code"] = tags.get(N._key(ln))
    if once:
        CO.tag_firm(firm, golden, job)
    p = run / job / "plain" / "takeoff.csv"
    ours, codes = R.plain_lines(p), N.our_codes(p)
    for ln in ours:
        ln["code"] = codes.get(" ".join(str(ln.get("description") or "").split()))
    return firm, ours


def score_job(golden: Path, run: Path, job: str, once: bool = False) -> dict:
    firm, ours = coded(golden, run, job, once)
    ctx = N.context(golden, run, job)
    return {"job": job, **{k: ctx[k] for k in ("golden_sha", "set", "draft_sha")},
            "tag_sha": hashlib.sha256(N.TAG_PROMPT.read_bytes()).hexdigest()[:12],
            "firm_uncoded": sum(1 for ln in firm if N.group(ln.get("code")) is None),
            "ours_uncoded": sum(1 for ln in ours if N.group(ln.get("code")) is None),
            "levels": {lv: compare(firm, ours, lv, once) for lv in LEVELS}}


def jobs_in(runs: list[Path]) -> list[tuple[Path, str]]:
    return [(run, jd.name) for run in runs for jd in sorted(run.iterdir())
            if jd.is_dir() and R.JOB_RE.match(jd.name) and (jd / "plain" / "takeoff.csv").exists()]


def ledger_rows(res: list[dict], label: str, commit: str, when: str) -> list[dict]:
    return [{"when": when, "label": label, "commit": commit, "set": s["set"], "job": s["job"], "level": lv,
             "golden_sha": s["golden_sha"], "tag_sha": s["tag_sha"], "draft_sha": s["draft_sha"],
             **{k: s["levels"][lv][k] for k in ("buckets", "within_tol", "within_25", "closeness", "extra")},
             "firm_uncoded": s["firm_uncoded"], "ours_uncoded": s["ours_uncoded"]}
            for s in res for lv in LEVELS]


def append(rows: list[dict], path: Path = LEDGER) -> None:
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerows({k: r.get(k, "") for k in FIELDS} for r in rows)


def _pct(a, b) -> str:
    return f"{100 * a / b:.0f}%" if b else "-"


def to_markdown(res: list[dict]) -> str:
    out = ["| Job | Set | Level | Buckets | Within tolerance | Within 25% | Closeness | Extra (ours only) |",
           "|---|---|---|---|---|---|---|---|"]
    for s in res:
        for lv in LEVELS:
            c = s["levels"][lv]
            out.append(f"| {s['job']} | {s['set']} | {lv} | {c['buckets']} | {_pct(c['within_tol'], c['buckets'])} | "
                       f"{_pct(c['within_25'], c['buckets'])} | "
                       f"{'-' if c['closeness'] is None else format(100 * c['closeness'], '.0f') + '%'} | {c['extra']} |")
    out += ["", "| Set | Level | Jobs | Mean within tolerance | Mean within 25% | Mean closeness |", "|---|---|---|---|---|---|"]
    for st in sorted({s["set"] for s in res}):
        ss = [s for s in res if s["set"] == st]
        for lv in LEVELS:
            cs = [s["levels"][lv] for s in ss if s["levels"][lv]["buckets"]]
            if not cs:
                continue
            m = lambda f: statistics.mean(f(c) for c in cs)  # noqa: E731
            out.append(f"| {st} | {lv} | {len(cs)} | {100 * m(lambda c: c['within_tol'] / c['buckets']):.0f}% | "
                       f"{100 * m(lambda c: c['within_25'] / c['buckets']):.0f}% | {100 * m(lambda c: c['closeness']):.0f}% |")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.totals", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--label", help="add the rows to evals/totals.csv under this label")
    ap.add_argument("--detail", type=Path, help="write each job's buckets (codes and sums, no text) to this folder")
    ap.add_argument("--once", action="store_true",
                    help="size level by the one counting rule with firm area tags (ADR 0052; off by default)")
    a = ap.parse_args(argv)
    res = [score_job(a.golden, run, job, a.once) for run, job in jobs_in(a.runs)]
    if a.detail:
        a.detail.mkdir(parents=True, exist_ok=True)
        for s in res:
            (a.detail / f"{s['job']}.json").write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
    if a.label:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                                cwd=Path(__file__).resolve().parents[1]).stdout.strip()
        append(ledger_rows(res, a.label, commit, time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())))
    print(to_markdown(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
