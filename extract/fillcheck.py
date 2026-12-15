"""Test 1: is the key set complete against the drawings? Plain code, no firm lines, any job (W1.34, E54).

```
pages.json ─┐                      ┌─► sheets: every page read, or skipped with a reason
transcripts ├─► sheetmap kinds ────┼─► rows: every schedule row an entry, or "not ours" with a reason
specs.json  │                      ├─► legend items: each an entry, or "not ours" (a line type, no node)
            │                      ├─► keys by shape: one typed not_takeoff whose items map to nodes is a miss
rows.json   │                      ├─► storeys (title, or the views on a sheet of several):
                                   │   floor, wall and ceiling finish entries on each
key set ────┘                      ├─► elevations: each facing named has an entry
                                   ├─► sheets that imply an element: foundation plan -> a run (m), lean-to or
                                   │   glazed roof -> flashing, a printed joint of new walls to an old one -> junction (m)
                                   ├─► printed items by unit: dpc, flashing, toothing, screed, window sill or board
                                   │   (W1.75) -> an entry in m or m2
                                   ├─► skirtings in m on each storey with rooms (or a plan with rooms, no storey
                                   │   in its title), and their decoration
                                   ├─► sheets that must yield: each the source of an entry; its groups listed
                                   └─► entries with no source sheet
   = named misses + a fill report per job; `fixable`: the misses the inventory fix turn may answer, each with
     its NRM element, unit, allowed nodes and pages (W1.75, extract/keyset_fix.py)
```

    python -m extract.fillcheck OUT --job F-0xx [--json REPORT]

Key set before house (W1.44, ADR 0067 fail early): the house stage runs `gate` before any model call and refuses a
key set whose test 1 has a miss, or whose test 1 cannot run, with exit REFUSED (4), unless an accept file names
every miss with a reason (a research run goes on, logged in the house's `_meta.test1`).
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

import hashlib

from extract import keyset as K
from extract import keyset_rules as R
from extract import schedules as SC
from extract import sheetmap as M
from extract.validate import facts, split

FACINGS = {  # word on an elevation -> words one of the 2.5 entries must carry
    "brick": r"brick", "render": r"render", "cladding": r"cladding|boarding|board", "weatherboard": r"board",
    "stone": r"stone", "flint": r"flint", "tile hanging": r"tile", "timber": r"timber|board|cladding",
}
CATCH = re.compile(r"\.other$|\.general_")


def _catch_all(node: str) -> bool:
    return bool(CATCH.search(node or ""))


def _sources(e: dict, row_page: dict | None = None) -> set[str]:
    """The sheets an entry cites: its type and locator pages, its schedule rows' pages, its legend rows' pages."""
    row_page = row_page or {}
    out = {(e.get("type") or {}).get("page"), (e.get("locator") or {}).get("page"), e.get("page")}
    out |= {row_page.get(r) for r in e.get("rows") or []}
    out |= {x.get("page") or row_page.get(x.get("row")) for x in e.get("legend") or [] if isinstance(x, dict)}
    return {p for p in out if p}


def digested(out: Path) -> list[str]:
    """Pages the spec digest read: the scrapbook's text pages marked yes or maybe (or planning), and the pages added
    later (specs.json `added`, E58)."""
    out, res = Path(out), []
    if (out / "scrapbook.json").exists():
        for e in json.loads((out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]:
            if not e.get("drawing") and e.get("page") and (e.get("takeoff") in ("yes", "maybe")
                                                            or e.get("kind") == "planning"):
                res.append(e["ref"])
    if (out / "specs.json").exists():
        for a in json.loads((out / "specs.json").read_text(encoding="utf-8")).get("added") or []:
            res += a.get("pages") or []
    return res


FINISHES = {"3.2": "floor", "3.1": "wall", "3.3": "ceiling"}
_ORDER = ("lg", "gf", "ff", "sf", "tf", "4f")
NOT_NEW = ("existing", "drainage_survey", "asbestos_survey", "ground_report", "planning_image")


def _storey_order(s: str) -> tuple:
    return (_ORDER.index(s) if s in _ORDER else len(_ORDER), s)


# W1.80 (K24): a view on a sheet that is a proposed floor plan; its storey from our storey words (SC.storey_of).
# A view of what exists or is taken down is not ours.
PLAN_VIEW = re.compile(r"\bplan\b|\blayout\b")
NOT_PROPOSED_VIEW = re.compile(r"\b(existing|demolition|demolished|as existing|removed|survey)\b")


def _view_storey(what) -> str | None:
    """The storey a view's title names, or None: not a plan view, a view of what exists, a roof plan, no storey."""
    w = str(what or "").lower()
    if not PLAN_VIEW.search(w) or NOT_PROPOSED_VIEW.search(w):
        return None
    s = SC.storey_of(w)
    return s if s != "roof" else None


