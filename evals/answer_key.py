"""The answer key v4 (W1.199, ADR 0105, 0106): the expected set plus OUR lines measured from the drawings, each line
marked by source, with a confidence and its evidence, and the job's EXPECTED GAPS. Plain code, no model.

```
EXP_V3/F-0xx/expected.json  (built by evals.expected_set: the firm's drawings-only lines, in our terms)
  + edits.json   (made outside git, from the drawings):
      removed  firm refs not on the drawings (ADR 0105 rule 2), each with why + evidence
      ours     our measured lines: node, building, storey, unit, quantity, confidence, evidence {pages, how},
               replaces (the firm refs it stands for), default (a stated default, always with its gap), checked (a person
               looked at it on the drawing: golden-set.md step 4, "a person checked ours"; ADR 0127)
      gaps     the questions to the estimator: id, question, why, evidence, lines it affects, default answer
      gap_changes  each change to the gaps after the freeze: date, why, and truthfully whether run results had been
               seen: runs_unseen true, or false with a red_team pass record (golden-set.md step 4, "Changing an approved
               calibrated take-off")
  ─► build    firm lines: source firm, confidence from the two runs (agreed high, verified medium), evidence = firm refs;
              a firm line whose refs are all removed or replaced leaves the key; half removed is refused
  ─► check    every rule below; a key with a problem is refused, never repaired
  ─► EXP_V4/F-0xx/expected.json + expected.md, marker row (not approved)
  ─► approve  python -m evals.expected_set approve --out EXP_V4 --job F-0xx --by "Florin <date>"
scorers: expected_set.require(EXP_V4, DRAWN, job) also runs check() on a v4 key; answer_key.scored(key) scores every
line with a number (ADR 0110, `score_rule`: no holes; defaults and low confidence too); a key without `score_rule`
keeps the old rule (our lines count only when 2+ independent methods agree within 5%)
```

    python -m evals.answer_key freeze --edits EDITS.json --date 2026-12-21    # before any run
    python -m evals.answer_key build --base EXP_V3 --edits EDITS.json --golden DRAWN --out EXP_V4 --job F-009
    python -m evals.answer_key convert --src EXP_OLD --out EXP_NEW --golden DRAWN --job F-009   # ADR 0110 flags only

No firm text is written to git (AGENTS.md rule 1): edits.json lives beside the key, outside the repo.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from evals import expected_set as E
from evals.run import HOLDOUT

SCHEMA, ADRS = "expected.v4", ("0105", "0106", "0108")
SOURCES = ("firm", "ours")
CONFIDENCE = ("high", "medium", "low")
HOW_CONFIDENCE = {"agreed": "high", "verified": "medium"}       # a firm line's confidence from the two rewrite runs
LINE_KEYS = ("id", "node", "building", "storey", "unit", "quantity")
GAP_KEYS = ("id", "question", "why", "evidence", "lines", "default")
# Florin, 21 Dec (ADR 0105 rules 3-4, ADR 0106 rule 4): our line counts in the headline only when 2+ independent
# methods agree within METHOD_TOL; ours against the firm's figure past FIRM_TOL is also a gap; at most GAP_CAP gaps.
METHOD_TOL, FIRM_TOL, GAP_CAP = 0.05, 0.10, 8
# Florin, 22 Dec (ADR 0110, superseding the scoring parts of 0105 rule 4; 0106 rule 4, gap scoring, stands): no holes. Every line
# with a number is scored, ours too, defaults and low confidence included; `headline` stays as a tag ("2+ methods
# agree") for a high-confidence view. An item line with a number scores as a count. A line with no number, and every
# firm line the key could not place (`not_scored`), is a hole, listed per job.
SCORE_ALL = "all lines with a number (ADR 0110)"


class NotAnswerKey(E.NotExpectedSet):
    """The answer key cannot be built or used; the message says why."""


def _evidence_ok(ev) -> bool:
    return isinstance(ev, dict) and bool(ev.get("pages")) and bool(str(ev.get("how") or "").strip())


def methods_agree(ln: dict) -> bool:
    """2+ distinct methods, each with evidence, whose quantities and the line's agree within METHOD_TOL. An `item`
    line never agrees: "1 item" by two methods is no measurement (manager review of F-009, 21 Dec)."""
    if E.unit(ln.get("unit")) == "item":
        return False
    ms = [m for m in ln.get("methods") or [] if isinstance(m.get("quantity"), (int, float))
          and _evidence_ok(m.get("evidence")) and isinstance(m.get("method"), str) and m["method"].strip()]
    if len({m["method"].strip() for m in ms}) < 2 or not isinstance(ln.get("quantity"), (int, float)):
        return False
    qs = [m["quantity"] for m in ms] + [ln["quantity"]]
    if not (all(q > 0 for q in qs) or all(q < 0 for q in qs)):  # a deduction line: every figure negative
        return False
    qs = [abs(q) for q in qs]
    return max(qs) / min(qs) - 1 <= METHOD_TOL


def hole_why(ln: dict) -> str | None:
    """Why a key line cannot be scored (ADR 0110), or None: only a line with no number is a hole."""
    q = ln.get("quantity")
    return None if isinstance(q, (int, float)) and not isinstance(q, bool) else "no quantity"


def holes(key: dict) -> list[dict]:
    """Every hole of a key: lines with no number, then the firm lines it could not place (no node, unit differs)."""
    return ([{"id": ln.get("id"), "why": hole_why(ln)} for ln in key.get("lines") or [] if hole_why(ln)]
            + [{"ref": n.get("ref"), "why": n.get("why")} for n in key.get("not_scored") or []])


def score_all(key: dict) -> dict:
    """The key under ADR 0110: every line flagged `scored`, the holes listed, the rule named. Nothing else changes."""
    lines = [ln | {"scored": hole_why(ln) is None} for ln in key["lines"]]
    out = key | {"lines": lines, "score_rule": SCORE_ALL}
    return out | {"holes": holes(out)}


def flags_only(old: dict, new: dict) -> list[str]:
    """What differs between a key and its ADR 0110 conversion beyond `scored`, `score_rule` and `holes` (empty: only
    the scoring flags changed). The proof for a converted approved key."""
    def bare(k: dict) -> dict:
        out = {x: v for x, v in k.items() if x not in ("score_rule", "holes", "inputs")}
        return out | {"lines": [{x: v for x, v in ln.items() if x != "scored"} for ln in k.get("lines") or []]}
    a, b = bare(old), bare(new)
    return sorted(x for x in set(a) | set(b) if json.dumps(a.get(x), sort_keys=True) != json.dumps(b.get(x), sort_keys=True))


def convert(src: Path, out: Path, golden: Path | None, job: str) -> tuple[dict, dict]:
    """An approved key re-flagged under ADR 0110 into a new folder, not approved there; refuses any other change."""
    E.require(src, golden, job)                            # only an approved, unchanged key is converted
    old = E._read(Path(src) / job / E.EXPECTED)
    if old.get("schema") != SCHEMA:
        raise NotAnswerKey(f"{job}: a {old.get('schema')} set is not an answer key; only a {SCHEMA} key is converted")
    new = score_all({k: v for k, v in old.items() if k != "inputs"})
    diff = flags_only(old, new)
    if diff:
        raise NotAnswerKey(f"{job}: the conversion changed more than the scoring flags: {diff}")
    save(out, golden, job, new, (old.get("inputs") or {}) | {"converted_from": E._sha(Path(src) / job / E.EXPECTED)})
    return old, new


def gaps_sha(gaps: list[dict]) -> str:
    return E._sha_text(json.dumps(gaps, sort_keys=True, ensure_ascii=False))


def scored(key: dict, ours: bool = True) -> dict:
    """The key as the plain judge scores it. Under ADR 0110 (`score_rule`): every line flagged `scored`. Before it:
    our lines whose methods do not agree are left out (they are gaps). ours=False: the firm's lines alone (every
    score is shown both ways, W1.200)."""
    if key.get("schema") != SCHEMA:
        return key
    if key.get("score_rule") == SCORE_ALL:
        return key | {"lines": [ln for ln in key["lines"] if ln.get("scored")
                                and (ours or ln.get("source") != "ours")]}
    return key | {"lines": [ln for ln in key["lines"] if ln.get("source") != "ours" or (ours and ln.get("headline"))]}


# W4.14 (ADR 0127): a person has looked at our line on the drawing (golden-set.md step 4, "a person checked ours").
CHECKED_FIELDS = ("by", "date", "picture", "what", "shows", "why_differs")
CHECKED_BY = ("owner", "estimator")                      # a role, never a name; an AI is neither
SHOWS = {"outline area": "m2", "run length": "m", "count": "nr"}        # what a look can show, and the unit it is in
OUTLINE_FAMILIES = ("ceiling", "false_ceiling", "floor_finish", "low_floor", "upper_floor")


def look_shows(ln: dict) -> str | None:
    """The one thing in SHOWS a look must show to support this line's quantity, or None: no look can. An outline on a
    plan gives no height, so an area up a wall (a wall, a wall finish, the face of a skirting) is never supported."""
    unit, node = E.unit(ln.get("unit")), str(ln.get("node") or "")
    if unit == "m2" and (node.split(".")[0] not in OUTLINE_FAMILIES or "skirting" in node):
        return None
    return next((s for s, u in SHOWS.items() if u == unit), None)


def _is_day(x) -> bool:
    try:
        return isinstance(x, str) and dt.date.fromisoformat(x).isoformat() == x
    except ValueError:
        return False


def _check_person(ln: dict, job) -> list[str]:
    """Every problem in a line's `checked` record: its parts, the line it stands on, the job, and what the look shows."""
    lid, c = ln.get("id"), ln["checked"]
    if not isinstance(c, dict) or set(c) != set(CHECKED_FIELDS):
        return [f"{lid}: checked needs exactly {', '.join(CHECKED_FIELDS)}"]
    out = []
    if c["by"] not in CHECKED_BY:
        out.append(f"{lid}: checked: by must be a role, one of {CHECKED_BY}, never a name")
    if not _is_day(c["date"]):
        out.append(f"{lid}: checked: date must be a day, YYYY-MM-DD")
    out += [f"{lid}: checked: {k} must be plain words, not empty" for k in ("picture", "what", "why_differs")
            if not (isinstance(c[k], str) and c[k].strip())]
    if c["shows"] not in list(SHOWS):
        out.append(f"{lid}: checked: shows must be one of {tuple(SHOWS)}")
    if not job:
        out.append(f"{lid}: checked, but the key names no job")
    elif job in HOLDOUT:
        out.append(f"{lid}: checked, never on a holdout job ({job})")
    if ln.get("source") != "ours":
        return out + [f"{lid}: checked, but it is not a line of ours"]
    if hole_why(ln):
        out.append(f"{lid}: checked, but it has no number")
    if not ln.get("from"):
        out.append(f"{lid}: checked, but it replaces no firm line")
    elif not isinstance(ln.get("firm_quantity"), (int, float)):
        out.append(f"{lid}: checked, but no firm figure in its unit stands beside it")
    can = look_shows(ln)
    if can is None:
        out.append(f"{lid}: checked, but no look at a plan shows the {ln.get('unit')} of {ln.get('node')}")
    elif c["shows"] != can:
        out.append(f"{lid}: checked: a look that shows {c['shows']} does not support a line in {ln.get('unit')}")
    return out


