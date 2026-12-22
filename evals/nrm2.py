"""NRM 2 work sections for trade-package take-offs (W1.200, ADR 0107). Plain code, no model.

Whole-building take-offs measure to NRM 1 elements (our nodes carry NRM 1 codes today); trade-package take-offs (a
dry-lining package and the like) measure to NRM 2 work sections. The job card's scope says which kind a job is.
`method/nrm2-map.v1.json` maps our nodes to a work section and an item in our own words, by section number only
(AGENTS.md rule 2: no NRM text here). A height-banded item is measured in height bands; the band edges live in the
private NRM repo and are passed in, never written in this repo.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

MAP = Path(__file__).resolve().parents[1] / "method" / "nrm2-map.v1.json"
KINDS = ("whole_building", "trade_package")


class NotMapped(Exception):
    """A node has no NRM 2 work section, or the map is broken; the message says why."""


def load(path: Path | None = None) -> dict:
    return json.loads(Path(path or MAP).read_text(encoding="utf-8"))


def standard(kind: str) -> str:
    """The measurement standard for a kind of take-off: NRM 1 for a whole building, NRM 2 for a trade package."""
    if kind not in KINDS:
        raise NotMapped(f"kind must be one of {KINDS}, not {kind!r}")
    return "NRM 1" if kind == "whole_building" else "NRM 2"


def section_of(node: str, m: dict | None = None) -> dict:
    """A node's NRM 2 work section and item; refuses a node the map does not hold (never a guess)."""
    if m is None:
        m = load()
    hit = (m.get("nodes") or {}).get(node)
    if not hit:
        raise NotMapped(f"{node}: no NRM 2 work section in {Path(MAP).name}; add it before scoring a trade package")
    return hit


def height_band(height_m: float, edges_m: list[float]) -> str:
    """The band a height falls in, given band edges (from the private NRM repo): 'up to E1', 'E1 to E2', ...,
    'over En'. Refuses no edges or edges out of order."""
    return band(height_m, edges_m, "height")


def band(value_m: float, edges_m: list[float], what: str = "width") -> str:
    """The band a height, a width on face or a girth falls in (W1.205: NRM 2 bands linings by width and decoration
    by girth), given band edges from the private NRM repo. Refuses a missing value or bad edges."""
    if isinstance(value_m, bool) or not isinstance(value_m, (int, float)) or not math.isfinite(value_m) \
            or value_m <= 0:
        raise NotMapped(f"{what} must be a positive measured number, not {value_m!r}: a missing {what} is a question")
    height_m = value_m
    if not edges_m or any(b <= a for a, b in zip(edges_m, edges_m[1:])) or edges_m[0] <= 0:
        raise NotMapped(f"{what} band edges must be positive and rising, not {edges_m}")
    if height_m <= edges_m[0]:
        return f"up to {edges_m[0]:g} m"
    for a, b in zip(edges_m, edges_m[1:]):
        if height_m <= b:
            return f"{a:g} to {b:g} m"
    return f"over {edges_m[-1]:g} m"


def check_map(m: dict, nodes: dict[str, dict]) -> list[str]:
    """Every mapped node exists in the dictionary; every section is one the map names; every item has our words."""
    out = []
    for k, v in (m.get("nodes") or {}).items():
        if k not in nodes:
            out.append(f"{k}: not a node in the dictionary")
        if v.get("section") not in (m.get("sections") or {}):
            out.append(f"{k}: section {v.get('section')!r} not in the map's sections")
        if not str(v.get("item") or "").strip():
            out.append(f"{k}: no item words")
        if not isinstance(v.get("height_banded"), bool):
            out.append(f"{k}: height_banded must be true or false")
        for f in ("width_banded", "girth_banded"):
            if f in v and not isinstance(v[f], bool):
                out.append(f"{k}: {f} must be true or false")
        if sum(bool(v.get(f)) for f in ("height_banded", "width_banded", "girth_banded")) > 1:
            out.append(f"{k}: one band kind at most")
        if "nrm2_unit" in v and (v.get("use") not in nodes or (m.get("nodes") or {}).get(v.get("use")) is None):
            out.append(f"{k}: NRM 2 measures it in {v['nrm2_unit']}; `use` must name a mapped node in that unit")
        elif "nrm2_unit" in v and nodes[v["use"]].get("unit") != v["nrm2_unit"]:
            out.append(f"{k}: `use` node {v['use']} is not in {v['nrm2_unit']}")
        if v.get("nrm2_item") not in (None, "none") or (v.get("nrm2_item") == "none" and not str(v.get("nearest") or "").strip()):
            out.append(f"{k}: nrm2_item is only 'none', and then `nearest` names the nearest work")
    return out
