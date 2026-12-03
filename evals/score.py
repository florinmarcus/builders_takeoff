"""Scores for one job and in total (W1.16, ADR 0017; metrics from ADR 0007 item 9). Plain code, no model.

Every score carries n, the count it is a share of. Numbers only: no descriptions, no quantities, so a report can
leave Florin's laptop (ADR 0017 decision 4).
"""
from __future__ import annotations

import re

from takeoff.review import validate

from .match import our_lines

# Quantity within tolerance, per unit: a share of the firm's quantity. Our own starting values (version 1).
TOLERANCE = {"m": 0.05, "m2": 0.05, "m3": 0.10, "t": 0.10, "nr": 0.0, "item": 0.0}
ARITH_TOL = 0.01                                              # a sum agrees within 1% (or 0.01)


def share(k: int, n: int) -> dict:
    return {"value": round(k / n, 4) if n else None, "k": k, "n": n}


# ---------------------------------------------------------------- arithmetic in "how measured"

_TOKEN = re.compile(r"\d+(?:\.\d+)?|[a-z][a-z0-9]*|[-+*/()=×]|[,;:.]|\S", re.I)
_OPS = {"+": "+", "plus": "+", "add": "+", "-": "-", "minus": "-", "less": "LESS",
        "*": "*", "x": "*", "×": "*", "by": "*", "/": "/", "(": "(", ")": ")", "=": "="}


def _tokens(text: str) -> list:
    """Numbers (millimetres turned to metres) and operators. Words and bracketed remarks are dropped; a comma,
    semicolon, colon or full stop ends a run."""
    text = re.sub(r"\([^()]*[a-z][^()]*\)", " ", text, flags=re.I)        # a remark in brackets is not a sum
    text = re.sub(r"(\d+(?:\.\d+)?)\s*mm\b", lambda m: str(float(m.group(1)) / 1000), text)   # mm to metres
    out = []
    for t in _TOKEN.findall(text):
        tl = t.lower()
        if re.fullmatch(r"\d+(?:\.\d+)?", t):
            out.append(float(t))
        elif tl in _OPS:
            out.append(_OPS[tl])
        elif t in ",;:.":
            out.append("|")
    return out


def _eval(toks: list) -> float:
    """+ - * / and brackets, left to right with the usual order. Raises ValueError if it does not parse."""
    pos = 0

    def atom():
        nonlocal pos
        if pos < len(toks) and toks[pos] == "(":
            pos += 1
            v = expr()
            if pos >= len(toks) or toks[pos] != ")":
                raise ValueError("bracket")
            pos += 1
            return v
        if pos < len(toks) and isinstance(toks[pos], float):
            pos += 1
            return toks[pos - 1]
        raise ValueError("number expected")

    def term():
        nonlocal pos
        v = atom()
        while pos < len(toks) and toks[pos] in ("*", "/"):
            op = toks[pos]; pos += 1
            r = atom()
            v = v * r if op == "*" else v / r
        return v

    def expr():
        nonlocal pos
        v = term()
        while pos < len(toks) and toks[pos] in ("+", "-"):
            op = toks[pos]; pos += 1
            r = term()
            v = v + r if op == "+" else v - r
        return v

    v = expr()
    if pos != len(toks):
        raise ValueError("left over")
    return v


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(ARITH_TOL * abs(b), 0.01)


def check_sum(how: str, quantity: float) -> bool | None:
    """True or False when "how measured" holds a sum we can read; None when it holds none.

    Steps like "11.60 x 2.70 = 31.32, less openings 5.04 + 1.26 = 25.02" are checked one by one: each "= r" must
    agree with the sum before it (a step may start from the last result), and the last result with the quantity.
    "less A + B" means less the sum of A and B. Words are skipped ("girth 15.561 x height 3.000" is a product)."""
    toks = _tokens(how.replace("√2", " x 1.41421356")) + ["|"]
    runs: list[tuple[list, float | None]] = []                # (sum, its stated result or None)
    run: list = []
    i = 0
    while i < len(toks):
        t = toks[i]
        if t == "=":
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            runs.append((run, nxt if isinstance(nxt, float) else None))
            run = []
            i += 2 if isinstance(nxt, float) else 1
            continue
        if t == "|":
            if run and run != ["LESS"]:
                runs.append((run, None))
                run = []
        else:
            run.append(t)
        i += 1
    prev, checked = None, False
    for run, result in runs:
        expr = list(run)
        if expr and expr[0] in ("+", "-", "*", "/", "LESS"):
            if prev is None:
                continue
            expr = [prev] + expr
        if "LESS" in expr:
            k = expr.index("LESS")
            expr = expr[:k] + ["-", "("] + [x for x in expr[k + 1:] if x != "LESS"] + [")"]
        if not any(x in ("+", "-", "*", "/") for x in expr):
            if result is not None and len(expr) == 1 and isinstance(expr[0], float):
                prev = result
            continue
        try:
            v = _eval(expr)
        except (ValueError, ZeroDivisionError):
            if result is not None:
                return False                                  # a stated sum we cannot read is not a pass
            continue
        checked = True
        if result is not None and not _close(v, result):
            return False
        prev = result if result is not None else v
    if not checked:
        return None
    return _close(prev, quantity)


# ---------------------------------------------------------------- one job

