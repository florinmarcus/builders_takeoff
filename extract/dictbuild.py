"""Build dictionary v2 bottom-up from the union of take-off lines (W1.34, ADR 0057, dictionary/build.md).

```
union.json (laptop: firm ideal lines + our drafts, every line of the 8 work jobs)
   │ code: dedupe exact lines, bucket by NRM 1 element (3 levels), else by group, else 'other'
   ▼
per element, batch by batch: Claude proposes nodes and places each line (prompts/dict_build.v1.md)
   │ code: keeps old nodes, checks enums, unit and element of every placement; a refused line is sent again once
   ▼
per group: lines coded to the group only, on the group's nodes (new nodes need a 3-level element of the group)
   ▼
lines coded 'other': placed on any node or any group's other (no new nodes)
   ▼
preliminaries, overheads, risks (9, 10, 13): on their group's other, no model
   ▼
OUT (laptop): placements.json, merge-log.json, coverage.json, calls/ ; dictionary.v2.json in git (--write)
```

    python -m extract.dictbuild --union U --out OUT [--model opus] [--chunk 150] [--workers 8] [--write]

Claude reads firm lines on the firm's plan (rule 5 as for the house step); firm text never leaves the laptop. Code
checks every merge (extract/dictionary.py) and the text leak before writing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import threading
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from extract import dictionary as DI
from extract import llm

PROMPT = Path(__file__).with_name("prompts") / "dict_build.v1.md"
MAP = DI.METHOD / "nrm1-map.v1.json"
UNITS = {"": "item", "no": "nr", "no.": "nr", "nr.": "nr", "sum": "item", "wk": "week", "wks": "week", "weeks": "week",
         "m²": "m2", "m³": "m3", "lm": "m"}
NO_NODES = re.compile(r"^(9|10|11|12|13)(\.|$)")         # preliminaries, overheads, fees, other costs, risks
EXCLUDED_KINDS = {"allowance", "running"}
# options, plus the provisional words of evals/kinds.ALLOW (prime cost is provisional: stages/2-keyset-schema.md)
OPTION = re.compile(r"\b(option|optional|alternative|provisional|prov\.? ?sum|p\.?c\.? sum|prime cost|"
                    r"contingenc\w*|allowance|budget for|tbc)\b", re.I)
GROUPS = {
    "0.1": "hazardous material removal", "0.2": "demolition", "0.3": "temporary support",
    "0.4": "specialist ground works", "0.5": "temporary diversions", "1.1": "substructure", "2.1": "frame",
    "2.2": "upper floors", "2.3": "roof", "2.4": "stairs and ramps", "2.5": "external walls",
    "2.6": "windows and external doors", "2.7": "internal walls and partitions", "2.8": "internal doors",
    "3.1": "wall finishes", "3.2": "floor finishes", "3.3": "ceiling finishes", "4.1": "fittings and furnishings",
    "5.1": "sanitary installations", "5.2": "services equipment", "5.3": "disposal installations",
    "5.4": "water installations", "5.5": "heat source", "5.6": "space heating and cooling", "5.7": "ventilation",
    "5.8": "electrical installations", "5.9": "fuel installations", "5.10": "lifts",
    "5.11": "fire and lightning protection", "5.12": "communication and security", "5.13": "specialist installations",
    "5.14": "builder's work in connection with services", "5.15": "testing and commissioning of services",
    "7.1": "minor works to existing buildings", "7.4": "repairs to existing buildings", "8.1": "site preparation",
    "8.2": "roads, paths and paving", "8.3": "soft landscaping", "8.4": "fencing and walls", "8.5": "site furniture",
    "8.6": "external drainage", "8.7": "external services", "8.8": "ancillary buildings",
    "9": "preliminaries", "9.1": "employer's preliminaries", "9.2": "main contractor's preliminaries",
    "10": "overheads and profit", "13": "risks", "13.1": "design risks", "13.2": "construction risks",
    "13.3": "employer change risks"}
_lock = threading.Lock()


def unit(u: str | None) -> str:
    u = str(u or "").strip().lower()
    return UNITS.get(u, u)


def element_of(code: str | None) -> str:
    """'2.3.2.1' -> '2.3.2'; '2.3' -> '2.3' (group only); unknown -> 'other'."""
    if not code or not re.match(r"^\d+(\.\d+)*$", str(code)):
        return "other"
    return ".".join(str(code).split(".")[:3])


def items(union: list[dict]) -> dict[str, dict]:
    """One item per distinct (element, unit, text), carrying every line id and job."""
    out: dict[tuple, dict] = {}
    for ln in union:
        el = element_of(ln.get("code"))
        k = (el, unit(ln.get("unit")), " ".join(str(ln.get("text") or "").lower().split()))
        it = out.setdefault(k, {"element": el, "unit": k[1], "text": ln.get("text") or "", "uids": [], "jobs": [],
                                "firm": 0, "ours": 0})
        it["uids"].append(ln["uid"])
        it["jobs"] = sorted(set(it["jobs"]) | {ln["job"]})
        it["firm" if ln["side"] == "firm" else "ours"] += 1
        if ln["side"] == "firm" and counted(ln):
            it["counted"] = it.get("counted", 0) + 1
    keyed = sorted(out.values(), key=lambda it: (it["element"], it["text"].lower()))
    return {f"i{n}": it | {"id": f"i{n}"} for n, it in enumerate(keyed)}


def counted(ln: dict) -> bool:
    """A firm line the 95% share counts: not prelims, overheads or risks, not a provisional sum, option or running
    cost (kind-tags.json kinds `allowance`, `running`; words for options and sums)."""
    return (ln.get("kind") not in EXCLUDED_KINDS and not NO_NODES.match(str(ln.get("code") or ""))
            and not OPTION.search(ln.get("text") or ""))


def element_names() -> dict[str, str]:
    m = json.loads(MAP.read_text(encoding="utf-8"))
    out: dict[str, str] = {}
    for s in m["sections"].values():                  # the first name wins: the insulation section repeats codes
        for e in s["elements"]:
            out.setdefault(e["code"], e["name"])
    return out


class Builder:
    def __init__(self, out: Path, call, chunk: int):
        self.out, self.call, self.chunk = out, call, chunk
        self.prompt = PROMPT.read_text(encoding="utf-8")
        self.elements: dict[str, dict] = {}            # nrm -> {name, axes, nodes: [..]}
        self.placed: dict[str, str] = {}               # item id -> node id or '<group>.other'
        self.log: list[dict] = []
        self.base_ids: set[str] = set()                # nodes of a base dictionary (a second pass): always kept
        (out / "calls").mkdir(parents=True, exist_ok=True)

    # -- one model call, remembered by its prompt hash
    def ask(self, text: str) -> dict | None:
        h = hashlib.sha256(text.encode("utf-8")).hexdigest()[:20]
        f = self.out / "calls" / f"{h}.json"
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
        for _ in range(2):
            ans, cost, secs = self.call(text)
            obj = llm.first_json(ans)
            if isinstance(obj, dict) and isinstance(obj.get("assign"), dict):
                obj["_header"] = next((x for x in text.splitlines() if x.startswith("# ")), "")[:200]
                f.write_text(json.dumps(obj, indent=1), encoding="utf-8")
                return obj
        return None

    def _node_ok(self, n: dict, element: str, axes: list[str]) -> str | None:
        en = ENUMS
        if not isinstance(n, dict) or not re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", str(n.get("id") or "")):
            return f"bad id {n.get('id') if isinstance(n, dict) else n!r}"
        for f, e in (("unit", "units"), ("faces", "faces"), ("layer", "layers"), ("measured_at", "levels"),
                     ("line_at", "levels")):
            if n.get(f) not in en[e]:
                return f"{n['id']}: {f} {n.get(f)!r}"
        t = n.get("type")
        if not isinstance(t, dict) or set(t) != set(axes) or not all(isinstance(v, str) and v for v in t.values()):
            return f"{n['id']}: type {t!r} vs axes {axes}"
        for ax, e in (("location", "door_locations"), ("fire", "fire_ratings")):
            if ax in t and t[ax] not in (*en[e], "any", "unspecified"):
                return f"{n['id']}: {ax} {t[ax]!r}"
        if len(str(n.get("what") or "").split()) > 16 or not n.get("what"):
            return f"{n['id']}: what"
        return None

    def _merge_nodes(self, element: str, ans: dict, group_pass: str | None = None) -> None:
        """Take new nodes from an answer; old nodes are kept as they are."""
        with _lock:
            for n in ans.get("nodes") or []:
                el = str(n.get("element") or element) if group_pass else element
                if group_pass and not (el.startswith(group_pass + ".") and el.count(".") == 2):
                    self.log.append({"element": element, "refused_node": n.get("id"), "why": f"element {el}"})
                    continue
                e = self.elements.setdefault(el, {"name": None, "axes": None, "nodes": []})
                if e["axes"] is None:
                    e["axes"] = [a for a in (ans.get("axes") or []) if a in ENUMS["axes"]]
                    if group_pass and n.get("type"):
                        e["axes"] = [a for a in n["type"] if a in ENUMS["axes"]]
                if not e["name"]:
                    e["name"] = ans.get("element_name") if not group_pass else (n.get("element_name") or None)
                have = {x["id"] for el2 in self.elements.values() for x in el2["nodes"]}
                if n.get("id") in have:
                    continue
                bad = self._node_ok(n, el, e["axes"])
                if bad:
                    self.log.append({"element": el, "refused_node": n.get("id"), "why": bad})
                    continue
                e["nodes"].append({k: n[k] for k in ("id", "type", "layer", "unit", "faces", "measured_at",
                                                      "line_at", "what")})

    def _place(self, its: list[dict], ans: dict, scope: str) -> list[dict]:
        """Code checks each placement: the node exists in the scope (the line's element, or its group for a
        group-only line) and has the line's unit; else the line is refused."""
        with _lock:
            by_id = {n["id"]: (el, n) for el, e in self.elements.items() for n in e["nodes"]
                     if el == scope or (scope.count(".") < 2 and DI.group_of(el) == scope)}
        refused = []
        assign = ans.get("assign") or {}
        for k, it in enumerate(its):
            nid = str(assign.get(str(k)) or "other")
            if nid == "other" or nid.endswith(".other"):
                g = DI.group_of(it["element"]) if it["element"] != "other" else None
                if nid.endswith(".other") and nid[:-6] and (g is None or nid[:-6] == g):
                    self.placed[it["id"]] = nid
                else:
                    self.placed[it["id"]] = f"{g}.other" if g else "other"
                continue
            hit = by_id.get(nid)
            if not hit or hit[1]["unit"] != it["unit"]:
                refused.append(it)
                continue
            self.placed[it["id"]] = nid
        return refused

    def _text(self, header: str, nodes: list[dict], its: list[dict]) -> str:
        lines = "\n".join(f"{k}\t{'F' if it['firm'] else 'O'}\t{it['unit'] or '-'}\t{it['text'][:240]}"
                          for k, it in enumerate(its))
        return (f"{self.prompt}\n\n# {header}\n\nNodes it already has:\n```json\n{json.dumps(nodes, indent=0)}\n```\n\n"
                f"Lines (index, F or O, unit, text):\n{lines}\n")

    def run_element(self, element: str, its: list[dict], names: dict[str, str]) -> None:
        refused = []
        name = names.get(element) or "(no name yet: give one)"
        for s in range(0, len(its), self.chunk):
            batch = its[s:s + self.chunk]
            e = self.elements.get(element) or {"axes": None, "nodes": []}
            hdr = f"Element {element}, {name}. Axes so far: {e['axes'] if e['axes'] is not None else 'none chosen yet'}."
            ans = self.ask(self._text(hdr, e["nodes"], batch))
            if ans is None:
                refused += batch
                continue
            self._merge_nodes(element, ans)
            refused += self._place(batch, ans, element)
        if refused:                                    # once more, with the nodes now known
            e = self.elements.get(element) or {"axes": None, "nodes": []}
            hdr = (f"Element {element}, {name}. Axes: {e['axes']}. These lines were refused last time (a node of "
                   f"another unit, or no answer): place each on a node of ITS OWN unit, adding nodes where needed.")
            ans = self.ask(self._text(hdr, e["nodes"], refused))
            if ans:
                self._merge_nodes(element, ans)
                still = self._place(refused, ans, element)
            else:
                still = refused
            for it in still:
                g = DI.group_of(element)
                self.placed[it["id"]] = f"{g}.other" if g else "other"
                self.log.append({"element": element, "refused_line": it["id"], "why": "no node of its unit"})

    def run_group(self, group: str, its: list[dict]) -> None:
        nodes = [n | {"element": el} for el, e in sorted(self.elements.items()) if DI.group_of(el) == group
                 for n in e["nodes"]]
        for s in range(0, len(its), self.chunk):
            batch = its[s:s + self.chunk]
            hdr = (f"Group {group}, {GROUPS.get(group, '')}: these lines name the group only. Place each on any node of "
                   f"the group. A new node must also carry \"element\" (a three-level NRM 1 code of group {group}) "
                   f"and \"element_name\", and its type must use the axes of that element's other nodes.")
            ans = self.ask(self._text(hdr, nodes, batch))
            if ans is None:
                for it in batch:
                    self.placed[it["id"]] = f"{group}.other"
                continue
            self._merge_nodes(group, ans, group_pass=group)
            for it in self._place(batch, ans, group):
                self.placed[it["id"]] = f"{group}.other"
                self.log.append({"element": group, "refused_line": it["id"], "why": "group pass"})
            nodes = [n | {"element": el} for el, e in sorted(self.elements.items()) if DI.group_of(el) == group
                     for n in e["nodes"]]

    def run_other(self, its: list[dict]) -> None:
        allnodes = [{"id": n["id"], "unit": n["unit"], "what": n["what"]}
                    for _, e in sorted(self.elements.items()) for n in e["nodes"]]
        groups = sorted({DI.group_of(el) for el in self.elements} | set(GROUPS))
        for s in range(0, len(its), self.chunk):
            batch = its[s:s + self.chunk]
            hdr = ("These lines have no NRM 1 code. Place each on any node below (its own unit only), or on "
                   f"'<group>.other' for one of the groups {groups}, or on 'other'. Add NO new nodes: answer with "
                   "\"nodes\": [] and the \"assign\" map only.")
            ans = self.ask(self._text(hdr, allnodes, batch))
            if ans is None:
                for it in batch:
                    self.placed[it["id"]] = "other"
                continue
            by_id = {n["id"]: n for n in allnodes}
            for k, it in enumerate(batch):
                nid = str((ans.get("assign") or {}).get(str(k)) or "other")
                if nid in by_id and by_id[nid]["unit"] == it["unit"]:
                    self.placed[it["id"]] = nid
                elif nid.endswith(".other") and nid[:-6] in groups:
                    self.placed[it["id"]] = nid
                else:
                    self.placed[it["id"]] = "other"

    def run_rescue(self, its: list[dict], scope: str) -> None:
        """Counted firm lines left on other, once more (prompts/dict_rescue.v1.md): an existing node of their unit,
        or a new general node of their group (any group for lines with no code). Code checks as before."""
        if not its:
            return
        def in_scope(el: str) -> bool:
            return el.count(".") == 2 and not NO_NODES.match(el) and (scope == "other" or DI.group_of(el) == scope)
        with _lock:
            nodes = [n | {"element": el, "axes": e["axes"]} for el, e in sorted(self.elements.items()) if in_scope(el)
                     for n in e["nodes"]]
        if scope == "other":
            nodes = [{"id": n["id"], "element": n["element"], "axes": n["axes"], "unit": n["unit"], "what": n["what"]}
                     for n in nodes]
        hdr = (f"Group {scope}, {GROUPS.get(scope, 'lines with no NRM 1 code: any group 0 to 8')}. Existing nodes "
               f"(each with its element and that element's axes) are below.")
        text = (f"{RESCUE.read_text(encoding='utf-8')}\n\n# {hdr}\n\nNodes:\n```json\n{json.dumps(nodes, indent=0)}\n```\n\n"
                "Lines (index, element, unit, text):\n"
                + "\n".join(f"{k}\t{it['element'] if it['element'].count('.') == 2 else '-'}\t{it['unit'] or '-'}\t"
                            f"{it['text'][:240]}" for k, it in enumerate(its)) + "\n")
        ans = self.ask(text)
        if ans is None:
            return
        with _lock:
            for n in ans.get("nodes") or []:
                el = str(n.get("element") or "") if isinstance(n, dict) else ""
                if not in_scope(el):
                    self.log.append({"element": scope, "refused_node": n.get("id") if isinstance(n, dict) else n,
                                     "why": f"rescue: element {el}"})
                    continue
                e = self.elements.setdefault(el, {"name": n.get("element_name"), "axes": None, "nodes": []})
                if e["axes"] is None:
                    e["axes"] = [a for a in (n.get("type") or {}) if a in ENUMS["axes"]]
                if n.get("id") in {x["id"] for e2 in self.elements.values() for x in e2["nodes"]}:
                    continue
                bad = self._node_ok(n, el, e["axes"])
                if bad:
                    self.log.append({"element": el, "refused_node": n.get("id"), "why": "rescue: " + bad})
                    continue
                e["nodes"].append({k: n[k] for k in ("id", "type", "layer", "unit", "faces", "measured_at",
                                                      "line_at", "what")})
                self.log.append({"element": el, "rescue_node": n["id"]})
            by_id = {n["id"]: (el, n) for el, e in self.elements.items() if in_scope(el) for n in e["nodes"]}
        for k, it in enumerate(its):
            nid = str((ans.get("assign") or {}).get(str(k)) or "other")
            hit = by_id.get(nid)
            same_el = it["element"].count(".") < 2 or (hit and hit[0] == it["element"])
            if hit and hit[1]["unit"] == it["unit"] and same_el:
                self.placed[it["id"]] = nid
                self.log.append({"element": scope, "rescued_line": it["id"], "node": nid})


