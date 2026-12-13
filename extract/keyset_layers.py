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

import json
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
def _pick(nids, nodes: dict) -> str | None:
    """The first node of the list the dictionary holds, an id merged in dictionary 2.4 read as its kept node."""
    from extract.dictmerge import canon
    merged = {"merged": json.loads(K.DICTIONARY.read_text(encoding="utf-8")).get("merged") or {}}
    return next((c for n in nids for c in [canon(merged, n)] if c in nodes), None)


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


# ---------- fill fix 4 (E60): wall parts and ceiling layers the sheets name ----------

PART_KINDS = ("section", "elevation", "detail", "notes", "floor_plan", "roof_plan", "foundation_plan")
PARTS = [  # part words on a sheet line, nodes in order (the first the dictionary holds wins)
    (r"\bpad ?stones?\b", ("ext_wall.padstone_nr",)),
    (r"\bcopings?\b", ("ext_wall.coping_m", "ext_wall.coping_item")),
    (r"\blintels?\b", ("ext_wall.lintel_nr", "ext_wall.lintel_item")),
    (r"\bchimney", ("ext_wall.chimney_item", "ext_wall.chimney_nr")),
    (r"\bcavity ?clos", ("ext_wall.cavity_closer_m",)),
    (r"\bcavity ?tray", ("ext_wall.cavity_tray_m", "ext_wall.cavity_tray_nr")),
    (r"\bd\.?p\.?c\b|\bdamp ?proof course", ("ext_wall.dpc_m",)),
    (r"\bweep ?(vent|hole)", ("ext_wall.weep_vent_nr",)),
    (r"\bwall ?ties\b", ("ext_wall.wall_ties",)),
    (r"\bbed ?joint reinforce", ("ext_wall.bed_joint_reinforcement_m",)),
    (r"\b(planted|green|living) wall", ("ext_wall.planted_wall",)),
    (r"\bcavity barrier", ("ext_wall.cavity_barrier_m",)),
    (r"\b(mf|metal ?frame|metal ?grid|suspended) ceiling", ("false_ceiling.metal_grid",)),
]


def named_parts(pages: list[dict], nodes: dict) -> list[tuple[str, str, str]]:
    """(node, page, words as printed) for each wall part or ceiling system a sheet line names."""
    out, seen = [], set()
    for p in pages:
        if M.sheet_kind(p) not in PART_KINDS:
            continue
        for line in "\n".join(str(p.get(k) or "") for k in ("notes", "tags", "what")).splitlines():
            low = line.lower()
            for rx, nids in PARTS:
                m = re.search(rx, low)
                nid = _pick(nids, nodes) if m else None
                if nid and nid not in seen:
                    seen.add(nid)
                    out.append((nid, p["ref"], m.group(0).strip()))
    return out


def all_surface_layers(pages: list[dict], nodes: dict) -> list[tuple[str, str, str]]:
    """As named_layers, but a line naming two surfaces ("plasterboard and skim to walls and ceilings") gives a
    layer for each."""
    out, seen = [], set()
    for p in pages:
        if M.sheet_kind(p) not in KINDS:
            continue
        for line in "\n".join(str(p.get(k) or "") for k in ("notes", "tags", "what")).splitlines():
            low = line.lower()
            pres = [pre for rx, pre in SURFACES if re.search(rx, low)]
            if "false_ceiling." in pres and "ceiling." in pres:
                pres.remove("ceiling.")                  # "suspended ceiling" is one surface
            for pre in pres:
                for rx, sufs in LAYERS:
                    m = re.search(rx, low)
                    nid = next((pre + s for s in sufs if pre + s in nodes), None) if m else None
                    if nid and nid not in seen:
                        seen.add(nid)
                        out.append((nid, p["ref"], m.group(0).strip()))
    return out