RED_TEAM_PASS = "pass"


def _check_red_team(rt, known: set) -> list[str]:
    """A gap change made after scores were seen rests on a red team that tried to defend the current number and
    could not (golden-set.md step 4, "Changing an approved calibrated take-off"). Only a pass counts."""
    if not isinstance(rt, dict) or not rt:
        return ["a gap change needs date, why and either runs_unseen: true, or runs_unseen: false with a red-team "
                "pass record (red_team: verdict, report, lines)"]
    out = []
    if rt.get("verdict") != RED_TEAM_PASS:
        out.append(f"a red-team record with verdict {rt.get('verdict')!r}: only a pass changes a gap")
    if not (isinstance(rt.get("report"), str) and rt["report"].strip()):
        out.append("a red-team record needs the report it rests on (a reference or its hash)")
    lines = rt.get("lines")
    if not (isinstance(lines, list) and lines and all(isinstance(x, str) and x.strip() for x in lines)):
        out.append("a red-team record needs the lines it covers (line ids or firm refs)")
    elif set(lines) - known:
        out.append(f"a red-team record names {', '.join(sorted(set(lines) - known))}, not a line or firm ref of this key")
    return out


def _check_freeze(key: dict, gaps: list[dict]) -> list[str]:
    """Gaps are frozen before any run (ADR 0106 rule 6): the frozen hash, then each dated change in order. A change
    says truthfully whether run results had been seen: not seen (`runs_unseen: true`), or seen and passed by a red
    team (`runs_unseen: false` with a `red_team` pass record; golden-set.md step 4). Anything else is refused."""
    fr = key.get("gaps_frozen") or {}
    if not gaps and not fr and not key.get("gap_changes"):
        return []
    if not fr.get("sha256") or not fr.get("date"):
        return ["gaps are not frozen (gaps_frozen needs date and sha256)"]
    known = {x for ln in key.get("lines") or [] for x in [ln.get("id"), *(ln.get("from") or [])] if x}
    known |= {x for coll, k in (("not_scored", "ref"), ("removed", "ref")) for n in key.get(coll) or [] if (x := n.get(k))}
    out, at = [], fr["sha256"]
    for c in key.get("gap_changes") or []:
        if not c.get("date") or not str(c.get("why") or "").strip():
            out.append("a gap change needs date, why and runs_unseen: true, or a red-team pass record")
        elif c.get("runs_unseen") is False:
            out += _check_red_team(c.get("red_team"), known)
        elif c.get("runs_unseen") is not True:
            out.append("a gap change must say runs_unseen: true or false (false needs a red-team pass record)")
        if c.get("sha256_before") != at:
            out.append("a gap change does not follow the frozen gaps")
        at = c.get("sha256_after")
    if gaps_sha(gaps) != at:
        out.append("gaps changed since they were frozen, with no dated change record")
    return out


