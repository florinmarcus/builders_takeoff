"""The estimator team (W1.200): our calibrated take-off, measured from the drawings by a lead and two blind estimators.
Plain code only: it prepares each job's items, compares the estimators' results and writes the answer key's edits.
The estimators are AI agents run by a Claude session (AGENTS.md rule 5: our code calls no model); their prompts are
the `team_*.vN.md` files beside this module. Evals only: product code (bim/, ai/) never imports this module or its
prompts (tests/test_team_isolation.py).

```
scope (job card) + the firm's weak lines (from the expected set)
  ─► prepare        TEAM/F-0xx/items.json, scope.json, nodes.json (refs chosen by the session) (plain code)
  ─► lead plans     team_lead_methods.v2: per item in scope + shown, 2 independent methods,
                    and the parts (block, storey) where the drawings allow a split (AI)               plan.json
  ─► assign         one method per estimator                                            (plain code)
  ─► estimators     team_estimator.v2 (a figure per part), blind to each other and to the firm               (AI)  est-1.json, est-2.json
  ─► compare        two different methods within 5%: agreed; else apart                 (plain code) compare.json
  ─► lead, if apart team_lead_compare.v2: a 3rd, then a 4th method; at the 4th the lead may measure itself
  ─► edits          agreed: our line (methods, evidence); not shown: removed; still apart: our line + gap
  ─► the session adds gaps: agreed lines over 10% from the firm; whole elements the firm left out (lines: [])
                    ─► python -m evals.answer_key freeze / build                       (plain code) edits.json
```

Every step's file stays in TEAM/F-0xx/ (outside git): methods, results and reasons are traced.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import expected_set as E

PROMPTS = Path(__file__).with_name("prompts")
ROLES = {"lead": "team_lead_methods.v2.md", "estimator": "team_estimator.v2.md", "compare": "team_lead_compare.v2.md"}
TOL, MAX_METHODS = 0.05, 4
GOOD = ("measured", "counted")


class TeamError(Exception):
    """The team step cannot go on; the message says why."""


def items_of(base: dict, refs: list[str], firm: dict[str, dict], buildings: dict[str, str] | None = None) -> list[dict]:
    """The items the team measures: one per firm ref, with our current node, unit, building and storey. A ref on no
    scored line takes its building from `buildings`, or the job's only building; on a job of several, it is refused."""
    by_ref = {r: ln for ln in base.get("lines") or [] for r in ln.get("from") or []}
    ns = {n["ref"]: n for n in base.get("not_scored") or []}
    only = [b for b in base.get("buildings") or [] if b != "site"]
    out = []
    for r in refs:
        if r not in firm:
            raise TeamError(f"{r}: not a firm line of this job")
        ln, n = by_ref.get(r), ns.get(r) or {}
        b = (ln or {}).get("building") or (buildings or {}).get(r) or (only[0] if len(only) == 1 else None)
        if not b:
            raise TeamError(f"{r}: no building: the job has {only}; name it (--building {r}=B..)")
        out.append({"ref": r, "node": (ln or {}).get("node") or n.get("node"),
                    "unit": (ln or {}).get("unit") or n.get("node_unit") or E.unit(firm[r].get("unit")),
                    "building": b, "storey": (ln or {}).get("storey") or "all", "on_line": ln is not None,
                    "firm_text": " ".join(str(firm[r].get("description") or "").split())})
    return out


def _pk(x: dict) -> tuple:
    return (str(x.get("building") or ""), str(x.get("storey") or ""))


def _parts_ok(g: dict, keys: list[tuple]) -> bool:
    """A split result: exactly the plan's parts, each a number >= 0, summing to the total within 0.5%."""
    ps = g.get("parts")
    if not isinstance(ps, list) or sorted(_pk(x) for x in ps) != sorted(keys):
        return False
    qs = [x.get("quantity") for x in ps]
    if any(isinstance(q, bool) or not isinstance(q, (int, float)) or q < 0 for q in qs):
        return False
    return abs(sum(qs) - g["quantity"]) <= 0.005 * g["quantity"]


