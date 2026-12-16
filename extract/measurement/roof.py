"""Roof layers against the frame's roof parts (W1.121, causes.md K53): plain code, no model. Compare, never measure.

W1.117 (F-012, house v15 twice on one inventory): the frame gives each roof part (RP) its plan area and pitch, code
works out its slope (`house8.compute_frame`), yet the rigid insulation came to 148 and 57 m2 on parts whose slope is
172 and 37 m2, and the VCL lay on the flat parts only while the insulation lay on the pitched ones too. Two checks,
each a send-back to the call that made the entry (once), then a code question by `house8.settle` if still off:

```
frame roof parts FRn (roof_part:     ── A. a roof layer entry (2.3 m2 on faces roof: insulation, VCL, underlay,
  plan value, pitch, slope)               battens, tiles, slate, single ply, membrane) that cites roof parts comes to
                                          ROOF_LAYER_BAND x the sum of those parts' areas (pitched: slope = plan /
                                          cos pitch; flat: plan); lead (dormer cheeks, flashings) is not a field layer
                                   ── B. a part a roof insulation entry cites, where the key set measures a VCL on
                                          other parts, is cited by the VCL too (the warm side of the insulation)
```

W1.122 (K54): the frame itself. Where the roof lines of a roof plan do not close, code measures the external wall
line drawn on it (RP-<ref>, `outline` wall_line); the old note called it the eaves outline, "add no overhang", and
both F-012 runs forced the main roof's parts to it (184.7 m2 plan), one carving a flat crown out of it on a guessed
figure (51.4 and 28.7 m2) where the roof plan draws ridges and slopes only (answer: 262 m2 on the slope, about 204
plan). Three more checks, the frame ones sent back in the roof frame call (once), then code questions:

```
RP-<ref> wall line (area, edge)   ── C. the roof parts over it (a part adding the RP's area, and the parts it cites)
                                          come to at least OVERHANG_MIN x its area: the overhang lies outside the walls
                                   ── D. a flat part among them resting on a guessed assumption (a crown no figure
                                          prints): measured from printed figures, else asked
                                   ── E. (house) the gutter, fascia and eaves runs, each with the verges, come to at
                                          least ROOF_EDGE_MIN x the wall line's length (every wall-line edge is eaves
                                          or verge)
```

Not checked here: flashing lengths (no abutment or valley length in the frame or on the roof plan's code reading); W1.134 checks that the valleys and abutments a roof plan specifies are measured at all (coverage.py G). A layer that cites no
roof part is not checked. Rule 4: the check never writes a quantity; code
multiplying the parts (ADR 0089) is not approved. Thresholds and evidence: rules-register.md ("Roof layers against
the frame's roof parts").
"""
from __future__ import annotations

import re
from collections import defaultdict

ROOF_LAYER_BAND = (0.9, 1.1)     # a layer on its cited parts: openings (rooflights) and laps inside the band
OVERHANG_MIN = 1.02              # roof parts over a wall-line roof plan: at least its area plus some overhang
ROOF_EDGE_MIN = 0.95             # gutter / fascia / eaves runs with the verges against the wall line's length
EDGE_FAMILIES = {"gutter": ("rwg.plastic_gutter_m", "rwg.metal_gutter_m", "rwg.gutter_m"),
                 "fascia": ("roof_cover.fascia_soffit_m", "roof_struct.fascia_soffit_m"),
                 "eaves": ("roof_cover.eaves_m",)}
VERGE = ("roof_cover.verge_m",)


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def roof_parts(frame: list[dict]) -> dict[str, dict]:
    """FRn -> the computed roof part (value: plan area; slope: plan / cos pitch, or plan when flat)."""
    return {f["id"]: f for f in frame or [] if isinstance(f, dict) and f.get("kind") == "roof_part"
            and _num(f.get("value")) and _num(f.get("slope")) and f["slope"] > 0}


def is_roof_layer(name: str, n: dict) -> bool:
    """A layer over the roof's field (2.3, m2, faces roof): coverings, underlay, battens, VCL, membranes, insulation.
    Structure (2.3.1 whole, board) and lead (dormer cheeks, flashings) are not."""
    if str(n.get("group")) != "2.3" or n.get("unit") != "m2" or n.get("faces") != "roof" or "lead" in str(name):
        return False
    return n.get("layer") == "insulation" or (n.get("element") == "2.3.2" and n.get("layer") == "whole")


def _is_insulation(n: dict) -> bool:
    return n.get("layer") == "insulation"


def _is_vcl(name: str) -> bool:
    return str(name).rsplit(".", 1)[-1] == "vcl"