def storey_rooms(inp: dict) -> tuple[dict[str, dict[str, list[str]]], list[dict]]:
    """({storey: {page ref: room names}}, questions) for every proposed floor plan with rooms.

    One storey per sheet (W1.46): the storey from the sheet's title, all its rooms on it. Several storeys on one sheet
    (W1.80, K24): the view titles (`inp["room_views"]`: per sheet, each room with the title of the view it sits in)
    name the storeys, and each room goes to its view's storey; they win over the title when they name two or more,
    or when the title names none. A room on such a sheet in no view naming a storey is a question naming the sheet
    and its rooms, never a guess. A room in a view of what exists is not ours. A sheet whose title and views name no
    storey shows none (as W1.46)."""
    rooms = inp.get("rooms") or {}
    views = inp.get("room_views") or {}
    out: dict[str, dict[str, list[str]]] = {}
    questions: list[dict] = []
    for p in inp["pages"]:
        ref = p["ref"]
        if M.sheet_kind(p) != "floor_plan" or not rooms.get(ref):
            continue
        title = SC.storey_of(p.get("title"))
        if title == "roof":
            continue
        rv = views.get(ref) or []
        named = {_view_storey(w) for _, w in rv} - {None}
        if len(named) >= 2 or (title is None and named):
            lost = []
            for name, what in rv:
                s = _view_storey(what)
                if s:
                    out.setdefault(s, {}).setdefault(ref, []).append(name)
                elif not NOT_PROPOSED_VIEW.search(str(what or "").lower()):
                    lost.append(name)
            if lost:
                questions.append({"page": ref, "rooms": lost, "text":
                                  f"which storey: sheet {ref} draws {', '.join(lost)[:200]} in no view naming a "
                                  f"storey ({', '.join(sorted(named, key=_storey_order))} named)"})
        elif title:
            out.setdefault(title, {})[ref] = list(rooms[ref])
        # neither title nor views name a storey: none, as W1.46 (a one-storey outbuilding's plan; rules register)
    return out, questions


def drawn_storeys(inp: dict) -> dict[str, list[str]]:
    """Storeys a proposed floor plan shows with rooms: {storey: [page refs]} (`storey_rooms`: from the sheet title,
    or from the views on a sheet that draws several storeys, W1.80). A plan of what exists, a services plan or a plan
    with no rooms shows none; a plan whose storey cannot be read is a question (`storey_rooms`), not a storey."""
    return {s: list(by) for s, by in storey_rooms(inp)[0].items()}


def rooms_on(inp: dict, storey: str) -> list[str]:
    """The rooms the proposed plans draw on one storey, sheet by sheet (`storey_rooms`)."""
    return [r for rs in storey_rooms(inp)[0].get(storey, {}).values() for r in rs]


_SYMBOL_COL = re.compile(r"(symbol|abbrev|code|key|hatch)", re.I)
_ITEM_COL = re.compile(r"(description|meaning|item)", re.I)


def legend_shaped(rows: list[dict]) -> bool:
    """A key by its shape: every row has a symbol column and an item column (plain code, not the inventory's type)."""
    return bool(rows) and all(any(_SYMBOL_COL.match(c) for c in r.get("cells") or {})
                              and any(_ITEM_COL.match(c) for c in r.get("cells") or {}) for r in rows)


def hidden_keys(rows: dict, kinds: dict, dic: dict, ks: dict | None = None) -> dict[str, int]:
    """W1.81 (K25): {schedule: items} for each schedule typed not_takeoff that is shaped as a key and whose items
    (not a line, route or note) map to a dictionary node that no inventory entry holds. Test 1 checked legend items
    only on schedules typed as services legends, so a key typed not_takeoff lost its items with no miss.
    W1.83 (K28): an item some entry (listed or a question) already holds is not lost; never a catch-all. An
    elevation's material tags are such a key. W1.84 (K28 tightened): held only by an entry on the item's own node
    (a question counted in another entry included), or an entry citing its key row or legend line. Another node of
    the same NRM item (x.y.z) holds nothing: a single socket does not hold a twin socket (5.8.2), a pendant point
    does not hold a downlight (5.8.3)."""
    held = [e for e in (ks or {}).get("entries") or [] if e.get("outcome") in ("listed", "question")
            and not _catch_all(e.get("node") or "")]          # a catch-all holds nothing the house measures
    on_node = {e.get("node") for e in held}
    on_row = {r for e in held for r in e.get("rows") or []}
    on_line = {(x.get("row"), x.get("item")) for e in held for x in e.get("legend") or []}

    def lost(it: dict) -> bool:
        nid = R.pick_legend(it["text"], dic)[0]
        if R.NOT_ITEM.search(it["text"]) or not nid:
            return False
        return not (nid in on_node or it["row"] in on_row or (it["row"], it["item"]) in on_line)
    out = {}
    for sid, k in kinds.items():
        if k != "not_takeoff" or not legend_shaped([r for r in rows["rows"] if r["schedule"] == sid]):
            continue
        n = sum(1 for it in R.legend_items(rows, {sid: "me_legend"}) if lost(it))
        if n:
            out[sid] = n
    return out


def rooms_no_storey(inp: dict) -> list[str]:
    """W1.81: proposed floor plans with rooms whose title and views name no storey ("Proposed Plan" of a one-storey
    job): `storey_rooms` gives them no storey (W1.80), yet they draw rooms."""
    rooms = inp.get("rooms") or {}
    placed = {ref for by in storey_rooms(inp)[0].values() for ref in by}
    return sorted(p["ref"] for p in inp["pages"] if M.sheet_kind(p) == "floor_plan" and rooms.get(p["ref"])
                  and SC.storey_of(p.get("title")) != "roof" and p["ref"] not in placed)


RUN_NODES = {"fnd.strip_m", "fnd.concrete_m", "fnd.general_m", "fnd_wall.cavity_m", "fnd.earthwork_support_m"}
FLASHING_NODES = {"roof_cover.flashing_m"}
LEAN_TO = re.compile(r"\blean[- ]?to\b", re.I)
ROOF_SHEETS = ("roof_plan", "section", "elevation", "floor_plan", "detail")