def _close(a: float, b: float) -> bool:
    return (a == 0 and b == 0) or (min(a, b) > 0 and max(a, b) / min(a, b) - 1 <= TOL)


def _agree(a: dict, b: dict, keys: list[tuple] | None) -> bool:
    """Two different methods agree: the totals within TOL, and for a split item every part within TOL."""
    if a["method"] == b["method"] or not _close(a["quantity"], b["quantity"]):
        return False
    if not keys:
        return True
    pa, pb = ({_pk(x): x["quantity"] for x in g["parts"]} for g in (a, b))
    return all(_close(pa[k], pb[k]) for k in keys)


def check_plan(plan: dict, job: dict | None = None) -> None:
    """Refuse a bad plan: scope exactly in | out; for in, shown a real bool; shown in-scope items need 2+ methods.
    With job.json: every part names one of the job's buildings and storeys."""
    for ref, p in plan.items():
        if job is not None:
            for x in p.get("parts") or []:
                if x.get("building") not in (job.get("buildings") or []) or x.get("storey") not in (job.get("storeys") or []):
                    raise TeamError(f"{ref}: part {_pk(x)} is not one of the job's buildings {job.get('buildings')} "
                                    f"and storeys {job.get('storeys')}")
        if p.get("scope") not in ("in", "out"):
            raise TeamError(f"{ref}: scope must be 'in' or 'out', not {p.get('scope')!r}")
        if p["scope"] == "in" and not isinstance(p.get("shown"), bool):
            raise TeamError(f"{ref}: shown must be true or false, not {p.get('shown')!r}")
        if p["scope"] == "in" and p["shown"] and len(p.get("methods") or []) < 2:
            raise TeamError(f"{ref}: a shown item needs 2 independent methods in the plan")
        if p["scope"] == "in" and p["shown"] and not str(p.get("node") or "").strip():
            raise TeamError(f"{ref}: a shown item needs a node from nodes.json in the plan")
        if p.get("parts") is not None:
            keys = [_pk(x) for x in p["parts"]]
            if not keys or len(set(keys)) != len(keys) or any(not all(k) for k in keys):
                raise TeamError(f"{ref}: parts must be distinct (building, storey) pairs, at least one "
                                f"(one part places the item on that building and storey)")


def assign(plan: dict, k: int, job: dict | None = None) -> dict:
    """Estimator k's work: the k-th method (0-based) of each item the lead planned."""
    check_plan(plan, job)
    out = {}
    for ref, p in plan.items():
        ms = p.get("methods") or []
        if p.get("scope") == "in" and p.get("shown") and len(ms) > k:
            out[ref] = {"node": p.get("node"), "unit": p.get("unit"), "method": ms[k]} | (
                {"parts": p["parts"]} if p.get("parts") else {})
    return out


def compare(plan: dict, results: list[dict], job: dict | None = None) -> dict:
    """Per item: out | not_shown | agreed (two different methods within TOL) | apart | cannot. Never an average.
    A split item whose totals agree but whose parts do not is agreed `unsplit`: one line at the total."""
    check_plan(plan, job)
    out = {}
    for ref, p in plan.items():
        if p.get("scope") != "in":
            out[ref] = {"status": "out"}
            continue
        if not p.get("shown"):
            out[ref] = {"status": "not_shown", "pages_checked": p.get("pages_checked") or []}
            continue
        got = [r[ref] for r in results if ref in r]
        unit = E.unit(p.get("unit"))
        wrong = [g for g in got if g.get("status") in GOOD and E.unit(g.get("unit")) != unit]
        if wrong:
            raise TeamError(f"{ref}: a result in {wrong[0].get('unit')!r}, the plan's unit is {unit!r}")
        keys = [_pk(x) for x in p["parts"]] if p.get("parts") else None
        good = [g for g in got if g.get("status") in GOOD and isinstance(g.get("quantity"), (int, float))
                and g["quantity"] > 0 and str(g.get("method") or "").strip() and (not keys or _parts_ok(g, keys))]
        pair = next(((a, b) for i, a in enumerate(good) for b in good[i + 1:] if _agree(a, b, keys)), None)
        tried = sorted({str(g.get("method")) for g in got if g.get("method")})
        whole = None
        if not pair and keys:                        # the totals agree, the parts do not: one line, unsplit
            whole = next(((a, b) for i, a in enumerate(good) for b in good[i + 1:] if _agree(a, b, None)), None)
        if pair:
            out[ref] = {"status": "agreed", "quantity": pair[0]["quantity"], "method": pair[0]["method"],
                        "methods": [pair[0], pair[1]], "tried": tried}
        elif whole:
            out[ref] = {"status": "agreed", "unsplit": True, "quantity": whole[0]["quantity"],
                        "method": whole[0]["method"], "methods": [whole[0], whole[1]], "tried": tried}
        elif got and all(g.get("status") == "cannot" for g in got):
            out[ref] = {"status": "cannot", "tried": tried, "results": got}
        else:
            out[ref] = {"status": "apart", "tried": tried, "results": got,
                        "next_allowed": len(tried) < MAX_METHODS}
    return out