def _check_firm(lines: list[dict], gaps: list[dict]) -> list[str]:
    """Ours against the firm's figure (ADR 0105 rule 5), once per group: our lines that split one firm line (by
    storey or block) share its `firm_group` and are compared on their sum. A group a person checked, every line of it,
    stands against the firm's figure on that check (W4.14, ADR 0127)."""
    groups: dict = {}
    for ln in lines:
        if ln.get("source") == "ours" and isinstance(ln.get("firm_quantity"), (int, float)) \
                and E.unit(ln.get("unit")) != "item":        # "1 item" is no measurement: no 10% comparison
            groups.setdefault(tuple(ln.get("firm_group") or [ln.get("id")]), []).append(ln)
    named = {lid for g in gaps for lid in g.get("lines") or []}
    out = []
    for grp, lns in groups.items():
        fq, ids = lns[0]["firm_quantity"], [ln["id"] for ln in lns]
        if any(ln["firm_quantity"] != fq for ln in lns):
            out.append(f"{ids}: one firm group with different firm_quantity")
            continue
        total = sum(ln["quantity"] for ln in lns if isinstance(ln.get("quantity"), (int, float)))
        if fq != 0 and abs(total / fq - 1) > FIRM_TOL and not all("checked" in ln for ln in lns):
            if not all(ln.get("headline") or "checked" in ln for ln in lns):
                out.append(f"{ids}: differs from the firm's figure by over 10% and its methods do not agree")
            if not named & set(ids):
                out.append(f"{ids}: differs from the firm's figure by over 10%: name it in a gap")
    return out


