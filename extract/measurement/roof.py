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

Not checked (the frame gives no figure): gutters, fascias and eaves (no eaves length per part), flashings (no
abutment length). A layer that cites no roof part is not checked. Rule 4: the check never writes a quantity; code
multiplying the parts (ADR 0089) is not approved. Thresholds and evidence: rules-register.md ("Roof layers against
the frame's roof parts").
"""
from __future__ import annotations

from collections import defaultdict

ROOF_LAYER_BAND = (0.9, 1.1)     # a layer on its cited parts: openings (rooflights) and laps inside the band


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


def roof_findings(ks: dict, nodes: dict, quantities: list[dict], frame: list[dict]) -> list[tuple[str, str]]:
    """A and B on one set of quantities (a call's own, or a whole house). [(entry, text)]."""
    return layer_findings(ks, nodes, quantities, frame) + vcl_findings(ks, nodes, quantities, frame)
