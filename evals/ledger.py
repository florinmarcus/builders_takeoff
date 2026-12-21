"""The score ledger (P109): one row per job per judge run, in git. Opaque job ids and numbers only.

Headline: coverage (same + covers, judge v2, ADR 0030). Guards: same, quantities within tolerance on same pairs,
our lines no firm line points to (unpaired), cost. Each row records what it was scored with (golden file hash,
judge, tag and draft prompt hashes, commit), so a change in any of them is a break in the series, not a jump.
Work set and holdout are always apart. Means are across jobs, not lines.

One score only (Florin, 15 Dec 2026, ADR 0073): every row is scored on the drawings-only golden set (column drawn =
"set"). Rows from before, scored on the full firm set, stay in the CSV as history; the table hides them, and
--history shows them labelled "old". Never quote, compare or report a full-set number.

Quantity rows (ADR 0053, bands ADR 0074): one row per job per draft, with the counting mode (plain or once) and the
hashes of the counting and tag rules. Scores are bands, by number only, never a word label: the count of firm lines
in each exclusive band (<=10%, 10-25%, 25-50%, >50%, unit mismatch, not found) and the cumulative shares within 10,
25 and 50%, of lines and of his counted money. Rows from before the bands keep their one number (qty_right,
money_right), shown as "within 25%". They come from the saved judge matches (judge-flow.json, stamped with its mode;
no model) and have no coverage columns.

    python -m evals.ledger [--label TEXT] [--set work|holdout] [--history]   # the table: per label, per job, mean of runs
    python -m evals.ledger add-qty --golden IDEAL --weights DIR --runs RUN [RUN ...] --label TEXT [--once] [--join] [--pull]
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
from pathlib import Path

LEDGER = Path(__file__).with_name("scores.csv")
SET = "set"                                        # column drawn: scored on the drawings-only set (ADR 0073)
OLD = {"": " (old: full firm set, not a score)", "yes": " (old: ADR 0060 tag on the full set)"}
from evals.run import HOLDOUT                     # AGENTS.md: fixed split, seed 20261203, and the second firm's
FIELDS = ["when", "label", "commit", "set", "job", "run", "golden_sha", "judge_sha", "tag_sha", "draft_sha",
          "review_sha", "firm_lines", "ours_lines", "covered", "same", "covers", "qty_comparable", "qty_ok",
          "unpaired_ours", "judge_usd", "draft_usd", "qty_lines", "qty_right", "money_right", "count_mode",
          "count_rules", "tags_rules", "drawing_lines", "drawing_covered", "drawn",
          # bands (W1.52, ADR 0074): exclusive counts, then cumulative shares of lines and of his counted money
          "b10", "b25", "b50", "over50", "unit_mismatch", "not_found", "qty_le10", "qty_le25", "qty_le50",
          "money_le10", "money_le25", "money_le50"]
BAND_FIELDS = ("b10", "b25", "b50", "over50", "unit_mismatch", "not_found")
CUM_KEYS = ("le10", "le25", "le50")
CUM_WORDS = {"le10": "within 10%", "le25": "within 25%", "le50": "within 50%"}
EXCL_WORDS = {"b10": "<=10%", "b25": "10-25%", "b50": "25-50%", "over50": ">50%", "unit_mismatch": "unit mismatch",
              "not_found": "not found"}
TARGET = "100% within 10%"                       # Florin 15 Dec (ADR 0083): lines and money


def _upgrade(path: Path) -> None:
    """Rewrite an older ledger whose header lacks today's columns (old rows keep their values, new columns empty)."""
    if not path.exists():
        return
    with open(path, encoding="utf-8", newline="") as f:
        head = next(csv.reader(f), [])
    if head == FIELDS:
        return
    rows = read(path)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) or "" for k in FIELDS})


def append(rows: list[dict], path: Path = LEDGER) -> None:
    """Every new row is scored on the drawings-only set (the scorers refuse any other golden folder, ADR 0073)."""
    _upgrade(path)
    rows = [r | {"drawn": SET} for r in rows]
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def read(path: Path = LEDGER) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _share(a, b) -> float | None:
    a, b = float(a or 0), float(b or 0)
    return a / b if b else None


def headline(r: dict) -> bool:
    """Scored on the drawings-only set (ADR 0073). Older rows (the full firm set, or ADR 0060's tag on it) stay in
    the CSV as history and are never shown without --history."""
    return r.get("drawn") == SET


def is_qty(r: dict) -> bool:
    return bool(r.get("count_mode")) and not r.get("firm_lines")