def _part_text(p: dict) -> str:
    if p.get("roof") == "pitched" and _num(p.get("pitch_deg")):
        return f"{p['id']} pitched {p['pitch_deg']:g} deg, plan {p['value']:.1f} m2, slope {p['slope']:.1f} m2"
    return f"{p['id']} {p.get('roof') or 'flat'}, plan {p['value']:.1f} m2"


def _layers(ks: dict, nodes: dict, quantities: list[dict], parts: dict):
    """{entry id: (node, value sum, cited part ids)} of the roof layer entries that cite a roof part."""
    entries = {e["id"]: e for e in ks.get("entries") or []}
    got: dict = defaultdict(lambda: [None, 0.0, set()])
    for q in quantities or []:
        e = entries.get(q.get("entry"))
        if not e or not is_roof_layer(e.get("node"), nodes.get(e.get("node")) or {}) or not _num(q.get("value")):
            continue
        g = got[e["id"]]
        g[0], g[1] = e["node"], g[1] + q["value"]
        g[2] |= {r for r in q.get("refs") or [] if r in parts}
    return {i: tuple(v) for i, v in got.items() if v[2]}


def layer_findings(ks: dict, nodes: dict, quantities: list[dict], frame: list[dict]) -> list[tuple[str, str]]:
    """A: each roof layer entry against the parts it cites. [(entry, text)]."""
    parts = roof_parts(frame)
    out = []
    for eid, (node, v, cited) in sorted(_layers(ks, nodes, quantities, parts).items()):
        ref = sum(parts[p]["slope"] for p in cited)
        lo, hi = ROOF_LAYER_BAND[0] * ref, ROOF_LAYER_BAND[1] * ref
        if lo <= v <= hi:
            continue
        out.append((eid, f"{eid} ({node}) comes to {v:.1f} m2; the roof parts it cites give {ref:.1f} m2 "
                         f"({'; '.join(_part_text(parts[p]) for p in sorted(cited))}): expected {lo:.1f} to "
                         f"{hi:.1f} m2 ({ROOF_LAYER_BAND[0]} to {ROOF_LAYER_BAND[1]} x). A roof layer covers the "
                         f"whole of each part it lies on: a pitched part on its slope (plan / cos pitch), a flat "
                         f"part on plan, less only openings. Measure it over every part it lies on, from the part's "
                         f"figures, and cite only those parts"))
    return out


def vcl_findings(ks: dict, nodes: dict, quantities: list[dict], frame: list[dict]) -> list[tuple[str, str]]:
    """B: the parts a roof insulation entry cites, where a VCL entry is measured on other parts. [(entry, text)]."""
    parts = roof_parts(frame)
    lay = _layers(ks, nodes, quantities, parts)
    vcl = {i: v for i, v in lay.items() if _is_vcl(v[0])}
    ins = {i: v for i, v in lay.items() if _is_insulation(nodes.get(v[0]) or {})}
    if not vcl or not ins:
        return []
    on_vcl = set().union(*(v[2] for v in vcl.values()))
    under = set().union(*(v[2] for v in ins.values())) - on_vcl
    if not under:
        return []
    ins_ids = sorted(i for i, v in ins.items() if v[2] & under)
    return [(i, f"{i} ({vcl[i][0]}) cites roof parts {', '.join(sorted(vcl[i][2]))} but not "
                f"{', '.join(sorted(under))}, where {', '.join(ins_ids)} lays roof insulation "
                f"({'; '.join(_part_text(parts[p]) for p in sorted(under))}): a vapour control layer goes on the "
                f"warm side of the insulation. Measure it on those parts too, from their figures, or name the "
                f"section that shows none there")
            for i in sorted(vcl)]


def roof_findings(ks: dict, nodes: dict, quantities: list[dict], frame: list[dict],
                  roof_plans: dict | None = None) -> list[tuple[str, str]]:
    """A, B and E (W1.122, with the code roof plans) on one set of quantities (a call's own, or a whole house)."""
    return (layer_findings(ks, nodes, quantities, frame) + vcl_findings(ks, nodes, quantities, frame)
            + edge_findings(ks, nodes, quantities, roof_plans or {}))


# ---------- W1.122: the frame's roof parts against a wall-line roof plan ----------

def wall_line_plans(roof_plans: dict) -> dict[str, dict]:
    """RP-<ref> -> the code roof plan measured on the external wall line (W1.122 `outline`, or the older note)."""
    return {k: v for k, v in (roof_plans or {}).items() if str(k).startswith("RP-") and isinstance(v, dict)
            and _num(v.get("roof_plan_m2")) and (v.get("outline") == "wall_line"
                                                  or "wall line" in str(v.get("note") or ""))}


def _adds(expr: str, value: float) -> bool:
    """The expression adds the figure (written as code writes it), never only subtracts it."""
    txt = f"{value:.4f}".rstrip("0").rstrip(".")
    hits = [m.start() for m in re.finditer(r"(?<![\d.])" + re.escape(txt) + r"(?![\d.])", str(expr or ""))]
    return any(not re.search(r"-\s*\(?\s*$", str(expr)[:i]) for i in hits)