def check(key: dict) -> list[str]:
    """Every problem in a v4 key, plain words. Empty means usable."""
    out: list[str] = []
    lines = key.get("lines") or []
    ids = [ln.get("id") for ln in lines]
    if len(set(ids)) != len(ids):
        out.append("line ids repeat")
    gaps = key.get("gaps") or []
    gap_ids = [g.get("id") for g in gaps]
    if "basis_note" in key and not (isinstance(key["basis_note"], str) and key["basis_note"].strip()):
        out.append("basis_note must be plain words (the standard the take-off follows), not empty")
    if len(set(gap_ids)) != len(gap_ids):
        out.append("gap ids repeat")
    rule = key.get("score_rule")
    if rule not in (None, SCORE_ALL):
        out.append(f"unknown score_rule {rule!r}")
    for ln in lines:
        lid = ln.get("id")
        if rule == SCORE_ALL and ln.get("scored") is not (hole_why(ln) is None):
            out.append(f"{lid}: scored must be true exactly when the line has a number (ADR 0110)")
        for k in LINE_KEYS:
            if k not in ln:
                out.append(f"{lid}: no {k}")
        if ln.get("source") not in SOURCES:
            out.append(f"{lid}: source must be one of {SOURCES}")
        if ln.get("confidence") not in CONFIDENCE:
            out.append(f"{lid}: confidence must be one of {CONFIDENCE}")
        named = any(lid in (g.get("lines") or []) for g in gaps)
        if ln.get("source") == "ours":
            if not _evidence_ok(ln.get("evidence")):
                out.append(f"{lid}: our line needs evidence with pages and how")
            if bool(ln.get("headline")) != methods_agree(ln):
                out.append(f"{lid}: headline must be true exactly when 2+ independent methods agree within 5% "
                           f"(never for an item line)")
            if not ln.get("headline") and "checked" not in ln and not named and E.unit(ln.get("unit")) != "item":
                out.append(f"{lid}: our line whose methods do not agree is a gap, not a number: name it in a gap")
            if any(not (isinstance(m.get("method"), str) and m["method"].strip()) for m in ln.get("methods") or []):
                out.append(f"{lid}: every method needs a name")
        if "checked" in ln:
            out += _check_person(ln, key.get("job"))
        if ln.get("source") == "firm" and not (ln.get("from") or []):
            out.append(f"{lid}: a firm line needs the firm refs it came from")
        if ln.get("default"):
            if not any(lid in (g.get("lines") or []) for g in gaps):
                out.append(f"{lid}: a default line needs a gap that names it (ADR 0106 rule 3)")
            if ln.get("confidence") == "high":
                out.append(f"{lid}: a default is never high confidence")
    out += _check_firm(lines, gaps)
    if len(gaps) > GAP_CAP:
        out.append(f"{len(gaps)} gaps, more than the cap of {GAP_CAP}: keep them few and pointed")
    out += _check_freeze(key, gaps)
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
    if any(not r.get("ref") for r in edits.get("removed") or []):
        raise NotAnswerKey("a removed entry has no ref")
    if any(not o.get("id") for o in edits.get("ours") or []):
        raise NotAnswerKey("an our line has no id")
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
    base_by_ref = {r: ln for ln in base.get("lines") or [] for r in ln.get("from") or []}
    for o in ours:
        if o.get("id") in taken:
            raise NotAnswerKey(f"our line {o.get('id')}: id already used by a firm line")
        fq = o.get("firm_quantity")
        if fq is not None and not isinstance(fq, (int, float)):
            raise NotAnswerKey(f"our line {o['id']}: firm_quantity must be a number")
        same = {id(base_by_ref[r]): base_by_ref[r] for r in o.get("replaces") or [] if r in base_by_ref}
        same = [ln for ln in same.values() if E.unit(ln.get("unit")) == E.unit(o.get("unit"))]
        if same:                                     # the firm's figure, from the lines ours replaces (ADR 0105 rule 5)
            firm_q = round(sum(float(ln.get("quantity") or 0) for ln in same), 6)
            if fq is not None and abs(fq - firm_q) > 1e-6:        # team edits may set it from the same lines
                raise NotAnswerKey(f"our line {o['id']}: firm_quantity {fq} differs from the replaced lines' {firm_q}")
            o = o | {"firm_quantity": firm_q, "firm_group": sorted({r for ln in same for r in ln.get("from") or []})}
        lines.append(o | {"source": "ours", "headline": methods_agree(o), "from": list(o.get("replaces") or [])})
    seen: dict = {}
    for o in lines:                                  # a firm line split into parts: every part names the same group
        for r in o.get("firm_group") or []:
            if seen.setdefault(r, tuple(o["firm_group"])) != tuple(o["firm_group"]):
                raise NotAnswerKey(f"firm ref {r}: our lines replacing it name different groups of firm lines")
    not_scored = [n for n in base.get("not_scored") or [] if n.get("ref") not in gone]
    key = {k: v for k, v in base.items() if k not in ("lines", "not_scored", "schema", "adr", "inputs")}
    key |= {"schema": SCHEMA, "adr": list(ADRS), "lines": lines, "not_scored": not_scored,
            "removed": list(removed.values()), "gaps": edits.get("gaps") or [],
            "gaps_frozen": edits.get("gaps_frozen") or {}, "gap_changes": edits.get("gap_changes") or [],
            **({"basis_note": edits["basis_note"]} if "basis_note" in edits else {}),
            "counts": (base.get("counts") or {}) | {"key_lines": len(lines), "ours": len(ours),
                                                     "removed": len(removed), "gaps": len(edits.get("gaps") or [])}}
    key = score_all(key)                             # ADR 0110: no holes; every line with a number is scored
    problems = check(key)
    if problems:
        raise NotAnswerKey("; ".join(problems))
    return key