def qty_rows(golden: Path, wdir: Path, runs: list[Path], label: str, commit: str, when: str, once: bool = False,
             st: str = "work", join: bool = False, pull: bool = False) -> list[dict]:
    """One ledger row per job per draft: quantity right and money right from the saved judge matches, under the
    count mode asked for (once: groups rebuilt by count_once; plain: the saved groups, refused if not plain)."""
    import hashlib
    from evals import judge_flow as F
    from evals import money_right as M
    from evals import run as R
    out = []
    for run in runs:
        for jd in sorted(p for p in run.iterdir() if (p / "plain" / F.OUT_FILE).exists() and R.JOB_RE.match(p.name)):
            if jd.name in HOLDOUT and st == "work":
                raise SystemExit(f"{jd.name} is holdout: use --set holdout")
            groups, s = M.regroup(golden, jd, once, join=join, pull=pull)
            m = M.job_money(golden, wdir, jd, once, join=join, pull=pull)
            s = s | {"qty_lines": m["qty_lines"], "qty_right": m["qty_right"]}
            n = m["qty_lines"]
            bands = {b: m["bands"][b] for b in BAND_FIELDS}
            bands |= {f"qty_{k}": round(m["bands_within"][k] / n, 4) if n else "" for k in CUM_KEYS}
            bands |= {f"money_{k}": "" if m["money_within"][k] is None else m["money_within"][k] for k in CUM_KEYS}
            ideal = golden / jd.name / "takeoff.csv"
            out.append({"when": when, "label": label, "commit": commit, "set": st, "job": jd.name, "run": run.name,
                        "golden_sha": hashlib.sha256(ideal.read_bytes()).hexdigest()[:12] if ideal.exists() else "",
                        "qty_lines": s.get("qty_lines"), "qty_right": s.get("qty_right"),
                        "money_right": "" if m["money_right"] is None else m["money_right"],
                        "count_mode": s["count_mode"] if (s.get("judge_mode") or "pair") == "pair"
                        else f"{s['judge_mode']}-{s['count_mode']}",          # node judge rows never mix (ADR 0056)
                        "count_rules": s.get("count_rules") or "",
                        "tags_rules": s.get("tags_rules") or "", "drawn": SET} | bands)
    return out


def _f(x) -> float | None:
    return None if x in (None, "") else float(x)


def row_bands(r: dict) -> dict:
    """One quantity row as bands: {"le10".."le50": line share, "money_le10"..: money share, band: count}. A row from
    before the bands has only its within 25% value (qty_right, money_right); the other bands are None."""
    n = float(r.get("qty_lines") or 0)
    if r.get("qty_le25") not in (None, ""):
        out = {k: _f(r.get(f"qty_{k}")) for k in CUM_KEYS} | {f"money_{k}": _f(r.get(f"money_{k}")) for k in CUM_KEYS}
        return out | {b: _f(r.get(b)) for b in BAND_FIELDS}
    out = {k: None for k in CUM_KEYS} | {f"money_{k}": None for k in CUM_KEYS} | {b: None for b in BAND_FIELDS}
    return out | {"le25": float(r["qty_right"] or 0) / n if n else None, "money_le25": _f(r.get("money_right"))}


def _mean(xs) -> float | None:
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


def _num(x) -> str:
    return "-" if x is None else f"{x:.1f}".rstrip("0").rstrip(".")


def qty_table(rows: list[dict]) -> str:
    """Per (label, mode, set, job): the bands, mean of the drafts; then the mean across jobs. Band words only: the
    cumulative shares within 10, 25, 50% of lines and of money, and the mean count in each exclusive band."""
    g: dict[tuple, list[dict]] = {}
    for r in rows:
        mode = r["count_mode"] + OLD.get(r.get("drawn") or "", "")        # old rows only with --history
        g.setdefault((r["label"], mode, r["set"], r["job"]), []).append(r)
    cum = " | ".join(CUM_WORDS[k] for k in CUM_KEYS)
    lines = [f"| Label | Mode | Set | Job | Drafts | Lines | {cum} | "
             + " | ".join(EXCL_WORDS[b] for b in BAND_FIELDS) + f" | Money {cum} |",
             "|---|---|---|---|---|---|" + "---|" * (len(CUM_KEYS) * 2 + len(BAND_FIELDS))]
    by: dict[tuple, list[dict]] = {}
    for (label, mode, st, job), rs in sorted(g.items()):
        bs = [row_bands(r) for r in rs]
        m = {k: _mean(b[k] for b in bs) for k in bs[0]}
        n = _mean(float(r["qty_lines"] or 0) for r in rs)
        lines.append(f"| {label} | {mode} | {st} | {job} | {len(rs)} | {_num(n)} | "
                     + " | ".join(_pct(m[k]) for k in CUM_KEYS) + " | "
                     + " | ".join(_num(m[b]) for b in BAND_FIELDS) + " | "
                     + " | ".join(_pct(m[f"money_{k}"]) for k in CUM_KEYS) + " |")
        by.setdefault((label, mode, st), []).append(m)
    lines += ["", f"| Label | Mode | Set | Jobs | Mean lines {cum} | Mean money {cum} (priced jobs) | Target |",
              "|---|---|---|---|" + "---|" * (len(CUM_KEYS) * 2) + "---|"]
    for (label, mode, st), v in by.items():
        lines.append(f"| {label} | {mode} | {st} | {len(v)} | "
                     + " | ".join(_pct(_mean(m[k] for m in v)) for k in CUM_KEYS) + " | "
                     + " | ".join(_pct(_mean(m[f"money_{k}"] for m in v)) for k in CUM_KEYS) + f" | {TARGET} |")
    return "\n".join(lines) + "\n"


