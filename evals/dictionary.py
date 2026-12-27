"""Dictionary v2 checks (W1.34): the node names the expected set and the node judge use (ADR 0085, 0056;
architecture/design/golden-set.md). Plain code, no model.

```
dictionary.v2.json ──► check_schema      enums, groups, elements, axes, nodes, one `<group>.other` per group
union + placements ──► check_merges      every line on a node shares the node's element (or group) and unit
firm lines        ───► check_text_leak   no word of a node's words is a firm word, unless it is a common word
node id           ───► general_node      its item is its element's whole item, of no stated kind (W1.82)
```

The union of lines, the placements and the merge log stay on the laptop; only the dictionary and the common-word
list are in git.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

METHOD = Path(__file__).resolve().parents[1] / "method"
DICTIONARY = METHOD / "dictionary.v2.json"
COMMON = METHOD / "common-words.v1.json"
CODE = re.compile(r"^\d+(\.\d+){0,2}$")
WORD = re.compile(r"[a-z][a-z0-9]*")
UNIT_TAIL = re.compile(r"_(nr|m|m2|m3|item|t|kg)$")      # a node id's unit tail: 'roof_struct.general_m2'
UNKNOWN = ("general", "unspecified", "not_stated", "unstated")  # a node whose item is its element's, kind not known
GENERIC = {"general", "unspecified", "not", "stated", "unstated", "finish"}   # stem words of a general node (W1.82)
ENUMS = ("storeys", "layers", "units", "faces", "keyset_outcomes", "type_status", "house_outcomes", "levels",
         "schedule_kinds", "type_sources", "axes", "entry_flags", "kinds", "question_kinds")


def load(path: Path | None = None) -> dict:
    return json.loads((path or DICTIONARY).read_text(encoding="utf-8"))


def as_of(dic: dict, version: str) -> dict:
    """The item list as it stood at `version`: nodes marked `since` a later version are left out (W1.204). A record
    made with an older list (a prompt-bench record) replays against exactly the nodes it saw."""
    def key(v: str) -> tuple:
        return tuple(int(x) for x in str(v).split("."))
    groups = [g | {"elements": [e | {"nodes": [n for n in e["nodes"] if key(n.get("since", "0")) <= key(version)]}
                                for e in g["elements"]]} for g in dic["groups"]]
    return dic | {"groups": groups, "version": version}


def common_words(path: Path | None = None) -> set[str]:
    return set(json.loads((path or COMMON).read_text(encoding="utf-8"))["words"])


def group_of(code: str | None) -> str | None:
    """'2.3.2' -> '2.3'; '9' -> '9'; None when it is no NRM 1 code."""
    if not code or not CODE.match(str(code)):
        return None
    return ".".join(str(code).split(".")[:2])


def general_node(node: str | None) -> bool:
    """Is the node's item its element's whole item, of no stated kind (W1.82)? Its stem is only GENERIC words:
    floor_finish.unspecified_finish, roof_struct.general_m2. Not roof_cover.insulation_unstated (insulation) nor
    floor_finish.unspecified_skirting_m (skirting)."""
    last = str(node or "").strip().rsplit(".", 1)[-1]
    stem = UNIT_TAIL.sub("", last)
    unknown = any(last.startswith(u) or f"_{u}" in last for u in UNKNOWN)
    return bool(stem) and unknown and not set(stem.split("_")) - GENERIC


def nodes(dic: dict) -> list[dict]:
    """Every node, flat, with its group and element."""
    return [n | {"group": g["nrm"], "element": e["nrm"]} for g in dic["groups"] for e in g["elements"] for n in e["nodes"]]


def ids(dic: dict) -> set[str]:
    """Every id a line may be placed on: the nodes and each group's `other`."""
    return {n["id"] for n in nodes(dic)} | {g["other"] for g in dic["groups"]}


def check_schema(dic: dict) -> list[str]:
    out = []
    if dic.get("schema") != "dictionary.v2":
        out.append(f"schema {dic.get('schema')!r}")
    en = dic.get("enums") or {}
    out += [f"enum {k} missing" for k in ENUMS if not en.get(k)]
    if out:
        return out
    seen = set()
    for g in dic["groups"]:
        if not CODE.match(g["nrm"]) or g.get("other") != f"{g['nrm']}.other":
            out.append(f"group {g['nrm']}: bad code or other id")
        for e in g["elements"]:
            if group_of(e["nrm"]) != g["nrm"] or not e.get("name"):
                out.append(f"element {e['nrm']} not in group {g['nrm']} or has no name")
            axes = e.get("axes") or []
            if not set(axes) <= set(en["axes"]):
                out.append(f"element {e['nrm']}: axes {axes}")
            types = set()
            for n in e["nodes"]:
                i = n.get("id", "?")
                if i in seen:
                    out.append(f"node {i}: id used twice")
                seen.add(i)
                for f, enum in (("unit", "units"), ("faces", "faces"), ("layer", "layers"), ("measured_at", "levels"),
                                ("line_at", "levels")):
                    if n.get(f) not in en[enum]:
                        out.append(f"node {i}: {f} {n.get(f)!r} not one of {enum}")
                t = n.get("type")
                if not isinstance(t, dict) or set(t) != set(axes) or not all(isinstance(v, str) and v for v in t.values()):
                    out.append(f"node {i}: type {t!r} does not give every axis {axes}")
                if not n.get("what") or len(str(n["what"]).split()) > 16:
                    out.append(f"node {i}: what missing or over 16 words")
                else:
                    for ax, enum in (("location", "door_locations"), ("fire", "fire_ratings")):
                        if ax in t and t[ax] not in (*en.get(enum, ()), "any", "unspecified"):
                            out.append(f"node {i}: {ax} {t[ax]!r} not one of {enum}, any or unspecified")
                types.add(json.dumps(t, sort_keys=True))
            if types != {json.dumps(t, sort_keys=True) for t in e.get("types") or []}:
                out.append(f"element {e['nrm']}: types list is not the node types")
    live = {n["id"] for g in dic["groups"] for e in g["elements"] for n in e["nodes"]}
    out += [f"merged alias {k} is also a live node" for k in dic.get("merged") or {} if k in live]
    return out + check_marks(dic)


