"""The key from house to line, as fixed values (W1.34, ADR 0052, enforced by draft v11).

Every take-off line with a quantity carries a key: which house cells it measures, of what kind, on which faces,
storey and layer. The allowed values live here, once, as constants; `problems(line)` names any value that is not
one of them, so a free string can never pass for a key.

- kind `measure`: the line is a measure of the quantity map (code adds house vocabulary ids); its cells are
  `measure.storey` (ceiling_dry.ff) and its faces come from the map.
- kind `house`: the line is one or more house quantity ids the map has no measure for yet (roof, drains ...);
  its cells are `q:<house id>` and its faces are `none` until the vocabulary names them (a coverage gap).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

MAP = Path(__file__).resolve().parents[1] / "plugin" / "skills" / "draft-takeoff" / "method" / "qty-map.v5.json"
VOCAB = Path(__file__).with_name("house_vocab.v3.json")

KINDS = ("measure", "house")
FACES = ("ext_wall", "int_wall", "wall_lining", "wall_trim", "floor", "skirting", "ceiling", "ceiling_trim", "none")
STOREYS = ("lg", "gf", "ff", "sf", "tf", "4f", "all")
LAYERS = ("board", "skim", "plaster", "paint", "tile", "screed", "insulation", "finish", "whole", "extra_over")
UNITS = ("m", "m2", "m3", "nr", "kg", "t", "week")
HOUSE_CELL = re.compile(r"q:[a-z0-9_]+")


def _map() -> dict:
    return json.loads(MAP.read_text(encoding="utf-8"))


def _measure_rx(mapping: dict | None = None) -> list[tuple[re.Pattern, str | None]]:
    out = []
    for m in (mapping or _map())["measures"]:
        rx = re.escape(m["key"])
        for ph in ("t", "f", "e"):
            rx = rx.replace(re.escape("{" + ph + "}"), "[a-z0-9]+")
        out.append((re.compile(rx + r"\.(" + "|".join(STOREYS[:-1]) + r")"), m.get("faces")))
    return out


def same_lists(mapping: dict | None = None) -> list[str]:
    """Where the constants here and the quantity map disagree (a test keeps them in step)."""
    mp = mapping or _map()
    out = []
    if set(mp.get("layers") or ()) != set(LAYERS):
        out.append(f"layers: map {sorted(mp.get('layers') or ())} vs keys {sorted(LAYERS)}")
    if set(mp.get("faces") or ()) | {"none"} != set(FACES):
        out.append(f"faces: map {sorted(mp.get('faces') or ())} vs keys {sorted(FACES)}")
    return out


def storey_of(cell: str) -> str:
    """'ceiling_dry.ff' -> 'ff'; a house cell has no storey of its own: 'all'."""
    return cell.rpartition(".")[2] if "." in cell and not cell.startswith("q:") else "all"


def problems(ln: dict, mapping: dict | None = None) -> list[str]:
    """What is wrong with a line's key: [] for a line without a quantity (it needs none) or a sound key."""
    if ln.get("quantity") is None:
        return []
    key = ln.get("key")
    if not isinstance(key, dict) or not ln.get("cells"):
        return ["quantity with no key"]
    out = []
    if key.get("kind") not in KINDS:
        out.append(f"kind {key.get('kind')!r} not one of {KINDS}")
    if key.get("faces") not in FACES:
        out.append(f"faces {key.get('faces')!r} not one of {FACES}")
    if key.get("layer") not in LAYERS:
        out.append(f"layer {key.get('layer')!r} not one of {LAYERS}")
    bad_st = [s for s in key.get("storeys") or [] if s not in STOREYS]
    if bad_st or not key.get("storeys"):
        out.append(f"storeys {key.get('storeys')!r} not from {STOREYS}")
    if ln.get("unit") not in UNITS:
        out.append(f"unit {ln.get('unit')!r} not one of {UNITS}")
    rxs = _measure_rx(mapping)
    for c in ln["cells"]:
        if key.get("kind") == "measure":
            hit = next((f for rx, f in rxs if rx.fullmatch(c)), "?")
            if hit == "?":
                out.append(f"cell {c!r} is no measure of the map")
            elif hit != key.get("faces"):
                out.append(f"cell {c!r} has faces {hit!r}, key says {key.get('faces')!r}")
        elif not HOUSE_CELL.fullmatch(c):
            out.append(f"cell {c!r} is not a house cell q:<id>")
    return out