def table(rows: list[dict]) -> list[dict]:
    """Per (label, set, job): mean and spread of the runs; then per (label, set): the mean across jobs."""
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        label = r["label"] + ("" if headline(r) else OLD.get(r.get("drawn") or "", " (old)"))
        groups.setdefault((label, r["set"], r["job"]), []).append(r)
    out = []
    for (label, st, job), rs in groups.items():
        cov = [_share(r["covered"], r["firm_lines"]) for r in rs]
        out.append({"label": label, "set": st, "job": job, "runs": len(rs),
                    "coverage": statistics.mean(cov), "spread": max(cov) - min(cov),
                    "same": statistics.mean(_share(r["same"], r["firm_lines"]) for r in rs),
                    "qty_ok": statistics.mean(x for x in (_share(r["qty_ok"], r["qty_comparable"]) for r in rs)
                                              if x is not None) if any(r["qty_comparable"] not in ("", "0")
                                                                       for r in rs) else None,
                    "unpaired": statistics.mean(_share(r["unpaired_ours"], r["ours_lines"]) for r in rs),
                    "usd": statistics.mean(float(r["judge_usd"] or 0) for r in rs) + float(rs[0]["draft_usd"] or 0),
                    # beside the headline: coverage on the firm lines tagged drawing-sourced (None: not tagged)
                    "drawing": statistics.mean(d) if (d := [x for x in (
                        _share(r.get("drawing_covered"), r.get("drawing_lines")) if r.get("drawing_lines") not in
                        (None, "", "0") else None for r in rs) if x is not None]) else None,
                    "when": max(r["when"] for r in rs)})
    return out


def _pct(x) -> str:
    return "-" if x is None else f"{100 * x:.0f}%"


def to_markdown(rows: list[dict]) -> str:
    t = table(rows)
    lines = ["| Label | Set | Job | Runs | Coverage | Drawing-only | Spread | Same | Qty ok | Unpaired ours | $ |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    by: dict[tuple, list[dict]] = {}
    for r in sorted(t, key=lambda r: (r["when"], r["label"], r["set"], r["job"])):
        lines.append(f"| {r['label']} | {r['set']} | {r['job']} | {r['runs']} | {_pct(r['coverage'])} | "
                     f"{_pct(r['drawing'])} | {100 * r['spread']:.0f} pts | {_pct(r['same'])} | {_pct(r['qty_ok'])} | "
                     f"{_pct(r['unpaired'])} | {r['usd']:.2f} |")
        by.setdefault((r["label"], r["set"]), []).append(r)
    lines += ["", "| Label | Set | Jobs | Mean coverage | Mean drawing-only | Mean same | Mean qty ok | Mean unpaired |",
              "|---|---|---|---|---|---|---|---|"]
    for (label, st), rs in by.items():
        q = [r["qty_ok"] for r in rs if r["qty_ok"] is not None]
        dr = [r["drawing"] for r in rs if r["drawing"] is not None]
        lines.append(f"| {label} | {st} | {len(rs)} | {_pct(statistics.mean(r['coverage'] for r in rs))} | "
                     f"{_pct(statistics.mean(dr) if dr else None)} | {_pct(statistics.mean(r['same'] for r in rs))} | {_pct(statistics.mean(q) if q else None)} | "
                     f"{_pct(statistics.mean(r['unpaired'] for r in rs))} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["add-qty"]:
        import subprocess
        from datetime import datetime, timezone
        ap = argparse.ArgumentParser(prog="python -m evals.ledger add-qty")
        ap.add_argument("--golden", required=True, type=Path)
        ap.add_argument("--weights", required=True, type=Path)
        ap.add_argument("--runs", required=True, nargs="+", type=Path)
        ap.add_argument("--label", required=True)
        ap.add_argument("--once", action="store_true", help="count mode once (ADR 0052); default plain")
        ap.add_argument("--set", default="work", choices=("work", "holdout"))
        ap.add_argument("--join", action="store_true", help="our storey lines of one total join their sibling's group (E41)")
        ap.add_argument("--pull", action="store_true", help="our unmatched lines join the one group of their item family; a firm group with no line of ours takes its one candidate (ADR 0081)")
        a = ap.parse_args(argv[1:])
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        when = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
        rows = qty_rows(a.golden, a.weights, a.runs, a.label, commit, when, a.once, a.set, a.join, a.pull)
        append(rows)
        print(qty_table(rows))
        return 0
    ap = argparse.ArgumentParser(prog="python -m evals.ledger", description=__doc__.split("\n")[0])
    ap.add_argument("--label")
    ap.add_argument("--set", choices=("work", "holdout"))
    ap.add_argument("--history", action="store_true",
                    help="also the old rows scored on the full firm set, labelled; never a headline (ADR 0073)")
    a = ap.parse_args(argv)
    rows = [r for r in read() if (not a.label or r["label"] == a.label) and (not a.set or r["set"] == a.set)
            and (a.history or headline(r))]
    cov, qty = [r for r in rows if not is_qty(r)], [r for r in rows if is_qty(r)]
    print((to_markdown(cov) if cov else "") + ("\n" + qty_table(qty) if qty else "") if rows else "no rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
