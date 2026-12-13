"""Key set fix 1 of the fill loop (W1.34, E55): finish layers the sheets name. Plain code, no model.

Sheet kinds floor plan, section, detail, notes and schedule (extract/sheetmap.py) must yield the finishes, 3.1 to
3.3. A sheet line that names a surface (wall, floor, ceiling) and a finish layer on it (plasterboard, skim, plaster,
paint, tiles, carpet, vinyl, timber, screed, tanking) gives an entry for that layer, where the building has none.

```
transcript lines (notes, tags, what is drawn) ──► surface word + layer word on one line ──► node of that layer
      └─ an element's unspecified finish entry, once a named layer is listed beside it: a question, counted in it
```
"""
from __future__ import annotations

import re

from extract import keyset as K
from extract import keyset_rules as R
from extract import sheetmap as M

KINDS = ("floor_plan", "section", "detail", "notes", "schedule", "roof_plan", "foundation_plan")
SURFACES = [  # surface words on the line, node prefix
    (r"\b(suspended|drop(ped)?|mf|metal frame) ceilings?\b", "false_ceiling."),
    (r"\bceilings?\b|\bsoffits?\b", "ceiling."),
    (r"\bfloors?\b|\bflooring\b", "floor_finish."),
    (r"\bwalls?\b|\bpartitions?\b|\blinings?\b", "wall_finish."),
]
LAYERS = [  # layer words, node suffix; the first that the dictionary holds for the surface wins
    (r"\b(moisture|water) ?(resistant|res|board)", ("moisture_plasterboard_board", "plasterboard_board")),
    (r"\bfire ?(line|rated|board)", ("fire_plasterboard_board", "plasterboard_board")),
    (r"plasterboard|gyproc|dry ?lin|\bp/?b\b", ("plasterboard_board", "plasterboard")),
    (r"\bskim(med)?\b", ("plaster_skim", "plasterboard_skim")),
    (r"\bplaster(ed)?\b(?!board)", ("plaster_plaster",)),
    (r"\b(paint(ed)?|emulsion|mist coat)\b", ("paint_paint",)),
    (r"\btil(e|es|ed|ing)\b", ("tiles_tile",)),
    (r"\bcarpet", ("carpet_finish",)),
    (r"\bvinyl\b|\blvt\b|\bsafety floor", ("vinyl_finish",)),
    (r"\b(timber|oak|engineered|wood(en)?) (floor|board)", ("timber_finish",)),
    (r"\bscreed\b", ("sand_cement_screed",)),
    (r"\btanking\b", ("tanking_finish_item",)),
]
RUNG = {"floor_plan": "plan_label", "schedule": "schedule_column"}


def named_layers(pages: list[dict], nodes: dict) -> list[tuple[str, str, str]]:
    """(node, page, layer words as printed) for each surface and layer named on one line of a sheet."""
    out, seen = [], set()
    for p in pages:
        kind = M.sheet_kind(p)
        if kind not in KINDS:
            continue
        for line in "\n".join(str(p.get(k) or "") for k in ("notes", "tags", "what")).splitlines():
            low = line.lower()
            pre = next((pre for rx, pre in SURFACES if re.search(rx, low)), None)
            if not pre:
                continue
            for rx, sufs in LAYERS:
                m = re.search(rx, low)
                nid = next((pre + s for s in sufs if pre + s in nodes), None) if m else None
                if nid and nid not in seen:
                    seen.add(nid)
                    out.append((nid, p["ref"], m.group(0).strip()))
    return out


def layer_entries(ks: dict, dic: dict, inp: dict) -> list[str]:
    nodes = K.dict_nodes(dic)
    b = R._main_building(ks)
    added, changed = [], []
    for nid, page, label in named_layers(inp["pages"], nodes):
        if not b or R._taken(ks, nid, b[0]):
            continue
        kind = M.sheet_kind(next(p for p in inp["pages"] if p["ref"] == page))
        ok = K._label_check("x", page, label, inp["texts"]) is None
        e = R._entry(ks, nodes, nid, b, ["all"], RUNG.get(kind, "buildup_title"), page if ok else None,
                     label if ok else None, status="confirmed" if ok else "to_confirm",
                     locator={"page": page, "what": "note", "label": label} if ok else None)
        if not ok:
            R._ask(ks, e["id"], nid, "type", f"which {nodes[nid]['what']}? Named on {page}", page)
            R._ask(ks, e["id"], nid, "locator", "where is this finish on the plans?", page)
        e["page"] = page                                   # the sheet that names it, even when its label is not exact
        added.append(e)
        changed.append(e["id"])
    return changed


def rung_layers(ks: dict, dic: dict, inp: dict) -> list[str]:
    done = layer_entries(ks, dic, inp)
    K.fill_counts(ks, inp["rows"])
    return done