def lean_to_pages(inp: dict) -> list[str]:
    """W1.59 C7: proposed roof plans, sections, elevations, plans and details that print a lean-to roof part (one
    roof slope against a wall: its top edge abuts the wall, a flashing measured in m)."""
    out = []
    for p in inp["pages"]:
        if M.sheet_kind(p) not in ROOF_SHEETS:
            continue
        if any(LEAN_TO.search(x) and not _NEGATED.search(x.lower()) for x in _lines(p, inp)):
            out.append(p["ref"])
    return sorted(out)


# 5.x group -> words that, printed on a proposed drawing, show that group's work (our own words; NRM 1 by number)
SERVICES = {
    "5.4": r"cold water|rising main|stop ?cock|outside tap|external tap|garden tap|bib tap|water softener",
    "5.5": r"boiler|heat pump|\bashp\b|hot water cylinder|unvented cylinder",
    "5.6": r"radiators?\b|underfloor heating|\bufh\b|towel rails?\b|room thermostat",
    "5.7": r"extract(or)? fans?\b|\bmvhr\b|heat recovery|mechanical ventilation|mechanical extract",
    "5.8": r"consumer unit|sockets?\b|light switch|downlights?\b|pendant|light fittings?\b|fused spur|\bfcu\b|"
           r"electrical (layout|plan|installation)|lighting (layout|plan)|power (layout|plan)",
    "5.9": r"gas (meter|supply|pipe|main)",
    "5.12": r"smoke (alarm|detector)s?|heat (alarm|detector)s?|carbon monoxide|\bco (alarm|detector)|fire alarm|"
            r"data (point|outlet)s?|tv (point|outlet)s?",
    "5.14": r"builder'?s work|\bbwic\b|boxing|access panels?\b|service ducts?\b|fire stopping",
}
SERVICE_TITLES = {"5.8": r"electric|lighting|small power|\bpower\b", "5.6": r"heating", "5.4": r"plumbing",
                  "5.7": r"ventilation", "5.12": r"fire alarm|\bdata\b|security"}
_NEGATED = re.compile(r"\b(no|none|not|omit(ted)?|by others|existing|retain(ed)?)\b")   # absent, or no new work


def _lines(p: dict, inp: dict) -> list[str]:
    """What a drawing prints, line by line: its title, tags and labels, notes, and its schedule rows. The
    transcriber's own prose ("what is drawn where") is left out: it says what is absent as often as what is there."""
    out = [str(p.get("title") or "")]
    for k in ("tags", "notes"):
        out += str(p.get(k) or "").splitlines()
    for r in (inp.get("rows") or {}).get("rows") or []:
        if r.get("page") == p["ref"]:
            out.append(" ".join(str(v) for v in (r.get("cells") or {}).values()) + f" {r.get('tag') or ''}")
    return out


GLAZED_ROOF = {"rooflight.glazed_roof"}
JUNCTION_NODES = {"alter.tooth_bond_m", "alter.wall_starter_m", "ext_wall.tie_in_m", "alter.make_good_junction_nr"}
SKIRTING_NODES = {"floor_finish.timber_skirting_m", "floor_finish.unspecified_skirting_m",
                  "floor_finish.tile_skirting_m", "floor_finish.vinyl_skirting_m", "floor_finish.skirting_paint_m2"}
PAINTED_SKIRTING = {"floor_finish.timber_skirting_m", "floor_finish.unspecified_skirting_m"}   # needs decoration
SKIRTING_DECORATION = {"floor_finish.skirting_paint_m2"}


def _nodes_of(nodes: dict, element: str, unit: str) -> set[str]:
    return {k for k, n in nodes.items() if str(n.get("element")) == element and n.get("unit") == unit}


# W1.64: an item a proposed drawing prints by name and NRM 1 measures by length or area needs an entry (or a
# question) in that unit: (element, unit, words, the nodes that hold it, words that say no new work). Nodes None:
# any node of that element and unit; a set: those only (a flashing is not held by a ridge, a screed not by the
# unnamed finish). Our own words; NRM 1 by section number. A chase or a tie into an existing wall is new work:
# "existing" is no negation there.
NOT_WORK = re.compile(r"\b(no|none|not|omit(ted)?|by others|retain(ed)?)\b")
PRINTED = (
    ("2.5.1", "m", r"\bd\.?p\.?c\b|damp[- ]?proof course|cavity trays?|cavity closers?|copings?\b|"
                   r"bed joint reinforcement|cavity barriers?", None, _NEGATED),
    ("2.3.2", "m", r"flashings?\b|\baprons?\b|soakers?\b", {"roof_cover.flashing_m"}, NOT_WORK),
    ("7.1.1", "m", r"tooth(ed|ing)?\b|wall starters?|starter (kit|ties)|\bchased?\b|"
                   r"(tied?|bond(ed)?|keyed?) in(to)? (the )?existing", None, NOT_WORK),
    ("3.2.1", "m2", r"\bscreed\b", {"floor_finish.sand_cement_screed", "low_floor.build_up_m2"}, _NEGATED),
    # W1.75 (K5e): a window's sill or board printed by name is measured along its length (2.6.1 m), beside the
    # window's own count or area; a sill height or level is a setting-out figure, not the item
    ("2.6.1", "m", r"\b(sills?|cills?)\b(?! (height|level|line))|window boards?", None, _NEGATED),
)
EXTRA = {"7.1.1": {"ext_wall.tie_in_m"}}          # a tie-in to an old wall is held in 2.5.1 too


