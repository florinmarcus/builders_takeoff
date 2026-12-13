"""The key from house to line, as fixed values (W1.34, ADR 0052, enforced by draft v11).

Every take-off line with a quantity carries a key: which house cells it measures, of what kind, on which faces,
storey and layer. The allowed values live here, once, as constants; `problems(line)` names any value that is not
one of them, so a free string can never pass for a key.

- kind `measure`: the line is a measure of the quantity map (code adds house vocabulary ids); its cells are
  `measure.storey` (ceiling_dry.ff) and its faces come from the map.
- kind `house`: the line is one or more house quantity ids the map has no measure for yet (roof, drains ...);
  its cells are `q:<house id>` and its faces are `none` until the vocabulary names them (a coverage gap).
- kind `element`: a count of house elements (doors, windows by type); cells `e:<element id>` with each element's
  count, unit nr.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

MAP = Path(__file__).resolve().parents[1] / "plugin" / "skills" / "draft-takeoff" / "method" / "qty-map.v5.json"
VOCAB = Path(__file__).with_name("house_vocab.v3.json")

DICTIONARY = MAP.with_name("dictionary.v2.json")          # the one source of the fixed values (ADR 0055, ADR 0057)
_ENUMS = json.loads(DICTIONARY.read_text(encoding="utf-8"))["enums"]
KINDS = tuple(_ENUMS["kinds"])
FACES = tuple(_ENUMS["faces"])
STOREYS = tuple(_ENUMS["storeys"])                         # 'all' last: a measure cell never ends in it
LAYERS = tuple(_ENUMS["layers"])
UNITS = tuple(_ENUMS["units"])
KEYSET_OUTCOMES = tuple(_ENUMS["keyset_outcomes"])         # listed, question, not_on_job (keyset.v2)
HOUSE_OUTCOMES = tuple(_ENUMS["house_outcomes"])           # measured, question
LEVELS = tuple(_ENUMS["levels"])                           # measured_at, line_at
AXES = tuple(_ENUMS["axes"])
TYPE_SOURCES = tuple(_ENUMS["type_sources"])
# keyset.v1 (draft v12 route, extract/nodes.py) gives each node a house outcome or not_on_job, in one field
OUTCOMES = HOUSE_OUTCOMES + ("not_on_job",)
HOUSE_CELL = re.compile(r"q:[A-Za-z0-9_]+")
ELEMENT_CELL = re.compile(r"e:[A-Za-z0-9_.-]+")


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
    if not set(mp.get("faces") or ()) <= set(FACES):
        out.append(f"faces: map {sorted(mp.get('faces') or ())} not all in the dictionary {sorted(FACES)}")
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
        elif key.get("kind") == "element":
            if not ELEMENT_CELL.fullmatch(c):
                out.append(f"cell {c!r} is not an element cell e:<id>")
            if ln.get("unit") != "nr":
                out.append(f"an element count in unit {ln.get('unit')!r}, not nr")
        elif not HOUSE_CELL.fullmatch(c):
            out.append(f"cell {c!r} is not a house cell q:<id>")
    return out
