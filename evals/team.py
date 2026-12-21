"""The estimator team (W1.200): our calibrated take-off, measured from the drawings by a lead and two blind estimators.
Plain code only: it prepares each job's items, compares the estimators' results and writes the answer key's edits.
The estimators are AI agents run by a Claude session (AGENTS.md rule 5: our code calls no model); their prompts are
the `team_*.v1.md` files beside this module. Evals only: product code (bim/, ai/) never imports this module or its
prompts (tests/test_team_isolation.py).

```
scope (job card) + the firm's weak lines (from the expected set)
  ─► prepare        TEAM/F-0xx/items.json, scope.json, nodes.json                       (plain code)
  ─► lead plans     team_lead_methods.v1: per item in scope + shown, 2 independent methods (AI)   plan.json
  ─► assign         one method per estimator                                            (plain code)
  ─► estimators     team_estimator.v1, blind to each other and to the firm               (AI)  est-1.json, est-2.json
  ─► compare        two different methods within 5%: agreed; else apart                 (plain code) compare.json
  ─► lead, if apart team_lead_compare.v1: a 3rd, then a 4th method; at the 4th the lead may measure itself
  ─► edits          agreed: our line (methods, evidence); not shown: removed; apart or assumed: our line + gap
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
ROLES = {"lead": "team_lead_methods.v1.md", "estimator": "team_estimator.v1.md", "compare": "team_lead_compare.v1.md"}
TOL, MAX_METHODS = 0.05, 4
GOOD = ("measured", "counted")


class TeamError(Exception):
    """The team step cannot go on; the message says why."""


def items_of(base: dict, refs: list[str], firm: dict[str, dict]) -> list[dict]:
    """The items the team measures: one per firm ref, with our current node, unit, building and storey."""
    by_ref = {r: ln for ln in base.get("lines") or [] for r in ln.get("from") or []}
    ns = {n["ref"]: n for n in base.get("not_scored") or []}
    out = []
    for r in refs:
        if r not in firm:
            raise TeamError(f"{r}: not a firm line of this job")
        ln, n = by_ref.get(r), ns.get(r) or {}
        out.append({"ref": r, "node": (ln or {}).get("node") or n.get("node"),
                    "unit": (ln or {}).get("unit") or n.get("node_unit") or E.unit(firm[r].get("unit")),
                    "building": (ln or {}).get("building") or "B1", "storey": (ln or {}).get("storey") or "all",
                    "firm_text": " ".join(str(firm[r].get("description") or "").split())})
    return out


def assign(plan: dict, k: int) -> dict:
    """Estimator k's work: the k-th method (0-based) of each item the lead planned."""
    out = {}
    for ref, p in plan.items():
        ms = p.get("methods") or []
        if p.get("scope") == "in" and p.get("shown") and len(ms) > k:
            out[ref] = {"node": p.get("node"), "unit": p.get("unit"), "method": ms[k]}
    return out


def compare(plan: dict, results: list[dict]) -> dict:
    """Per item: out | not_shown | agreed (two different methods within TOL) | apart | cannot. Never an average."""
    out = {}
    for ref, p in plan.items():
        if p.get("scope") != "in":
            out[ref] = {"status": "out"}
            continue
        if not p.get("shown"):
            out[ref] = {"status": "not_shown", "pages_checked": p.get("pages_checked") or []}
            continue
        got = [r[ref] for r in results if ref in r]
        good = [g for g in got if g.get("status") in GOOD and isinstance(g.get("quantity"), (int, float))
                and g["quantity"] > 0 and str(g.get("method") or "").strip()]
        pair = next(((a, b) for i, a in enumerate(good) for b in good[i + 1:]
                     if a["method"] != b["method"] and max(a["quantity"], b["quantity"])
                     / min(a["quantity"], b["quantity"]) - 1 <= TOL), None)
        tried = sorted({str(g.get("method")) for g in got if g.get("method")})
        if pair:
            out[ref] = {"status": "agreed", "quantity": pair[0]["quantity"], "method": pair[0]["method"],
                        "methods": [pair[0], pair[1]], "tried": tried}
        elif got and all(g.get("status") == "cannot" for g in got):
            out[ref] = {"status": "cannot", "tried": tried, "results": got}
        else:
            out[ref] = {"status": "apart", "tried": tried, "results": got,
                        "next_allowed": len(tried) < MAX_METHODS}
    return out


def _method(g: dict) -> dict:
    return {"method": g["method"], "quantity": g["quantity"], "evidence": g["evidence"]}


def to_edits(items: list[dict], plan: dict, cmp: dict, own: dict | None = None) -> dict:
    """edits.json for evals.answer_key: agreed -> our line; not shown -> removed; apart at the end or cannot -> our
    line (the lead's own measured number, `default`) named by a gap, or removed when nothing was measured."""
    own = own or {}
    ours, removed, gaps = [], [], []
    for it in items:
        ref, c, p = it["ref"], cmp.get(it["ref"]) or {}, plan.get(it["ref"]) or {}
        base = {"id": f"T{ref}", "node": p.get("node") or it["node"], "building": it["building"],
                "storey": it["storey"], "unit": p.get("unit") or it["unit"], "replaces": [ref]}
        if c.get("status") == "agreed":
            a, b = c["methods"]
            conf = "high" if all(x.get("status") in GOOD for x in (a, b)) else "medium"
            ours.append(base | {"quantity": c["quantity"], "confidence": conf, "evidence": a["evidence"],
                                "methods": [_method(a), _method(b)]})
        elif c.get("status") == "not_shown":
            removed.append({"ref": ref, "why": "not_on_drawings",
                            "evidence": {"pages": p.get("pages_checked") or [], "how": "the lead found it on no page"}})
        elif c.get("status") in ("apart", "cannot"):
            o = own.get(ref)
            if c.get("status") == "apart" and c.get("next_allowed"):
                raise TeamError(f"{ref}: apart after {len(c['tried'])} methods; the lead names the next one first")
            if not o:
                raise TeamError(f"{ref}: {c['status']}: the lead measures it in its own way (with evidence) or the "
                                f"item is removed by hand with a reason")
            ours.append(base | {"quantity": o["quantity"], "confidence": "low", "evidence": o["evidence"],
                                "methods": [_method(o)], "default": True})
            gaps.append({"id": f"G{ref}", "question": o.get("question") or f"{ref}: the methods disagree; which holds?",
                         "why": o.get("why_apart") or "independent methods disagree by more than 5%",
                         "evidence": o["evidence"], "lines": [f"T{ref}"], "default": f"{o['quantity']} {base['unit']}"})
    return {"removed": removed, "ours": ours, "gaps": gaps}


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
    c1 = sub.add_parser("compare")
    c1.add_argument("--plan", type=Path, required=True)
    c1.add_argument("--results", type=Path, nargs="+", required=True)
    c1.add_argument("--out", type=Path, required=True)
    e1 = sub.add_parser("edits")
    e1.add_argument("--items", type=Path, required=True)
    e1.add_argument("--plan", type=Path, required=True)
    e1.add_argument("--compare", type=Path, required=True)
    e1.add_argument("--own", type=Path)
    e1.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "assign":
            res = assign(_read(a.plan), a.k)
        elif a.cmd == "compare":
            res = compare(_read(a.plan), [_read(p) for p in a.results])
        else:
            res = to_edits(_read(a.items), _read(a.plan), _read(a.compare), _read(a.own) if a.own else None)
    except (TeamError, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    E._write(a.out, res)
    print(f"{a.cmd}: {len(res) if not isinstance(res, dict) or 'ours' not in res else {k: len(v) for k, v in res.items()}}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