def _method(g: dict) -> dict:
    return {"method": g["method"], "quantity": g["quantity"], "evidence": g["evidence"]}


def own_of(lead: dict | None) -> dict:
    """The lead's own measurements from team_lead_compare.v2's answer {ref: {why_apart, question, cause, next, own}}:
    only refs whose
    `own` is set (a `next`-only entry is no measurement yet)."""
    out = {}
    for ref, a in (lead or {}).items():
        o = a.get("own")
        if o:
            out[ref] = o | {"why_apart": a.get("why_apart"), "question": o.get("question") or a.get("question")}
    return out


def to_edits(items: list[dict], plan: dict, cmp: dict, lead: dict | None = None,
             firm_q: dict[str, tuple[float, str]] | None = None, scope_job: bool = False) -> dict:
    """edits.json for evals.answer_key: agreed -> our line; not shown -> removed; out -> nothing. Still apart, or
    cannot -> our line with the lead's own measured number (`default`, low) named by a gap; the lead may give it
    once 3 methods were tried (it is the 4th). With no own number the item is refused: remove it by hand, with a
    reason. Gaps for agreed lines over 10% from the firm's figure, and for whole elements the firm left out, are
    added by the session before `answer_key freeze` (architecture/design/golden-set.md, step 5)."""
    own = own_of(lead)
    firm_q = firm_q or {}
    ours, removed, gaps = [], [], []
    for it in items:
        ref = it["ref"]
        if ref not in cmp or ref not in plan:
            raise TeamError(f"{ref}: not in the plan or in compare.json; plan and compare every item")
        c, p = cmp[ref], plan[ref]
        st = c.get("status")
        unit = E.unit(p.get("unit") or it["unit"])
        base = {"id": f"T{ref}", "node": p.get("node") or it["node"], "building": it["building"],
                "storey": it["storey"], "unit": unit, "replaces": [] if scope_job else [ref]}
        fq = firm_q.get(ref)          # the firm's figure, read only now, after measuring; only in the same unit;
        sign = -1 if fq and isinstance(fq[0], (int, float)) and fq[0] < 0 else 1   # a deduction line (openings)
        if fq and not it.get("on_line") and E.unit(fq[1]) == unit and isinstance(fq[0], (int, float)) and fq[0] != 0:
            base["firm_quantity"] = float(fq[0])
        if sign < 0:
            base["deduction"] = True
        if st == "out":
            continue
        if st != "not_shown" and not str(base["node"] or "").strip():
            raise TeamError(f"{ref}: no node: the lead names one from nodes.json")
        if st == "agreed":
            a, b = c["methods"]
            conf = "high" if all(x.get("status") in GOOD for x in (a, b)) else "medium"
            if len(p.get("parts") or []) == 1:       # one part places the item
                base |= {"building": p["parts"][0]["building"], "storey": p["parts"][0]["storey"]}
            if p.get("parts") and not c.get("unsplit"):  # one line per part, each with both methods' part figures
                pa, pb = ({_pk(x): x["quantity"] for x in g["parts"]} for g in (a, b))
                for k in [_pk(x) for x in p["parts"]]:
                    if pa[k] == 0:
                        continue
                    line = base | {"id": f"T{ref}.{k[0]}.{k[1]}", "building": k[0], "storey": k[1],
                                   "quantity": pa[k], "confidence": conf, "evidence": a["evidence"],
                                   "methods": [_method(a) | {"quantity": pa[k]}, _method(b) | {"quantity": pb[k]}]}
                    if "firm_quantity" in base:      # off a scored line: the parts are compared once, on their sum
                        line["firm_group"] = [ref]
                    ours.append(line)
            else:
                ours.append(base | {"quantity": c["quantity"], "confidence": conf, "evidence": a["evidence"],
                                    "methods": [_method(a), _method(b)]})
        elif st == "not_shown" and scope_job:          # no firm line to remove: the item simply has no line
            continue
        elif st == "not_shown":
            removed.append({"ref": ref, "why": "not_on_drawings",
                            "evidence": {"pages": c.get("pages_checked") or [], "how": "the lead found it on no page"}})
        elif st in ("apart", "cannot"):
            o = own.get(ref)
            if not o:
                if st == "apart" and c.get("next_allowed"):
                    raise TeamError(f"{ref}: apart after {len(c['tried'])} methods; the lead names the next one first")
                raise TeamError(f"{ref}: {st}: the lead measures it in its own way (with evidence) or the item is "
                                f"removed by hand with a reason")
            if st == "apart" and len(c.get("tried") or []) < MAX_METHODS - 1:
                raise TeamError(f"{ref}: the lead's own number is the 4th method; only {len(c['tried'])} tried")
            q = o.get("quantity")
            if isinstance(q, bool) or not isinstance(q, (int, float)) or q <= 0:
                raise TeamError(f"{ref}: the lead's own quantity must be a positive number, not {q!r}")
            if not str(o.get("method") or "").strip():
                raise TeamError(f"{ref}: the lead's own measure needs a method name")
            if not o.get("unit") or E.unit(o["unit"]) != unit:
                raise TeamError(f"{ref}: the lead's number is in {o.get('unit')!r}, the plan's unit is {unit!r}")
            if len(p.get("parts") or []) == 1:      # one part places the item, whoever measured it
                base |= {"building": p["parts"][0]["building"], "storey": p["parts"][0]["storey"]}
            ours.append(base | {"quantity": o["quantity"], "confidence": "low", "evidence": o["evidence"],
                                "methods": [_method(o)], "default": True})
            gaps.append({"id": f"G{ref}", "question": o.get("question") or f"{ref}: the methods disagree; which holds?",
                         "why": o.get("why_apart") or "independent methods disagree by more than 5%",
                         "evidence": o["evidence"], "lines": [f"T{ref}"], "default": f"{sign * abs(o['quantity'])} {unit}"})
        else:
            raise TeamError(f"{ref}: unknown compare status {st!r}")
    for o in ours:                    # our measure of a deduction line keeps the firm line's sign
        if o.get("deduction") and o["quantity"] > 0:
            o["quantity"] = -o["quantity"]
            o["methods"] = [m | {"quantity": -abs(m["quantity"])} for m in o["methods"]]
    return {"removed": removed, "ours": ours, "gaps": gaps}