def check_marks(dic: dict) -> list[str]:
    """W1.99 (ADR 0088): `twin_of` names the one node kept for the item (a node, not itself a twin); `split_kinds`
    lists the kinds of a point node: nodes of its element and unit, none of them a twin or a point node."""
    by = {n["id"]: n for n in nodes(dic)}
    out = []
    for i, n in by.items():
        t = n.get("twin_of")
        if t is not None and (t not in by or t == i or by[t].get("twin_of")):
            out.append(f"node {i}: twin_of {t!r} is not a kept node")
        ks = n.get("split_kinds")
        if ks is None:
            continue
        if t is not None or not isinstance(ks, list) or not ks:
            out.append(f"node {i}: split_kinds must be a list of kinds, on a node that is no twin")
            continue
        for k in ks:
            m = by.get(k)
            if m is None or m.get("element") != n["element"] or m.get("unit") != n["unit"] \
                    or m.get("twin_of") or m.get("split_kinds"):
                out.append(f"node {i}: split kind {k!r} is not a node of its element and unit (nor a twin or point)")
    return out


def twin_of(node: dict | None) -> str | None:
    """The node kept for this node's item, when it is a twin (W1.99, ADR 0088)."""
    return (node or {}).get("twin_of")


def split_kinds(node: dict | None) -> list[str]:
    """The kinds of a point node (lighting points: pendant, downlight ...); [] for any other node."""
    return list((node or {}).get("split_kinds") or [])


def check_merges(dic: dict, placed: dict[str, str], lines: dict[str, dict]) -> list[str]:
    """`placed`: line id -> node id or '<group>.other'. A line on a node must share its unit and its element (or, for a
    line coded to the group only, its group); a line on `other` must be of that group (or have no group)."""
    by_id = {n["id"]: n for n in nodes(dic)}
    others = {g["other"]: g["nrm"] for g in dic["groups"]}
    out = []
    for lid, nid in placed.items():
        ln = lines[lid]
        code = ln.get("code")
        if nid == "other":                             # a line with no NRM 1 code and no group of its own
            if group_of(code):
                out.append(f"{lid}: code {code} on plain other")
            continue
        if nid in others:
            if group_of(code) and group_of(code) != others[nid]:
                out.append(f"{lid}: code {code} on {nid}")
            continue
        n = by_id.get(nid)
        if n is None:
            out.append(f"{lid}: {nid!r} is no node")
            continue
        if ln.get("unit") != n["unit"]:
            out.append(f"{lid}: unit {ln.get('unit')!r} on {nid} ({n['unit']})")
        if group_of(code) and code != (n["element"] if str(code).count(".") == 2 else n["group"]):
            out.append(f"{lid}: code {code} on {nid} ({n['element']})")
    return out


def node_words(dic: dict) -> dict[str, set[str]]:
    """Every word we wrote: element names, node ids, type values and `what`, by where it stands."""
    out: dict[str, set[str]] = {}
    for g in dic["groups"]:
        out.setdefault(f"group {g['nrm']}", set()).update(WORD.findall(g["name"].lower()))
        for e in g["elements"]:
            out.setdefault(f"element {e['nrm']}", set()).update(WORD.findall(e["name"].lower()))
            for n in e["nodes"]:
                text = " ".join([n["id"].replace("_", " ").replace(".", " "), n["what"], *n["type"].values()])
                out.setdefault(n["id"], set()).update(WORD.findall(text.lower().replace("_", " ")))
    return out


def check_text_leak(dic: dict, firm_texts: list[str], common: set[str] | None = None) -> list[str]:
    """A word of ours that appears in the firm lines and is not a common building word fails (build.md step 4)."""
    common = common_words() if common is None else common
    firm = set()
    for t in firm_texts:
        firm.update(WORD.findall(str(t).lower()))
    return [f"{where}: {w!r}" for where, ws in node_words(dic).items() for w in sorted(ws)
            if w in firm and w not in common]