def printed_items(inp: dict) -> dict[tuple[str, str], tuple[str, str]]:
    """{(element, unit): (first page, word)} for each PRINTED row a proposed drawing prints (`_lines`)."""
    found: dict[tuple[str, str], tuple[str, str]] = {}
    for p in sorted(inp["pages"], key=lambda p: p["ref"]):
        if M.sheet_kind(p) in NOT_NEW:
            continue
        for line in _lines(p, inp):
            low = line.lower()
            for el, unit, rx, _, neg in PRINTED:
                m = re.search(rx, low)
                if m and (el, unit) not in found and not neg.search(low):
                    found[(el, unit)] = (p["ref"], m.group(0).strip())
    return found


# W1.67: words a proposed sheet prints where new walls join an existing building (our own words; NRM 1 7.1.1,
# 2.5.1 by number). "New opening in the existing wall" is an alteration, no joint: a joint needs a wall word.
JUNCTION_SHOWN = re.compile(
    r"tooth(ed|ing)?\b|wall starters?|starter (kit|ties)|"
    r"(tied?|bond(ed)?|keyed?|join(ed|s)?|abut(s|ting)?|built) (in(to)?|to|up to|against|with) (the )?existing|"
    r"junction (with|to) (the )?existing")
JUNCTION_NEAR = re.compile(                       # both on one line, when no joint word is printed
    r"new (external |cavity |extension )?walls?\b.*\bexisting (wall|house|building|dwelling|property)|"
    r"existing (wall|house|building|dwelling|property)\b.*\bnew (external |cavity |extension )?walls?\b")


def junction_shown(inp: dict) -> tuple[str, str] | None:
    """(first page, words) where a proposed drawing prints new walls joining an existing building, or None."""
    for p in sorted(inp["pages"], key=lambda p: p["ref"]):
        if M.sheet_kind(p) in NOT_NEW:
            continue
        for line in _lines(p, inp):
            low = line.lower()
            m = JUNCTION_SHOWN.search(low) or JUNCTION_NEAR.search(low)
            if m and not NOT_WORK.search(low):
                return p["ref"], m.group(0).strip()[:60]
    return None


def document_page(p: dict) -> bool:
    """W1.67: a page the scan classed as no drawing (`pages.py` `is_drawing`: under A3 and few vector lines) that
    has a text layer: a specification, scope or appendix page. Not an unread drawing sheet. A page with no text
    layer (a scanned drawing) or a page the scan did not class stays a drawing."""
    return p.get("drawing") is False and (p.get("text_chars") or 0) > 0


def services_shown(inp: dict) -> dict[str, tuple[str, str]]:
    """{5.x group: (first page, word)} for each services group a proposed drawing shows. Builder's work (5.14) only
    where printed: on a job with services it is usual, and test 1 asks only for what the drawings show."""
    found: dict[str, tuple[str, str]] = {}
    for p in sorted(inp["pages"], key=lambda p: p["ref"]):
        kind = M.sheet_kind(p)
        if kind in NOT_NEW:
            continue
        if kind == "services_plan":
            t = str(p.get("title") or "").lower()
            for g, rx in SERVICE_TITLES.items():
                m = re.search(rx, t)
                if m and g not in found:
                    found[g] = (p["ref"], m.group(0).strip())
        for line in _lines(p, inp):
            low = line.lower()
            if _NEGATED.search(low):
                continue
            for g, rx in SERVICES.items():
                m = re.search(rx, low)
                if m and g not in found:
                    found[g] = (p["ref"], m.group(0).strip())
    return dict(sorted(found.items(), key=lambda kv: [int(x) for x in kv[0].split(".")]))


def transcript_rooms(out: Path) -> dict[str, list[str]]:
    """{page ref: room names} from each transcript's facts (`rooms`)."""
    res = {}
    for path in sorted((Path(out) / SC.FOLDER).glob("*.md")):
        meta, body = split(path.read_text(encoding="utf-8"))
        obj = facts(body) or {}
        names = [str(r.get("name") if isinstance(r, dict) else r) for r in obj.get("rooms") or []
                 if (r.get("name") if isinstance(r, dict) else isinstance(r, str) and r.strip())]
        if names:
            res[meta.get("ref") or path.stem] = names
    return res


def transcript_room_views(out: Path) -> dict[str, list[tuple[str, str | None]]]:
    """{page ref: [(room name, title of the view it sits in)]} from each transcript's facts (`rooms[].view` against
    `views[].what`); a room with no view, or a view the sheet does not list, has None (W1.80)."""
    res = {}
    for path in sorted((Path(out) / SC.FOLDER).glob("*.md")):
        meta, body = split(path.read_text(encoding="utf-8"))
        obj = facts(body) or {}
        what = {v.get("id"): v.get("what") for v in obj.get("views") or [] if isinstance(v, dict)}
        pairs = [(str(r["name"]), what.get(r.get("view"))) for r in obj.get("rooms") or []
                 if isinstance(r, dict) and r.get("name")]
        if pairs:
            res[meta.get("ref") or path.stem] = pairs
    return res