RESCUE = Path(__file__).with_name("prompts") / "dict_rescue.v1.md"
ENUMS: dict = {}


def enums() -> dict:
    """The fixed enums of levels.md (written once, here, into dictionary.v2.json; code reads them from there)."""
    return {
        "storeys": ["lg", "gf", "ff", "sf", "tf", "4f", "roof", "all"],
        "layers": ["board", "skim", "plaster", "paint", "tile", "screed", "insulation", "finish", "whole", "extra_over"],
        "units": ["m", "m2", "m3", "nr", "kg", "t", "week", "item"],
        "faces": ["ext_wall", "int_wall", "wall_lining", "wall_trim", "floor", "skirting", "ceiling", "ceiling_trim",
                  "roof", "roof_edge", "opening", "foundation", "slab", "none"],
        "keyset_outcomes": ["listed", "question", "not_on_job"],
        "type_status": ["confirmed", "to_confirm"],
        "house_outcomes": ["measured", "question"],
        "levels": ["room", "storey", "building", "job"],
        "schedule_kinds": ["door", "window", "finish", "build-up", "sanitary", "me_legend", "not_takeoff"],
        "type_sources": ["code", "schedule_column", "spec_item", "buildup_title", "legend", "detail_title",
                         "plan_label", "usual"],
        "axes": ["location", "fire", "material", "code"],
        "door_locations": ["flat_entrance", "communal", "room", "cupboard_or_store", "riser", "external"],
        "fire_ratings": ["none", "fd30", "fd60", "fd90"],
        "entry_flags": ["option", "provisional"],
        "kinds": ["measure", "house", "element"],
        "question_kinds": ["type", "locator", "count", "usual", "revision", "other"],
    }


