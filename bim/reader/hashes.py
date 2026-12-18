"""Stage hashes of the walls stage: what the finders found, the bands, the externals (design:
architecture/design/testing.md, "The isolation gates"). Numbers only, rounded, in a fixed order, so two runs of the
same code on the same page give the same hashes and any change of a stage's output changes its hash. Plain code.
"""
from __future__ import annotations

import hashlib
import json

STAGES = ("candidates", "bands", "externals")
DP = 6                       # decimals kept: paper mm and sheet metres alike


def _r(x: float) -> float:
    v = round(float(x), DP)
    return 0.0 if v == 0 else v          # no -0.0


def _pts(*pts) -> list:
    return [[_r(p[0]), _r(p[1])] for p in pts]


def _h(rows: list) -> str:
    blob = json.dumps(sorted(rows, key=lambda r: json.dumps(r)), separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def _band(b) -> list:
    return [_pts(b.u, b.w), _r(b.t0), _r(b.t1), _r(b.s0), _r(b.s1), sorted(b.finders), sorted(b.candidates)]


def stage_hashes(candidates: list, bands: list, externals: list) -> dict[str, str]:
    """`candidates`: WallCandidate list (paper mm); `bands`: Band list; `externals`: (id, External) pairs."""
    return {
        "candidates": _h([[c.id, c.finder, c.kind, _pts(*c.face_a, *c.face_b), list(c.primitives)]
                          for c in candidates]),
        "bands": _h([_band(b) for b in bands]),
        "externals": _h([[i, _band(e.band), _r(e.outer), _r(e.inner)] for i, e in externals]),
    }