def load(out: Path, folder: Path | None = None) -> dict:
    out = Path(out)
    if folder is None:                         # the v1 key set, else the one frozen key set (v2 writes its own folder)
        have = sorted((out / "keyset").glob("*/keyset.json"))
        folder = out / "keyset" / "keyset.v1-dictionary.v2"
        if not (folder / "keyset.json").exists() and len(have) == 1:
            folder = have[0].parent
    pg = json.loads((out / "pages.json").read_text(encoding="utf-8"))
    inp = K.keyset_inputs(out) | {"digested": digested(out), "rooms": transcript_rooms(out),
                                  "room_views": transcript_room_views(out)}
    return {"all_pages": pg["pages"] if isinstance(pg, dict) else pg, "inp": inp,
            "ks": json.loads((folder / "keyset.json").read_text(encoding="utf-8")),
            "dic": json.loads(K.DICTIONARY.read_text(encoding="utf-8"))}


def fill_check(all_pages: list[dict], inp: dict, ks: dict, dic: dict) -> dict:
    nodes = K.dict_nodes(dic)
    misses: list[str] = []
    report: dict = {}
    fixable: list[dict] = []           # W1.75: the misses a fix turn may answer, with their nodes and page evidence

    def can_fix(miss: str, rule: str, element: str, unit: str, ok_nodes: set, pages: list, word: str = "") -> None:
        fixable.append({"miss": miss, "rule": rule, "element": element, "unit": unit, "nodes": sorted(ok_nodes),
                        "pages": sorted(set(pages)), "word": word})
    listed = [e for e in ks["entries"] if e.get("outcome") == "listed"]
    read = {p["ref"]: p for p in inp["pages"]}
    spec_pages = {str(s.get("page")) for s in inp["specs"]}
    kinds = {s["id"]: s.get("kind") for s in ks.get("schedules") or []}
    reasons = {s["id"]: s.get("reason") for s in ks.get("schedules") or []}
    by_row = {}
    for e in ks["entries"]:
        for r in e.get("rows") or []:
            by_row[r] = e
    row_page = {r["id"]: r.get("page") for r in inp["rows"]["rows"]}
    legend_used = {(x["row"], x.get("item")) for e in ks["entries"] for x in e.get("legend") or []}

    # 1. sheets: read, or skipped with a reason
    sheets = Counter()
    for p in all_pages:
        ref = p["ref"]
        if ref in read:
            sheets[f"read: {M.sheet_kind(read[ref] | {'file': p.get('file')})}"] += 1
        elif ref in spec_pages:
            sheets["read: spec"] += 1
        elif ref in set(inp.get("digested") or ()):        # the digest read it and found no work item on it
            sheets["read: spec, no work items"] += 1
        elif M.skip_reason(p.get("file")):
            sheets[f"skipped: {M.skip_reason(p.get('file'))} (no quantities, judged by title)"] += 1
        elif document_page(p):                             # W1.67: text only, small, few lines: no drawing sheet
            sheets["skipped: document page, text only (not a drawing)"] += 1
        else:
            sheets["not read"] += 1
            misses.append(f"sheet {ref} ({p.get('file')}) not read")
    report["sheets"] = dict(sheets)

    # 2. schedule rows: an entry, or not ours with the schedule's reason; a catch-all only is a miss
    rows = Counter()
    not_ours = {x["row"]: x.get("reason") for x in ks.get("rows_not_ours") or []}
    for r in inp["rows"]["rows"]:
        k = kinds.get(r["schedule"])
        e = by_row.get(r["id"])
        if k == "me_legend":
            continue                                        # by item, below
        if k == "not_takeoff":
            rows[f"not ours: {reasons.get(r['schedule']) or 'not a take-off schedule'}"[:90]] += 1
        elif r["id"] in not_ours:
            rows[f"not ours: {not_ours[r['id']]}"[:90]] += 1
        elif e is None:
            rows["no entry"] += 1
            misses.append(f"{k} row {r['id']} ({r.get('tag')}) on {r.get('page')} not used")
        elif _catch_all(e["node"]):
            rows["catch-all only"] += 1
            misses.append(f"{k} row {r['id']} ({r.get('tag')}) on {r.get('page')} held only by catch-all "
                          f"{e['id']} ({e['node']})")
        else:
            rows[f"entry ({k})"] += 1
    report["rows"] = dict(rows)

    # 3. legend items: an entry, or not ours (a line type or route); no node is a named dictionary gap
    leg = Counter()
    for it in R.legend_items(inp["rows"], kinds):
        e = by_row.get(it["row"])
        if (it["row"], it["item"]) in legend_used:
            leg["entry (legend)"] += 1
        elif R.NOT_ITEM.search(it["text"]):
            leg["not ours: a line, route or note"] += 1
        else:
            nid, _ = R.pick_legend(it["text"], dic)
            holders = [x for x in ks["entries"] if x.get("outcome") in ("listed", "question") and x["node"] == nid]
            other = [x for x in holders if x.get("legend")]            # W1.59 C1: held for another legend kind
            if nid and other and not any(x is e for x in holders):
                leg["node held by another kind"] += 1
                misses.append(f"legend item '{it['text'][:60]}' on {it['page']} ({it['row']}): its node {nid} is "
                              f"held by {other[0]['id']} for another kind, not stated shared")
            elif nid and holders:
                leg["entry (node already listed)"] += 1
            elif e is not None and not _catch_all(e["node"]):
                leg[f"entry ({e['node']})"[:60]] += 1
            elif nid is None:
                leg["no node"] += 1
                misses.append(f"legend item '{it['text'][:60]}' on {it['page']} ({it['row']}) matches no node")
            elif e is None:
                leg["not used"] += 1
                misses.append(f"legend item '{it['text'][:60]}' on {it['page']} ({it['row']}) not used ({nid})")
            else:
                leg["catch-all only"] += 1
                misses.append(f"legend item '{it['text'][:60]}' on {it['page']} ({it['row']}) held only by "
                              f"catch-all {e['id']} ({e['node']})")
    report["legend_items"] = dict(leg)

    # 3b. W1.81 (K25): a key typed not_takeoff is checked by its shape, not its type: rows with a symbol and an item
    # column whose items map to dictionary nodes are take-off items, and a not_takeoff type hides them
    keys = {}
    for sid, n in hidden_keys(inp["rows"], kinds, dic, ks).items():
        page = next((r.get("page") for r in inp["rows"]["rows"] if r["schedule"] == sid), None)
        keys[sid] = n
        misses.append(f"key {sid} on {page} typed not_takeoff but holds {n} take-off items")
    report["hidden_keys"] = keys

    # 4. storeys (W1.46): floor (3.2), wall (3.1) and ceiling (3.3) finishes, as an entry or a question, on every
    # storey a plan with rooms shows, and on every storey an entry names (any building; "all" covers each storey)
    held = [e for e in ks["entries"] if e.get("outcome") in ("listed", "question")]
    drawn = drawn_storeys(inp)
    named = {s for e in listed for s in e.get("storeys") or []} - {"all", "site", "roof"}
    st = {}
    for s in sorted(set(drawn) | named, key=_storey_order):
        have = {g for e in held if s in (e.get("storeys") or []) or "all" in (e.get("storeys") or [])
                for g in FINISHES if str(e.get("group")) == g}
        for g, what in FINISHES.items():
            if g not in have:
                misses.append(f"storey {s}: no {what} finish")
        st[s] = {"have": sorted(have), "plans": drawn.get(s, [])}
    # W1.64: a storey a plan draws with rooms has skirtings (3.2.1 m), an entry or a question; a painted kind needs
    # its decoration (3.2.1 m2)
    report["storeys"] = st
    # W1.80 (K24): rooms on a sheet whose storey cannot be read are a question in the inventory, never a guess
    asked = {(q.get("page"), q.get("text")) for q in ks.get("questions") or []}
    sq = storey_rooms(inp)[1]
    for q in sq:
        if (q["page"], q["text"]) not in asked:
            misses.append(f"storeys: {q['text']}; no question")
    report["storey_questions"] = [q["text"] for q in sq]
    # W1.81 (K26): the skirting itself, in m: a decoration entry (m2) alone no longer holds a storey; a plan with
    # rooms and no storey in its title or views ("Proposed Plan") needs one too
    skirt, sk = [e for e in held if e["node"] in SKIRTING_NODES], {}
    run_m = [e for e in skirt if e["node"] not in SKIRTING_DECORATION]
    for s in sorted(drawn, key=_storey_order):
        sk[s] = sorted({e["node"] for e in skirt if s in (e.get("storeys") or []) or "all" in (e.get("storeys") or [])})
        if not any(s in (e.get("storeys") or []) or "all" in (e.get("storeys") or []) for e in run_m):
            misses.append(f"skirting: storey {s} drawn with rooms, no skirting entry or question (3.2.1 m)")
    loose = rooms_no_storey(inp)
    if loose and not drawn and not run_m:
        misses.append(f"skirting: plan {loose[0]} drawn with rooms, no skirting entry or question (3.2.1 m)")
    report["skirting_no_storey"] = loose
    if any(e["node"] in PAINTED_SKIRTING for e in skirt) and not any(e["node"] in SKIRTING_DECORATION for e in skirt):
        misses.append("skirting: a painted kind listed, no skirting decoration entry or question (3.2.1 m2)")
    report["skirting"] = sk

    # 4a. sheet kinds and roof parts (W1.59 C7): what a sheet implies that the inventory must hold
    held_nodes = {e["node"] for e in held}
    implied = {}
    fnd = sorted(p["ref"] for p in inp["pages"] if M.sheet_kind(p) == "foundation_plan")
    if fnd:
        ok = bool(held_nodes & RUN_NODES)
        implied["foundation_run"] = {"pages": fnd, "held": ok}
        if not ok:
            misses.append("foundation plan present: no 1.1.1 run entry (m)")
            can_fix(misses[-1], "foundation_run", "1.1.1", "m", RUN_NODES, fnd)
    lean = lean_to_pages(inp)
    if lean:
        ok = bool(held_nodes & FLASHING_NODES)
        implied["abutment_flashing"] = {"pages": lean, "held": ok}
        if not ok:
            misses.append("lean-to roof part abuts a wall: no abutment flashing entry (2.3.2 m)")
            can_fix(misses[-1], "abutment_flashing", "2.3.2", "m", FLASHING_NODES, lean, "lean-to")
    # W1.64: a glazed roof (2.3.5) on a job with walls meets a wall: its abutment flashing (2.3.2 m), as for a lean-to
    walled = [e for e in listed if str(e.get("group")) in ("2.5", "7.1")]
    glazed = [e for e in held if e["node"] in GLAZED_ROOF]
    if glazed and walled:
        ok = bool(held_nodes & FLASHING_NODES)
        pages = sorted({p for e in glazed for p in _sources(e, row_page)})
        implied["glazed_roof_abutment"] = {"pages": pages, "held": ok}
        if not ok and not lean:
            misses.append("glazed roof meets a wall: no abutment flashing entry (2.3.2 m)")
            can_fix(misses[-1], "glazed_roof_abutment", "2.3.2", "m", FLASHING_NODES, pages, "glazed roof")
    # W1.64: new external walls (2.5) on a job that alters an existing building (7.1) meet the old walls: the joint
    # by length (7.1.1 or 2.5.1 m: toothing, wall starters, tie-in) or a junction count
    # W1.67: only where a proposed sheet prints the joint (`junction_shown`); 2.5 and 7.1 entries alone are no evidence
    joint = junction_shown(inp)
    if joint and any(str(e.get("group")) == "2.5" for e in listed) and any(str(e.get("group")) == "7.1" for e in listed):
        ok = bool(held_nodes & JUNCTION_NODES)
        implied["existing_wall_junction"] = {"page": joint[0], "word": joint[1], "held": ok}
        if not ok:
            misses.append("new external walls meet an existing building: no junction entry (7.1.1 or 2.5.1 m)")
            can_fix(misses[-1], "existing_wall_junction", "7.1.1", "m", JUNCTION_NODES, [joint[0]], joint[1])
    report["implied"] = implied

    # 4c. printed items by unit (W1.64): a drawing prints an item NRM 1 measures in m or m2; an entry or a question
    # on a node of that element and unit (an entry of the element in another unit does not hold it)
    pr, shown = {}, printed_items(inp)
    for el, unit, _, only, _ in PRINTED:
        hit = shown.get((el, unit))
        if not hit:
            continue
        may = only if only is not None else _nodes_of(nodes, el, unit) | EXTRA.get(el, set())
        ok = bool(held_nodes & may)
        pr[f"{el} {unit}"] = {"page": hit[0], "word": hit[1], "held": ok}
        if not ok:
            misses.append(f"printed {el} {unit}: '{hit[1]}' on {hit[0]}, no entry or question on a {el} node in {unit}")
            can_fix(misses[-1], f"printed {el} {unit}", el, unit, may, [hit[0]], hit[1])
    report["printed"] = pr

    # 4b. services (W1.46): a services word printed on a drawing (a label, a note, a tag, a schedule row) or a
    # services sheet title needs an entry or a question in its 5.x group; no evidence, no miss (drawings only)
    sv = {}
    have5 = {str(e.get("group")) for e in held}
    for g, (page, word) in services_shown(inp).items():
        ok = g in have5
        sv[g] = {"page": page, "word": word, "held": ok}
        if not ok:
            misses.append(f"services {g}: '{word}' on {page}, no entry or question in group {g}")
    report["services"] = sv

    # 5. elevations: each facing word named has a 2.5 entry that carries it
    walls = [e for e in listed if str(e.get("group")) == "2.5"]
    wall_text = " ".join(K._flat(f"{e['node']} {(e.get('type') or {}).get('label') or ''} "
                                 f"{(nodes.get(e['node']) or {}).get('what', '')}") for e in walls)
    face = {}
    for p in inp["pages"]:
        if M.sheet_kind(p) != "elevation":
            continue
        t = inp["texts"].get(p["ref"], {})
        text = f"{t.get('text', '')} {t.get('notes', '')}"
        for word, carry in FACINGS.items():
            if re.search(rf"\b{word}", text):
                ok = bool(re.search(carry, wall_text))
                face[f"{p['ref']} {word}"] = ok
                if not ok:
                    misses.append(f"elevation {p['ref']} names {word}: no external wall entry (2.5) for it")
    report["elevations"] = face

    # 6. sheets that must yield: each the source of an entry, and its groups have a listed entry
    # every sheet (E71, Florin: no sheet is ignored): a source, a check, a duplicate dropped with its reason, or
    # not ours by its file's reason; a drawn sheet that is none of these is a miss
    src = Counter(p for e in listed for p in _sources(e, row_page))
    chk = Counter(c["page"] for e in listed for c in e.get("checks") or [])
    dropped = {d["page"]: d.get("reason") for d in ks.get("sheets_dropped") or []}
    groups = {str(e.get("group")) for e in listed}
    kinds_seen = Counter()
    roles = Counter()
    for p in all_pages:
        if p["ref"] not in read and p["ref"] not in spec_pages and p["ref"] not in set(inp.get("digested") or ()) \
                and (M.skip_reason(p.get("file")) or document_page(p)):
            roles["not ours"] += 1
    REPORTS = ("drainage_survey", "asbestos_survey", "ground_report")
    served_docs = {p.get("file") for p in inp["pages"] if M.sheet_kind(p) in REPORTS and (src[p["ref"]] or chk[p["ref"]])}
    for p in inp["pages"]:
        kind = M.sheet_kind(p)
        kinds_seen[kind] += 1
        ref = p["ref"]
        if kind in REPORTS and not src[ref] and not chk[ref] and p.get("file") in served_docs:
            roles["check (same report)"] += 1      # a report serves as one document: its other pages check too
        elif src[ref]:
            roles["source"] += 1
        elif chk[ref]:
            roles["check"] += 1
        elif ref in dropped:
            roles["duplicate"] += 1
        elif kind in ("floor_plan", "services_plan", "section", "elevation", "detail", "roof_plan", "foundation_plan",
                      "drainage_plan", "schedule", "drainage_survey", "existing", "planning_image",
                      "asbestos_survey", "ground_report"):
            roles["none"] += 1
            misses.append(f"{kind.replace('_', ' ')} {ref} ({(p.get('title') or '')[:40]}) is no entry's source or "
                          f"check")
        else:
            roles[f"other: {kind}"] += 1
    report["sheet_roles"] = dict(roles)
    for kind in kinds_seen:
        for g in M.yields(kind):
            if not any(x.startswith(g) or x == g.rstrip(".") for x in groups):
                misses.append(f"{kind.replace('_', ' ')} present: no listed entry in group {g}")
    report["sheet_kinds"] = dict(kinds_seen)

    # 7. entries with no source sheet
    none = [e["id"] for e in listed if not _sources(e, row_page)
            and (e.get("type") or {}).get("rung") != "usual"]
    report["no_source"] = none
    for i in none:
        misses.append(f"entry {i} has no source sheet")
    report["entries"] = {"listed": len(listed), "question": sum(e.get("outcome") == "question" for e in ks["entries"]),
                         "not_on_job": sum(e.get("outcome") == "not_on_job" for e in ks["entries"])}
    report["misses"] = misses
    report["fixable"] = fixable
    report["passes"] = not misses
    return report


