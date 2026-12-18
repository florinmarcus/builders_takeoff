"""AI mode of the full circle on the flavoured Duplex: the real drawing expert and drawing checker (subagents of a
Claude session, the same prompts as the real-plan run) label each flavour's candidates; code scores them against the
reference's truth. Design: architecture/design/bim-reader.md, "The loop that stops us going in circles".

Our code calls no model API (rule 5): this tool writes tiles and reads answers; the session runs the subagents.

    python tools/duplex_ai_run.py prepare --out /tmp/duplex-ai-a            # tiles per flavour (hatch style)
    python tools/duplex_ai_run.py check-ids --out DIR --flavour F --expert E.json   # {tile: ids} for the checker
    python tools/duplex_ai_run.py score --out DIR --flavour F --expert E.json --checker C.json
    python tools/duplex_ai_run.py --check RUN_A RUN_B      # the noise band against evals/duplex_ai_baseline.json
    python tools/duplex_ai_run.py --update RUN_A RUN_B
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from real_run import (
    worse_in_band,
)

BASELINE = ROOT / "evals" / "duplex_ai_baseline.json"
STYLE = "hatch"
FLAVOURS = {"plain": (), "floor_pattern": ("floor_pattern",), "site_line": ("site_line",),
            "all": ("floor_pattern", "site_line")}
GATED = {"real_walls_kept": 1, "noise_thrown_out": 1, "paired_within_10": 1, "closed": 1,
         "wrong_labels": -1, "false_missed_here": -1}


def _duplex():
    import hashlib
    import os
    cache = Path(os.environ.get("BT_BIM_CACHE", Path.home() / ".cache" / "builders-takeoff" / "bim"))
    path = next(cache.glob("duplex-*.ifc"), None)
    if path is None:
        raise SystemExit("the pinned Duplex model is not cached: run `uv run pytest -m bim tests/test_bim_plans.py`")
    import ifcopenshell

    from tests.test_bim_plans import DUPLEX_SHA256
    if hashlib.sha256(path.read_bytes()).hexdigest() != DUPLEX_SHA256:
        raise SystemExit("the cached Duplex model is not the pinned one")
    return ifcopenshell.open(str(path))


def prepare(out: Path) -> dict:
    from evals.duplex_ai import prepare_flavour
    m = _duplex()
    got = {}
    for name, fl in FLAVOURS.items():
        p = prepare_flavour(m, STYLE, fl, Path(out) / name)
        got[name] = {"candidates": p["candidates"], "tiles": p["tiles"]}
    return got


def check_ids(out: Path, flavour: str, expert_file: Path) -> dict:
    from bim.reader.expert import check_ids_for, checker_tiles
    d = Path(out) / flavour / "job"
    need, _ = check_ids_for(d, json.loads(Path(expert_file).read_text()))
    return checker_tiles(d, need)


def score(out: Path, flavour: str, expert_file: Path, checker_file: Path) -> dict:
    """One round, final: the expert's labels after the checker; the AI scored against the truth."""
    from evals.duplex_ai import close_flavour, score_ai
    d = Path(out) / flavour
    expert, checker = json.loads(Path(expert_file).read_text()), json.loads(Path(checker_file).read_text())
    t = json.loads((d / "truth.json").read_text())
    r, within, walls = close_flavour(_duplex(), d, expert, checker, final_round=True)
    row = score_ai(t["labels"], expert.get("labels", {}), checker.get("labels", {}), expert.get("missed_here", []),
                   set(t["truly_missing"]), within, walls, r.closed)
    row["problems"] = r.problems
    (d / "result.json").write_text(json.dumps(row, indent=1, sort_keys=True) + "\n")
    return row


def summary_of(out: Path) -> dict[str, dict]:
    rows = {}
    for name in FLAVOURS:
        f = Path(out) / name / "result.json"
        if f.exists():
            rows[name] = json.loads(f.read_text())
    return rows


def check(baseline: dict, runs: list[dict]) -> list[str]:
    worse = []
    for name, base in sorted(baseline["flavours"].items()):
        if any(name not in r for r in runs):
            worse.append(f"{name}: not in the run")
            continue
        for k, sign in GATED.items():
            b, n = [x[k] for x in base], [r[name][k] for r in runs]
            if worse_in_band(b, n, sign):
                worse.append(f"{name}: {k} {b} -> {n}")
    return worse


def ratchet(mode: str, run_dirs: list[Path], baseline_file: Path = BASELINE) -> int:
    if len(run_dirs) != 2:
        print("FAIL: two runs a side (the noise band)")
        return 1
    runs = [summary_of(d) for d in run_dirs]
    base = json.loads(Path(baseline_file).read_text()) if Path(baseline_file).exists() else {"flavours": {}}
    head = ["flavour"] + [f"{k} (base -> run)" for k in GATED]
    print("| " + " | ".join(head) + " |\n|" + "---|" * len(head))
    for name in FLAVOURS:
        b = base["flavours"].get(name)
        cells = [name] + [(", ".join(str(x[k]) for x in b) if b else "-") + " -> " +
                          ", ".join(str(r.get(name, {}).get(k, "-")) for r in runs) for k in GATED]
        print("| " + " | ".join(cells) + " |")
    worse = check(base, runs)
    if worse:
        print("FAIL: " + "; ".join(worse))
        return 1
    if mode == "update":
        if any(set(FLAVOURS) - set(r) for r in runs):
            print("FAIL: every flavour needs two runs")
            return 1
        keep = [k for k in GATED]
        base = {**base, "flavours": {n: [{k: r[n][k] for k in keep} for r in runs] for n in FLAVOURS}}
        Path(baseline_file).write_text(json.dumps(base, indent=1, sort_keys=True) + "\n")
        print(f"baseline updated: {baseline_file}")
        return 0
    print("PASS: no flavour worse than the noise band")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", nargs=2, metavar="RUN_DIR")
    ap.add_argument("--update", nargs=2, metavar="RUN_DIR")
    ap.add_argument("--baseline", default=str(BASELINE))
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("prepare")
    p.add_argument("--out", required=True)
    c = sub.add_parser("check-ids")
    s = sub.add_parser("score")
    for x in (c, s):
        x.add_argument("--out", required=True)
        x.add_argument("--flavour", required=True, choices=sorted(FLAVOURS))
        x.add_argument("--expert", required=True)
    s.add_argument("--checker", required=True)
    a = ap.parse_args(argv)
    if a.check or a.update:
        return ratchet("check" if a.check else "update", [Path(d) for d in (a.check or a.update)], Path(a.baseline))
    if a.cmd is None:
        ap.error("a command, or --check / --update")
    if Path(a.out).resolve().is_relative_to(ROOT):
        raise SystemExit("refused: --out must be outside git")
    if a.cmd == "prepare":
        print(json.dumps(prepare(Path(a.out)), indent=1))
    elif a.cmd == "check-ids":
        print(json.dumps(check_ids(Path(a.out), a.flavour, Path(a.expert))))
    else:
        print(json.dumps(score(Path(a.out), a.flavour, Path(a.expert), Path(a.checker)), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