def parts_over(rp_id: str, rp: dict, frame: list[dict]) -> list[dict]:
    """The roof parts over a roof plan: a part citing it whose expression adds its area, and the parts that part
    cites (a part carved out of it, like a flat crown or a dormer)."""
    parts = roof_parts(frame)
    on = [p for p in parts.values() if rp_id in (p.get("refs") or []) and _adds(p.get("expr"), rp["roof_plan_m2"])]
    ids = {p["id"] for p in on} | {r for p in on for r in p.get("refs") or [] if r in parts}
    return [parts[i] for i in sorted(ids, key=lambda x: int(x[2:]) if x[2:].isdigit() else 0)]


def _guessed(assumptions: list[dict]) -> set[str]:
    ids = {str(a.get("id")) for a in assumptions or [] if isinstance(a, dict) and a.get("guess")}
    return ids | {f"frame_{i}" for i in ids}


def frame_findings(frame: list[dict], roof_plans: dict, assumptions: list[dict]) -> list[str]:
    """C and D on one frame (a roof call's own, or a whole house's)."""
    guessed, out = _guessed(assumptions), []
    for rp_id, rp in sorted(wall_line_plans(roof_plans).items()):
        over = parts_over(rp_id, rp, frame)
        if not over:
            continue
        area, edge = rp["roof_plan_m2"], rp.get("edge_m")
        tot = sum(p["value"] for p in over)
        ids = ", ".join(p["id"] for p in over)
        if tot < OVERHANG_MIN * area:
            band = f"{edge:.1f} m (edge_m) x the overhang" if _num(edge) else "the wall line's length x the overhang"
            out.append(f"roof parts {ids} over {rp_id} add up to {tot:.1f} m2 plan; {rp_id} is {area:.1f} m2 measured "
                       f"on the external wall line, not the roof's edge: the eaves overhang lies outside it. Add the "
                       f"overhang band ({band} an eaves detail, section or the roof plan prints) to the parts at the "
                       f"eaves; a pitched part's slope follows from its plan. No overhang printed: ask, never assume")
        for p in over:
            g = sorted(set(p.get("refs") or []) & guessed)
            if p.get("roof") == "flat" and g:
                out.append(f"{p['id']} is a flat part of {p['value']:.1f} m2 carved out of the roof over {rp_id} on a "
                           f"guessed figure ({', '.join(g)}): a flat crown is measured from the figures the roof plan "
                           f"or a section prints for it (its edges, or the ridge and hip lines around it). Where the "
                           f"roof plan draws ridges and slopes there, the roof is pitched: no flat part. Neither "
                           f"printed: ask, never a guessed share")
    return out


def edge_findings(ks: dict, nodes: dict, quantities: list[dict], roof_plans: dict) -> list[tuple[str, str]]:
    """E: per edge family the house measures (gutter, fascia, eaves), with the verges, against the wall line's
    length of the wall-line roof plans. One building only. [(entry, text)]."""
    wl = {k: v for k, v in wall_line_plans(roof_plans).items() if _num(v.get("edge_m"))}
    real = [b for b in ks.get("buildings") or [] if (b.get("id") if isinstance(b, dict) else b) != "site"]
    if not wl or len(real) > 1:
        return []
    edge = sum(v["edge_m"] for v in wl.values())
    entries = {e["id"]: e for e in ks.get("entries") or []}
    sums: dict = defaultdict(lambda: [0.0, set()])
    for q in quantities or []:
        e = entries.get(q.get("entry"))
        if not e or not _num(q.get("value")):
            continue
        for fam, names in list(EDGE_FAMILIES.items()) + [("verge", VERGE)]:
            if e.get("node") in names:
                sums[fam][0] += q["value"]
                sums[fam][1].add(e["id"])
    verge = sums["verge"][0] if "verge" in sums else 0.0
    out = []
    for fam in EDGE_FAMILIES:
        if fam not in sums:
            continue
        v, ids = sums[fam]
        if v + verge < ROOF_EDGE_MIN * edge:
            vt = f" and the verges {verge:.1f} m" if verge else ""
            for i in sorted(ids):
                out.append((i, f"{i} ({entries[i]['node']}): the {fam} runs come to {v:.1f} m{vt}; the external wall "
                               f"line on the roof plan ({', '.join(sorted(wl))}) is {edge:.1f} m long, and each roof "
                               f"edge over it is eaves or verge: expected at least {ROOF_EDGE_MIN * edge:.1f} m. "
                               f"Measure the {fam} along every eaves (main roof, wings, projections, dormers), at the "
                               f"overhang, from the roof plan's figures"))
    return out