def by_check(misses: list[str]) -> Counter:
    def kind(m: str) -> str:
        for k, rx in (("sheet not read", r"^sheet "), ("legend no node", r"matches no node"),
                      ("legend catch-all", r"^legend .*catch-all"), ("legend unused", r"^legend .*not used"), ("row catch-all", r"row .*catch-all"),
                      ("row unused", r"row .*not used"), ("storey finish", r"^storey .*: no \w+ finish$"),
                      ("services", r"^services 5\."),
                      ("sheet implies", r"present: no 1\.1\.1|abuts a wall|meets a wall|meet an existing"),
                      ("skirting", r"^skirting: "), ("printed unit", r"^printed \d"),
                      ("legend kind shared", r"for another kind, not stated shared"),
                      ("key typed not_takeoff", r"^key .* typed not_takeoff"),
                      ("elevation facing", r"^elevation .* names"), ("sheet no source", r"no entry's source"),
                      ("group missing", r"present: no listed"), ("entry no source", r"no source sheet")):
            if re.search(rx, m):
                return k
        return "other"
    return Counter(kind(m) for m in misses)


REFUSED = 4                # house exit code: the key set fails test 1 (house refused is 2, a model answer error 3)
REFUSED_FILE = "test1.refused.json"


def run_test1(out: Path, ks_path: Path, dic: dict) -> dict:
    """Test 1 on one frozen key set (its own folder, not the folder `load` guesses)."""
    d = load(out, Path(ks_path).parent)
    return fill_check(d["all_pages"], d["inp"], d["ks"], dic)