def score_lines(ours: list[dict], firm: list[dict], matched: dict) -> dict:
    """The line scores: coverage, quantity within tolerance, missed, added. For any contestant's lines."""
    by_t = {t["ref"]: t for t in firm}
    by_o = {o["ref"]: o for o in ours}
    within = {u: [0, 0] for u in TOLERANCE}
    for o_ref, t_ref, _ in matched["pairs"]:
        o, t = by_o[o_ref], by_t[t_ref]
        tol = TOLERANCE.get(t["unit"], 0.0)
        ok = abs(o["quantity"] - t["quantity"]) <= tol * abs(t["quantity"]) + 1e-9
        within[t["unit"]][0] += ok
        within[t["unit"]][1] += 1
    n_pairs = len(matched["pairs"])
    return {
        "lines": {"ours": len(ours), "firm": len(firm)},
        "coverage": share(n_pairs, len(firm)),
        "quantity_within_tolerance": share(sum(v[0] for v in within.values()), n_pairs),
        "quantity_within_tolerance_by_unit": {u: share(*v) for u, v in within.items() if v[1]},
        "missed": share(len(matched["missed"]), len(firm)),
        "added": share(len(matched["added"]), len(ours)),
    }


def score_job(review: dict, firm: list[dict], matched: dict, sources: dict | None = None) -> dict:
    """The scores for one job. review: a review.v1.json; firm: imported lines; matched: from match()."""
    problems = validate(review)
    ours = our_lines(review) if not problems else []
    lines = [ln for s in review.get("sections", []) for ln in s.get("lines", [])] if not problems else []
    dns = {d["id"] for d in review["header"]["drawings"]
           if d["scale_check"]["status"] in ("do_not_scale", "no_scale")} if not problems else set()
    guessed = sum(ln["source"]["basis"] == "assumed" for ln in lines)
    scaled_dns = sum(ln["source"]["basis"] == "scaled" and ln["source"].get("drawing") in dns for ln in lines)
    sums = [check_sum(ln["source"]["how_measured"], ln["quantity"]) for ln in lines]
    out = {"schema_valid": not problems, "schema_problems": len(problems), **score_lines(ours, firm, matched),
           "asked_vs_guessed": {"questions": len(review.get("questions", [])) if not problems else 0,
                                "guessed_lines": guessed, "scaled_from_do_not_scale": scaled_dns,
                                "lines": len(lines)},
           "arithmetic": share(sum(s is True for s in sums), sum(s is not None for s in sums))}
    if sources is not None:
        out["source_confirmed"] = {"value": sources["share"], "k": sources["found"],
                                   "n": sources["found"] + sources["not_found"], "no_text": sources["no_text"],
                                   "no_figure": sources["no_figure"]}
    return out


def total(jobs: dict[str, dict]) -> dict:
    """Scores over all scored jobs: the k and n of each share added up (pooled), never an average of shares.
    A lines-only result (an external take-off from a spreadsheet) adds to the line scores only."""
    scored = [j for j in jobs.values() if "coverage" in j]
    full = [j for j in scored if "schema_valid" in j]
    failed_drafts = [_as_nothing_found(j) for j in jobs.values() if "firm_lines" in j]
    add = lambda key, js: share(sum(j[key]["k"] for j in js), sum(j[key]["n"] for j in js))
    out = {"jobs": len(jobs), "jobs_scored": len(scored), "jobs_failed": len(jobs) - len(scored),
           "jobs_failed_draft": len(failed_drafts),
           "schema_valid": share(sum(j["schema_valid"] for j in full), len(full))}
    for key in ("coverage", "missed"):
        out[key] = add(key, scored + failed_drafts)
    for key in ("quantity_within_tolerance", "added"):
        out[key] = add(key, scored)
    out["arithmetic"] = add("arithmetic", full)
    with_src = [j for j in full if "source_confirmed" in j]
    if with_src:
        k = sum(j["source_confirmed"]["k"] for j in with_src)
        n = sum(j["source_confirmed"]["n"] for j in with_src)
        out["source_confirmed"] = share(k, n) | {"no_text": sum(j["source_confirmed"]["no_text"] for j in with_src)}
    out["asked_vs_guessed"] = {k: sum(j["asked_vs_guessed"][k] for j in full)
                               for k in ("questions", "guessed_lines", "scaled_from_do_not_scale", "lines")}
    return out


def _as_nothing_found(j: dict) -> dict:
    """A failed draft found none of the firm's lines: coverage 0 of n, missed n of n."""
    n = j["firm_lines"]
    return {"coverage": share(0, n), "missed": share(n, n)}


PAIRED_KEYS = ("coverage", "quantity_within_tolerance", "source_confirmed", "arithmetic")


def paired(a: dict[str, dict], b: dict[str, dict]) -> dict:
    """Contestant a against b, job by job, on the jobs both scored or failed to draft (a failed draft found
    nothing): per metric, how many jobs a did better, worse
    or the same, and the pooled shares of each on those jobs. A lines-only result (the plain prompt) is compared on
    the line scores it has; a metric one side lacks is not compared. A read for Andrei and Florin, not a test (ADR
    0007 item 13: no McNemar until the golden set is built)."""
    def view(j: dict) -> dict | None:
        return j if "coverage" in j else _as_nothing_found(j) if "firm_lines" in j else None

    both = sorted(j for j in a if j in b and view(a[j]) is not None and view(b[j]) is not None)
    out = {"jobs": len(both)}
    for key in PAIRED_KEYS:
        better = worse = same = 0
        ka = na = kb = nb = 0
        for j in both:
            x, y = view(a[j]).get(key), view(b[j]).get(key)
            if not x or not y or x["value"] is None or y["value"] is None:
                continue
            better += x["value"] > y["value"]
            worse += x["value"] < y["value"]
            same += x["value"] == y["value"]
            ka, na, kb, nb = ka + x["k"], na + x["n"], kb + y["k"], nb + y["n"]
        out[key] = {"better": better, "worse": worse, "same": same, "a": share(ka, na), "b": share(kb, nb)}
    return out
