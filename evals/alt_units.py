"""A second unit for our line, from data the line already carries (W1.34, unit gap). Plain code, no model.

Two estimators often measure one thing in different units that NRM 1 allows either way: windows counted (nr) or by
area (m2), a foundation by length (m) or by volume (m3). The quantity score compares totals per unit, so such a pair
scores as a miss though neither side is wrong. Here our draft line gets a second quantity only when its own sourced
numbers give it; a conversion we cannot source is not made (never invent a quantity, AGENTS.md rule 4):

    count    m2 or m line whose expression is a count times the size printed in its own words
             ("6 * 1.023 * 1.95" for "... 1023 x 1950 ..."): nr = the count (a literal, or a measured quantity in nr)
    size     nr line whose own words print one size "W x H" in mm: m2 = count x W x H
    base     line whose expression is a sum of measured quantities (house.json) of one other unit times literal factors
             ("(q:trench_a + q:trench_b) * 0.6 * 0.225"): that unit = the sum (the length or area the layer is laid on)

No weight from a steel count: the section gives kg/m but the length is not on the line, so t stays a miss.
"""
from __future__ import annotations

import ast
import re

SIZE = re.compile(r"(?<![\dx.])(\d{2,5}(?:\.\d+)?)\s*[x×]\s*(\d{2,5}(?:\.\d+)?)(?!\s*[x×]?\s*\d)")
EPS = 1e-6


def sizes(text: str) -> list[tuple[float, float]]:
    """Two-number sizes in mm printed in the words ("1023 x 1950"); three-number sections (RHS250x100x10) are not."""
    return [(float(a), float(b)) for a, b in SIZE.findall(str(text or ""))]


def _factors(node) -> list | None:
    """A product as its factors: [(node, power +1 or -1)], or None if the expression is not a product."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        a, b = _factors(node.left), _factors(node.right)
        return None if a is None or b is None else a + b
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        a = _factors(node.left)
        if a is None or not isinstance(node.right, ast.Constant):
            return None
        return a + [(node.right, -1)]
    return [(node, 1)]


def _qsum(node, measured: dict) -> tuple[str, float] | None:
    """(unit, value) of one measured quantity, or of a sum of measured quantities in one unit."""
    if isinstance(node, ast.Name) and node.id in measured:
        q = measured[node.id]
        return (q["unit"], float(q["value"])) if q.get("unit") and isinstance(q.get("value"), (int, float)) else None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = _qsum(node.left, measured), _qsum(node.right, measured)
        return (a[0], a[1] + b[1]) if a and b and a[0] == b[0] else None
    return None


def _num(node) -> float | None:
    return float(node.value) if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) else None


def alt(line: dict, measured_quantities: list[dict]) -> dict[str, float]:
    """{unit: quantity} beside the line's own unit, from the rules above; {} when none applies."""
    unit, qty, expr, words = line.get("unit"), line.get("quantity"), line.get("qty"), line.get("description")
    if not unit or not isinstance(qty, (int, float)) or qty <= 0:
        return {}
    measured = {q["id"]: q for q in measured_quantities if q.get("id")}
    out: dict[str, float] = {}
    if unit == "nr" and qty == int(qty):                                            # size
        s = sizes(words)
        if len(s) == 1:
            out["m2"] = round(qty * s[0][0] * s[0][1] / 1e6, 4)
    if not isinstance(expr, str) or "q:" not in expr and not re.search(r"\d", expr):
        return out
    try:
        tree = ast.parse(re.sub(r"q:([A-Za-z0-9_]+)", r"\1", expr), mode="eval").body
    except SyntaxError:
        return out
    fs = _factors(tree)
    if not fs:
        return out
    if unit in ("m2", "m"):                                                          # count
        dims = [d for s in sizes(words) for d in s]
        need = 2 if unit == "m2" else 1
        used, count, ok = 0, 1.0, True
        for node, p in fs:
            v = _num(node)
            if p == 1 and v is not None and used < need and any(abs(v * 1000 - d) < 0.5 + EPS for d in dims):
                used += 1
            elif p == 1 and v is not None and v == int(v) and v >= 1:
                count *= v
            elif p == 1 and (q := _qsum(node, measured)) and q[0] == "nr":
                count *= q[1]
            else:
                ok = False
        if ok and used == need and count == int(count):
            out["nr"] = count
    bases = [(n, p) for n, p in fs if _num(n) is None]                               # base
    if len(bases) == 1 and bases[0][1] == 1:
        q = _qsum(bases[0][0], measured)
        if q and q[0] != unit and q[0] in ("m", "m2") and len(fs) > 1:
            out.setdefault(q[0], round(q[1], 4))
    return out