ENUMS.update(enums())

SOURCES_MAP = {
    "about": "Schedule kind to the elements its rows type (the document-source mark, stages/6-score.md). Work "
             "sections and sheet kinds to elements: to build from the first key sets (parking lot).",
    "schedule_kinds": {"door": ["2.6.2", "2.8.1"], "window": ["2.6.1", "2.3.5"], "finish": ["3.1.1", "3.2.1", "3.3.1"],
                       "build-up": ["1.1.3", "2.2.1", "2.3.1", "2.3.2", "2.5.1", "2.7.1"], "sanitary": ["5.1.1"],
                       "me_legend": ["5.4.2", "5.6.1", "5.7.1", "5.8.1", "5.8.2", "5.8.3"], "not_takeoff": []},
}


def dictionary(b: Builder, names: dict[str, str]) -> dict:
    groups: dict[str, dict] = {}
    held = set(b.placed.values()) | b.base_ids            # bottom-up: a node no line sits on is dropped (base kept)
    for el in sorted(b.elements, key=lambda c: [int(x) for x in c.split(".")]):
        e = b.elements[el] | {"nodes": [n for n in b.elements[el]["nodes"] if n["id"] in held]}
        if not e["nodes"]:
            continue
        g = DI.group_of(el)
        grp = groups.setdefault(g, {"nrm": g, "name": GROUPS.get(g, g), "other": f"{g}.other", "elements": []})
        types = []
        for n in e["nodes"]:
            if n["type"] not in types:
                types.append(n["type"])
        grp["elements"].append({"nrm": el, "name": names.get(el) or e["name"] or el, "axes": e["axes"] or [],
                                "types": types, "nodes": e["nodes"]})
    used = {p[:-6] for p in b.placed.values() if p.endswith(".other") and p != "other"}
    for g in used - set(groups):
        groups[g] = {"nrm": g, "name": GROUPS.get(g, g), "other": f"{g}.other", "elements": []}
    return {
        "schema": "dictionary.v2",
        "about": "What a take-off measures, as one tree: NRM 1 group > element > node (element > type > layer, one "
                 "unit). Built bottom-up from the lines of 8 work jobs, the firm's and ours, deduped by meaning: Claude "
                 "proposed nodes and placements (extract/prompts/dict_build.v1.md), code checked every merge "
                 "(extract/dictionary.py). Our own words; NRM 1 cited by section number only. Work no node holds sits "
                 "on '<group>.other'. ADR 0057, architecture/design/dictionary/.",
        "enums": ENUMS,
        "groups": sorted(groups.values(), key=lambda g: [int(x) for x in g["nrm"].split(".")]),
        "usual": {"about": "Usual lists per building use: a proposal only (open question 12); none counts toward any "
                           "bar until built from more than the work set.", "lists": []},
        "sources_map": SOURCES_MAP,
    }


