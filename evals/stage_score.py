"""The stage score (W1.72, ADR 0084): each stage of a run against the drawings-only firm lines. Plain code, no model.

The ruler for every fix after W1.72. Deterministic: the same files give byte-identical output. It reads the frozen
inventory, the house and the saved pair-judge matches; it never re-judges and adds no judge rule.

```
golden (drawings-only set, ADR 0073)  ─► firm lines: measured, a unit other than item, a quantity (judge_flow.base_of)
RUN/F-0xx/plain/keyset.json   ─► inventory  per firm line: covered | another_unit | missing | no_code
                                            (a listed entry of the line's NRM element, x.y, whose item the firm text
                                            names (item_named, W1.79); in the firm unit or one of its `also` units)
RUN/F-0xx/plain/house.json    ─► house      per NRM element (x.y), firm unit and node family: our house total vs
                                            the firm total of its lines, in the ADR 0074 bands; no line pairing;
                                            a layer never summed with its whole (W1.79)
RUN/F-0xx/plain/judge-flow.json ─► draft    the pair judge, count once: per firm line its band (judge_flow.bands);
                                            --pull: with the judge's code pull (Florin decides the frozen ruler)
   ─► stage-score.json + stage-score.md (default: in RUN)
--a RUN --b RUN ─► every firm line and element row that moved, stage by stage, better or worse
```

House family (the "type" of an element row): our quantities are split by their node's item family
(judge_flow.family). A firm line goes to the one family of ours in its element and unit whose item its text names
(item_named); when it names a whole and a layer of it, the whole. A line naming none or two wholes, and a whole family
no firm line names, go to the element's rest row ("*"). A layer (layer_of: the dictionary's `layer` ranks below the
cell's best, or its stem is a part of another node's stem there) keeps its own row, never the rest row. So every firm
line and every quantity of ours sits in exactly one row. Totals are plain sums on both sides alike (no count once:
house quantities carry no faces tags).

    python -m evals.stage_score --golden DRAWN_SET --run RUN --job F-007 [--job F-012] [--out DIR] [--pull]
    python -m evals.stage_score --golden DRAWN_SET --a RUN --b RUN --job F-007 [--job F-012] [--out DIR] [--pull]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from evals import drawn_set as DS
from evals import judge as J
from evals import judge_flow as F
from evals import judge_nrm as N
from evals import kinds as K
from extract import dictionary as DI

OUT_JSON, OUT_MD = "stage-score.json", "stage-score.md"
SCHEMA = "stage-score.v1"
INV = ("covered", "another_unit", "missing", "no_code")          # best first
INV_WORDS = {"covered": "covered", "another_unit": "another unit", "missing": "missing", "no_code": "no NRM code"}
RANK = {b: i for i, b in enumerate(F.BANDS)} | {b: i for i, b in enumerate(INV)}
REST = "*"                                                       # the element's rest row (house)
STAGES = ("inventory", "house", "draft")


class StageError(ValueError):
    """The inputs cannot be scored; the message says why."""


def _sha(p: Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.exists() else None


def _read(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _round(x: float) -> float:
    return round(float(x), 3)


# ---------------------------------------------------------------------------------------------------------- inputs
def node_table(dic: dict | None = None) -> dict[str, dict]:
    """{node id: node with its element (x.y.z) and the element's name} from the data dictionary; merged ids follow
    their merge."""
    dic = dic or DI.load()
    names = {e["nrm"]: e.get("name") or "" for g in dic["groups"] for e in g["elements"]}
    out = {n["id"]: n | {"element_name": names.get(n["element"], "")} for n in DI.nodes(dic)}
    out |= {a: out[t] for a, t in (dic.get("merged") or {}).items() if t in out}
    return out


def firm_base(golden: Path, job: str) -> list[dict]:
    """The counted firm lines of the drawings-only set, each with its cached NRM 1 code. Refuses any other set."""
    try:
        DS.require(golden, job)
    except DS.NotDrawnSet as e:
        raise StageError(str(e)) from e
    firm = J.firm_lines(golden, job)
    gd = golden / job
    tags = _read(gd / "nrm-tags.json") or {}
    kinds = _read(gd / K.FILE)
    if kinds is None:
        raise StageError(f"{job}: no {K.FILE} in the golden set; the judge tags the kinds (python -m evals.judge_flow)")
    for ln in firm:
        ln["code"] = tags.get(N._key(ln))
    return F.base_of(firm, kinds)


def _item(code: str | None) -> list[str]:
    m = N.CODE_RE.match(code or "")
    return m.group(1).split(".")[:3] if m else []


# ------------------------------------------------------------------------------------------------------- item test
# The judge's item test (judge_flow.names_item: item words, WORD_ALIAS, COMPOSITE_WORDS), read on word parts (W1.79).
# Our own words, no firm text; a new row needs a tech golden case (tests/test_tech_golden_w179.py, _w182.py).
COMPOUND_TAILS = ("works", "work")             # 'brickwork' is brick, 'blockwork' block; never 'bathroom', 'plasterboard'
ITEM_ALIAS = {"basin": {"whb", "washbasin", "handbasin"},       # a firm's word for an item word; a phrase is matched
              "batten": {"strip light", "fluorescent"},          # on the words and their forms (W1.85). The element
              "wc": {"toilet"},                                  # still has to match: roof battens are 2.3, not 5.8
              "ufh": {"underfloor heating", "underfloor"},
              "paint": {"coat", "decoration"},                   # 'two coats emulsion' is the paint
              "decoration": {"coat", "paint"},
              "trim": {"architrave"},
              "railing": {"iron fencing", "iron fence", "iron railing"},
              "installation": {"water point"},                   # cold water: the points are the installation
              "distribution": {"water point"},                   # hot water: the same
              "fd30": {"fire rated", "fire door", "fr"},          # 'FR door': whole token only (W1.85)
              "plywood": {"ply"}}                                # 'subfloor ply' (W1.85)
ITEM_TAILS = ("stone",)                        # 'sandstone' is stone; a tail word that is an item word of its own
ING_KEEP = {"roofing", "flooring", "lighting"}           # ('padstone') or an -ing noun of the trade stays whole (W1.82)
KIND_LAYERS = {"finish": {"finish", "tile"}}    # a general node's kinds (W1.85): a floor tile is a floor finish
ROOM_PHRASE = re.compile(r"\b[a-z]+[\s-]+rooms?\b")              # 'bath room', 'plant room': a room, not an item
UNKNOWN = ("general", "unspecified", "not_stated", "unstated")  # a node whose item is its element's, kind not known
GENERIC = {"general", "unspecified", "not", "stated", "unstated", "finish"}   # stem words of a general node (W1.82)
STOP = {"and", "the", "to", "of", "for", "with", "above", "below", "ground", "standard"}
SHORT_MIN = 2                                  # a node whose whole stem is this short is named by it ('wc', W1.82)
DOTTED = re.compile(r"\b(?:[a-z]\.){1,3}[a-z]\b\.?")              # 'w.c.' is 'wc'
# Place words (W1.82): what follows one of these says where the item is, not what it is ('flashing to glazed roof').
PLACE = re.compile(r"\b(?:to|at|around|abutting|against|over|under|beneath|below|above|beside|adjacent|into|in|on)\b")


_WHOLE: set[str] = set()
_VOCAB: set[str] = set()


def _vocab() -> set[str]:
    """Words a split compound may join into (W1.85): the dictionary's item words and every alias word."""
    if not _VOCAB:
        _VOCAB.update(_whole_words())
        for al in (*ITEM_ALIAS.values(), *F.WORD_ALIAS.values()):
            _VOCAB.update(w for a in al for w in a.split())
    return _VOCAB


def _seq(text: str) -> list[list[str]]:
    """The text's words in order, and when two neighbours join into a word of _vocab ('under floor': underfloor),
    the same words with them joined (W1.85). The parts are kept: the joined word is added, never a replacement."""
    t = DOTTED.sub(lambda m: m.group(0).replace(".", ""), str(text or "").lower())
    ws = re.findall(r"[a-z0-9]+", ROOM_PHRASE.sub(" ", re.sub(r"[-/]", " ", t)))
    out, joined, i, hit = [ws], [], 0, False
    voc = _vocab()
    while i < len(ws):
        if i + 1 < len(ws) and ws[i] + ws[i + 1] in voc:
            joined.append(ws[i] + ws[i + 1])
            i, hit = i + 2, True
        else:
            joined.append(ws[i])
            i += 1
    return out + [joined] if hit else out


def _forms(w: str) -> set[str]:
    """A word and its plain forms, for a phrase alias (W1.85): plural 's', 'ies', 'es', '-ing' ('lighting': light).
    Inside a phrase no word stays whole: 'strip lighting' is a strip light."""
    out = {w}
    if w.endswith("ies") and len(w) > 4:
        out.add(w[:-3] + "y")
    if w.endswith("s") and len(w) > F.WORD_MIN:
        out.add(w[:-1])
    if w.endswith("ing") and len(w) - 3 >= F.WORD_MIN:
        out.add(w[:-3])
    return out


def _phrase_in(phrase: str, text: str) -> bool:
    """Every word of the phrase, in order, as a run of the text's words or their forms (W1.85)."""
    ps = phrase.split()
    for ws in _seq(text):
        for i in range(len(ws) - len(ps) + 1):
            if all(p in _forms(ws[i + j]) for j, p in enumerate(ps)):
                return True
    return False


def _whole_words() -> set[str]:
    """Words that stay whole (W1.82): every item word of the dictionary, and ING_KEEP."""
    if not _WHOLE:
        nodes = node_table()
        _WHOLE.update(*(F.item_words(k) for k in nodes))
        _WHOLE.update(ING_KEEP)
    return _WHOLE


def _tokens(text: str | None) -> set[str]:
    """The text's words and their forms: a plural 's' or 'ies' ('gullies': gully), an '-ing' verb ('trenching':
    trench, never a word that stays whole: 'heating', 'lighting', 'roofing'), a compound's head ('brickwork': brick)
    or its item tail ('sandstone': stone, never 'padstone')."""
    t = DOTTED.sub(lambda m: m.group(0).replace(".", ""), str(text or "").lower())
    t = ROOM_PHRASE.sub(" ", t)
    toks = set(re.findall(r"[a-z0-9]+", t))
    toks |= {w for ws in _seq(text or "")[1:] for w in ws}          # a split compound, joined (W1.85)
    whole = _whole_words()
    toks |= {x[:-3] + "y" for x in toks if len(x) > F.WORD_MIN + 1 and x.endswith("ies")}
    toks |= {x[:-3] for x in toks if x.endswith("ing") and len(x) - 3 >= F.WORD_MIN and x not in whole}
    toks |= {tail for x in toks for tail in ITEM_TAILS if x.endswith(tail) and x != tail and x not in whole}
    toks |= {x[:-1] for x in toks if len(x) > F.WORD_MIN and x.endswith("s")}
    toks |= {x[:-len(tail)] for x in toks for tail in COMPOUND_TAILS
             if x.endswith(tail) and len(x) - len(tail) >= F.WORD_MIN}
    return toks


def unknown_item(node: str | None) -> bool:
    """A general or unspecified node: it holds its element's item, of a kind the drawings did not state."""
    stem = str(node or "").rsplit(".", 1)[-1]
    return any(stem.startswith(u) or f"_{u}" in stem for u in UNKNOWN)


def general_node(node: str | None) -> bool:
    """Is the node's item its element's whole item, of no stated kind (W1.82)? Its stem is only GENERIC words:
    floor_finish.unspecified_finish, roof_struct.general_m2. Not roof_cover.insulation_unstated (insulation) nor
    floor_finish.unspecified_skirting_m (skirting)."""
    stem = _stem(node)
    return bool(stem) and unknown_item(node) and not set(stem.split("_")) - GENERIC


def _words(node: str | None) -> set[str]:
    """The node's item words: judge_flow.item_words, and a whole stem of SHORT_MIN letters ('sanitary.wc_nr')."""
    stem = _stem(node)
    short = {stem} if SHORT_MIN <= len(stem) < F.WORD_MIN and stem.isalpha() else set()
    return F.item_words(node) | short


def _word_named(w: str, toks: set[str], text: str) -> bool:
    """One item word named: itself or its alias as a word of the text, or an alias phrase on the text's words and
    their forms (_phrase_in, W1.85); a short word by its plural."""
    al = {w} | F.WORD_ALIAS.get(w, set()) | ITEM_ALIAS.get(w, set())
    if {a for a in al if " " not in a} & toks or any(_phrase_in(a, text) for a in al if " " in a):
        return True
    return len(w) < F.WORD_MIN and f"{w}s" in toks


def _names(node: str | None, toks: set[str], text: str) -> bool:
    """The node's item named directly: an item word, its alias (a word or a phrase of the text), a short word or its
    plural, a composite part."""
    if any(_word_named(w, toks, text) for w in _words(node)):
        return True
    return bool(F.COMPOSITE_WORDS.get(str(node).strip(), set()) & toks)


_BY_ELEMENT: dict[int, dict[str, list[tuple[str, str]]]] = {}


def _element_nodes(nodes: dict[str, dict]) -> dict[str, list[tuple[str, str]]]:
    """{x.y: [(node, x.y.z)]} of the dictionary, cached per node table."""
    key = id(nodes)
    if key not in _BY_ELEMENT:
        out: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for nid, n in nodes.items():
            el = F.element_code(n.get("element"))
            if el:
                out[el].append((nid, ".".join(str(n.get("element")).split(".")[:3])))
        _BY_ELEMENT.clear()
        _BY_ELEMENT[key] = dict(out)
    return _BY_ELEMENT[key]


def _sub(node: str | None, nodes: dict[str, dict]) -> str:
    return ".".join(str((nodes.get(node) or {}).get("element") or "").split(".")[:3])


def item_named(node: str | None, text: str | None, nodes: dict[str, dict], code: str | None = None) -> bool:
    """Does this firm text name the node's item (W1.79, W1.82)? judge_flow's item test on word parts: an item word (or
    its WORD_ALIAS or ITEM_ALIAS) is a word of the text or the head of a compound ('Facing brickwork' names
    ext_wall.brick), a composite node by its parts, a two-letter stem by itself ('WC', 'W.C.'); a room phrase ('bath
    room') names no item. A general or unspecified node is also named by its element's own words ('Ceilings' names
    ceiling.unspecified_finish). The item word decides (W1.82): the words after a place word ('to', 'at', 'abutting')
    name the node only when the words before it name no item of the line's element (x.y, from `code`) in the
    dictionary, or one in the node's own sub-element (x.y.z). 'Flashing to glazed roof' names no rooflight and no
    roof structure; 'Plasterboard and skim to ceilings' still names the ceiling finish. No node: never. Plain word
    match, no model; in doubt, not named."""
    if not node:
        return False
    low = str(text or "").lower()
    m = PLACE.search(low)
    el = F.element_code(code)
    if m and el:
        head_t = _tokens(low[:m.start()])
        head = {s for nid, s in _element_nodes(nodes).get(el, []) if _names(nid, head_t, low[:m.start()])}
        if head and _sub(node, nodes) not in head:
            low = low[:m.start()]                            # the place says where, not what
    toks = _tokens(low)
    if _names(node, toks, low):
        return True
    if general_node(node):
        n = nodes.get(node) or {}
        words = _tokens(n.get("element_name")) - STOP
        return bool({w for w in words if len(w) >= F.WORD_MIN} & toks)
    return False


def names_other(general: str | None, text: str | None, nodes: dict[str, dict], code: str | None = None) -> bool:
    """Does this text name another item or layer of the general node's element (W1.85)? The words of the element's
    nodes (x.y) other than the general node's own (its item words, its element's name) are split in two: kinds, the
    words of a node in its sub-element, unit and layer (KIND_LAYERS: a floor finish's kinds are finishes and tiles:
    carpet, vinyl, decking), and others (skirting, paint and its alias decoration, plywood and its alias ply, screed).
    A text naming an other word, not a kind word, names another item; read on the words before a place word ('Carpet
    to stairs and steps' names carpet). The general fallback refuses such a line: the general node holds its element's
    item of no stated kind, not every line of the element. Plain word match, no model."""
    g = nodes.get(general) or {}
    el = F.element_code(g.get("element") or code)
    if not el:
        return False
    own = _words(general) | {w for w in _tokens(g.get("element_name")) - STOP if len(w) >= F.WORD_MIN}
    kinds_of = KIND_LAYERS.get(g.get("layer") or "whole", {g.get("layer") or "whole"})
    kind, other = set(), set()
    for nid, sub in _element_nodes(nodes).get(el, []):
        if nid == general or general_node(nid):
            continue
        n = nodes.get(nid) or {}
        ws = _words(nid) - own
        if sub == _sub(general, nodes) and n.get("unit") == g.get("unit") and (n.get("layer") or "whole") in kinds_of:
            kind |= ws
        else:
            other |= ws
    low = str(text or "").lower()
    m = PLACE.search(low)
    if m and m.start() > 0:
        low = low[:m.start()]
    toks = _tokens(low)
    return any(_word_named(w, toks, low) for w in sorted(other - kind))


# ------------------------------------------------------------------------------------------------------- inventory
def inventory(firm: list[dict], ks: dict, nodes: dict[str, dict]) -> dict:
    """Per firm line: covered (a listed entry of the same item in the firm unit, or an `also` unit), another_unit
    (the item is listed, not in the firm unit), missing (not listed), no_code (the line has no NRM code).
    The same item (W1.79): the entry's node sits in the line's NRM element (x.y) and the firm text names its item
    (item_named). Code and unit alone joined a DPC to a strip foundation. A third level that differs (firm 3.3.2,
    ours 3.3.1) alone is not another item: the firm's x.y.z is the judge's tag, ours the dictionary's placement, and
    the judge's own pull reads one item across sub-codes of one element (judge_flow.code_pull).
    A general node (general_node, W1.82: floor_finish.unspecified_finish) holds every item of its sub-element whose
    kind the drawings did not state: when no named entry covers the line, a listed general entry of the line's own
    sub-element (x.y.z) in the firm unit covers it ('Carpet to bedrooms' by the unspecified floor finish). Not across
    sub-elements: a roof structure (2.3.1) is no roof covering (2.3.2). A named entry wins."""
    entries = []
    for e in ks.get("entries") or []:
        if e.get("outcome", "listed") != "listed":
            continue
        n = nodes.get(e.get("node")) or {}
        units = {e.get("unit") or n.get("unit")} | {x.get("unit") for x in e.get("also") or [] if isinstance(x, dict)}
        item = n.get("element") or e.get("element")
        entries.append({"id": e.get("id"), "node": e.get("node"), "item": item,
                        "sub": ".".join(str(item or "").split(".")[:3]), "general": general_node(e.get("node")),
                        "units": units - {None}})
    lines = {}
    for f in firm:
        el = F.element_code(f.get("code"))
        sub = ".".join(_item(f.get("code")))
        hit = [e for e in entries if el and F.element_code(e["item"]) == el
               and item_named(e["node"], f.get("description"), nodes, f.get("code"))]
        unit = f.get("unit")
        gen = [e for e in entries if e["general"] and e["sub"] == sub and unit in e["units"]
               and not names_other(e["node"], f.get("description"), nodes, f.get("code"))]
        if not _item(f.get("code")):
            st, ids = "no_code", []
        elif any(unit in e["units"] for e in hit):
            st, ids = "covered", sorted(e["id"] for e in hit if unit in e["units"])
        elif hit:
            st, ids = "another_unit", sorted(e["id"] for e in hit)
        elif gen:
            st, ids = "covered", sorted(e["id"] for e in gen)
        else:
            st, ids = "missing", []
        lines[f["ref"]] = {"status": st, "code": f.get("code"), "unit": unit, "entries": ids}
    counts = {s: sum(1 for v in lines.values() if v["status"] == s) for s in INV}
    n = len(lines)
    return {"lines": n, "counts": counts, "covered_share": round(counts["covered"] / n, 4) if n else None,
            "refs": lines}


# ----------------------------------------------------------------------------------------------------------- house
LAYER_RANK = {"whole": 0, "finish": 1, "board": 2, "tile": 2, "screed": 2, "plaster": 3, "skim": 3, "insulation": 4,
              "paint": 5, "extra_over": 6}        # the dictionary's `layer`: the lowest rank in a cell is its whole


def house_quantities(house: dict, ks: dict, nodes: dict[str, dict]) -> list[dict]:
    """Our measured house figures (check figures left out), each with its node, element (x.y), unit, family and the
    dictionary's layer rank."""
    entries = {e.get("id"): e for e in ks.get("entries") or []}
    out = []
    for q in house.get("quantities") or []:
        if q.get("check") is True or not isinstance(q.get("value"), (int, float)) or isinstance(q.get("value"), bool):
            continue
        e = entries.get(q.get("entry")) or {}
        node = q.get("node") or e.get("node")
        n = nodes.get(node) or {}
        el = F.element_code(n.get("element") or e.get("element"))
        unit = q.get("unit") or e.get("unit") or n.get("unit")
        layer = n.get("layer") or "whole"                  # no layer given (a node the dictionary lacks): whole
        if layer not in LAYER_RANK:
            raise StageError(f"node {node}: layer {layer!r} is not one the stage score ranks (LAYER_RANK); "
                             f"add it there with a tech golden case")
        if el and unit:
            out.append({"id": q.get("id"), "node": node, "element": el, "unit": unit, "family": F.family(node),
                        "rank": LAYER_RANK[layer], "value": float(q["value"])})
    return out


def _stem(node: str | None) -> str:
    return F.UNIT_TAIL.sub("", str(node or "").strip().rsplit(".", 1)[-1])


def layer_of(q: dict, cell: list[dict]) -> bool:
    """Is this quantity a layer of the cell's whole (W1.79)? Its dictionary layer ranks below the cell's best (a
    stud partition's insulation, a floor's board, a wall's render), or its stem is a part of another node's stem
    there ('stud_partition_insulation' of 'stud_partition'). A layer is never summed with the whole."""
    best = min(x.get("rank", 0) for x in cell)
    st = _stem(q["node"])
    return q.get("rank", 0) > best or any(st.startswith(_stem(x["node"]) + "_") for x in cell
                                          if x["node"] and x["node"] != q["node"])


def house(firm: list[dict], qs: list[dict], nodes: dict[str, dict] | None = None) -> dict:
    """Per (element x.y, firm unit, family) row: our total vs the firm total, banded (ADR 0074). A row whose element
    we have only in other units: unit_mismatch; nothing of ours there: not_found. Rows of ours with no firm line in
    that element and unit are listed under ours_only, not scored."""
    cell_q: dict[tuple, list[dict]] = defaultdict(list)
    for q in qs:
        cell_q[(q["element"], q["unit"])].append(q)
    cell_f: dict[tuple, list[dict]] = defaultdict(list)
    for f in firm:
        el = F.element_code(f.get("code"))
        if el:
            cell_f[(el, f.get("unit"))].append(f)
    ours_el = {q["element"] for q in qs}
    rows: dict[tuple, dict] = {}

    def row(el, unit, fam):
        return rows.setdefault((el, unit, fam), {"element": el, "unit": unit, "family": fam, "firm_refs": [],
                                                 "firm": 0.0, "ours": 0.0, "ours_ids": []})
    nodes = nodes if nodes is not None else node_table()
    for cell in sorted(set(cell_f) | set(cell_q), key=str):
        fl, ql = cell_f.get(cell, []), cell_q.get(cell, [])
        fams: dict[str, list[str]] = defaultdict(list)
        whole: set[str] = set()
        layer = {id(q): layer_of(q, ql) for q in ql}
        for q in ql:
            fam = q["family"] or (_stem(q["node"]) if layer[id(q)] else None)
            if fam:
                fams[fam].append(q["node"])
                if not layer[id(q)]:
                    whole.add(fam)
        gen = {fam for fam, ns in fams.items() if fam in whole and all(general_node(n) for n in ns)}
        rest = next(iter(gen)) if len(gen) == 1 else REST            # a general whole is the rest row (W1.82)
        named = set()
        for f in fl:
            hit = sorted(fam for fam, ns in fams.items()
                         if any(item_named(n, f.get("description"), nodes, f.get("code")) for n in ns))
            hit = [h for h in hit if h in whole] or hit             # a whole and its layer named: the whole
            hit = [h for h in hit if h not in gen] or hit           # a named item and the general one: the named
            fam = hit[0] if len(hit) == 1 else rest
            if len(hit) != 1 and rest in gen and names_other(fams[rest][0], f.get("description"), nodes, f.get("code")):
                fam = REST                                  # unnamed, names another item: not the general row (W1.85)
            named.add(fam)
            r = row(*cell, fam)
            r["firm_refs"].append(f["ref"])
            r["firm"] += float(f["quantity"])
        for q in ql:
            if layer[id(q)]:
                fam = q["family"] or _stem(q["node"])               # a layer keeps its own row, never the rest
            else:
                fam = q["family"] if q["family"] in named and q["family"] not in gen else rest
            r = row(*cell, fam)
            r["ours"] += q["value"]
            r["ours_ids"].append(q["id"])
    scored, ours_only = [], []
    for k in sorted(rows, key=str):
        r = rows[k]
        r |= {"firm": _round(r["firm"]), "ours": _round(r["ours"]), "firm_refs": sorted(r["firm_refs"]),
              "ours_ids": sorted(map(str, r["ours_ids"]))}
        if not r["firm_refs"]:
            ours_only.append(r)
            continue
        if r["ours_ids"]:
            r["band"] = F.band_of(r["ours"], r["firm"])
        elif cell_q.get((r["element"], r["unit"])):
            r["band"] = "not_found"                      # the element is there in his unit, this family is not
        elif r["element"] in ours_el:
            r["band"] = "unit_mismatch"
        else:
            r["band"] = "not_found"
        scored.append(r)
    counts = {b: sum(1 for r in scored if r["band"] == b) for b in F.BANDS}
    n = len(scored)
    cum = {k: sum(counts[b] for b in F.CUM_OF[k]) for k, _ in F.CUM}
    return {"rows_n": n, "counts": counts, "cum": cum,
            "shares": {k: round(v / n, 4) if n else None for k, v in cum.items()},
            "rows": scored, "ours_only": ours_only}


def row_key(r: dict) -> str:
    return f"{r['element']}|{r['unit']}|{r['family']}"


# ----------------------------------------------------------------------------------------------------------- draft
def draft(golden: Path, jd: Path, firm: list[dict], pull: bool = False) -> dict | None:
    """The pair judge, count once, from the saved matches (money_right.regroup; no model, no new rule). None when the
    run holds no judged draft for the job. pull: with the judge's code pull (W1.79 leaves it a flag, off by default;
    Florin decides which way the ruler is frozen)."""
    if not (jd / "plain" / F.OUT_FILE).exists():
        return None
    from evals import money_right as M
    groups, s = M.regroup(golden, jd, once=True, pull=pull)
    rb: dict[str, str] = {}
    for g in groups:
        rb |= g.get("bands") or {}
    refs = {f["ref"]: rb.get(f["ref"], "not_found") for f in firm}
    counts = {b: sum(1 for v in refs.values() if v == b) for b in F.BANDS}
    n = len(refs)
    cum = {k: sum(counts[b] for b in F.CUM_OF[k]) for k, _ in F.CUM}
    return {"lines": n, "counts": counts, "cum": cum, "shares": {k: round(v / n, 4) if n else None for k, v in cum.items()},
            "count_mode": s.get("count_mode"), "judge_mode": s.get("judge_mode"), "pull": pull, "refs": refs}


# ------------------------------------------------------------------------------------------------------------- job
def score_job(golden: Path, run: Path, job: str, nodes: dict[str, dict] | None = None, pull: bool = False) -> dict:
    nodes = nodes if nodes is not None else node_table()
    firm = firm_base(golden, job)
    jd = run / job
    plain = jd / "plain"
    ks, hs = _read(plain / "keyset.json"), _read(plain / "house.json")
    out = {"job": job, "firm_lines": len(firm),
           "inputs": {"keyset": _sha(plain / "keyset.json"), "house": _sha(plain / "house.json"),
                      "judge_flow": _sha(plain / F.OUT_FILE)}}
    out["inventory"] = inventory(firm, ks, nodes) if ks is not None else None
    out["house"] = house(firm, house_quantities(hs, ks or {}, nodes), nodes) if hs is not None else None
    out["draft"] = draft(golden, jd, firm, pull)
    return out


def score(golden: Path, run: Path, jobs: list[str], pull: bool = False) -> dict:
    nodes = node_table()
    return {"schema": SCHEMA, "run": run.name, "pull": pull,
            "jobs": {j: score_job(golden, run, j, nodes, pull) for j in sorted(jobs)}}


# --------------------------------------------------------------------------------------------------------- compare
def _moves(a: dict, b: dict, stage: str) -> list[dict]:
    """Firm lines (inventory, draft) or element rows (house) whose status or band differs between a and b."""
    if stage == "house":
        ga = {row_key(r): r["band"] for r in (a or {}).get("rows") or []}
        gb = {row_key(r): r["band"] for r in (b or {}).get("rows") or []}
    else:
        key = "status" if stage == "inventory" else None
        ga = {k: (v[key] if key else v) for k, v in ((a or {}).get("refs") or {}).items()}
        gb = {k: (v[key] if key else v) for k, v in ((b or {}).get("refs") or {}).items()}
    out = []
    for k in sorted(set(ga) | set(gb)):
        x, y = ga.get(k), gb.get(k)
        if x == y:
            continue
        way = "new" if x is None else "gone" if y is None else "better" if RANK[y] < RANK[x] else "worse"
        out.append({"id": k, "a": x, "b": y, "way": way})
    return out


def headline(s: dict | None, stage: str) -> tuple[int, int] | None:
    """(n up to the stage's top mark, out of N): covered lines; rows or lines within 10%."""
    if not s:
        return None
    if stage == "inventory":
        return s["counts"]["covered"], s["lines"]
    return s["cum"]["le10"], s["rows_n"] if stage == "house" else s["lines"]


def compare(sa: dict, sb: dict) -> dict:
    jobs = {}
    for job in sorted(set(sa["jobs"]) & set(sb["jobs"])):
        a, b = sa["jobs"][job], sb["jobs"][job]
        st = {}
        for stage in STAGES:
            mv = _moves(a[stage], b[stage], stage)
            ha, hb = headline(a[stage], stage), headline(b[stage], stage)
            st[stage] = {"a": ha, "b": hb, "better": sum(m["way"] == "better" for m in mv),
                         "worse": sum(m["way"] == "worse" for m in mv), "moves": mv}
        jobs[job] = st
    return {"schema": SCHEMA + "-compare", "a": sa["run"], "b": sb["run"], "jobs": jobs}


# -------------------------------------------------------------------------------------------------------- markdown
def _bands_row(s: dict, n: int) -> str:
    return " | ".join(F.band_text(s["cum"][k], n) for k, _ in F.CUM) + " | " + " | ".join(
        str(s["counts"][b]) for b in ("over50", "unit_mismatch", "not_found"))


def to_markdown(res: dict) -> str:
    out = [f"# Stage score: {res['run']}", "",
           "| Job | Stage | Of | Within 10% | within 25% | within 50% | >50% | unit mismatch | not found |",
           "|---|---|---|---|---|---|---|---|---|"]
    inv = ["", "| Job | Inventory: firm lines | covered | another unit | missing | no NRM code |", "|---|---|---|---|---|---|"]
    for job, s in res["jobs"].items():
        if s["house"]:
            out.append(f"| {job} | house | {s['house']['rows_n']} element rows | {_bands_row(s['house'], s['house']['rows_n'])} |")
        else:
            out.append(f"| {job} | house | no house.json | - | - | - | - | - | - |")
        if s["draft"]:
            out.append(f"| {job} | draft | {s['draft']['lines']} firm lines | {_bands_row(s['draft'], s['draft']['lines'])} |")
        else:
            out.append(f"| {job} | draft | no judged draft | - | - | - | - | - | - |")
        i = s["inventory"]
        if i:
            inv.append(f"| {job} | {i['lines']} | " + " | ".join(F.band_text(i["counts"][k], i["lines"]) for k in INV) + " |")
        else:
            inv.append(f"| {job} | no keyset.json | - | - | - | - |")
    return "\n".join(out + inv) + "\n"


def compare_markdown(res: dict) -> str:
    out = [f"# Stage score: {res['a']} (a) against {res['b']} (b)", "",
           "| Job | Stage | a | b | better | worse |", "|---|---|---|---|---|---|"]
    fmt = lambda h: "-" if h is None else F.band_text(*h)
    for job, st in res["jobs"].items():
        for stage in STAGES:
            v = st[stage]
            out.append(f"| {job} | {stage} | {fmt(v['a'])} | {fmt(v['b'])} | {v['better']} | {v['worse']} |")
    out.append("")
    words = INV_WORDS | F.BAND_WORDS
    for job, st in res["jobs"].items():
        for stage in STAGES:
            mv = st[stage]["moves"]
            if mv:
                out += [f"## {job} {stage}: {len(mv)} moved", "", "| Firm line or row | a | b | way |", "|---|---|---|---|"]
                out += [f"| {m['id']} | {words.get(m['a'], '-')} | {words.get(m['b'], '-')} | {m['way']} |" for m in mv]
                out.append("")
    return "\n".join(out)


def dumps(res: dict) -> str:
    return json.dumps(res, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.stage_score", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path, help="the drawings-only set (ADR 0073); any other refused")
    ap.add_argument("--run", type=Path, help="run folder: RUN/F-0xx/plain/{keyset,house,judge-flow}.json")
    ap.add_argument("--a", type=Path, help="compare: the run before")
    ap.add_argument("--b", type=Path, help="compare: the run after")
    ap.add_argument("--job", action="append", required=True, help="F-0xx; give it again for more jobs")
    ap.add_argument("--out", type=Path, help="folder for stage-score.json and .md (default: the run, or --b)")
    ap.add_argument("--pull", action="store_true", help="draft: with the judge's code pull (default off; Florin "
                    "decides which way the ruler is frozen)")
    a = ap.parse_args(argv)
    from evals import run as R
    try:
        if a.run and not (a.a or a.b):
            R.check_out(a.run, a.golden)
            res = score(a.golden, a.run, a.job, a.pull)
            text, md, out = dumps(res), to_markdown(res), a.out or a.run
            name_json, name_md = OUT_JSON, OUT_MD
        elif a.a and a.b and not a.run:
            for r in (a.a, a.b):
                R.check_out(r, a.golden)
            res = compare(score(a.golden, a.a, a.job, a.pull), score(a.golden, a.b, a.job, a.pull))
            text, md, out = dumps(res), compare_markdown(res), a.out or a.b
            name_json, name_md = "stage-compare.json", "stage-compare.md"
        else:
            ap.error("give --run RUN, or --a RUN --b RUN")
    except (StageError, R.RunError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    (out / name_json).write_text(text, encoding="utf-8")
    (out / name_md).write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