def load_accept(path: Path) -> dict:
    """An accept file: {"reason": "why these misses may go on to the house", "misses": ["<miss as test 1 names
    it>", ...]}. A fill report from `--json` has the misses; the reason must be written by the person who accepts."""
    raw = Path(path).read_bytes()
    a = json.loads(raw)
    if not isinstance(a, dict) or not str(a.get("reason") or "").strip():
        raise ValueError(f"{path}: an accept file needs a 'reason'")
    if not isinstance(a.get("misses"), list) or not all(isinstance(m, str) for m in a["misses"]):
        raise ValueError(f"{path}: 'misses' must be a list of test 1 misses, word for word")
    return {"file": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "reason": a["reason"].strip(),
            "misses": a["misses"]}


def gate(out: Path, ks_path: Path, dic: dict, accept: dict | None = None) -> dict:
    """Key set before house (W1.44). `passes` when test 1 has no miss, or every miss is named in `accept`
    (`load_accept`). Test 1 that cannot run (no pages.json, a broken input) never passes: no result, no house.
    `record` is what the house keeps in `_meta.test1`: None for a clean key set (the house file is unchanged)."""
    try:
        rep = run_test1(out, ks_path, dic)
    except (OSError, ValueError, KeyError, TypeError) as x:
        return {"passes": False, "error": f"test 1 could not run on {ks_path}: {type(x).__name__}: {x}",
                "misses": [], "unaccepted": [], "record": None}
    misses = rep["misses"]
    named = set((accept or {}).get("misses") or ())
    unaccepted = [m for m in misses if m not in named]
    record = None
    if misses and not unaccepted:
        record = {"accepted": misses, "reason": accept["reason"], "file": accept["file"], "sha256": accept["sha256"],
                  "by_check": dict(by_check(misses))}
    return {"passes": not unaccepted, "error": None, "misses": misses, "unaccepted": unaccepted, "record": record}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path, help="scan folder: pages.json, transcripts/, specs.json, keyset/")
    ap.add_argument("--job", required=True)
    ap.add_argument("--json", type=Path, help="write the fill report here (laptop only: it names sheets)")
    ap.add_argument("--show", type=int, default=20, help="misses to print")
    a = ap.parse_args(argv)
    d = load(a.out)
    rep = fill_check(d["all_pages"], d["inp"], d["ks"], d["dic"])
    rep["job"], rep["version"] = a.job, d["ks"].get("version")
    if a.json:
        a.json.write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    c = by_check(rep["misses"])
    print(f"{a.job} v{rep['version']}: test 1 {'PASS' if rep['passes'] else 'FAIL'}, {len(rep['misses'])} misses "
          f"{dict(c)}")
    for m in rep["misses"][:a.show]:
        print("  -", m)
    return 0 if rep["passes"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