def _add(ks: dict, nodes: dict, inp: dict, found: list[tuple[str, str, str]], what: str) -> list[str]:
    b = R._main_building(ks)
    changed = []
    for nid, page, label in found:
        if not b or R._taken(ks, nid, b[0]):
            continue
        pg = next((p for p in inp["pages"] if p["ref"] == page), None)
        rung = RUNG.get(M.sheet_kind(pg), "buildup_title") if pg else "spec_item"     # else a spec item's id
        ok = K._label_check("x", page, label, inp["texts"]) is None
        e = R._entry(ks, nodes, nid, b, ["all"], rung, page if ok else None,
                     label if ok else None, status="confirmed" if ok else "to_confirm",
                     locator={"page": page, "what": "note", "label": label} if ok else None)
        if not ok:
            R._ask(ks, e["id"], nid, "type", f"which {nodes[nid]['what']}? Named on {page}", page)
            R._ask(ks, e["id"], nid, "locator", f"where is this {what} on the drawings?", page)
        e["page"] = page
        changed.append(e["id"])
    return changed


def rung_parts(ks: dict, dic: dict, inp: dict) -> list[str]:
    nodes = K.dict_nodes(dic)
    done = _add(ks, nodes, inp, named_parts(inp["pages"], nodes), "part")
    done += _add(ks, nodes, inp, all_surface_layers(inp["pages"], nodes), "finish")
    K.fill_counts(ks, inp["rows"])
    return done


# ---------- fill fix 5 (E63): absent items the sheets name, by sheet kind ----------

ITEMS = [  # item words on a sheet line, nodes in order
    (r"\bduct(ing)? panel|\bipu? panel|\bvanity panel", ("sanitary.duct_panel_nr",)),
    (r"\bwall[ -]?hung (wc|w\.c|toilet|pan)", ("sanitary.wc_wall_hung_nr",)),
    (r"\bshower (screen|enclosure|door)", ("san_anc.shower_screen_nr",)),
    (r"\bmetal stud", ("int_wall.metal_stud_partition",)),
    (r"\b(timber )?stud (partition|wall)", ("int_wall.stud_partition",)),
    (r"\bbox(ing|ed) (in|out)|\bboxing\b", ("int_wall.boxing_m", "int_wall.boxing_nr")),
    (r"\b(loft|quilt) insulation|\bmineral wool quilt|\binsulation quilt", ("roof_struct.loft_quilt_m2",)),
    (r"\b(timber|oak|softwood) (balustrad|handrail|newel|spindle)", ("stair_bal.timber_m",)),
    (r"\baccess panel|\baccess hatch", ("int_wall.access_panel_nr",)),
]


def rung_items(ks: dict, dic: dict, inp: dict) -> list[str]:
    nodes = K.dict_nodes(dic)
    found, seen = [], set()
    for p in inp["pages"]:
        if M.sheet_kind(p) not in PART_KINDS:
            continue
        t = inp["texts"].get(p["ref"], {})
        lines = "\n".join(str(p.get(k) or "") for k in ("notes", "tags", "what")).splitlines()
        for line in lines + [f"{t.get('text', '')} {t.get('notes', '')}"]:   # and the page text as printed
            low = line.lower()
            for rx, nids in ITEMS:
                m = re.search(rx, low)
                nid = _pick(nids, nodes) if m else None
                if nid and nid not in seen:
                    seen.add(nid)
                    found.append((nid, p["ref"], m.group(0).strip()))
    for sp in inp.get("specs") or []:                   # a spec item that names the item
        low = " ".join(str(sp.get(k) or "") for k in ("section", "item", "spec")).lower()
        for rx, nids in ITEMS:
            m = re.search(rx, low)
            nid = _pick(nids, nodes) if m else None
            if nid and nid not in seen:
                seen.add(nid)
                found.append((nid, sp["id"], m.group(0).strip()))
    done = _add(ks, nodes, inp, found, "item")
    K.fill_counts(ks, inp["rows"])
    return done