def table(key: dict) -> str:
    """expected.md for Florin: numbers, nodes, units, sources and gaps; for a line a person checked, the whole record."""
    out = [f"# {key.get('job')}: answer key ({SCHEMA})", "",
           f"{len(key['lines'])} lines, {key['counts'].get('ours', 0)} ours, {len(key['removed'])} removed, "
           f"{len(key['gaps'])} gaps", ""]
    if key.get("basis_note"):                           # e.g. a trade package measured to NRM 2 (ADR 0107)
        out += [f"Basis note: {key['basis_note']}", ""]
    if key.get("basis") == "scope":                     # ADR 0108: the approver reads the scope it approves
        out += ["Basis: scope (no firm quantities; our full take-off). Scope from the job card:", ""]
        out += [f"- {k}: {v}" for k, v in sorted(key["scope"].items())] + [""]
    out += ["| id | source | node | building | storey | unit | quantity | firm | confidence | headline |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for ln in key["lines"]:
        out.append(f"| {ln['id']} | {ln['source']}{' (default)' if ln.get('default') else ''} | {ln['node']} | "
                   f"{ln['building']} | {ln['storey']} | {ln['unit']} | {ln['quantity']} | {ln.get('firm_quantity', '')} | "
                   f"{ln['confidence']} | {'no' if ln['source'] == 'ours' and not ln.get('headline') else 'yes'} |")
    checked = [ln for ln in key["lines"] if "checked" in ln]
    if checked:                                         # W4.14, ADR 0127
        out += ["", "## Checked by a person", "",
                "| id | quantity | firm | by | date | picture | what | shows | how it is measured | why the firm's differs |",
                "|---|---|---|---|---|---|---|---|---|---|"]
        out += [f"| {ln['id']} | {ln['quantity']} | {ln['firm_quantity']} | {c['by']} | {c['date']} | {c['picture']} | "
                f"{c['what']} | {c['shows']} | {ln['evidence']['how']} | {c['why_differs']} |"
                for ln in checked for c in (ln["checked"],)]
    out += ["", "## Gaps", "", "| id | lines | default |", "|---|---|---|"]
    out += [f"| {g['id']} | {', '.join(g['lines'])} | {g['default']} |" for g in key["gaps"]]
    out += ["", "## Removed (not on the drawings)", ""] + [f"- {r['ref']}" for r in key["removed"]]
    return "\n".join(out) + "\n"


def check_scope(key: dict, row: dict) -> list[str]:
    """A job with no firm quantities (ADR 0108): every line is ours, and the key holds the job card's scope, the one
    its marker row was built and approved with."""
    out = []
    if any(ln.get("source") != "ours" for ln in key.get("lines") or []):
        out.append("a scope-basis key holds our lines only (the job has no firm quantities)")
    sc = key.get("scope")
    if not isinstance(sc, dict) or not sc:
        out.append("a scope-basis key needs the job card's scope")
    elif E._sha_text(json.dumps(sc, sort_keys=True, ensure_ascii=False)) != row.get("scope_sha256"):
        out.append("the scope changed since the key was built")
    return out


def build_scope(edits: dict, scope: dict, job: str) -> dict:
    """The key of a job with no firm quantities (ADR 0108): an empty base, our lines only, the job card's scope."""
    if not isinstance(scope, dict) or not scope:
        raise NotAnswerKey(f"{job}: a job with no firm quantities needs its job card scope")
    blds = scope.get("buildings")
    if not isinstance(blds, list) or not [b for b in blds if b != "site"]:
        raise NotAnswerKey(f"{job}: the scope must name the job's buildings (scope['buildings'])")
    if edits.get("removed"):
        raise NotAnswerKey(f"{job}: nothing to remove: the job has no firm lines")
    if not edits.get("ours"):
        raise NotAnswerKey(f"{job}: no lines of ours: a job with no firm quantities is scored on our take-off only")
    if any(o.get("replaces") for o in edits["ours"]):
        raise NotAnswerKey(f"{job}: our lines replace nothing on a job with no firm lines (team edits --scope-job)")
    key = build({"job": job, "lines": [], "not_scored": [], "buildings": list(blds)}, edits)
    return key | {"scope": scope, "basis": "scope"}


def save(out: Path, golden: Path | None, job: str, key: dict, inputs: dict) -> Path:
    """Write expected.json and expected.md, and the job's marker row, not approved; the marker carries the v4 schema."""
    jd = Path(out) / job
    row = ((E._read(Path(out) / E.MARKER) or {}).get("jobs") or {}).get(job) or {}
    if row.get("approved"):
        raise NotAnswerKey(f"{job}: an approved key is in {Path(out).name}; a new key goes to a new folder")
    old = E._read(jd / E.EXPECTED)
    if old and old.get("schema") != SCHEMA:
        raise NotAnswerKey(f"{job}: {Path(out).name} holds a {old.get('schema')} key; a new key goes to a new folder")
    if key.get("job") != job and any("checked" in ln for ln in key["lines"]):   # else the holdout check read another job
        raise NotAnswerKey(f"{job}: the key is of job {key.get('job')}; a key with a checked line is saved as its own job")
    key = key | {"inputs": inputs}
    E._write(jd / E.EXPECTED, key)
    (jd / E.TABLE).write_text(table(key), encoding="utf-8")
    mp = Path(out) / E.MARKER
    m = E._read(mp) or {"jobs": {}}
    m["schema"], m["adr"] = SCHEMA, list(ADRS)
    if key.get("basis") == "scope":              # ADR 0108: no drawn set; the scope is the basis
        m["jobs"][job] = {"expected_sha256": E._sha(jd / E.EXPECTED), "basis": "scope", "drawn_set": None,
                          "scope_sha256": E._sha_text(json.dumps(key["scope"], sort_keys=True, ensure_ascii=False)),
                          "approved": None}
    else:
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
    bs = sub.add_parser("build-scope", help="the key of a job with no firm quantities (ADR 0108)")
    bs.add_argument("--edits", required=True, type=Path)
    bs.add_argument("--scope", required=True, type=Path, help="the job card's scope (JSON)")
    bs.add_argument("--out", required=True, type=Path)
    bs.add_argument("--job", required=True)
    cv = sub.add_parser("convert", help="an approved key re-flagged under ADR 0110 (no holes) into a new folder")
    cv.add_argument("--src", required=True, type=Path, help="the approved key folder")
    cv.add_argument("--out", required=True, type=Path, help="the new folder")
    cv.add_argument("--golden", required=True, type=Path, help="the approved drawings-only set")
    cv.add_argument("--job", required=True)
    f = sub.add_parser("freeze", help="freeze the gaps in an edits file before any run: date and hash")
    f.add_argument("--edits", required=True, type=Path)
    f.add_argument("--date", required=True, help="the day the gaps were frozen, before any tool run")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "freeze":
            edits = json.loads(a.edits.read_text(encoding="utf-8"))
            if edits.get("gaps_frozen"):
                raise NotAnswerKey("gaps already frozen; a change needs a dated gap_changes record")
            edits["gaps_frozen"] = {"date": a.date, "sha256": gaps_sha(edits.get("gaps") or [])}
            a.edits.write_text(json.dumps(edits, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"frozen {len(edits.get('gaps') or [])} gaps on {a.date}")
            return 0
        if a.cmd == "convert":
            old, new = convert(a.src, a.out, a.golden, a.job)
            before = len(scored({k: v for k, v in old.items()})["lines"])
            print(f"{a.job}: lines {len(new['lines'])}, scored {before} -> {len(scored(new)['lines'])}, "
                  f"holes {len(new['holes'])}; only the scoring flags changed; not counted until approved")
            return 0
        if a.cmd == "build-scope":
            edits = json.loads(a.edits.read_text(encoding="utf-8"))
            key = build_scope(edits, json.loads(a.scope.read_text(encoding="utf-8")), a.job)
            p = save(a.out, None, a.job, key, {"edits": E._sha(a.edits), "scope": E._sha(a.scope)})
            print(f"{a.job}: {key['counts']}; not counted until approved: {p.parent / E.TABLE}")
            return 0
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