def prepare(base: dict, refs: list[str], firm: dict[str, dict], scope: dict, nodes: dict[str, dict], out: Path,
            buildings: dict[str, str] | None = None, storeys: list[str] | None = None) -> list[dict]:
    """TEAM/F-0xx/items.json, scope.json (the job card's scope, the lead's input), nodes.json (our item list) and
    job.json (the job's buildings and storeys: the only names a split may use)."""
    items = items_of(base, refs, firm, buildings)
    E._write(out / "job.json", {"buildings": list(base.get("buildings") or []), "storeys": list(storeys or [])})
    E._write(out / "items.json", items)
    E._write(out / "scope.json", scope)
    E._write(out / "nodes.json", {k: {"unit": v.get("unit"), "what": v.get("what")} for k, v in nodes.items()})
    return items


def render(role: str, paths: dict[str, str]) -> str:
    """A team prompt with its input and output paths appended."""
    if role not in ROLES:
        raise TeamError(f"no role {role!r}; one of {sorted(ROLES)}")
    body = (PROMPTS / ROLES[role]).read_text(encoding="utf-8")
    return body + "\n\n## Paths\n" + "\n".join(f"- {k}: {v}" for k, v in sorted(paths.items())) + "\n"


def _read(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.team", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("assign")
    a1.add_argument("--plan", type=Path, required=True)
    a1.add_argument("--k", type=int, required=True)
    a1.add_argument("--out", type=Path, required=True)
    a1.add_argument("--job-info", type=Path, help="TEAM/F-0xx/job.json (needed when the plan splits items)")
    c1 = sub.add_parser("compare")
    c1.add_argument("--plan", type=Path, required=True)
    c1.add_argument("--results", type=Path, nargs="+", required=True)
    c1.add_argument("--out", type=Path, required=True)
    c1.add_argument("--job-info", type=Path, help="TEAM/F-0xx/job.json (needed when the plan splits items)")
    e1 = sub.add_parser("edits")
    e1.add_argument("--items", type=Path, required=True)
    e1.add_argument("--plan", type=Path, required=True)
    e1.add_argument("--compare", type=Path, required=True)
    e1.add_argument("--lead", type=Path, help="team_lead_compare.v2's answer")
    e1.add_argument("--golden", type=Path, help="the drawings-only set: the firm's figures, read after measuring")
    e1.add_argument("--job")
    e1.add_argument("--scope-job", action="store_true",
                    help="a job with no firm quantities (ADR 0108): items written from the scope; no firm figures")
    e1.add_argument("--out", type=Path, required=True)
    p1 = sub.add_parser("prepare", help="items.json, scope.json, nodes.json for one job")
    p1.add_argument("--golden", type=Path, required=True, help="the approved drawings-only set")
    p1.add_argument("--base", type=Path, required=True, help="the expected set folder (v3)")
    p1.add_argument("--job", required=True)
    p1.add_argument("--refs", nargs="+", required=True, help="the firm refs the team measures")
    p1.add_argument("--scope", type=Path, required=True, help="the job's scope from its job card (JSON)")
    p1.add_argument("--out", type=Path, required=True, help="TEAM/F-0xx")
    p1.add_argument("--building", action="append", default=[], help="REF=B2: the building of a ref on no scored line")
    p1.add_argument("--storeys", nargs="*", default=[], help="the job's storey names (gf ff sf ...), for splits")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "prepare":
            from evals import dictionary as DI
            from evals import judge as J
            firm = {f["ref"]: f for f in J.firm_lines(a.golden, a.job)}
            items = prepare(_read(a.base / a.job / E.EXPECTED), a.refs, firm, _read(a.scope),
                            E.node_table(DI.load()), a.out, dict(x.split("=", 1) for x in a.building), a.storeys)
            print(f"prepare: {len(items)} items in {a.out}")
            return 0
        if a.cmd in ("assign", "compare"):
            plan = _read(a.plan)
            if any(p.get("parts") for p in plan.values()) and not a.job_info:
                raise TeamError("the plan splits items: give --job-info TEAM/F-0xx/job.json")
            job = _read(a.job_info) if a.job_info else None
            res = assign(plan, a.k, job) if a.cmd == "assign" else compare(plan, [_read(p) for p in a.results], job)
        else:
            if a.scope_job:
                if a.golden:
                    raise TeamError("a scope job has no firm lines: no --golden")
                fq = None
            else:
                if not (a.golden and a.job):
                    raise TeamError("edits needs --golden and --job (or --scope-job for a job with no firm quantities)")
                from evals import judge as J
                fq = {f["ref"]: (f.get("quantity"), f.get("unit")) for f in J.firm_lines(a.golden, a.job)}
            res = to_edits(_read(a.items), _read(a.plan), _read(a.compare), _read(a.lead) if a.lead else None, fq,
                           a.scope_job)
    except (TeamError, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    E._write(a.out, res)
    print(f"{a.cmd}: {len(res) if not isinstance(res, dict) or 'ours' not in res else {k: len(v) for k, v in res.items()}}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
