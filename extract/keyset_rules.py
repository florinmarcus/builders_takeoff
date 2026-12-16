"""Key set rules by code for rung 5 (W1.34, E53): drawn items the first key sets lumped or left out. No model.

```
rows.json (schedules, by code) + transcripts ──┐
frozen key set ────────────────────────────────┼─► legend_entries   one entry per services legend item (rung legend)
dictionary v2.3 ───────────────────────────────┤   sanitary_entries  bath, basin, WC, shower tray counts from the plans
                                               │   door_entries      each door mark: one entry, node from fire + type
                                               └─► finish_entries    one entry per floor finish on the finish legend
         a lumped entry emptied by a rule becomes a question, counted in the entry that took its work
```

Only drawn items (Florin, 13 Dec 2026): every new entry cites the page that shows it. Each rule leaves an entry the
model already placed alone, and never adds a node the key set already holds in that building.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter

from extract import keyset as K, sheetmap as M

# ---------- shared ----------

STOP = set("a an and at be by for from in into is of on or per the to with within no not any all refer see mm "
           "type level fitting fittings unit point outlet mounted low high energy efficiency rated class location "
           "indicative approved equal separate circuit back up battery min nr item m2 lm".split())
SAME = [(r"\bfused\b", "fuse"), (r"\bdown ?light(er)?s?\b", "downlight"), (r"\bextractor\b", "extract"),
        (r"\btelevision\b", "tv"), (r"\bair ?con(ditioning)?\b", "aircon"), (r"\bco-?ax\b", "tv"),
        (r"\bwi-?fi\b", "wifi"), (r"\bsmoke alarm\b", "smoke detector"), (r"\bheat alarm\b", "heat detector"),
        (r"\blighting\b", "light"), (r"\bluminaire\b", "light"), (r"\bchandelier\b", "pendant light"),
        (r"\buplight\b", "light"), (r"\bstrip ?light\b", "batten light")]


def _words(text: str) -> list[str]:
    text = (text or "").lower()
    for rx, to in SAME:
        text = re.sub(rx, to, text)
    out = []
    for w in re.findall(r"[a-z]+", text):
        w = w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
        if len(w) > 1 and w not in STOP:
            out.append(w)
    return out


def _next_id(ks: dict) -> str:
    n = max([int(m.group(1)) for e in ks["entries"] if (m := re.fullmatch(r"e(\d+)", str(e.get("id"))))] or [0])
    return f"e{n + 1}"


def _ask(ks: dict, entry: str, node: str, kind: str, text: str, page: str | None = None) -> None:
    ks.setdefault("questions", []).append({"id": f"q{len(ks['questions']) + 1}", "entry": entry, "node": node,
                                           "kind": kind, "page": page, "text": text})


def _entry(ks: dict, dic_nodes: dict, node: str, buildings: list, storeys: list, rung: str, page: str | None,
           label: str | None, status: str = "confirmed", locator: dict | None = None, rows: list | None = None,
           **extra) -> dict:
    n = dic_nodes[node]
    e = {"id": _next_id(ks), "node": node, "group": n["group"], "element": n["element"],
         "type": {"status": status, "codes": [], "rung": rung, "axes": dict(n.get("type") or {}), "page": page,
                  "label": label},
         "locator": locator, "buildings": list(buildings), "storeys": list(storeys), "rooms": [],
         "rows": list(rows or []), "outcome": "listed", "flags": [], "unit": n["unit"], "page": None,
         "expect_count": None} | extra
    ks["entries"].append(e)
    return e


def _taken(ks: dict, node: str, building: str) -> dict | None:
    """The entry already on this node in this building (listed or kept as a question), if any."""
    return next((e for e in ks["entries"] if e.get("node") == node and building in (e.get("buildings") or [])
                 and e.get("outcome") in ("listed", "question")), None)


def _retire(ks: dict, e: dict, into: list[str], why: str) -> None:
    """A lumped entry whose work now sits in other entries: a question, counted in the first of them."""
    e["outcome"], e["counted_in"] = "question", into[0]
    _ask(ks, e["id"], e["node"], "other", f"counted in {', '.join(into)}? {why}; this one is not measured unless "
                                          "you say it holds more", (e.get("type") or {}).get("page"))


def _main_building(ks: dict) -> list[str]:
    bs = [b["id"] for b in ks.get("buildings") or [] if b["id"] != "site"]
    return bs[:1]


def _outside(h: dict | None) -> bool:
    """Is a row's holder outside work (on building `site`, or in a site group)? A schedule the key set calls
    `finish` may be an external one (paving, hard landscape: E90, F-011); its rows stay with that holder, as no floor
    finish sits on `site`."""
    return bool(h) and ("site" in (h.get("buildings") or []) or bool(K.SITE_GROUPS.match(str(h.get("group") or ""))))


# ---------- 1. services legends: one entry per legend item ----------

LEGEND_GROUPS = re.compile(r"^5\.")
NOT_ITEM = re.compile(r"\b(flow and return|circuit|supply$|automatic air vent|drain[- ]?off cock)|\b(line|pipe|pipework|route|cable|duct|zone|boundary|refer|denote|indicate|section|"
                      r"setting out|hatch|tray|trunking|run)\b", re.I)


def legend_items(rows: dict, kinds: dict) -> list[dict]:
    """(row, symbol, description, page) for each item of each services legend row. Legends printed in pairs of
    columns (Symbol 1, Description 1, ...) give one item per pair."""
    out = []
    for r in rows["rows"]:
        if kinds.get(r["schedule"]) != "me_legend":
            continue
        cells = r.get("cells") or {}
        names = list(cells)
        sym = [c for c in names if re.match(r"(symbol|abbrev|code|key|hatch)", c, re.I)]
        desc = [c for c in names if re.match(r"(description|meaning|item|notes?)", c, re.I)]
        pairs = list(zip(sym, desc)) if sym and len(sym) == len(desc) else [(None, d) for d in desc]
        for k, (s, d) in enumerate(pairs):
            text = str(cells.get(d) or "").strip()
            if text:
                out.append({"row": r["id"], "item": k + 1, "symbol": str(cells.get(s) or "").strip() if s else "",
                            "text": text, "page": r.get("page")})
    return out


_AKA: dict[str, set[str]] = {}


def _name(nid: str) -> set[str]:
    return set(_words(nid.split(".", 1)[1].replace("_", " "))) | _AKA.get(nid, set())


def _corpus(dic: dict, groups: re.Pattern, unit: str | None = "nr", items: bool = True) -> dict[str, list[str]]:
    """Nodes of the groups by their words. `items` False: only nodes in `unit` (a legend row counts symbols, E80)."""
    out = {}
    for g in dic["groups"]:
        for e in g["elements"]:
            if not groups.match(e["nrm"]):
                continue
            for n in e["nodes"]:
                ok = unit is None or n["unit"] == unit or (items and (n["unit"] == "item" or n.get("aka")))
                if ok and not K.is_general(n):
                    out[n["id"]] = _words(n["id"].split(".", 1)[1].replace("_", " ") + " "
                                          + " ".join(map(str, (n.get("type") or {}).values())) + " " + n["what"]
                                          + " " + " ".join(n.get("aka") or []))
                    _AKA[n["id"]] = set(_words(" ".join(n.get("aka") or [])))   # aka words count as the name
    return out


OUTLET = re.compile(r"\boutlets?\b\W*$", re.I)
GENERIC_HEAD = {"light", "lighting", "fitting", "fittings", "unit", "units", "point", "system", "outlet", "fixture",
                "mounted", "installed", "specialist", "control"}     # E66: a head noun names the item, these do not
KIND_NOUNS = {"light": ("lighting.",), "socket": ("power.",), "switch": ("lighting.", "power.")}  # W1.59 C1: the
# kind an item's head names; a node agrees when its family is the kind's or its words carry the kind
WET = ("cold_water.", "hot_water.", "gas.", "foul_ag.")
MIN_SCORE = 12.0         # below it, a legend item matches no node: no entry, reported (rules register, E53)
SURE_SCORE = 17.0        # at or over it the type is confirmed; between, to confirm with a type question


def pick_node(text: str, corpus: dict[str, list[str]]) -> tuple[str | None, float]:
    """The node whose words best match the item's words, weighted by how rare each word is among the nodes. The
    item is the text before a dash, bracket or comma (the rest is detail). Words of the node's name (its id) count
    three times; its head noun (the item's last word) in the name adds once more. A tie goes to the plainer node
    (fewer words). None under MIN_SCORE."""
    df = Counter(w for ws in corpus.values() for w in set(ws))
    N = len(corpus)
    head = re.split(r"\s[-(/]|\(|,|:|\.\s|\s@|\s(with|in|for|to|over|above|below|or|c/w)\s", text or "",
                    flags=re.I)[0]
    hw = _words(head) or _words(text)
    nouns = [w for w in hw if w not in GENERIC_HEAD]              # "led batten light": the batten, not the light
    words, noun = set(hw), (nouns[-1] if nouns else hw[-1] if hw else None)
    best: list[tuple[float, int, int, str]] = []
    for nid, ws in corpus.items():
        if "electric" in words and nid.startswith(WET):
            continue
        name = _name(nid)
        s = sum(math.log(N / df[w]) * (3 if w in name else 1) for w in words & set(ws))
        if noun in name and df[noun]:
            s += math.log(N / df[noun])
        if name and name <= words:                     # the node's whole name is in the item
            s += 3
        best.append((s, -len(name), -len(ws), nid))
    kinds = set(KIND_NOUNS) & words                     # W1.59 C1: a light is never an aircon unit
    agree = [b for b in best if b[0] > 0 and all(b[3].startswith(KIND_NOUNS[k]) or k in corpus[b[3]]
                                                  for k in kinds)] if kinds else []
    best = agree or best
    named = [b for b in best if noun in _name(b[3]) and b[0] > 0]
    if OUTLET.search(head):                             # E80: the outlet is counted, not the equipment it serves
        named = [b for b in best if "outlet" in b[3] and b[0] > 0] or named
    best = named or best                                # a node named by the item's head noun first
    best.sort(reverse=True)
    if not best or best[0][0] < MIN_SCORE:
        return None, 0.0
    return _detail_node(text, words, noun, corpus, best[0][3], best[0][0])


def _detail_node(text: str, words: set[str], noun: str | None, corpus: dict[str, list[str]], nid: str,
                 score: float) -> tuple[str, float]:
    """W1.100 (K35): the detail after the head ('double socket outlets with integral USB charger socket') names a
    node of the head noun whose whole name the head pick lacks: that node, the more specific kind, never folded into
    the plain one. Only a node's own name words count (its id), all in the item, one of them only in the detail."""
    full = set(_words(text))

    def own(n: str) -> set[str]:
        return set(_words(n.split(".", 1)[1].replace("_", " ")))
    if not noun or own(nid) <= full:
        return nid, score
    spec = [n for n in corpus if n != nid and noun in own(n) and own(n) <= full and own(n) - words
            and n.split(".")[0] == nid.split(".")[0]]
    if not spec:
        return nid, score
    return max(spec, key=lambda n: (len(own(n)), n)), score


def pick_legend(text: str, dic: dict) -> tuple[str | None, float]:
    """A legend item counts symbols: the best nr node (E80). Only an item no nr node takes (a system or an area,
    "underfloor heating system") falls back to any unit."""
    nid, score = pick_node(text, _corpus(dic, LEGEND_GROUPS, items=False))
    return (nid, score) if nid else pick_node(text, _corpus(dic, LEGEND_GROUPS))


def legend_entries(ks: dict, dic: dict, rows: dict, texts: dict) -> list[str]:
    """One entry per services node a legend item names, where the key set has none in that building (rung legend).
    The legend row is the type's source; the symbols are counted per room on the plans (a locator question). Items
    are not row-assigned: one legend row may print several items. Low scores give a type to confirm.
    W1.59 C1: an item whose node a legend entry of the building already holds joins that entry's legend (the share
    is stated, so the house counts both kinds in it), with a locator question; an item another entry counts stays."""
    nodes, kinds = K.dict_nodes(dic), {s["id"]: s.get("kind") for s in ks.get("schedules") or []}
    holder = {r: e for e in ks["entries"] for r in e.get("rows") or []}
    picks: dict[tuple, list] = {}
    for it in legend_items(rows, kinds):
        if NOT_ITEM.search(it["text"]):
            continue
        nid, score = pick_legend(it["text"], dic)
        if not nid:
            continue
        bs = (holder.get(it["row"]) or {}).get("buildings") or _main_building(ks)
        for b in bs:
            if b != "site":
                picks.setdefault((nid, b), []).append(it | {"score": score})
    added = []
    for (nid, b), its in sorted(picks.items()):
        t = _taken(ks, nid, b)
        if t and t.get("legend") and t.get("outcome") == "listed":
            used = {(y.get("row"), y.get("item")) for e in ks["entries"] if e.get("outcome") == "listed"
                    for y in e.get("legend") or []}
            join = [x for x in its if (x["row"], x["item"]) not in used]
            if join:                               # W1.59 C1: the share is stated, so the house sums both kinds
                t["legend"] = t["legend"] + [{"row": x["row"], "item": x["item"], "symbol": x["symbol"],
                                              "text": x["text"]} for x in join]
                names = "; ".join(sorted({x["text"] for x in join}))[:300]
                _ask(ks, t["id"], nid, "locator", f"count the symbols of these legend items too, in this entry "
                                                  f"(they share its node): {names}", join[0]["page"])
                added.append(t["id"])
            continue
        if t:
            continue
        top = max(its, key=lambda x: x["score"])
        sure = top["score"] >= SURE_SCORE and K._label_check("x", top["page"], top["text"], texts) is None
        e = _entry(ks, nodes, nid, [b], ["all"], "legend", top["page"], top["text"] if sure else None,
                   status="confirmed" if sure else "to_confirm",
                   legend=[{"row": x["row"], "item": x["item"], "symbol": x["symbol"], "text": x["text"]}
                           for x in its])
        names = "; ".join(sorted({x["text"] for x in its}))[:300]
        _ask(ks, e["id"], nid, "locator", f"count each symbol of this legend item per room on the plans "
                                          f"(legend {top['page']}: {names})", top["page"])
        if not sure:
            _ask(ks, e["id"], nid, "type", f"is the legend item '{names}' a {nodes[nid]['what']}? Placed by its "
                                           "words only", top["page"])
        added.append(e["id"])
    return added


# ---------- 2. sanitary appliances: a count entry per kind, from the plans ----------

SANITARY = [  # node, words that name it, rooms that hold it, nodes that already count it, nodes that rule it out
    ("sanitary.bath_nr", r"\bbath\b(?!room)", r"\bbath(room)?\b", ("sanitary.bath_nr",), ()),
    ("sanitary.basin_nr", r"\b(basin|whb|wash ?hand)", r"\b(bath(room)?|en-?suite|ens\b|wc|w\.c\.|cloak(room)?|"
     r"shower room)", ("sanitary.basin_nr",), ()),
    ("sanitary.wc_nr", r"\b(wc|w\.c\.|toilet)\b", r"\b(bath(room)?|en-?suite|ens\b|wc|w\.c\.|cloak(room)?|toilet)",
     ("sanitary.wc_nr", "sanitary.wc_wall_hung_nr"), ()),
    ("sanitary.shower_tray_nr", r"\bshower tray\b", r"\b(shower|en-?suite)", ("sanitary.shower_tray_nr",),
     ("sanitary.level_shower_nr", "sanitary.wet_room_former_nr")),
]
LUMPED = ("sanitary.fittings_item", "sanitary.general_item", "sanitary.general_nr")


def sanitary_entries(ks: dict, dic: dict, pages: list[dict], texts: dict) -> list[str]:
    """Where the key set lumps sanitary appliances in one entry, a count entry per kind (bath, basin, WC, shower
    tray) the plans show a room for; the lumped entry becomes a question, counted in them."""
    nodes = K.dict_nodes(dic)
    lumped = [e for e in ks["entries"] if e.get("node") in LUMPED and e.get("outcome") == "listed"]
    if not lumped:
        return []
    have = {e["node"] for e in ks["entries"] if e.get("outcome") in ("listed", "question")}
    plans = [p for p in pages if (p.get("kind") or "") == "plan"]
    added = []
    for nid, word, rooms, counted, ruled_out in SANITARY:
        if have & set(counted) or have & set(ruled_out):
            continue
        hit = None
        for rx in (word, rooms):
            for p in plans:
                m = re.search(rx, texts.get(p["ref"], {}).get("text", ""), re.I)
                if m:
                    hit = (p["ref"], m.group(0))
                    break
            if hit:
                break
        if not hit:
            continue
        src = lumped[0]
        e = _entry(ks, nodes, nid, src["buildings"], src.get("storeys") or ["all"], "plan_label", None, None,
                   status="to_confirm", locator={"page": hit[0], "what": "room", "label": hit[1]})
        _ask(ks, e["id"], nid, "type", f"which {nodes[nid]['what']}? The plans draw it; its type is not named",
             hit[0])
        added.append(e["id"])
    if len(added) >= 2:                                 # one kind split out leaves the lump holding the rest
        for e in lumped:
            _retire(ks, e, added, "sanitary appliances are counted by kind on the plans")
        return added + [e["id"] for e in lumped]
    return added


# ---------- 3. doors: each mark in one entry; the node from the schedule's fire rating and type ----------

DOOR_TEXT = re.compile(r"^(location|room|door ?type|type|comments?|notes?|remarks?|description)\b", re.I)


def door_node(row: dict) -> str:
    """The 2.8.1 node of a door schedule row: fire rating from its fire column (FD20, FD30, FD60, else none); kind
    from its location, type and comment columns only (not handing or opening sizes): riser, cupboard or store,
    flat entrance, communal, pair (a pair, double doors, french doors: two leaves; W1.105), pocket, an opening with
    no leaf, else a room door."""
    cells = " ".join(str(v) for k, v in (row.get("cells") or {}).items() if DOOR_TEXT.match(str(k)))
    fire = str((row.get("axes") or {}).get("fire") or "")
    f = "fd20" if re.search(r"20", fire) else "fd30" if re.search(r"30", fire) else \
        "fd60" if re.search(r"60", fire) else "none"
    t = f"{(row.get('axes') or {}).get('location') or ''} {cells}".lower()
    if re.search(r"\briser\b", t):
        return f"int_door.riser_{f}"
    if re.search(r"\b(cupboard|cup'?d|cpd|cup|store|storage|coats|airing|cloaks?)\b", t):
        return f"int_door.cupboard_or_store_{f}"
    if re.search(r"\bflat entrance\b|\bentrance door\b", t):
        return f"int_door.flat_entrance_{f}"
    if re.search(r"\b(communal|corridor|lobby)\b", t):
        return f"int_door.communal_{f}"
    if re.search(r"\b(pairs?|double doors?|french doors?)\b", t):
        return f"int_door.room_pair_{f}"
    if re.search(r"\bpocket\b|\bsliding\b", t) and f == "none":
        return "int_door.room_pocket_none"
    if re.search(r"\barch(way)?\b|\bopening only\b|\bno door\b", t) and f == "none":
        return "int_door.room_opening_nr"
    return f"int_door.room_{f}"


FIRES = ("none", "fd20", "fd30", "fd60", "fd90")


def _kind(node: str) -> tuple[str, str | None]:
    head, _, last = node.rpartition("_")
    return (head, last) if last in FIRES else (node, None)


def _keep_kind(rule: str, held: str, nodes: dict) -> str:
    """The schedule sets the fire rating. The kind of door comes from the schedule's words when they name one;
    when they only give a room, the kind the key set already holds stays (it read the plans), at the new rating."""
    (rk, rf), (hk, hf) = _kind(rule), _kind(held)
    if rk == "int_door.room" and hk.startswith("int_door.") and hk != rk and hf is not None:
        kept = f"{hk}_{rf}"
        return kept if kept in nodes else rule
    return rule


def _mark(tag) -> str:
    """A door mark as printed, case and spaces aside: not the normalised tag, which reads D0-03 and D1-03 alike."""
    return re.sub(r"\s+", "", str(tag or "")).upper()


def door_marks_twice(ks: dict, rows: dict, kinds: dict) -> list[str]:
    """Code check: a door mark (a door schedule row's tag, or a mark in an entry's type codes) in two listed
    entries of internal doors (2.8)."""
    tag = {r["id"]: _mark(r.get("tag")) for r in rows["rows"] if kinds.get(r["schedule"]) == "door"}
    seen: dict[str, str] = {}
    out = []
    for e in ks.get("entries") or []:
        if e.get("outcome") != "listed" or not str(e.get("element") or e.get("group") or "").startswith("2.8"):
            continue
        marks = {tag[r] for r in e.get("rows") or [] if tag.get(r)} | {_mark(c) for c in
                                                                        (e.get("type") or {}).get("codes") or []}
        for m in sorted(marks):
            if m in seen and seen[m] != e["id"]:
                out.append(f"{e['id']}: door mark {m} is also in {seen[m]}")
            seen.setdefault(m, e["id"])
    return out


def door_entries(ks: dict, dic: dict, rows: dict) -> list[str]:
    """Every internal door row of a door schedule moves to the entry of its node (fire rating and type from the
    row); a new entry where the building has none. Each entry's codes become its rows' marks. An entry left with
    no rows becomes a question, counted in the entry that took most of them."""
    nodes, kinds = K.dict_nodes(dic), {s["id"]: s.get("kind") for s in ks.get("schedules") or []}
    by_row = {r["id"]: r for r in rows["rows"]}
    holder = {r: e for e in ks["entries"] for r in e.get("rows") or []}
    moved: dict[str, Counter] = {}
    changed = []
    for r in rows["rows"]:
        h = holder.get(r["id"])
        if kinds.get(r["schedule"]) != "door" or not h or h.get("outcome") != "listed" \
                or not str(h.get("group") or "").startswith("2.8"):
            continue
        nid = _keep_kind(door_node(r), h["node"], nodes)
        if nid not in nodes or nid == h["node"]:
            continue
        b = h["buildings"][0]
        t = _taken(ks, nid, b)
        if t and t.get("outcome") != "listed":
            continue
        raw = K._flat((r.get("axes") or {}).get("fire", ""))
        if t and any(K._flat(by_row[x]["axes"].get("fire", "")) != raw for x in t.get("rows") or [] if x in by_row):
            continue                                       # one entry reads one fire rating (check_axes)
        if not t:
            t = _entry(ks, nodes, nid, h["buildings"], h.get("storeys") or ["all"], "schedule_column", r["page"],
                       r.get("tag"), locator=h.get("locator"))
            if not h.get("locator"):
                _ask(ks, t["id"], nid, "locator", "where are these doors on the plans?", r["page"])
            changed.append(t["id"])
        h["rows"].remove(r["id"])
        t["rows"].append(r["id"])
        holder[r["id"]] = t
        moved.setdefault(h["id"], Counter())[t["id"]] += 1
        changed.append(t["id"])
    tag = {r["id"]: r.get("tag") for r in rows["rows"]}
    for e in ks["entries"]:
        if str(e.get("group") or "").startswith("2.8") and e.get("rows") and e.get("type"):
            e["type"]["codes"] = sorted({tag[x] for x in e["rows"] if tag.get(x)})
    for hid, to in moved.items():
        h = next(e for e in ks["entries"] if e["id"] == hid)
        changed.append(hid)
        if not h["rows"]:
            h["type"]["codes"] = []
            _retire(ks, h, [k for k, _ in to.most_common()], "its door marks moved to the entries of their fire "
                                                             "rating and type, by the door schedule")
    return sorted(set(changed), key=lambda x: int(x[1:]))


# ---------- 4. floor finishes: one entry per finish on the finish legend ----------

FINISHES = [  # first match wins: the specific before the general
    (r"\bstair|runner|nosing", None), (r"\bmicro ?cement", "floor_finish.microcement_finish"),
    (r"\bresin\b", "floor_finish.resin_finish"), (r"\b(marble|stone|limestone|travertine|slate)\b",
                                                  "floor_finish.stone_tile"),
    (r"\b(vinyl|lvt|lino|safety floor)", "floor_finish.vinyl_finish"), (r"\bcarpet", "floor_finish.carpet_finish"),
    (r"\b(porcelain|ceramic|tiles?|checker|quarry)\b", "floor_finish.tiles_tile"),
    (r"\b(timber|oak|plank|engineered|wood|parquet|herringbone floor)", "floor_finish.timber_finish"),
    (r"\bmat(ting)?\b", "floor_finish.matting_finish"), (r"\bscreed\b", "floor_finish.sand_cement_screed"),
    (r"\bpaint", "floor_finish.floor_paint")]


def finish_node(text: str) -> str | None:
    for rx, nid in FINISHES:
        if re.search(rx, text or "", re.I):
            return nid
    return None


def finish_entries(ks: dict, dic: dict, rows: dict, texts: dict) -> list[str]:
    """Rows of a floor finish schedule or legend move to the entry of their finish's node (one per node per
    building, the contract's rule); the entry lists its finishes, one per row text, so a draft writes a line each.
    An entry left with no rows becomes a question, counted in the entries that took them."""
    nodes, kinds = K.dict_nodes(dic), {s["id"]: s.get("kind") for s in ks.get("schedules") or []}
    holder = {r: e for e in ks["entries"] for r in e.get("rows") or []}
    moved: dict[str, Counter] = {}
    changed = []
    for r in rows["rows"]:
        if kinds.get(r["schedule"]) != "finish":
            continue
        text = max((str(v) for v in (r.get("cells") or {}).values()), key=len, default="")
        nid = finish_node(text)
        h = holder.get(r["id"])
        if not nid or nid not in nodes or (h and h.get("node") == nid) or _outside(h):
            continue
        bs = (h or {}).get("buildings") or _main_building(ks)
        t = _taken(ks, nid, bs[0])
        if t and t.get("outcome") != "listed":
            continue
        if not t:
            ok = K._label_check("x", r["page"], text, texts) is None
            t = _entry(ks, nodes, nid, bs, ["all"], "legend", r["page"] if ok else None, text if ok else None,
                       status="confirmed" if ok else "to_confirm",
                       locator={"page": r["page"], "what": "legend", "label": text} if ok else None)
            if not ok:
                _ask(ks, t["id"], nid, "type", f"which floor finish is '{text}'?", r["page"])
                _ask(ks, t["id"], nid, "locator", "where is this finish on the plans?", r["page"])
            changed.append(t["id"])
        if h:
            h["rows"].remove(r["id"])
            moved.setdefault(h["id"], Counter())[t["id"]] += 1
        t["rows"].append(r["id"])
        holder[r["id"]] = t
        changed.append(t["id"])
        fs = t.setdefault("finishes", [])
        if K._flat(text) not in {K._flat(x) for x in fs}:
            fs.append(text)
    for hid, to in moved.items():
        h = next(e for e in ks["entries"] if e["id"] == hid)
        changed.append(hid)
        if not h["rows"] and h.get("outcome") == "listed":
            _retire(ks, h, [k for k, _ in to.most_common()], "its finishes moved to one entry per finish")
    return sorted(set(changed), key=lambda x: int(x[1:]))


# ---------- all four, as one rebuild ----------

def rung5(ks: dict, dic: dict, inp: dict) -> dict[str, list[str]]:
    rows, texts = inp["rows"], inp["texts"]
    out = {"doors": door_entries(ks, dic, rows), "finishes": finish_entries(ks, dic, rows, texts),
           "sanitary": sanitary_entries(ks, dic, inp["pages"], texts),
           "legend": legend_entries(ks, dic, rows, texts)}
    K.fill_counts(ks, rows)
    return out


# ---------- legend lumps: count each symbol once (fill loop, E56) ----------

def legend_lumps(ks: dict, dic: dict, inp: dict) -> list[str]:
    """An entry holding services legend rows, beside the entries made per legend item, would count symbols twice.
    - A lump (a catch-all, or its items went to two or more item entries): every item has its own entry, so it
      becomes a question, counted in them; else it stays, with `legend_except` naming the items counted elsewhere.
    - One item entry only, on a services node: the key set read that row in context, so its entry stays and the
      item entry made by words becomes a question, counted in it.
    Rows never move: each stays in one entry."""
    rows = inp["rows"]
    kinds = {s["id"]: s.get("kind") for s in ks.get("schedules") or []}
    sched = {r["id"]: r["schedule"] for r in rows["rows"]}
    items: dict[str, list] = {}
    for it in legend_items(rows, kinds):
        items.setdefault(it["row"], []).append(it)
    by = {e["id"]: e for e in ks["entries"]}
    listed = {e["id"] for e in ks["entries"] if e.get("outcome") == "listed"}
    # an item entry counted in its twin (resolve_conflicts: a power consumer unit in the mains_dist one, W1.69)
    # still owns its legend row, through the entry it is counted in
    owner = {(x["row"], x.get("item")): e["id"] if e["id"] in listed else e["counted_in"] for e in ks["entries"]
             if e["id"] in listed or e.get("outcome") == "question" and e.get("counted_in") in listed
             for x in e.get("legend") or []}
    changed = []
    for e in list(ks["entries"]):
        if e.get("outcome") != "listed" or e.get("legend") or not e.get("rows"):
            continue
        mine = [it for r in e["rows"] if kinds.get(sched.get(r)) == "me_legend" for it in items.get(r, [])
                if not NOT_ITEM.search(it["text"])]
        # an item owned through e itself (its twin is counted in e) is held here, not elsewhere: never counted in
        # itself (W1.83, K27)
        own = [o if o != e["id"] else None for o in (owner.get((it["row"], it["item"])) for it in mine)]
        got = {o for o in own if o}
        if not got:
            continue
        lump = K.is_general(K.dict_nodes(dic).get(e["node"]) or {}) or e["node"].endswith(".other") or len(got) >= 2
        if lump and all(own):
            _retire(ks, e, [k for k, _ in Counter(own).most_common()], "each services legend item on its rows has its "
                                                                         "own entry, counted per room")
            changed.append(e["id"])
        elif lump:
            e["legend_except"] = [{"row": it["row"], "item": it["item"], "entry": o} for it, o in zip(mine, own) if o]
            changed.append(e["id"])
        elif str(e.get("group", "")).startswith("5"):
            o = by[next(iter(got))]
            if all(x["row"] in e["rows"] for x in o.get("legend") or []):
                _retire(ks, o, [e["id"]], "the key set holds this legend row on a services node already")
                changed.append(o["id"])
    return changed


# ---------- every listed entry has a source sheet (fill loop, E59) ----------

def _page_words(text: str) -> set[str]:
    return {w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w
            for w in re.findall(r"[a-z]+", text.lower())}


def entry_sources(ks: dict, dic: dict, inp: dict) -> list[str]:
    """Rule 4 (never invent a quantity): a listed entry that cites no sheet, no row and no legend row gets the page
    where all of its node's own words are printed: a sheet whose kind yields its group, or a spec item's page. With
    no such page it is a usual item: outcome question, for the estimator, never measured by itself."""
    from evals.drawing_tags import node_words
    from extract import fillcheck as F, sheetmap as M
    nodes = K.dict_nodes(dic)
    row_page = {r["id"]: r.get("page") for r in inp["rows"]["rows"]}
    cands = []                                            # (ref, group prefixes, words)
    for p in inp["pages"]:
        t = inp["texts"].get(p["ref"], {})
        cands.append((p["ref"], M.yields(M.sheet_kind(p)), _page_words(f"{t.get('text', '')} {t.get('notes', '')}")))
    for s in inp.get("specs") or []:
        cands.append((s.get("page"), ("",), _page_words(" ".join(str(s.get(k) or "") for k in
                                                                    ("section", "item", "spec")))))
    changed = []
    for e in ks["entries"]:
        if e.get("outcome") != "listed" or F._sources(e, row_page):
            continue
        n = nodes.get(e.get("node")) or {}
        own, g = node_words(n), f"{e.get('group') or n.get('group') or ''}."
        hit = next((ref for ref, ys, ws in cands if ref and own and own <= ws
                    and any(g.startswith(y if y.endswith(".") or not y else y + ".") for y in ys)), None) \
            or K.named_on(n, inp["texts"], inp["rows"])     # E80: a line naming it is a source too
        if hit:
            e["page"] = hit
        else:
            e["outcome"] = "question"
            e.setdefault("type", {})["rung"] = "usual"
            _ask(ks, e["id"], e["node"], "other", "no sheet or spec item names this: is it on the job? A usual item "
                                                  "for the estimator, not measured unless you say so")
        changed.append(e["id"])
    return changed


# ---------- also measured as: a second quantity where the drawings give both (E62) ----------

SIZE_COL = re.compile(r"width|size|length|w ?x ?h|opening|leaf|depth|height|area|dimension", re.I)
COUNT_WHAT = {"tag", "legend", "symbol", "code", "mark"}
DRAWN = {"floor_plan", "elevation", "section", "detail", "roof_plan", "foundation_plan", "site_plan", "services_plan",
         "drainage_plan"}


def also_measured(ks: dict, dic: dict, inp: dict) -> list[str]:
    """Dictionary 2.4 keeps one node per item in NRM 1's unit. Where the drawings give the item in a twin's unit
    as well, the entry carries a second quantity, `also`, from the same source; NRM's unit stays first.
    - nr: a count on the drawings: schedule rows, legend items, tags or symbols, or the item drawn on a sheet;
    - m, m2, m3: a size on the drawings: a schedule size column with a number, or the item drawn on a sheet to scale;
    - item: only a sanitary set (5.1) that is also counted. A lump sum with no count stays a known gap."""
    from extract import sheetmap as M
    nodes = K.dict_nodes(dic)
    rows = {r["id"]: r for r in inp["rows"]["rows"]}
    kind = {p["ref"]: M.sheet_kind(p) for p in inp["pages"]}
    changed = []
    for e in ks["entries"]:
        n = nodes.get(e.get("node")) or {}
        if e.get("outcome") != "listed" or not n.get("also_units"):
            continue
        rs = [rows[r] for r in e.get("rows") or [] if r in rows]
        loc = e.get("locator") or {}
        drawn = any(kind.get(p) in DRAWN for p in (loc.get("page"), e.get("page"), (e.get("type") or {}).get("page")))
        count = bool(rs or e.get("legend") or str(loc.get("what") or "").lower() in COUNT_WHAT or drawn)
        size = any(SIZE_COL.search(c) and re.search(r"\d", str(v)) for r in rs for c, v in r["cells"].items()) \
            or drawn
        got = []
        for u in n["also_units"]:
            if (u == "nr" and count) or (u in ("m", "m2", "m3") and size) or \
                    (u == "item" and count and str(n.get("group", "")).startswith("5.1")):
                got.append({"unit": u, "as": "also measured as", "source": "same as the entry",
                            "count": sum(r["count"] for r in rs) if u == "nr" and rs else None})
        if got and got != e.get("also"):
            e["also"] = got
            changed.append(e["id"])
    return changed


# ---------- finish schedule rows: an entry by the type named, or not ours (E64) ----------

NOT_WORK = re.compile(r"setting[ -]?out|\brefer to\b|\bsee (the )?(schedule|drawing)|\bdatum\b|\bnorth\b|"
                      r"\bgrid line|\bexisting to remain\b", re.I)
FINISH_ROW = [  # finish schedule rows the floor finish words do not take: other elements, by the words
    (r"\bstair\b.*\b(carpet|runner)|\b(carpet|runner)\b.*\bstair", ("stair_finish.carpet_finish_m2", "stair_finish.carpet_finish_nr")),
    (r"\bjoinery|\bbuilt[ -]?in|\bwardrobe|\bcupboard unit", ("fittings.timber_item",)),
]


def finish_rows(ks: dict, dic: dict, inp: dict) -> list[str]:
    """A finish schedule or legend row held only by a catch-all (.other):
    - no work (a key to codes, a setting-out mark): `rows_not_ours`, with the reason;
    - a type its words name: the entry of that node (floor finishes by FINISHES, then stair carpet, joinery);
    - no type named: the element's unspecified finish node, type to confirm.
    The node holds once per building; the entry lists the codes."""
    nodes = K.dict_nodes(dic)
    kinds = {s["id"]: s.get("kind") for s in ks.get("schedules") or []}
    holder = {r: e for e in ks["entries"] for r in e.get("rows") or []}
    changed = []
    for r in inp["rows"]["rows"]:
        h = holder.get(r["id"])
        if kinds.get(r["schedule"]) != "finish" or not h or not str(h["node"]).endswith(".other") or _outside(h):
            continue
        cells = r.get("cells") or {}
        text = max((str(v) for v in cells.values()), key=len, default="")
        code = next((str(v) for k, v in cells.items() if re.search(r"symbol|code|hatch|ref", k, re.I) and v), None)
        h["rows"].remove(r["id"])
        changed.append(h["id"])
        if NOT_WORK.search(text):
            ks.setdefault("rows_not_ours", []).append({"row": r["id"], "reason": "no work: a key or a setting-out "
                                                                                   "mark on the finishes schedule"})
            continue
        nid = finish_node(text)
        from extract.keyset_layers import _pick
        nid = nid if nid in nodes else next((x for rx, ns in FINISH_ROW if re.search(rx, text, re.I)
                                             for x in [_pick(ns, nodes)] if x), None)
        status = "confirmed" if nid else "to_confirm"
        nid = nid or "floor_finish.unspecified_finish"
        bs = h.get("buildings") or _main_building(ks)
        t = _taken(ks, nid, bs[0])
        if not t:
            ok = K._label_check("x", r["page"], text, inp["texts"]) is None and status == "confirmed"
            t = _entry(ks, nodes, nid, bs, ["all"], "legend", r["page"] if ok else None, text if ok else None,
                       status="confirmed" if ok else "to_confirm",
                       locator={"page": r["page"], "what": "legend", "label": text} if ok else None)
            if not ok:
                _ask(ks, t["id"], nid, "type", f"which finish is '{text}'?", r["page"])
                _ask(ks, t["id"], nid, "locator", "where is this finish on the plans?", r["page"])
            t["page"] = r["page"]
            changed.append(t["id"])
        t.setdefault("rows", []).append(r["id"])
        if code:
            tt = t.setdefault("type", {})
            tt["codes"] = sorted(set(tt.get("codes") or []) | {code})
    for e in list(ks["entries"]):
        if e["id"] in changed and str(e["node"]).endswith(".other") and not e.get("rows") \
                and e.get("outcome") == "listed":
            e["outcome"] = "question"
            e.setdefault("type", {})["rung"] = "usual"
            _ask(ks, e["id"], e["node"], "other", "its finish schedule rows went to their own entries: anything "
                                                  "left here?")
    K.fill_counts(ks, inp["rows"])
    return list(dict.fromkeys(changed))


# ---------- openings: count from the schedule rows or the elevation tags, area from the sizes (E65) ----------

OPENING_GROUPS = ("2.6", "2.8")
PART = re.compile(r"sill|\.eo_|board|sealant|trickle|vent|seal|guard|threshold|ironmongery|lintel|blind|restrictor|"
                  r"porch|trim|frame_only|glass", re.I)
UNSTATED = {"unstated", "unspecified", "not_stated", "any"}
W_COL = re.compile(r"width|\bw\b", re.I)
H_COL = re.compile(r"height|\bh\b", re.I)
WXH = re.compile(r"(\d{3,4})\s*[x×]\s*(\d{3,4})")
TAG = {"2.6.1": re.compile(r"\bW[\s-]?\d{1,3}[A-Z]?\b"), "2.6.2": re.compile(r"\bE?D[\s-]?\d{1,3}[A-Z]?\b"),
       "2.8.1": re.compile(r"\bD[\s-]?\d{1,3}[A-Z]?\b")}


def _size_mm(cells: dict) -> tuple[float, float] | None:
    w = h = None
    for k, v in cells.items():
        m = WXH.search(str(v))
        if m and re.search(r"size|w ?x ?h|opening|leaf", k, re.I):
            return float(m.group(1)), float(m.group(2))
        num = re.search(r"\d{3,4}", str(v))
        if num and W_COL.search(k) and "leaf" not in k.lower() and w is None:
            w = float(num.group(0))
        elif num and H_COL.search(k) and "leaf" not in k.lower() and "cill" not in k.lower() and h is None:
            h = float(num.group(0))
    return (w, h) if w and h else None


def _opening(n: dict) -> bool:
    return str(n.get("group", "")).startswith(OPENING_GROUPS) and n.get("element") and not PART.search(n["id"])


def openings(ks: dict, dic: dict, inp: dict) -> list[str]:
    """Every window and door entry (not its parts) cites where it is counted, and carries its count and area.
    1. A typed opening entry with no rows, beside an unstated one of its element that holds the schedule rows: the
       spec or label gave the type the schedule does not; the rows move to it, the unstated entry is counted in it.
    2. With schedule rows: `quantities` {nr: the rows' count, m2: the sum of width x height where the rows give sizes}.
    3. No rows and no schedule of its kind: the locator is an elevation (or plan) printing its tags, what "tag"."""
    from extract import sheetmap as M
    nodes = K.dict_nodes(dic)
    rows = {r["id"]: r for r in inp["rows"]["rows"]}
    listed = [e for e in ks["entries"] if e.get("outcome") == "listed" and _opening(nodes.get(e["node"]) or {})]
    changed = []
    by_el: dict[tuple, list] = {}
    for e in listed:
        by_el.setdefault((nodes[e["node"]]["element"], tuple(e.get("buildings") or [])), []).append(e)
    for (el, _), es in by_el.items():
        loose = [e for e in es if set((nodes[e["node"]].get("type") or {}).values()) & UNSTATED and e.get("rows")]
        typed = [e for e in es if not set((nodes[e["node"]].get("type") or {}).values()) & UNSTATED
                 and not e.get("rows") and (e.get("type") or {}).get("status") == "confirmed"]
        if len(loose) == 1 and len(typed) == 1:
            u, t = loose[0], typed[0]
            t["rows"], u["rows"] = u["rows"], []
            t["locator"] = t.get("locator") or u.get("locator")
            ks["questions"] = [q for q in ks.get("questions") or [] if not (q.get("entry") == t["id"]
                                                                            and q.get("kind") == "locator")]
            _retire(ks, u, [t["id"]], "the schedule rows are the same openings; the type comes from "
                                      f"{(t.get('type') or {}).get('rung')} {(t.get('type') or {}).get('page')}")
            changed += [t["id"], u["id"]]
    pages = [(p["ref"], M.sheet_kind(p), f"{inp['texts'].get(p['ref'], {}).get('text', '')} "
              f"{p.get('tags') or ''}") for p in inp["pages"]]
    for e in [e for e in ks["entries"] if e.get("outcome") == "listed" and _opening(nodes.get(e["node"]) or {})]:
        rs = [rows[r] for r in e.get("rows") or [] if r in rows]
        if rs:
            sizes = [(_size_mm(r["cells"]), r["count"]) for r in rs]
            area = sum(w * h / 1e6 * c for s, c in sizes if s for w, h in [s])
            q = {"nr": sum(r["count"] for r in rs), "m2": round(area, 2) if any(s for s, _ in sizes) else None,
                 "from": "schedule rows" + (", width x height" if any(s for s, _ in sizes) else "")}
            if q != e.get("quantities"):
                e["quantities"] = q
                changed.append(e["id"])
            continue
        rx = TAG.get(nodes[e["node"]]["element"])
        if not rx or (e.get("locator") or {}).get("what") == "tag":
            continue
        hit = next(((ref, m.group(0)) for kind in ("elevation", "floor_plan") for ref, k, t in pages if k == kind
                    for m in [rx.search(t)] if m), None)
        if hit and K._label_check("x", hit[0], hit[1], inp["texts"]) is None:
            e["locator"] = {"page": hit[0], "what": "tag", "label": hit[1]}
            e["quantities"] = {"nr": None, "m2": None, "from": f"tags drawn on {hit[0]}, counted by the house"}
            ks["questions"] = [q for q in ks.get("questions") or [] if not (q.get("entry") == e["id"]
                                                                            and q.get("kind") == "locator")]
            changed.append(e["id"])
    K.fill_counts(ks, inp["rows"])
    return list(dict.fromkeys(changed))


def legend_again(ks: dict, dic: dict, inp: dict) -> list[str]:
    """Rebuild rule `legend25` (E66): the legend rung again on dictionary 2.5 and the head-noun fix, then symbols
    counted once."""
    done = legend_entries(ks, dic, inp["rows"], inp["texts"])
    done += legend_lumps(ks, dic, inp)
    K.fill_counts(ks, inp["rows"])
    return list(dict.fromkeys(done))


# ---------- E80: usual only when nothing names it; legend rows on nr nodes; one opening entry per type ----------

def named_again(ks: dict, dic: dict, inp: dict) -> list[str]:
    """A usual item (outcome question, rung usual, no counted_in) that a transcript, key or legend line names is
    listed again: that page is its source, its type to confirm. The usual question goes; type and locator
    questions stay or are added."""
    nodes = K.dict_nodes(dic)
    changed = []
    for e in ks["entries"]:
        t = e.get("type") or {}
        if e.get("outcome") != "question" or t.get("rung") != "usual" or e.get("counted_in"):
            continue
        n = nodes.get(e.get("node")) or {}
        p = K.named_on(n, inp["texts"], inp["rows"])
        if not p:
            continue
        e["outcome"], e["page"] = "listed", p
        t.update({"rung": "plan_label", "status": "to_confirm", "page": None, "label": None})
        e["type"] = t
        ks["questions"] = [q for q in ks.get("questions") or [] if not (q.get("entry") == e["id"]
                                                                        and q.get("kind") == "other")]
        loc = e.get("locator") or {}
        if loc and K._label_check("x", loc.get("page"), loc.get("label"), inp["texts"]) is not None:
            e["locator"] = None                         # a usual item's old locator may cite only a note
        kinds = {q.get("kind") for q in ks["questions"] if q.get("entry") == e["id"]}
        if "type" not in kinds:
            _ask(ks, e["id"], e["node"], "type", f"named on {p} by its words: is it a {n.get('what')}?", p)
        if "locator" not in kinds and not e.get("locator"):
            _ask(ks, e["id"], e["node"], "locator", f"where is it on the plans? Named on {p}", p)
        changed.append(e["id"])
    return changed


def legend_nr(ks: dict, dic: dict, inp: dict) -> list[str]:
    """A legend entry on a node not counted in nr (an item or other node), or an outlet row on equipment: its rows
    matched again on the nr nodes. A new node: a new entry with the legend rows, the old one counted in it (or, where
    the building already holds the new node, the rows join that entry)."""
    nodes = K.dict_nodes(dic)
    corpus = _corpus(dic, LEGEND_GROUPS, items=False)
    changed = []
    for e in list(ks["entries"]):
        t = e.get("type") or {}
        if e.get("outcome") != "listed" or t.get("rung") != "legend" or not e.get("legend"):
            continue
        n = nodes.get(e["node"]) or {}
        texts = [x["text"] for x in e["legend"] if not NOT_ITEM.search(x["text"])]
        if not texts:                                   # a pipework accessory: in the pipework's rate, left as it is
            continue
        outlet = any(OUTLET.search(x) for x in texts) and "outlet" not in e["node"]
        if n.get("unit") == "nr" and not outlet:
            continue
        nid, score = max((pick_node(x, corpus) for x in texts), key=lambda r: r[1])
        if not nid or nid == e["node"]:
            continue
        b = (e.get("buildings") or _main_building(ks))[0]
        to = _taken(ks, nid, b)
        if to and score < SURE_SCORE:                   # a weak match never joins another entry: left as it is
            continue
        if to and to.get("outcome") == "listed":
            to["legend"] = (to.get("legend") or []) + [x for x in e["legend"] if x not in (to.get("legend") or [])]
        else:
            top = e["legend"][0]
            page = t.get("page")
            sure = score >= SURE_SCORE and page and K._label_check("x", page, top["text"], inp["texts"]) is None
            to = _entry(ks, nodes, nid, e.get("buildings") or [b], e.get("storeys") or ["all"], "legend", page,
                        top["text"] if sure else None, status="confirmed" if sure else "to_confirm",
                        legend=list(e["legend"]))
            _ask(ks, to["id"], nid, "locator", f"count each symbol of this legend item per room on the plans "
                                               f"(legend {page}: {'; '.join(texts)[:300]})", page)
            if not sure:
                _ask(ks, to["id"], nid, "type", f"is the legend item '{'; '.join(texts)[:200]}' a "
                                                f"{nodes[nid]['what']}? Placed by its words only", page)
        e["legend"] = None
        _retire(ks, e, [to["id"]], "a legend row counts symbols: its entry is on an nr node")
        changed += [e["id"], to["id"]]
    K.fill_counts(ks, inp["rows"])
    return list(dict.fromkeys(changed))


TYPE_COL = re.compile(r"^\W*((door|window|opening) ?)?type\b", re.I)
NOT_TYPE_COL = re.compile(r"room|location|level|floor|storey|comment|note|remark|qty|quantit|count|no\.? off",
                          re.I)                         # where a door is, not what it is
MARK_COL = re.compile(r"^\W*((door|window|opening)\s*)?(ref(erence)?|mark|tag|code|no\.?|number|id)\b",
                      re.I)                         # "Door Ref", "Window Reference", "Door No." (P141)


def per_type(ks: dict, dic: dict, inp: dict) -> list[str]:
    """NRM counts enumerated items by type: a window or door entry on several types becomes one entry per type.
    The type is the schedule's type column where it has one, else rows alike in every cell but mark, room and
    comments are one type, named by its first mark; with no rows, each code (tag) in the entry's type. Each entry keeps the node and type source, takes its own rows, codes and a locator
    printing its mark, and carries `type.mark`; quantities follow (rule openings)."""
    from extract import sheetmap as M
    nodes = K.dict_nodes(dic)
    rows = {r["id"]: r for r in inp["rows"]["rows"]}
    pages = [p["ref"] for p in inp["pages"] if M.sheet_kind(p) in ("elevation", "floor_plan")]
    changed = []
    for e in [e for e in ks["entries"] if e.get("outcome") == "listed" and _opening(nodes.get(e["node"]) or {})
              and nodes[e["node"]]["unit"] == "nr" and not (e.get("type") or {}).get("mark")]:
        groups: dict[str, list[str]] = {}
        sigs: dict[str, str] = {}                       # type (type column, or the row's other cells) -> first mark
        rs = [rows[r] for r in e.get("rows") or [] if r in rows]
        for r in rs:
            c = r.get("cells") or {}
            mark = next((str(v).strip() for col, v in c.items() if MARK_COL.search(col) and str(v).strip()), None)
            k = next((str(v).strip() for col, v in c.items() if TYPE_COL.search(col) and str(v).strip()), None) \
                or json.dumps(sorted((col, K._flat(str(v))) for col, v in c.items()
                                     if not (MARK_COL.search(col) or NOT_TYPE_COL.search(col))))
            sigs.setdefault(k, mark or r["id"])
            groups.setdefault(sigs[k], []).append(r["id"])
        if not rs:
            groups = {c: [] for c in (e.get("type") or {}).get("codes") or []}
        if len(groups) < 2:
            continue
        qs = [q for q in ks.get("questions") or [] if q.get("entry") == e["id"]]
        for k, (mark, rids) in enumerate(groups.items()):
            x = e if k == 0 else json.loads(json.dumps(e)) | {"id": _next_id(ks)}
            if k:
                ks["entries"].append(x)
                for q in qs:
                    _ask(ks, x["id"], x["node"], q["kind"], q["text"], q.get("page"))
            x["type"]["mark"] = mark
            x["type"]["codes"] = sorted({str(rows[r].get("tag") or mark) for r in rids}) if rids else [mark]
            x["rows"] = rids
            x.pop("quantities", None)
            loc = x.get("locator") or {}
            if not rids:
                hit = next((p for p in [loc.get("page")] + pages
                            if p and K._label_check("x", p, mark, inp["texts"]) is None), None)
                if hit:
                    x["locator"] = {"page": hit, "what": "tag", "label": mark}
            changed.append(x["id"])
    K.fill_counts(ks, inp["rows"])
    openings(ks, dic, inp)
    return list(dict.fromkeys(changed))


# ---------- finish plans: wall, floor and ceiling finish codes and notes (E68) ----------

FINISH_PLAN = [(r"reflected ceiling|ceiling (plan|layout)", r"^3\.3"), (r"wall finish", r"^3\.1"),
               (r"floor finish", r"^3\.2")]
CODE_LINE = re.compile(r"^\W*([A-Z]{1,2}\d{1,2}[A-Z]?)\b\s*[-:]?\s*(.+)$")


def cite(e: dict, page: str, what: str = "quantity") -> None:
    """Another sheet that shows the entry's item: a check (E71). `what` "quantity": the house measures it again to
    confirm the quantity, a mismatch flagged for the estimator; "type": it confirms the type only (a planning image's
    materials), never a quantity."""
    if page and page not in {(e.get("type") or {}).get("page"), (e.get("locator") or {}).get("page"), e.get("page")}:
        if not any(c["page"] == page for c in e.get("checks") or []):
            e.setdefault("checks", []).append({"page": page, "what": what})
            e["checks"].sort(key=lambda c: c["page"])


def finish_plans(ks: dict, dic: dict, inp: dict) -> list[str]:
    """A finish plan (its title says wall finishes, floor finishes or reflected ceiling) yields its group: each
    code legend line ("W4 porcelain tile finish full height") or note line names a node of the group by its words.
    A node the building lacks: a new entry citing the plan (confirmed when the words are printed and the match is
    sure, else to confirm). A node held: the code joins the entry's codes and the plan is cited."""
    nodes = K.dict_nodes(dic)
    b = _main_building(ks)
    changed = []
    for p in inp["pages"]:
        title = str(p.get("title") or "").lower()
        grp = next((g for rx, g in FINISH_PLAN if re.search(rx, title)), None)
        if not grp or not b:
            continue
        corpus = _corpus(dic, re.compile(grp), unit=None)
        for line in str(p.get("notes") or "").splitlines():
            line = line.strip().strip('-*" ').strip()
            m = CODE_LINE.match(line)
            code, text = (m.group(1), m.group(2)) if m else (None, line)
            if len(text) < 4 or NOT_ITEM.search(text):
                continue
            nid, score = pick_node(text, corpus)
            if not nid or (not code and score < SURE_SCORE):   # a note line must name its item surely
                continue
            t = _taken(ks, nid, b[0])
            if t and t.get("outcome") == "listed":
                if code:
                    tt = t.setdefault("type", {})
                    tt["codes"] = sorted(set(tt.get("codes") or []) | {code})
                cite(t, p["ref"])
                changed.append(t["id"])
                continue
            if t:
                continue
            label = text[:60]
            ok = score >= SURE_SCORE and K._label_check("x", p["ref"], label, inp["texts"]) is None
            e = _entry(ks, nodes, nid, b, ["all"], "plan_label", p["ref"] if ok else None, label if ok else None,
                       status="confirmed" if ok else "to_confirm",
                       locator={"page": p["ref"], "what": "plan_label", "label": label} if ok else None)
            if not ok:
                _ask(ks, e["id"], nid, "type", f"which {nodes[nid]['what']}? On {p['ref']}: {label}", p["ref"])
                _ask(ks, e["id"], nid, "locator", "which rooms, on the finish plan?", p["ref"])
            e["page"] = p["ref"]
            if code:
                e["type"]["codes"] = [code]
            changed.append(e["id"])
    K.fill_counts(ks, inp["rows"])
    return list(dict.fromkeys(changed))


# ---------- opening sheets: window and door schedules, door elevations and heights (E69) ----------

OPENING_SHEET = re.compile(r"\b(window|door)s?\b.*\b(schedule|elevations?|heights?|types?)\b|"
                           r"\b(schedule|elevations?|heights?|types?)\b.*\b(window|door)s?\b", re.I)


def opening_sheets(ks: dict, dic: dict, inp: dict) -> list[str]:
    """A sheet whose title names window or door schedules, elevations, heights or types shows the openings the
    key set already holds: it is cited on every counted window or door entry it names (external, internal, or
    both when the title says only "door"). Traceability only: no entry, count or type changes."""
    changed = []
    for p in inp["pages"]:
        t = str(p.get("title") or "").lower()
        if M.title_kind(p) or not OPENING_SHEET.search(t):
            continue
        heads = (("ext_window.",) if "window" in t else ()) + (
            ("ext_door.",) if "external door" in t else ("int_door.",) if "internal door" in t
            else ("ext_door.", "int_door.") if "door" in t else ())
        for e in ks["entries"]:
            if (e.get("outcome") == "listed" and str(e.get("node", "")).startswith(heads)
                    and (e.get("rows") or (e.get("quantities") or {}).get("nr"))):
                before = len(e.get("checks") or [])
                cite(e, p["ref"])
                if len(e.get("checks") or []) != before:
                    changed.append(e["id"])
    return list(dict.fromkeys(changed))


# ---------- views: every sheet that shows an entry's item is cited on it (E70) ----------

VIEW_KINDS = {"services": ("services_plan", "drainage_plan"), "sections": ("section", "detail"),
              "views": ("floor_plan", "elevation", "roof_plan", "foundation_plan", "site_plan"),
              "exists": ("drainage_survey", "existing", "planning_image"),
              "reports": ("drainage_survey", "asbestos_survey", "ground_report")}
DUP_SAME = 0.85          # page words shared (Jaccard) at or over it, with the same kind and title: the same view


def cite_views(ks: dict, dic: dict, inp: dict, kinds: tuple[str, ...]) -> list[str]:
    """A drawn sheet of these kinds serves each listed entry it shows: the sheet's kind yields the entry's group and
    all of the entry node's own words are printed on it. Its role (sheetmap.role): a source where the entry has
    none and the kind may source it, else a check of the quantity, or of the type only (planning images). A
    dropped duplicate serves nothing. No entry, count or type changes."""
    from evals.drawing_tags import node_words
    from extract import fillcheck as F
    nodes = K.dict_nodes(dic)
    row_page = {r["id"]: r.get("page") for r in inp["rows"]["rows"]}
    dropped = {d["page"] for d in ks.get("sheets_dropped") or []}
    changed = []
    for p in inp["pages"]:
        kind = M.sheet_kind(p)
        if kind not in kinds or p["ref"] in dropped:
            continue
        t = inp["texts"].get(p["ref"], {})
        ws = _page_words(f"{t.get('text', '')} {t.get('notes', '')} {p.get('title') or ''}")
        ys = M.yields(kind) + M.checks(kind)
        for e in ks["entries"]:
            if e.get("outcome") != "listed":
                continue
            n = nodes.get(e.get("node")) or {}
            own, g = node_words(n), f"{e.get('group') or n.get('group') or ''}."
            if not (own and own <= ws and any(g.startswith(y if y.endswith(".") else y + ".") for y in ys)):
                continue
            r = M.role(kind, g)
            if r == "source" and not F._sources(e, row_page):
                e["page"] = p["ref"]
                changed.append(e["id"])
                continue
            before = len(e.get("checks") or [])
            cite(e, p["ref"], "type" if r == "materials" else "quantity")
            if len(e.get("checks") or []) != before:
                changed.append(e["id"])
    return list(dict.fromkeys(changed))


def _norm_title(t: str) -> str:
    t = re.sub(r"\(r\dc\d\)|\*+|[\"'`]|\brev(ision)?\.?\s*\w+\b|\bsheet \d+( of \d+)?\b", " ", str(t or "").lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", t)).strip()


def sheet_roles(ks: dict, dic: dict, inp: dict) -> list[str]:
    """Rebuild rule `sheetroles` (E71, Florin: no sheet is ignored). Old `cited` lists become `checks`. A sheet
    with the same kind and title as another, sharing at least DUP_SAME of its words, is the same view (a duplicate
    revision): dropped, with the sheet it repeats, into `sheets_dropped`; the one an entry already uses is kept,
    else the later. Then survey reports, existing sheets and planning images serve the entries they show."""
    from extract import fillcheck as F
    changed = []
    for e in ks["entries"]:
        for ref in e.pop("cited", None) or []:
            cite(e, ref)
            changed.append(e["id"])
    row_page = {r["id"]: r.get("page") for r in inp["rows"]["rows"]}
    used = {ref for e in ks["entries"] for ref in F._sources(e, row_page)} | \
           {c["page"] for e in ks["entries"] for c in e.get("checks") or []}
    words = {p["ref"]: _page_words(" ".join(str(inp["texts"].get(p["ref"], {}).get(k) or "") for k in ("text", "notes")))
             for p in inp["pages"]}
    groups: dict[tuple, list] = {}
    for p in inp["pages"]:
        kind = M.sheet_kind(p)
        if kind in ("schedule", "notes", "spec", "location_plan") or not _norm_title(p.get("title")):
            continue
        groups.setdefault((kind, _norm_title(p.get("title"))), []).append(p["ref"])
    dropped = []
    for (kind, title), refs in groups.items():
        keep: list[str] = []
        for ref in sorted(refs, key=lambda r: (r not in used, [-int(x) for x in re.findall(r"\d+", r)])):
            a = words[ref]
            twin = next((k for k in keep if a and words[k] and len(a & words[k]) / len(a | words[k]) >= DUP_SAME),
                        None)
            if twin:
                dropped.append({"page": ref, "same_as": twin, "reason": f"same view as {twin}: a duplicate revision"})
            else:
                keep.append(ref)
    ks["sheets_dropped"] = sorted(dropped, key=lambda d: d["page"])
    gone = {d["page"] for d in dropped}
    for e in ks["entries"]:                          # a dropped sheet checks nothing
        if e.get("checks"):
            e["checks"] = [c for c in e["checks"] if c["page"] not in gone]
            if not e["checks"]:
                e.pop("checks")
    changed += cite_views(ks, dic, inp, VIEW_KINDS["exists"])
    return list(dict.fromkeys(changed))


def report_pages(ks: dict, dic: dict, inp: dict) -> list[str]:
    """Rebuild rule `reports` (E72): the survey and ground report pages read by their text layer (extract/reports.py)
    serve the entries they show, by sheetmap role: a drainage survey sources or checks 8.6, an asbestos survey 0.2,
    a ground report's summary checks the foundations. The scan hash now covers reports.json."""
    if inp.get("out"):
        ks.setdefault("hashes", {})["scan"] = K.scan_hash(inp["out"])
    return cite_views(ks, dic, inp, VIEW_KINDS["reports"])



# ---------- existing sheets: strip-out and alteration (E73) ----------

ALTER_NOTE = re.compile(r"\b(remove[ds]?|demolish(ed)?|take[ns]? down|block(ed)? up|infill(ed)?|form(ed)? (new )?"
                        r"opening|break(ing)? out|strip(ped)? out|existing .* to be (removed|demolished))\b", re.I)
ROOM_AREA = re.compile(r"\b([A-Z][A-Z .\-/&]{1,30}?)[,:]?\s+(?:area:?\s*)?(\d{1,3}(?:\.\d)?)\s*m(?:²|2)\b")
AREA_MOVE = 0.10        # a room whose area moves more than this between existing and proposed plans is altered


def _rooms(text: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for name, a in ROOM_AREA.findall(text or ""):
        n = re.sub(r"\s+", " ", name).strip(" .-/&").lower()
        if len(n) >= 2:
            out[n] = out.get(n, 0.0) + float(a)
    return out


def existing_works(ks: dict, dic: dict, inp: dict) -> list[str]:
    """Rebuild rule `existing` (E73). An existing sheet sources strip-out and alteration (0.2, 7.1):
    - each note line on it that says what goes (remove, take down, block up, form opening, break out) names a node
      of 0.2 or 7.1 by its words: a new entry citing the existing sheet, confirmed when sure, else to confirm;
    - with no such note, existing plans whose rooms differ from the proposed plans' (a room gone, new, or its area
      moved more than AREA_MOVE) show an alteration: one strip-out entry, to confirm, citing the existing plan, the
      proposed plan as its check, and the rooms that changed. Never a quantity from the room list: the extents are
      the house's, measured old against new."""
    nodes = K.dict_nodes(dic)
    b = _main_building(ks)
    corpus = _corpus(dic, re.compile(r"^(0\.2|7\.1)"), unit=None)
    existing = [p for p in inp["pages"] if M.sheet_kind(p) == "existing"]
    dropped = {d["page"] for d in ks.get("sheets_dropped") or []}
    existing = [p for p in existing if p["ref"] not in dropped]
    if not existing or not b:
        return []
    changed = []
    for p in existing:
        for line in str(p.get("notes") or "").splitlines():
            line = line.strip().strip('-*" ').strip()
            if not ALTER_NOTE.search(line) or NOT_ITEM.search(line):
                continue
            nid, score = pick_node(line, corpus)
            if not nid or _taken(ks, nid, b[0]):
                continue
            label = line[:60]
            ok = score >= SURE_SCORE
            e = _entry(ks, nodes, nid, b, ["all"], "plan_label", p["ref"], label,
                       status="confirmed" if ok else "to_confirm",
                       locator={"page": p["ref"], "what": "plan_label", "label": label})
            if not ok:
                _ask(ks, e["id"], nid, "type", f"which {nodes[nid]['what']}? On {p['ref']}: {label}", p["ref"])
            e["page"] = p["ref"]
            changed.append(e["id"])
    if changed or _taken(ks, "alter.strip_out_item", b[0]):
        return changed
    plans = [p for p in existing if "plan" in str(p.get("title") or "").lower()]
    proposed = [p for p in inp["pages"] if M.sheet_kind(p) == "floor_plan" and p["ref"] not in dropped]
    if not plans or not proposed:
        return changed
    old, new = {}, {}
    for p in plans:
        old.update(_rooms(inp["texts"].get(p["ref"], {}).get("text", "")))
    for p in proposed:
        for k, v in _rooms(inp["texts"].get(p["ref"], {}).get("text", "")).items():
            new[k] = max(new.get(k, 0.0), v)
    if not old or not new:
        return changed
    moved = sorted(k for k in set(old) | set(new)
                   if k not in old or k not in new or abs(old[k] - new[k]) > AREA_MOVE * max(old[k], new[k]))
    if not moved:
        return changed
    e = _entry(ks, nodes, "alter.strip_out_item", b, ["all"], "plan_label", plans[0]["ref"], None,
               status="to_confirm", locator={"page": plans[0]["ref"], "what": "existing against proposed",
                                             "label": ", ".join(moved[:12])})
    e["page"] = plans[0]["ref"]
    cite(e, proposed[0]["ref"])
    _ask(ks, e["id"], e["node"], "locator", f"strip-out: rooms that change between the existing plan {plans[0]['ref']} "
                                            f"and the proposed plans: {', '.join(moved[:12])}; which parts go?",
         plans[0]["ref"])
    return changed + [e["id"]]


# ---------- P142: a generic entry takes the type a sheet line prints (tech golden L3, 13 Dec) ----------

TYPE_SKIP = {"general", "unspecified", "unstated", "not", "stated", "given", "extra", "over", "item", "type", "build",
             "whole", "and", "the", "m", "nr"}
LINE_MAX = 160
EXISTING = re.compile(r"\b(existing|demoli|remove|strip out)", re.I)
WHAT_UNSTATED = re.compile(r"not stated|not given|unstated", re.I)
TYPE_FACE_WORDS = {"ext_wall": {"wall", "walls", "leaf"}, "foundation": {"foundation", "foundations", "footing"},
              "slab": {"slab", "floor"}, "roof": {"roof"}, "ceiling": {"ceiling"}}


def _tw_stem(w: str) -> str:
    return w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w


def _tw_words(text: str) -> set[str]:
    return {_tw_stem(w) for w in re.findall(r"[a-z]+", str(text).lower())}


def type_words(node_id: str) -> set[str]:
    """The type a node names, from its id after the element prefix: `ext_wall.brick` -> {brick},
    `low_floor.concrete_slab_m2` -> {concrete, slab}. Unit and generic words dropped."""
    return {_tw_stem(w) for w in re.findall(r"[a-z]+", node_id.split(".", 1)[-1].replace("_", " "))
            if w not in TYPE_SKIP}


def sheet_lines(inp: dict) -> list[tuple[str, str, str, set[str]]]:
    """(page, section, line, words) for every short printed line of the drawings' labels and notes, split at full
    stops and semicolons. Spec items and long paragraphs are left out: a paragraph names many types at once
    (measured on F-011: spec paragraphs and a demolition note typed six entries wrongly)."""
    out = []
    for p in inp.get("pages") or []:
        for sec in ("tags", "notes"):                    # printed words only: "what is drawn" is the reader's
            for ln in re.split(r"\n|(?<=[a-z0-9)])[.;]\s", str(p.get(sec) or "")):
                ln = ln.strip(" -*\"'.")
                ws = _tw_words(ln)
                if len(ws) >= 2 and len(ln) <= LINE_MAX and not EXISTING.search(ln):
                    out.append((p["ref"], sec, ln, ws))
    return out


def typed_from_sheets(ks: dict, dic: dict, inp: dict) -> list[str]:
    """P142: an entry the model put on a general node of an element, where one short printed line names both the
    element (its face: wall, floor, roof...) and every word of a typed node's type (same element, unit and face),
    moves to that typed node; a second typed node so named becomes an entry of its own (the layers of a build-up).
    A label line confirms the type (rung plan_label); a notes line is no rung (N4), so the type stays to confirm with
    a question that quotes it. Plain code: the same sheets give the same nodes. No such line: left to
    `general_to_confirm`."""
    nodes, lines, done = K.dict_nodes(dic), sheet_lines(inp), []
    texts = inp.get("texts") or {}
    for e in list(ks.get("entries") or []):
        n = nodes.get(e.get("node"))
        if not n or not n.get("element") or e.get("outcome") != "listed" or not K.is_general(n):
            continue
        face = TYPE_FACE_WORDS.get(n.get("faces"), _tw_words(str(n.get("faces") or "").replace("_", " ")))
        hits = []
        for nid, m in nodes.items():
            if (m.get("element") != n["element"] or m.get("unit") != n.get("unit") or m.get("faces") != n.get("faces")
                    or K.is_general(m) or WHAT_UNSTATED.search(str(m.get("what"))) or "extra_over" in nid
                    or nid.endswith(".other")):
                continue
            tw = type_words(nid)
            line = next(((pg, sec, ln) for pg, sec, ln, ws in lines if tw and tw <= ws and ws & face), None)
            if line:
                hits.append((nid, line))
        if len(hits) > 1:                               # a node for any material yields to the material named
            hits = [h for h in hits if (nodes[h[0]].get("type") or {}).get("material") != "any"]
        bs = e.get("buildings") or []
        hits = [(nid, ln) for nid, ln in hits if not any(_taken(ks, nid, b) for b in bs)]
        for i, (nid, (pg, sec, ln)) in enumerate(sorted(hits)):
            m = nodes[nid]
            label = ln if sec == "tags" and K._flat(ln) in (texts.get(pg) or {}).get("text", "") else None
            t = ({"status": "confirmed", "codes": [], "rung": "plan_label", "axes": dict(m.get("type") or {}),
                  "page": pg, "label": ln} if label else
                 {"status": "to_confirm", "codes": [], "rung": None, "axes": dict(m.get("type") or {}),
                  "seen": {"page": pg, "label": ln}})
            x = e if i == 0 else json.loads(json.dumps(e)) | {"id": _next_id(ks)}
            x.update({"node": nid, "group": m["group"], "element": m["element"], "unit": m["unit"], "type": t})
            if i:
                ks["entries"].append(x)
            done.append(x["id"])
            ks["questions"] = [q for q in ks.get("questions") or [] if not (q.get("kind") == "type"
                                                                             and q.get("entry") == x["id"])]
            if not label:
                _ask(ks, x["id"], nid, "type", f"{m['what']}: the note on {pg} says \"{ln}\"; is that the type?", pg)
    return done


# ---------- W1.59 C13: no floor finish named, so split the floor by room kind (wet / dry) per storey ----------

WET_ROOM = re.compile(r"\b(bath(room)?|en-?suite|ens|shower( room)?|wc|w\.c\.|cloak(room)?|toilet|wet ?room)\b", re.I)
UNNAMED_FLOOR = ("floor_finish.unspecified_finish", "floor_finish.general_item")


NOT_FINISH_ROOM = re.compile(r"\b(lift|shaft|void|riser|duct|flue|chimney|aperture)\b", re.I)   # W1.128 (K58)


def room_kind(name: str) -> str:
    """'wet' (bathroom, en-suite, shower, WC, cloakroom), 'dry' (rooms and circulation: the dictionary has no
    circulation floor node, so a landing or hall floor is dry), or 'none' (W1.128: a lift, shaft, void, riser, duct
    or aperture is no finish room)."""
    if NOT_FINISH_ROOM.search(name or ""):
        return "none"
    return "wet" if WET_ROOM.search(name or "") else "dry"


def floor_split(ks: dict, dic: dict, inp: dict) -> list[str]:
    """Rebuild rule `floorsplit`. A listed floor finish entry on the unnamed finish node, holding no schedule rows,
    over storeys a proposed plan draws with rooms and no typed floor finish names (`covers`: a screed or membrane is
    a layer under the finish, not one; W1.73, F-007 r7): per storey with both wet and dry rooms,
    one entry for the wet-room floor and one for the rest, each on the unnamed node with its storey, its rooms and a
    mark (one node twice in a building only by mark), type to confirm with a type question. The firm prices a
    wet-room floor apart (tiles, tanking). The old entry keeps the storeys not split, else it is counted in the new
    ones. Drawn rooms only: every new entry cites the plan that names its rooms."""
    from extract import fillcheck as F                  # test 1 reads the same plans with rooms
    nodes = K.dict_nodes(dic)
    if inp.get("rooms") is None:
        inp = inp | {"rooms": F.transcript_rooms(inp["out"]) if inp.get("out") else {}}
    if inp.get("room_views") is None:                  # W1.80: several storeys on one sheet, read from its views
        inp = inp | {"room_views": F.transcript_room_views(inp["out"]) if inp.get("out") else {}}
    drawn = F.drawn_storeys(inp)
    changed = []
    for e in list(ks["entries"]):
        if e.get("node") not in UNNAMED_FLOOR or e.get("outcome") != "listed" or e.get("rows") \
                or (e.get("type") or {}).get("mark"):
            continue
        node = "floor_finish.unspecified_finish"
        have = e.get("storeys") or []
        bs = e.get("buildings") or _main_building(ks)
        made, split = [], []
        for s in sorted(drawn, key=F._storey_order):
            if "all" not in have and s not in have:
                continue
            if _covered(ks, nodes, "floor", bs, s):     # a finish named on this storey: its rooms are not ours
                continue                                # (W1.73: a screed or membrane names no finish)
            rooms = {r: room_kind(r) for r in F.rooms_on(inp, s)}
            wet = sorted(r for r, k in rooms.items() if k == "wet")
            dry = sorted(r for r, k in rooms.items() if k == "dry")
            if not wet or not dry:
                continue
            page = drawn[s][0]
            for kind, names in (("wet", wet), ("dry", dry)):
                n = _entry(ks, nodes, node, bs, [s], "plan_label", page,
                           None, status="to_confirm", locator={"page": page, "what": "room", "label": names[0]})
                n["type"]["mark"] = f"{s} {kind} rooms"
                n["rooms"] = names
                _ask(ks, n["id"], node, "type", f"which floor finish in the {kind} rooms of {s} "
                                                f"({', '.join(names)[:200]})? The drawings name none", page)
                made.append(n["id"])
            split.append(s)
        if not made:
            continue
        rest = [s for s in have if s != "all" and s not in split] if "all" not in have else \
            [s for s in drawn if s not in split]
        e["type"] = dict(e.get("type") or {})          # one node twice in a building only by mark (check_keyset)
        if rest:
            e["storeys"] = sorted(rest, key=F._storey_order)
            e["type"]["mark"] = "storeys not split"
        else:
            e["type"]["mark"] = "split by room kind"
            _retire(ks, e, made, "the floor is split by room kind per storey (wet rooms and the rest)")
        changed += [e["id"]] + made
    return changed


# ---------- W1.73: finishes and skirting from the drawn rooms of every storey (K1a, K1b, K5b) ----------

SURFACES = ("floor", "wall", "ceiling", "skirting")
ROOM_NODE = {"floor": "floor_finish.unspecified_finish", "wall": "wall_finish.unspecified_finish",
             "ceiling": "ceiling.unspecified_finish", "skirting": "floor_finish.unspecified_skirting_m"}
UNNAMED = {"floor": set(UNNAMED_FLOOR), "wall": {"wall_finish.unspecified_finish", "wall_finish.general_item"},
           "ceiling": {"ceiling.unspecified_finish", "ceiling.general_item"},
           "skirting": {"floor_finish.unspecified_skirting_m"}}
SURFACE_WORDS = {"floor": "floor finish", "wall": "wall finish", "ceiling": "ceiling finish", "skirting": "skirting"}
COVER_LAYERS = {"floor": ("finish", "tile", "paint"), "wall": ("board", "finish", "skim", "plaster", "tile", "paint"),
                "ceiling": ("board", "skim", "paint", "finish")}
NOT_A_COVER = {"unspecified", "existing", "adhesive", "membrane", "tanking_membrane", "composite_decking",
               "entrance_matting", "tanking", "tile_backer_board"}
PAINTED_SKIRTING = ("floor_finish.timber_skirting_m", "floor_finish.unspecified_skirting_m")
SKIRTING_PAINT = "floor_finish.skirting_paint_m2"
ROOM_MARK = re.compile(r" (wet|dry) rooms$")


def covers(n: dict, surface: str) -> bool:
    """Does a typed node name the finish a room's surface gets? Read from the dictionary (faces, unit, layer,
    material): a screed, a membrane, a backer board or an adhesive is a layer under the finish, not the finish
    (W1.73: a printed screed made `floorsplit` leave the whole building, F-007 r7)."""
    if (n.get("type") or {}).get("material") in NOT_A_COVER:
        return False
    if surface == "skirting":
        return n.get("faces") == "skirting" and n.get("unit") == "m"
    face = {"floor": "floor", "wall": "wall_lining", "ceiling": "ceiling"}[surface]
    return n.get("faces") == face and n.get("unit") == "m2" and n.get("layer") in COVER_LAYERS[surface]


def _on(e: dict, buildings: list, storey: str) -> bool:
    st = e.get("storeys") or []
    return e.get("outcome") in ("listed", "question") and not e.get("counted_in") \
        and bool(set(e.get("buildings") or buildings) & set(buildings)) and (storey in st or "all" in st)


def _covered(ks: dict, nodes: dict, surface: str, buildings: list, storey: str) -> bool:
    """A typed finish of this surface on this storey, or an entry the room split already made for it."""
    for e in ks["entries"]:
        if not _on(e, buildings, storey):
            continue
        if covers(nodes.get(e.get("node")) or {}, surface):
            return True
        if e.get("node") in UNNAMED[surface] and ROOM_MARK.search(str((e.get("type") or {}).get("mark") or "")):
            return True
    return False


def room_finishes(ks: dict, dic: dict, inp: dict) -> list[str]:
    """Rebuild rule `roomfinish` (W1.73). Every storey a proposed plan draws with rooms has a floor (3.2.1 m2), wall
    (3.1.1 m2) and ceiling (3.3.1 m2) finish and a skirting (3.2.1 m), each split into the wet rooms and the rest
    (marks `<s> wet rooms`, `<s> dry rooms`, the rooms listed), unless a typed finish of that surface is on the
    storey. The house measures them room by room from the drawn rooms (areas; perimeters times height less the
    openings; perimeters less the door widths). No finish named: the type is to confirm with a question, the
    quantity is still the drawn rooms' (rule 4: the area is drawn, the type is the question). An unnamed entry of
    the surface (unspecified or one sum, no schedule rows) gives up the storeys split, retired when none is left.
    A painted kind of skirting (timber or not named) gets its decoration (3.2.1 m2) per storey. Plain code."""
    from extract import fillcheck as F
    nodes = K.dict_nodes(dic)
    if inp.get("rooms") is None:
        inp = inp | {"rooms": F.transcript_rooms(inp["out"]) if inp.get("out") else {}}
    if inp.get("room_views") is None:                  # W1.80: several storeys on one sheet, read from its views
        inp = inp | {"room_views": F.transcript_room_views(inp["out"]) if inp.get("out") else {}}
    drawn = F.drawn_storeys(inp)
    bs = _main_building(ks)
    changed: list[str] = []
    have_q = {(q.get("page"), q.get("text")) for q in ks.get("questions") or []}
    for q in F.storey_rooms(inp)[1]:                  # W1.80 (K24): rooms in no storey: a question, never a guess
        if bs and (q["page"], q["text"]) not in have_q:
            _ask(ks, None, None, "other", q["text"], q["page"])
    if not bs or not drawn:
        return changed
    order = sorted(drawn, key=F._storey_order)
    gave: dict[str, tuple[str, list[str]]] = {}       # unnamed entry id -> (its surface, the storeys it gave up)
    for surface in SURFACES:
        for s in order:
            if _covered(ks, nodes, surface, bs, s):
                continue
            rooms = {r: room_kind(r) for r in F.rooms_on(inp, s)}
            page = drawn[s][0]
            old = [e for e in ks["entries"] if e.get("node") in UNNAMED[surface] and e.get("outcome") == "listed"
                   and not e.get("rows") and _on(e, bs, s)]
            for kind in ("wet", "dry"):
                names = sorted(r for r, k in rooms.items() if k == kind)
                if not names:
                    continue
                node = ROOM_NODE[surface]
                n = _entry(ks, nodes, node, bs, [s], "plan_label", page, None, status="to_confirm",
                           locator={"page": page, "what": "room", "label": names[0]})
                n["type"]["mark"] = f"{s} {kind} rooms"
                n["rooms"] = names
                _ask(ks, n["id"], node, "type", f"which {SURFACE_WORDS[surface]} in the {kind} rooms of {s} "
                                                f"({', '.join(names)[:200]})? The drawings name none; the quantity "
                                                f"is measured from the drawn rooms", page)
                changed.append(n["id"])
            for e in old:
                gave.setdefault(e["id"], (surface, []))[1].append(s)
    by = {e["id"]: e for e in ks["entries"]}
    for eid, (surface, split) in gave.items():
        e = by[eid]
        have = e.get("storeys") or []
        rest = [s for s in (order if "all" in have else have) if s not in split and s != "all"]
        made = [c for c in changed if by[c]["node"] == ROOM_NODE[surface] and by[c]["storeys"][0] in split]
        e["type"] = dict(e.get("type") or {})
        if rest:
            e["storeys"] = sorted(rest, key=F._storey_order)
            e["type"]["mark"] = "storeys not split"
        else:
            e["type"]["mark"] = "split by room kind"
            _retire(ks, e, made, "the storey's rooms are now entries of their own, wet rooms and the rest")
        changed.append(eid)
    for s in order:                                   # a painted skirting needs its decoration
        if not any(_on(e, bs, s) and e.get("node") in PAINTED_SKIRTING for e in ks["entries"]) or \
                any(_on(e, bs, s) and e.get("node") == SKIRTING_PAINT for e in ks["entries"]):
            continue
        page = drawn[s][0]
        names = sorted({r for r in F.rooms_on(inp, s) if room_kind(r) != "none"})
        n = _entry(ks, nodes, SKIRTING_PAINT, bs, [s], "plan_label", page, None, status="to_confirm",
                   locator={"page": page, "what": "room", "label": names[0] if names else None})
        n["type"]["mark"] = f"{s} rooms"
        n["rooms"] = names
        _ask(ks, n["id"], SKIRTING_PAINT, "type", f"skirting decoration on {s}: which paint system? The drawings "
                                                  f"name none; the area is the skirting's", page)
        changed.append(n["id"])
    return changed + [c for c in room_types(ks, dic, inp) if c not in changed]   # W1.95: a type a page names


# ---------- W1.95: the type a page names for a room or a storey (cause K33) ----------
# The plain judge matches exact nodes; an unnamed entry where a schedule, room tag, note or section names the type
# is a lost line. Drawings first, never a guess: no line naming the type, the unnamed entry and its question stay.

SURFACE_WORD = {"floor": re.compile(r"\bfloor(s|ing)?\b", re.I), "wall": re.compile(r"\bwalls?\b", re.I),
                "ceiling": re.compile(r"\bceilings?\b", re.I), "skirting": re.compile(r"\bskirtings?\b", re.I)}
SURFACE_COL = {"floor": re.compile(r"floor", re.I), "wall": re.compile(r"wall", re.I),
               "ceiling": re.compile(r"ceiling", re.I), "skirting": re.compile(r"skirting", re.I)}
ROOM_COL = re.compile(r"\b(room|location|space|area)\b", re.I)
TILE = r"\b(tiles?|tiled|tiling|porcelain|ceramic)\b"
ROOM_TYPES = {  # per surface, first match wins: the specific before the general; a node the dictionary lacks is skipped
    "wall": [(TILE, "wall_finish.tiles_tile"), (r"\bpanelling\b", "wall_finish.timber_panelling_finish"),
             (r"\bmicro ?cement\b", "wall_finish.microcement_finish"),
             (r"\b(plaster ?board|dry ?lin\w*)\b.*\bskim|\bskim\b.*\bplaster ?board", "wall_finish.plasterboard_finish"),
             (r"\bplaster ?board\b", "wall_finish.plasterboard_board"), (r"\bplaster(ed)?\b", "wall_finish.plaster_plaster")],
    "ceiling": [(r"\b(moisture|mr)\b.*\bboard", "ceiling.moisture_plasterboard_board"),
                (r"\bfire\w*\b.*\bboard|\bfireline\b", "ceiling.fire_plasterboard_board"),
                (r"\b(acoustic|soundbloc)\b", "ceiling.acoustic_plasterboard_board"),
                (r"\binsulated plaster ?board\b", "ceiling.insulated_plasterboard_board"),
                (r"\bplaster ?board\b", "ceiling.plasterboard_board")],
    "skirting": [(r"\b(vinyl|coved)\b", "floor_finish.vinyl_skirting_m"), (TILE, "floor_finish.tile_skirting_m"),
                 (r"\b(timber|softwood|hardwood|oak|mdf|pine|ogee|torus|bullnose)\b", "floor_finish.timber_skirting_m")],
}
UPPER_UNNAMED = {"whole": ("upper_floor.not_stated", "upper_floor.general_m2"), "board": ("upper_floor.not_stated_board",)}
UPPER_TYPES = {
    "whole": [(r"\b(i[ -]?joists?|jji|engineered joists?)\b", "upper_floor.i_joist"),
              (r"\b(posi[ -]?joists?|metal web|open web)\b", "upper_floor.metal_web_joist"),
              (r"\b(s\.? ?w\.?|softwood|timber|c16|c24)\b.*\bjoists?\b|\bjoists?\b.*\b(softwood|c16|c24)\b",
               "upper_floor.softwood_joist")],
    "board": [(r"\bchipboard\b", "upper_floor.chipboard_board"), (r"\bosb\b", "upper_floor.osb_board"),
              (r"\b(plywood|ply)\b", "upper_floor.plywood_board")],
}
UPPER_WORD = {"whole": re.compile(r"\bjoists?\b", re.I), "board": re.compile(r"\b(floor(ing)?|deck(ing)?)\b", re.I)}
NOT_UPPER = re.compile(r"\b(ceiling|roof|rafters?|garage)\b", re.I)
ALL_ROOMS = re.compile(r"\b(throughout|all rooms|generally)\b", re.I)
ROOM_WORD = re.compile(r"\b(bath(room)?s?|en[ -]?suites?|shower( room)?s?|wcs?|toilets?|cloak(room)?s?|wet (rooms?|areas?)|"
                       r"bed(room)?s?|kitchens?|living|lounges?|dining|halls?|landings?|utility|utilities|garages?|"
                       r"study|studies|snugs?|stores?|offices?|porch(es)?|conservator(y|ies)|corridors?|stairs?)\b", re.I)
WET_WORDS = re.compile(r"\bwet (rooms|areas)\b", re.I)


def room_type_node(surface: str, text: str, nodes: dict) -> list[str]:
    """Every typed node one text names for a surface (floor by the FINISHES words, a room's finish only: a screed
    or membrane is not, `covers`). Two or more: the text is ambiguous and names none (never a guess)."""
    if surface == "floor":
        hits = [nid for rx, nid in FINISHES if nid and re.search(rx, text, re.I)]
        hits = [h for h in hits if covers(nodes.get(h) or {}, "floor")]
    else:
        hits = [nid for rx, nid in ROOM_TYPES[surface] if re.search(rx, text, re.I)]
        hits = [h for h in hits if h in nodes]
    return list(dict.fromkeys(hits))[:1] if surface != "floor" else list(dict.fromkeys(hits))


def _room_words(name: str) -> set[str]:
    return _tw_words(re.sub(r"en[ -]suite", "ensuite", str(name), flags=re.I)) - {"room"}


def line_rooms(line: str, rooms: list[str]) -> list[str] | None:
    """The rooms one printed line names: each room whose words it holds ('bedrooms' names Bedroom 1 and 2), the wet
    rooms for 'wet rooms' or 'wet areas'; None when it names no room (a storey-wide statement)."""
    ws = _room_words(line)
    hit = [r for r in rooms if _room_words(r) and _room_words(r) <= ws]
    if WET_WORDS.search(line):
        hit += [r for r in rooms if room_kind(r) == "wet" and r not in hit]
    if hit:
        return hit
    if ROOM_WORD.search(line) and not ALL_ROOMS.search(line):
        return []                                      # names a room the plans do not draw (or spell otherwise): none
    return None


def type_statements(inp: dict, nodes: dict) -> list[dict]:
    """What the drawings name, one statement per (source, surface): {surface, node, page, text, room (a schedule's
    room cell, else None), line (a printed line, rooms read from it), sure}. Schedule rows with a room column and a
    surface column (a room finishes schedule) are sure; a label is sure; a notes line is no rung (N4): the type is
    held, to confirm with a question that quotes it."""
    out = []
    sch = {s["id"]: s for s in (inp.get("rows") or {}).get("schedules") or []}
    for r in (inp.get("rows") or {}).get("rows") or []:
        cells = r.get("cells") or {}
        s = sch.get(r.get("schedule")) or {}
        rc = (s.get("roles") or {}).get("location") or next((c for c in cells if ROOM_COL.search(c)), None)
        if not rc or not cells.get(rc):
            continue
        for col, v in cells.items():
            surf = next((k for k, rx in SURFACE_COL.items() if rx.search(col)), None)
            if surf is None and re.search(r"finish", col, re.I):
                surf = "floor"
            if surf and v and col != rc:
                got = room_type_node(surf, str(v), nodes)
                if len(got) == 1:
                    out.append({"surface": surf, "node": got[0], "page": r.get("page"), "text": f"{cells[rc]}: {v}",
                                "cell": str(v), "room": str(cells[rc]), "line": None, "sure": True,
                                "row": r.get("id")})
    for pg, sec, ln, _ws in sheet_lines(inp):
        for surf, rx in SURFACE_WORD.items():
            if not rx.search(ln):
                continue
            got = room_type_node(surf, ln, nodes)
            if len(got) == 1:
                out.append({"surface": surf, "node": got[0], "page": pg, "text": ln, "room": None, "line": ln,
                            "sure": sec == "tags"})
        if NOT_UPPER.search(ln):
            continue
        for part, rx in UPPER_WORD.items():
            if not rx.search(ln):
                continue
            got = list(dict.fromkeys(nid for r_, nid in UPPER_TYPES[part] if re.search(r_, ln, re.I) and nid in nodes))
            if len(got) == 1:
                out.append({"surface": "upper_" + part, "node": got[0], "page": pg, "text": ln, "room": None,
                            "line": ln, "sure": sec == "tags"})
    return out


def _flatname(x: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(x).lower()).strip()


def _typed_by(stmts: list[dict], surface: str, room: str, rooms: list[str]) -> list[dict]:
    """The one statement typing a room's surface: a schedule row naming the room, else a line naming it, else a
    storey-wide line (no room named, or 'throughout'). Two different nodes at the same level: none."""
    lv = {0: [], 1: [], 2: []}
    for s in stmts:
        if s["surface"] != surface:
            continue
        if s["room"] is not None:
            if _flatname(s["room"]) == _flatname(room):
                lv[0].append(s)
            continue
        named = line_rooms(s["line"], rooms)
        if named is not None and room in named:
            lv[1].append(s)
        elif named is None or ALL_ROOMS.search(s["line"]):
            lv[2].append(s)
    for k in (0, 1, 2):
        if lv[k]:
            return lv[k] if len({s["node"] for s in lv[k]}) == 1 else []
    return []


def _typed_entry(ks: dict, nodes: dict, st: dict, bs: list, storeys: list, mark: str | None, rooms: list,
                 locator: dict | None) -> dict:
    """An entry on the typed node a statement names. A schedule row or a label confirms the type (its cell or line
    is the label); a notes line holds the type to confirm, with a question quoting it. The locator is the unnamed
    entry's (its room on the plan)."""
    label = (st.get("cell") or st["text"])[:120]
    n = _entry(ks, nodes, st["node"], bs, storeys, "plan_label" if st["sure"] else None,
               st["page"] if st["sure"] else None, label if st["sure"] else None,
               status="confirmed" if st["sure"] else "to_confirm", locator=locator)
    if mark:
        n["type"]["mark"] = mark
    n["rooms"] = rooms
    if st.get("rows") or st.get("row"):
        n["type"]["rows"] = st.get("rows") or [st["row"]]   # the rows that type it (held once: `_hold_rows`)
    if not st["sure"]:
        n["type"]["seen"] = {"page": st["page"], "label": st["text"][:160]}
        _ask(ks, n["id"], st["node"], "type", f"{nodes[st['node']]['what']}: the note on {st['page']} says "
                                              f"\"{st['text'][:160]}\"; is that the type?", st["page"])
    return n


def room_types(ks: dict, dic: dict, inp: dict) -> list[str]:
    """Rebuild rule `roomtype` (W1.95, cause K33). Where a page names the type of a room's floor, wall, ceiling or
    skirting (a room finishes schedule row, a room tag, a note or spec line naming the room or room kind, or a
    storey-wide line such as 'Ceilings: 12.5mm plasterboard and skim'), the room goes from the unnamed entry
    (`roomfinish`, `floorsplit`) to an entry on the typed node, one per type and storey room kind; the unnamed entry
    keeps only the rooms no page types, with its question, and is retired when none is left. An unnamed upper floor
    (structure or deck) takes the joist or board a section or note line names. Plain code; never a guess: a line
    naming two types for one surface types nothing."""
    from extract import fillcheck as F
    nodes = K.dict_nodes(dic)
    stmts = type_statements(inp, nodes)
    if not stmts:
        return []
    if inp.get("rooms") is None:
        inp = inp | {"rooms": F.transcript_rooms(inp["out"]) if inp.get("out") else {}}
    if inp.get("room_views") is None:
        inp = inp | {"room_views": F.transcript_room_views(inp["out"]) if inp.get("out") else {}}
    bs = _main_building(ks)
    allrooms = list(dict.fromkeys(r for s in F.drawn_storeys(inp) for r in F.rooms_on(inp, s)))
    changed: list[str] = []
    for surface in SURFACES:
        for e in [x for x in ks["entries"] if x.get("node") in UNNAMED[surface] and x.get("outcome") == "listed"
                  and not x.get("rows") and not x.get("counted_in")]:
            storeys = [s for s in e.get("storeys") or [] if s != "all"]
            rooms = list(e.get("rooms") or [])
            if not rooms:                              # a storey-level entry: typed only by a storey-wide line
                st = [s for s in stmts if s["surface"] == surface and s["room"] is None
                      and (line_rooms(s["line"], allrooms) is None or ALL_ROOMS.search(s["line"]))]
                if len({s["node"] for s in st}) != 1:
                    continue
                n = _typed_entry(ks, nodes, st[0], e.get("buildings") or bs, e.get("storeys") or ["all"],
                                 (e.get("type") or {}).get("mark"), [], e.get("locator"))
                _retire(ks, e, [n["id"]], f"the type is printed on {st[0]['page']}")
                changed += [e["id"], n["id"]]
                continue
            by: dict[str, tuple[dict, list[str]]] = {}
            for r in rooms:
                sts = _typed_by(stmts, surface, r, allrooms)
                if sts:
                    st, rs = by.setdefault(sts[0]["node"], (dict(sts[0]), []))
                    rs.append(r)
                    st["rows"] = list(dict.fromkeys((st.get("rows") or []) + [x["row"] for x in sts if x.get("row")]))
            if not by:
                continue
            mark = (e.get("type") or {}).get("mark")
            loc = e.get("locator") or {}
            made = [_typed_entry(ks, nodes, st, e.get("buildings") or bs, storeys or ["all"], mark, sorted(rs),
                                 {"page": loc.get("page"), "what": "room", "label": sorted(rs)[0]}
                                 if loc.get("page") else loc or None)["id"]
                    for _nid, (st, rs) in sorted(by.items())]
            left = [r for r in rooms if not any(r in v[1] for v in by.values())]
            if left:
                ks["questions"] = [q for q in ks.get("questions") or [] if not (q.get("entry") == e["id"]
                                                                                 and q.get("kind") == "type")]
                e["rooms"] = left
                if loc.get("what") == "room":
                    e["locator"] = loc | {"label": left[0]}
                _ask(ks, e["id"], e["node"], "type", f"which {SURFACE_WORDS[surface]} in {', '.join(left)[:200]}"
                                                     f"{' (' + ', '.join(storeys) + ')' if storeys else ''}? "
                                                     f"No page names it; the quantity is measured from the drawn rooms",
                     (e.get("type") or {}).get("page"))
            else:
                _retire(ks, e, made, "every room's type is printed: the rooms are now typed entries")
            changed += [e["id"]] + made
    for part, unnamed in UPPER_UNNAMED.items():          # upper floors: the joist and the deck a page names
        st = [s for s in stmts if s["surface"] == "upper_" + part]
        if len({s["node"] for s in st}) != 1:
            continue
        st, m = st[0], nodes[st[0]["node"]]
        ents = [x for x in ks["entries"] if x.get("node") in unnamed and x.get("outcome") == "listed"]
        if not ents and part == "board":                # a deck named, no deck entry: beside the floor structure
            holder = next((x for x in ks["entries"] if x.get("outcome") == "listed" and str(x.get("node")).startswith(
                "upper_floor.") and (nodes.get(x["node"]) or {}).get("layer") == "whole"), None)
            if holder and not _taken(ks, st["node"], (holder.get("buildings") or bs)[0]):
                changed.append(_typed_entry(ks, nodes, st, holder.get("buildings") or bs,
                                            holder.get("storeys") or ["all"], None, [], holder.get("locator"))["id"])
            continue
        for e in ents:
            if any(_taken(ks, st["node"], b) for b in e.get("buildings") or bs):
                continue
            t = {"status": "confirmed" if st["sure"] else "to_confirm", "codes": [],
                 "rung": "plan_label" if st["sure"] else None, "axes": dict(m.get("type") or {}),
                 "page": st["page"] if st["sure"] else None, "label": st["text"][:120] if st["sure"] else None}
            if not st["sure"]:
                t["seen"] = {"page": st["page"], "label": st["text"][:160]}
            e.update({"node": st["node"], "group": m["group"], "element": m["element"], "unit": m["unit"], "type": t})
            ks["questions"] = [q for q in ks.get("questions") or [] if not (q.get("kind") == "type"
                                                                             and q.get("entry") == e["id"])]
            if not st["sure"]:
                _ask(ks, e["id"], st["node"], "type", f"{m['what']}: the note on {st['page']} says "
                                                      f"\"{st['text'][:160]}\"; is that the type?", st["page"])
            changed.append(e["id"])
    _hold_rows(ks, changed)
    return list(dict.fromkeys(changed))


def _hold_rows(ks: dict, changed: list[str]) -> None:
    """A schedule row is held by one entry (check_keyset): a row no entry holds goes to the first typed entry it
    types (floor before wall, ceiling and skirting); the others cite it in `type.rows`."""
    held = {r for e in ks["entries"] for r in e.get("rows") or []}
    for e in ks["entries"]:
        if e["id"] not in changed or e.get("outcome") != "listed":
            continue
        for r in (e.get("type") or {}).get("rows") or []:
            if r not in held:
                e.setdefault("rows", []).append(r)
                held.add(r)
