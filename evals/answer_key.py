"""The answer key v4 (W1.199, ADR 0105, 0106): the expected set plus OUR lines measured from the drawings, each line
marked by source, with a confidence and its evidence, and the job's EXPECTED GAPS. Plain code, no model.

```
EXP_V3/F-0xx/expected.json  (built by evals.expected_set: the firm's drawings-only lines, in our terms)
  + edits.json   (made outside git, from the drawings):
      removed  firm refs not on the drawings (ADR 0105 rule 2), each with why + evidence
      ours     our measured lines: node, building, storey, unit, quantity, confidence, evidence {pages, how},
               replaces (the firm refs it stands for), default (a stated default, always with its gap)
      gaps     the questions to the estimator: id, question, why, evidence, lines it affects, default answer
  ─► build    firm lines: source firm, confidence from the two runs (agreed high, verified medium), evidence = firm refs;
              a firm line whose refs are all removed or replaced leaves the key; half removed is refused
  ─► check    every rule below; a key with a problem is refused, never repaired
  ─► EXP_V4/F-0xx/expected.json + expected.md, marker row (not approved)
  ─► approve  python -m evals.expected_set approve --out EXP_V4 --job F-0xx --by "Florin <date>"
scorers: expected_set.require(EXP_V4, DRAWN, job) also runs check() on a v4 key
```

    python -m evals.answer_key build --base EXP_V3 --edits EDITS.json --golden DRAWN --out EXP_V4 --job F-009

No firm text is written to git (AGENTS.md rule 1): edits.json lives beside the key, outside the repo.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import expected_set as E

SCHEMA, ADRS = "expected.v4", ("0105", "0106")
SOURCES = ("firm", "ours")
CONFIDENCE = ("high", "medium", "low")
HOW_CONFIDENCE = {"agreed": "high", "verified": "medium"}       # a firm line's confidence from the two rewrite runs
LINE_KEYS = ("id", "node", "building", "storey", "unit", "quantity")
GAP_KEYS = ("id", "question", "why", "evidence", "lines", "default")


class NotAnswerKey(E.NotExpectedSet):
    """The answer key cannot be built or used; the message says why."""


def _evidence_ok(ev) -> bool:
    return isinstance(ev, dict) and bool(ev.get("pages")) and bool(str(ev.get("how") or "").strip())


def check(key: dict) -> list[str]:
    """Every problem in a v4 key, plain words. Empty means usable."""
    out: list[str] = []
    lines = key.get("lines") or []
    ids = [ln.get("id") for ln in lines]
    if len(set(ids)) != len(ids):
        out.append("line ids repeat")
    gaps = key.get("gaps") or []
    gap_ids = [g.get("id") for g in gaps]
    if len(set(gap_ids)) != len(gap_ids):
        out.append("gap ids repeat")
    for ln in lines:
        lid = ln.get("id")
        for k in LINE_KEYS:
            if k not in ln:
                out.append(f"{lid}: no {k}")
        if ln.get("source") not in SOURCES:
            out.append(f"{lid}: source must be one of {SOURCES}")
        if ln.get("confidence") not in CONFIDENCE:
            out.append(f"{lid}: confidence must be one of {CONFIDENCE}")
        if ln.get("source") == "ours" and not _evidence_ok(ln.get("evidence")):
            out.append(f"{lid}: our line needs evidence with pages and how")
        if ln.get("source") == "firm" and not (ln.get("from") or []):
            out.append(f"{lid}: a firm line needs the firm refs it came from")
        if ln.get("default"):
            if not any(lid in (g.get("lines") or []) for g in gaps):
                out.append(f"{lid}: a default line needs a gap that names it (ADR 0106 rule 3)")
            if ln.get("confidence") == "high":
                out.append(f"{lid}: a default is never high confidence")
    known = set(ids)
    for g in gaps:
        gid = g.get("id") or "?"
        for k in GAP_KEYS:
            if k not in g:
                out.append(f"gap {gid}: no {k}")
        if not str(g.get("question") or "").strip():
            out.append(f"gap {gid}: no question to the estimator")
        if not _evidence_ok(g.get("evidence")):
            out.append(f"gap {gid}: needs evidence with pages and how")
        for lid in g.get("lines") or []:
            if lid not in known:
                out.append(f"gap {gid}: names line {lid}, not in the key")
    for r in key.get("removed") or []:
        if not str(r.get("why") or "").strip() or not _evidence_ok(r.get("evidence")):
            out.append(f"removed {r.get('ref')}: needs why and evidence with pages and how")
    return out


def build(base: dict, edits: dict) -> dict:
    """The v4 key from a v3 expected set and the edits. Refuses a firm line only partly removed or replaced."""
    removed = {r["ref"]: r for r in edits.get("removed") or []}
    ours = edits.get("ours") or []
    replaced = {ref: o["id"] for o in ours for ref in o.get("replaces") or []}
    both = set(removed) & set(replaced)
    if both:
        raise NotAnswerKey(f"refs both removed and replaced: {sorted(both)}")
    gone = set(removed) | set(replaced)
    known = {r for ln in base.get("lines") or [] for r in ln.get("from") or []}
    known |= {n.get("ref") for n in base.get("not_scored") or []}
    unknown = sorted(gone - known)
    if unknown:
        raise NotAnswerKey(f"removed or replaced refs not in the expected set: {unknown}")
    lines = []
    for ln in base.get("lines") or []:
        refs = set(ln.get("from") or [])
        hit = refs & gone
        if hit and hit != refs:
            raise NotAnswerKey(f"{ln.get('id')}: only some of its firm refs are removed or replaced ({sorted(hit)}); "
                               f"replace the whole line")
        if hit:
            continue
        if ln.get("how") not in HOW_CONFIDENCE:
            raise NotAnswerKey(f"{ln.get('id')}: how {ln.get('how')!r} is not one of {sorted(HOW_CONFIDENCE)}")
        lines.append(ln | {"source": "firm", "confidence": HOW_CONFIDENCE[ln["how"]],
                           "evidence": {"firm_refs": ln.get("from") or []}})
    taken = {ln["id"] for ln in lines}
    for o in ours:
        if o.get("id") in taken:
            raise NotAnswerKey(f"our line {o.get('id')}: id already used by a firm line")
        lines.append(o | {"source": "ours"})
    not_scored = [n for n in base.get("not_scored") or [] if n.get("ref") not in gone]
    key = {k: v for k, v in base.items() if k not in ("lines", "not_scored", "schema", "adr", "inputs")}
    key |= {"schema": SCHEMA, "adr": list(ADRS), "lines": lines, "not_scored": not_scored,
            "removed": list(removed.values()), "gaps": edits.get("gaps") or [],
            "counts": (base.get("counts") or {}) | {"key_lines": len(lines), "ours": len(ours),
                                                     "removed": len(removed), "gaps": len(edits.get("gaps") or [])}}
    problems = check(key)
    if problems:
        raise NotAnswerKey("; ".join(problems))
    return key


def table(key: dict) -> str:
    """expected.md for Florin: numbers, nodes, units, sources and gaps only."""
    out = [f"# {key.get('job')}: answer key ({SCHEMA})", "",
           f"{len(key['lines'])} lines, {key['counts'].get('ours', 0)} ours, {len(key['removed'])} removed, "
           f"{len(key['gaps'])} gaps", "",
           "| id | source | node | building | storey | unit | quantity | confidence |",
           "|---|---|---|---|---|---|---|---|"]
    for ln in key["lines"]:
        out.append(f"| {ln['id']} | {ln['source']}{' (default)' if ln.get('default') else ''} | {ln['node']} | "
                   f"{ln['building']} | {ln['storey']} | {ln['unit']} | {ln['quantity']} | {ln['confidence']} |")
    out += ["", "## Gaps", "", "| id | lines | default |", "|---|---|---|"]
    out += [f"| {g['id']} | {', '.join(g['lines'])} | {g['default']} |" for g in key["gaps"]]
    out += ["", "## Removed (not on the drawings)", ""] + [f"- {r['ref']}" for r in key["removed"]]
    return "\n".join(out) + "\n"


def save(out: Path, golden: Path, job: str, key: dict, inputs: dict) -> Path:
    """Write expected.json and expected.md, and the job's marker row, not approved; the marker carries the v4 schema."""
    jd = Path(out) / job
    key = key | {"inputs": inputs}
    E._write(jd / E.EXPECTED, key)
    (jd / E.TABLE).write_text(table(key), encoding="utf-8")
    mp = Path(out) / E.MARKER
    m = E._read(mp) or {"jobs": {}}
    m["schema"], m["adr"] = SCHEMA, list(ADRS)
    m["jobs"][job] = {"expected_sha256": E._sha(jd / E.EXPECTED), "drawn_takeoff_sha256": E.drawn_sha(golden, job),
                      "drawn_set": Path(golden).name, "approved": None}
    E._write(mp, m)
    return jd / E.EXPECTED


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.answer_key", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="a v4 answer key from a v3 expected set and an edits file")
    b.add_argument("--base", required=True, type=Path, help="the v3 expected set folder")
    b.add_argument("--edits", required=True, type=Path, help="edits.json (outside the repo)")
    b.add_argument("--golden", required=True, type=Path, help="the approved drawings-only set")
    b.add_argument("--out", required=True, type=Path, help="the v4 key folder (outside the repo)")
    b.add_argument("--job", required=True)
    a = ap.parse_args(argv)
    try:
        bp = a.base / a.job / E.EXPECTED
        base = E._read(bp)
        if not base:
            raise NotAnswerKey(f"{a.job}: no {E.EXPECTED} in {a.base}")
        edits = json.loads(a.edits.read_text(encoding="utf-8"))
        key = build(base, edits)
        p = save(a.out, a.golden, a.job, key, {"base": E._sha(bp), "edits": E._sha(a.edits)})
    except (E.NotExpectedSet, OSError, ValueError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    print(f"{a.job}: {key['counts']}; not counted until Florin reads {p.parent / E.TABLE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