def coverage(union: list[dict], its: dict[str, dict], placed: dict[str, str]) -> dict:
    by_uid = {u: iid for iid, it in its.items() for u in it["uids"]}
    out = {}
    for job in sorted({ln["job"] for ln in union if ln["side"] == "firm"}):
        firm = [ln for ln in union if ln["job"] == job and ln["side"] == "firm"]
        cnt = [ln for ln in firm if counted(ln)]
        on = [ln for ln in cnt if not placed[by_uid[ln["uid"]]].endswith("other")]
        all_on = [ln for ln in firm if not placed[by_uid[ln["uid"]]].endswith("other")]
        out[job] = {"firm_lines": len(firm), "counted": len(cnt), "on_a_node": len(on),
                    "share": round(len(on) / len(cnt), 3) if cnt else None,
                    "all_lines_on_a_node": len(all_on), "share_all": round(len(all_on) / len(firm), 3)}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--union", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--chunk", type=int, default=150)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--write", action="store_true", help="write plugin/.../dictionary.v2.json when every check passes")
    ap.add_argument("--base", type=Path, help="second pass: start from this dictionary's nodes (build.md, second firm)")
    ap.add_argument("--leak-union", type=Path, nargs="*", default=[], help="more unions whose firm words the leak check reads")
    ap.add_argument("--version", default=None, help="version field of the written dictionary (second pass: 2.2)")
    a = ap.parse_args(argv)
    union = json.loads(a.union.read_text(encoding="utf-8"))
    its = items(union)
    names = element_names()
    b = Builder(a.out, llm.claude_call(a.model, 3.0, 900), a.chunk)
    if a.base:                                            # second pass: the base's nodes are the nodes it already has
        base = DI.load(a.base)
        for g in base["groups"]:
            for e in g["elements"]:
                b.elements[e["nrm"]] = {"name": e["name"], "axes": list(e["axes"]),
                                        "nodes": [{k: n[k] for k in ("id", "type", "layer", "unit", "faces",
                                                                     "measured_at", "line_at", "what")}
                                                  for n in e["nodes"]]}
                names.setdefault(e["nrm"], e["name"])
        b.base_ids = {n["id"] for n in DI.nodes(base)}
    buckets: dict[str, list[dict]] = defaultdict(list)
    for it in its.values():
        buckets[it["element"]].append(it)
    for el, lst in buckets.items():                      # no model: preliminaries, overheads, risks
        if el != "other" and NO_NODES.match(el):
            for it in lst:
                b.placed[it["id"]] = f"{DI.group_of(el)}.other"
    elems = [el for el in buckets if el != "other" and not NO_NODES.match(el) and el.count(".") == 2]
    grps = [el for el in buckets if el != "other" and not NO_NODES.match(el) and el.count(".") < 2]
    print(f"{len(its)} items; {len(elems)} elements, {len(grps)} group buckets, {len(buckets.get('other', []))} other",
          flush=True)
    with ThreadPoolExecutor(a.workers) as ex:
        for f in [ex.submit(b.run_element, el, buckets[el], names) for el in sorted(elems, key=lambda e: -len(buckets[e]))]:
            f.result()
    print("elements done", flush=True)
    with ThreadPoolExecutor(a.workers) as ex:
        for f in [ex.submit(b.run_group, g, buckets[g]) for g in grps]:
            f.result()
    print("groups done", flush=True)
    b.run_other(buckets.get("other", []))
    lost: dict[str, list[dict]] = defaultdict(list)       # counted firm lines still on other: one rescue pass
    for iid, nid in sorted(b.placed.items(), key=lambda kv: int(kv[0][1:])):   # item order, not thread order
        it = its[iid]
        if it.get("counted") and nid.endswith("other"):
            lost[DI.group_of(it["element"]) or "other"].append(it)
    print(f"rescue: {sum(len(v) for v in lost.values())} firm lines in {len(lost)} groups", flush=True)
    for g in sorted(lost, key=lambda g: (g == "other", [int(x) for x in g.split(".")] if g != "other" else [])):
        b.run_rescue(lost[g], g)                          # in a fixed order: a rerun from the memo is the same file
    dic = dictionary(b, names)
    if a.base:                                            # general nodes for any element the pass added (v2.1 rule)
        from extract import dictgeneral as G
        dic, _ = G.add_general(dic, a.version or "2.2")
        dic["about"] += (f" v{dic['version']}: a second pass from v{DI.load(a.base).get('version', '2')} on more lines "
                         "(the second firm's jobs, ADR 0051): the same prompts and checks; earlier nodes kept as they were.")
    problems = DI.check_schema(dic)
    lines = {iid: {"code": it["element"] if it["element"] != "other" else None, "unit": it["unit"]}
             for iid, it in its.items()}
    problems += DI.check_merges(dic, b.placed, lines)
    more = [ln for u in a.leak_union for ln in json.loads(u.read_text(encoding="utf-8"))]
    leak = DI.check_text_leak(dic, [ln["text"] for ln in union + more if ln["side"] == "firm"])
    cov = coverage(union, its, b.placed)
    log = defaultdict(lambda: {"items": 0, "lines": 0, "firm": 0, "ours": 0, "jobs": set(), "texts": []})
    for iid, nid in b.placed.items():
        it = its[iid]
        r = log[nid]
        r["items"] += 1
        r["lines"] += len(it["uids"])
        r["firm"] += it["firm"]
        r["ours"] += it["ours"]
        r["jobs"] |= set(it["jobs"])
        r["texts"].append(f"[{','.join(it['jobs'])}] {it['unit']} {it['text'][:160]}")
    merge_log = {k: v | {"jobs": sorted(v["jobs"])} for k, v in sorted(log.items(), key=lambda kv: -kv[1]["items"])}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "items.json").write_text(json.dumps(its, indent=0), encoding="utf-8")
    (a.out / "placements.json").write_text(json.dumps(b.placed, indent=0), encoding="utf-8")
    (a.out / "merge-log.json").write_text(json.dumps(merge_log, indent=1), encoding="utf-8")
    (a.out / "build-log.json").write_text(json.dumps(b.log, indent=1), encoding="utf-8")
    (a.out / "coverage.json").write_text(json.dumps(cov, indent=1), encoding="utf-8")
    (a.out / "dictionary.v2.json").write_text(json.dumps(dic, indent=1), encoding="utf-8")
    (a.out / "problems.json").write_text(json.dumps({"checks": problems, "leak": leak}, indent=1), encoding="utf-8")
    n = DI.nodes(dic)
    print(f"nodes {len(n)}; by group {dict(Counter(x['group'] for x in n))}")
    print(f"checks {len(problems)}; text leak {len(leak)}")
    print(json.dumps(cov, indent=1))
    if a.write and not problems and not leak:
        DI.DICTIONARY.write_text(json.dumps(dic, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {DI.DICTIONARY}")
    return 0 if not problems and not leak else 1


if __name__ == "__main__":
    sys.exit(main())
