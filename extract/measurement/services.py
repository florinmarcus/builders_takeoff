"""Services counts against the scan (W1.55, ADR 0076): the house's per-room services and its symbol counts checked
with what the scan already holds. One job: compare, never count. Domain code: no file, no model, no print.

```
services_findings(key_set, house, nodes, grounds) -> [Finding(entry, text)]
  ├─ wet_rooms_unserved   every wet room the room list names (RS- room sizes, else SYM- rooms) is named by a 5.1 or
  │                       5.6 count (its room, its basis) or by a question; a wet room with none is a finding
  ├─ symbol_counts        an entry whose counts cite a SYM- sheet: no more than the symbols of its own legend kinds
  │                       on those sheets, and no other legend kind named in its basis (two kinds merged)
  ├─ node_symbols_short   per node (W1.60 C1c): the counts of every entry of it, citing SYM- sheets, no fewer than
  │                       the symbols of every legend kind mapped to it there (two kinds, one node: both counted)
  ├─ node_symbols_by_sheet per node and SYM- sheet (W1.113, K48): where the cited sheets' totals agree, the counts
  │                       citing one sheet equal its legend kinds' symbols there, within 0 (a count moved between
  │                       storeys), and a sheet drawing them that no count cites is short (a storey left out)
  ├─ room_sets_differ     per building (W1.60 C3): a room a WC pan or shower count names and no basin count names
  │                       (where basins are counted by room), and no question asks about
  └─ room_sets_unfitted   per room (W1.102): a room the house counts a sanitary room set in (an en-suite) and no
                          count of a fitting the set plainly holds names (WC pan, basin, basin tap, shower or bath;
                          each kind only where the key set lists it): implied (ADR 0079), so a question does not
                          settle it

legend_from_rows(key_set, rows) -> key_set      (P210, W1.120: legend items from me_legend rows, before any check)
legend_items_uncounted(key_set, house, grounds) -> [Finding(entry, text)]       (W1.92: no less than, per item)
     an entry that counts from a symbols sheet (SYM-): every legend item it holds is named by a SYM- count of it
     (basis or ref: the item's words, its symbol or its sheet kind) or by a question; the items left are a finding
     W1.100 (K35): an item whose words carry the whole name of another listed entry's node (and not its own entry's:
     'double socket outlets with integral USB charger socket' in the twin socket entry, a USB socket entry listed)
     is that entry's kind (`held_elsewhere`): never asked for here, and a count here naming it is a finding (folded)
     W1.111 (K47): only a node name of 2+ words, in the item's own element family (x.y), carrying more of the
     item's words than its own entry's node: a strip light is never the strip foundation's
```

A finding is never a number: it goes back to the house call as a fix turn (`house_calls.measure_entries`, soft).
One of `services_findings` still there after the fixes becomes a count question by code
(`house8.services_questions`); one of `legend_items_uncounted` becomes a house problem (`validate_house`, the house
is refused: a legend item dropped is never silent). Rule 4: the check never adds a count itself.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

WET_ROOM = re.compile(r"\b(bath(room)?s?|shower( room)?|wc|w c|toilet|lavatory|en ?suite|wet room|utility|kitchen)\b")
SERVICE_GROUPS = ("5.1", "5.6")          # sanitary installations, space heating: one or more in every wet room
WC_NODES = ("sanitary.wc_nr", "sanitary.wc_wall_hung_nr")
SHOWER_NODES = ("sanitary.shower_tray_nr", "sanitary.level_shower_nr", "sanitary.wet_room_former_nr")
BASIN_NODES = ("sanitary.basin_nr",)
ROOM_SET_NODES = ("sanitary.room_set_item",)
# W1.102: the fittings a sanitary room set (an en-suite, a bathroom) plainly holds, each kind with the nodes that
# count it; the first listed node of a kind gets the finding. Implied by the drawn room, never a usual item.
SET_FITTINGS = (("WC pan", WC_NODES), ("basin", BASIN_NODES), ("basin tap", ("sanitary.basin_tap_nr",)),
                ("shower or bath", ("sanitary.shower_valve_nr",) + SHOWER_NODES + ("sanitary.bath_nr",)))
OTHER_KIND_MIN = 4                       # a legend kind's name shorter than this is not looked for in a basis


@dataclass(frozen=True)
class Finding:
    entry: str | None
    text: str


def norm(s) -> str:
    """Lower case, words only: 'EN-SUITE 2' and 'En suite 2' are one name."""
    t = re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()
    return re.sub(r"\ben ?suite\b", "en suite", t)


def _says(text: str, name: str) -> bool:
    return bool(name) and re.search(rf"(^|\s){re.escape(name)}(\s|$)", text) is not None


def _counts(q: dict) -> bool:
    """A count the symbols checks compare: a number, in nr (W1.120: an m2 of underfloor heating citing the services
    sheet is no symbol count; no unit given: a count, as before)."""
    return isinstance(q.get("value"), (int, float)) and str(q.get("unit") or "nr").lower() == "nr"


def _counted_kind(basis: str, name: str) -> bool:
    """W1.120: a basis counts a legend kind when a number stands within two words of its name ('high level 5',
    '17 double socket'); 'CO symbol in the utility, by the boiler' names the boiler, it does not count it."""
    if not _says(basis, name):
        return False
    n = re.escape(name)
    return re.search(rf"(^|\s)\d+(\s\S+){{0,2}}\s{n}(\s|$)|(^|\s){n}(\s\S+){{0,2}}\s\d+(\s|$)", basis) is not None


ENTRY_ID = re.compile(r"\be\d+\b")


def _moved(house: dict, qs: list[dict], mine: set, grounds: dict) -> list[tuple[dict, list[str]]]:
    """W1.120: counts of other entries a basis names by id ('less the 15 in the en-suites (e338)'): the symbols moved
    to that entry, with the SYM- sheets each cites. The node's counts plus these are what the house counts of it."""
    named = {i for q in qs for i in ENTRY_ID.findall(str(q.get("basis") or ""))} - set(mine)
    return [(q, sorted({str(r).partition(":")[0] for r in q.get("refs") or []
                        if str(r).startswith("SYM-") and str(r).partition(":")[0] in grounds}))
            for q in house.get("quantities") or [] if q.get("entry") in named and _counts(q)]


def _group(e: dict, n: dict) -> str:
    return str(n.get("group") or e.get("group") or "")


def _in_groups(e: dict, n: dict, groups: tuple[str, ...]) -> bool:
    g = _group(e, n)
    return any(g == x or g.startswith(x + ".") for x in groups)


def room_list(grounds: dict) -> list[tuple[str, str]]:
    """(sheet, room name) for every room the scan names: the room sizes step (sized rooms and the labels it did not
    size), or, with no room sizes, the rooms of the symbol counts (outside the building left out)."""
    out: list[tuple[str, str]] = []
    for k, v in sorted(grounds.items()):
        if re.fullmatch(r"RS-[^/]+", str(k)) and isinstance(v, dict) and "rooms" in v:
            out += [(k, r.get("name")) for r in v.get("rooms") or [] if isinstance(r, dict) and r.get("name")]
            out += [(k, nm) for nm in (v.get("sum") or {}).get("not_sized") or []]
    if out:
        return out
    for k, v in sorted(grounds.items()):
        if str(k).startswith("SYM-") and isinstance(v, dict):
            out += [(k, r.get("room")) for r in v.get("rooms") or [] if isinstance(r, dict) and r.get("room")
                    and norm(r.get("room")) != "external"]
    return out


def wet_rooms(grounds: dict) -> Counter:
    """How many rooms of each wet room name (normalised) the room list shows, over every sheet."""
    return Counter(norm(nm) for _, nm in room_list(grounds) if WET_ROOM.search(norm(nm)))


def wet_rooms_unserved(key_set: dict, house: dict, nodes: dict, grounds: dict) -> list[Finding]:
    """A wet room no sanitary or heating count names. Applies only where the house counts (nr) in 5.1 or 5.6: a
    house with none there has nothing to check per room. A room is named by a count's room, by its basis, or by
    any question's text (asked is answered for this check)."""
    entries = {e["id"]: e for e in key_set.get("entries") or []}
    svc = {i for i, e in entries.items() if _in_groups(e, nodes.get(e.get("node")) or {}, SERVICE_GROUPS)}
    counts = [q for q in house.get("quantities") or [] if q.get("entry") in svc and q.get("unit") == "nr"]
    wet = wet_rooms(grounds)
    if not counts or not wet:
        return []
    rooms = Counter(room for _, room in {(q.get("storey"), norm(q.get("room"))) for q in counts if q.get("room")})
    said = " | ".join([norm(q.get("basis")) for q in counts]
                      + [norm(q.get("text") or q.get("question") or q.get("q")) for q in house.get("questions") or []]
                      + [norm(r.get("question")) for r in house.get("results") or [] if r.get("question")])
    out = []
    for name, need in sorted(wet.items()):
        got = rooms.get(name, 0)
        if got < need and not _says(said, name):
            out.append(Finding(None, f"wet room {name!r}: the room list shows {need}, the sanitary and heating counts "
                                     f"(NRM 5.1, 5.6) name {got}: count what is drawn in it, naming the room, or ask "
                                     f"about it; never a count the drawings do not show"))
    return out


def _sheet_kinds(sym: dict) -> list[tuple[str, str]]:
    """(counts key, meaning) of each legend kind a symbols sheet lists."""
    return [(str(x.get("symbol") or ""), str(x.get("meaning") or "")) for x in sym.get("legend") or []
            if isinstance(x, dict) and x.get("symbol")]


def _own_kinds(e: dict, sym: dict) -> set[str]:
    """The sheet's legend kinds (counts keys) the entry's legend items name: by meaning, by short name or by the
    printed symbol, word for word once normalised."""
    mine = {norm(x.get("text")) for x in e.get("legend") or []} | \
           {norm(x.get("symbol")) for x in e.get("legend") or [] if x.get("symbol")} | \
           {norm(a) for x in e.get("legend") or [] for a in x.get("aka") or []}
    mine.discard("")
    return {k for k, m in _sheet_kinds(sym) if norm(k) in mine or norm(m) in mine}


UNIT_WORDS = frozenset({"nr", "m", "m2", "m3", "item", "kg", "t", "general", "other"})


def _node_words(node) -> set[str]:
    """A node's own name, its id's words stemmed: 'power.usb_socket_nr' -> {'usb', 'socket'}; the unit left out.
    A general or other node has no name to carry (empty)."""
    ws = str(node or "").split(".", 1)[-1].split("_")
    if any(w in ("general", "other") for w in ws):
        return set()
    return {_stem(w) for w in ws if w and w not in UNIT_WORDS}


HELD_MIN_WORDS = 2       # W1.111: a node name of one word ('strip') never holds another entry's legend item


def _family(x: dict) -> str:
    """An entry's element family (x.y): its group, else its element's first two parts."""
    return str(x.get("group") or ".".join(str(x.get("element") or "").split(".")[:2]))


def held_elsewhere(item: dict, e: dict, entries: list[dict]) -> dict | None:
    """W1.100 (K35): the other listed entry whose legend kind this item is. Its words (text and symbol) carry the
    whole name of that entry's node and not the whole name of `e`'s node: 'double switched socket outlets with
    integral USB charger socket' is a USB socket, not a twin socket. Same building (or none given). The longest name
    wins. None: the item is `e`'s own.
    W1.111 (K47): the other node's name has 2 words or more (HELD_MIN_WORDS), its entry is in `e`'s element family
    (x.y), and its name carries more of the item's words than `e`'s own node name does. F-007: 'Strip light fitting'
    is never the strip foundation's (one word, 1.1 not 5.8); 'Wall mounted external ... light fitting' stays on the
    external wall light entry (ext_wall_light carries wall and light, as wall_light does)."""
    words = set(_stem(item.get("text")).split()) | set(_stem(item.get("symbol")).split())
    mine = _node_words(e.get("node"))
    if not mine or mine <= words:
        return None
    own = len(mine & words)
    bs, fam = set(e.get("buildings") or []), _family(e)
    hits = [x for x in entries if x.get("id") != e.get("id") and x.get("node") != e.get("node")
            and x.get("outcome", "listed") == "listed"
            and len(n := _node_words(x.get("node"))) >= HELD_MIN_WORDS and n <= words and len(n) > own
            and (not fam or _family(x) == fam)
            and (not bs or not x.get("buildings") or bs & set(x.get("buildings") or []))]
    return max(hits, key=lambda x: (len(_node_words(x.get("node"))), str(x.get("id")))) if hits else None


def own_legend(e: dict, entries: list[dict]) -> dict:
    """The entry with only its own legend items: those another listed entry's node names are left out (W1.100)."""
    if not e.get("legend"):
        return e
    return e | {"legend": [x for x in e["legend"] if not held_elsewhere(x, e, entries)]}


LEGEND_KIND = "me_legend"


def _same_kind(a: str, b: str) -> bool:
    """Two legend rows' words are one kind: the same once normalised, or the same once a printed ' - ' tail is taken
    off one of them ('DATA POINT (CAT 6A)' on one sheet, 'DATA POINT (CAT 6A) - MEDIA PLATE' on the next). 'DOUBLE
    SWITCHED WALL SOCKET' and 'DOUBLE SWITCHED WALL SOCKET HIGH LEVEL' are two kinds (no tail)."""
    head = (lambda t: norm(str(t).split(" - ")[0]))
    na, nb = norm(a), norm(b)
    return bool(na and nb) and (na == nb or na == head(b) or nb == head(a))


def legend_from_rows(key_set: dict, rows: list[dict]) -> dict:
    """P210 (W1.120, K52): the key set with legend items filled from legend rows. An inventory may hold a services
    legend as schedule rows (`rows`, a schedule of kind me_legend; F-012) and not as `legend` items (F-007): every
    symbols check reads `legend` only, so it was blind there. An entry with no `legend` gets one item per me_legend
    row it holds: the row's tag as the symbol (not a tag of one character or a word of the text: a transcribed 'switch' or '2'
    names no kind), its longest other cell as the text (the printed description, which is
    the SYM- legend meaning); a kind printed again in another sheet's legend (the same words, or the same less a printed ' - ' tail; `_same_kind`) is one item: the fuller words its text, the other its `aka`, and any tag kept. `rows`: the rows.json rows (id, tag, cells). Entries with `legend` items, and rows of
    another kind, are left as they are. A new dict; the key set is not changed (it is frozen)."""
    kinds = {s.get("id"): s.get("kind") for s in key_set.get("schedules") or []}
    by_id = {str(r.get("id")): r for r in rows or [] if isinstance(r, dict)}
    out = []
    for e in key_set.get("entries") or []:
        legend_rows = [by_id[str(r)] for r in e.get("rows") or []
                       if kinds.get(str(r).split(".")[0]) == LEGEND_KIND and str(r) in by_id]
        if e.get("legend") or not legend_rows:
            out.append(e)
            continue
        items: list[dict] = []
        for r in legend_rows:
            tag = str(r.get("tag") or "").strip()
            cells = [str(v).strip() for v in (r.get("cells") or {}).values() if str(v).strip() and str(v).strip() != tag]
            text = max(cells, key=len) if cells else tag
            if not (text or tag):
                continue
            sym = tag if len(norm(tag)) >= 2 and not _says(norm(text), norm(tag)) else ""   # 'switch', '2': no name
            same = next((x for x in items if _same_kind(x["text"], text)), None)
            if same is None:
                items.append({"row": r["id"], "item": 1, "symbol": sym, "text": text, "from": "rows"})
                continue
            if norm(text) != norm(same["text"]):         # both wordings name it (`_own_kinds`, `_item_names`)
                short, full = sorted((same["text"], text), key=lambda t: len(norm(t)))
                same["text"], same["aka"] = full, sorted(set(same.get("aka") or []) | {short})
            same["symbol"] = same["symbol"] or sym
        out.append(e | {"legend": items} if items else e)
    return key_set | {"entries": out}


def symbol_counts(key_set: dict, house: dict, grounds: dict, everyone: list[dict] | None = None) -> list[Finding]:
    """An entry with legend items whose counts cite a symbols sheet (SYM-<ref>): its total is no more than the
    symbols of its own legend kinds on the cited sheets, and its basis names no other legend kind of those sheets.
    An entry whose legend items match no kind of the sheet is left alone (nothing to compare). W1.100: an item
    another listed entry's node names is not its own kind (`own_legend`; `everyone`: every entry of the key set,
    default the given ones)."""
    alle = everyone if everyone is not None else key_set.get("entries") or []
    entries = {e["id"]: own_legend(e, alle) for e in key_set.get("entries") or [] if e.get("legend")}
    by = defaultdict(list)
    for q in house.get("quantities") or []:
        if q.get("entry") in entries and _counts(q):
            cited = sorted({str(r).partition(":")[0] for r in q.get("refs") or []
                            if str(r).startswith("SYM-") and str(r).partition(":")[0] in grounds})
            if cited:
                by[q["entry"]].append((q, cited))
    out = []
    for i, qs in sorted(by.items()):
        e = entries[i]
        sheets = sorted({s for _, c in qs for s in c})
        own = {s: _own_kinds(e, grounds[s]) for s in sheets}
        if not any(own.values()):
            continue
        total = sum(q["value"] for q, _ in qs)
        found = sum((grounds[s].get("totals") or {}).get(k, 0) or 0 for s in sheets for k in own[s])
        kinds = sorted({k for v in own.values() for k in v})
        if total > found + 1e-6:
            out.append(Finding(i, f"{i} ({e.get('node')}): counts {total:g} citing {', '.join(sheets)}; the symbols "
                                  f"scan finds {found:g} of its legend kind {kinds} there: count only its own symbols "
                                  f"(another kind counted in?), or ask"))
        own_names = {norm(k) for k in kinds} | {norm(m) for s in sheets for k, m in _sheet_kinds(grounds[s])
                                                if k in own[s]}
        basis = " | ".join(norm(q.get("basis")) for q, _ in qs)
        for nm in sorted(own_names, key=len, reverse=True):
            basis = re.sub(rf"(^|\s){re.escape(nm)}(\s|$)", " ", basis) if nm else basis
        others = sorted({k for s in sheets for k, _ in _sheet_kinds(grounds[s])
                         if k not in own[s] and len(norm(k)) >= OTHER_KIND_MIN and norm(k) not in own_names
                         and (grounds[s].get("totals") or {}).get(k) and _counted_kind(basis, norm(k))})
        if others:
            out.append(Finding(i, f"{i} ({e.get('node')}): its basis counts legend kind {others} beside its own "
                                  f"{kinds}: one entry per legend kind; count each in its own entry, or ask"))
    return out


def node_symbols_short(key_set: dict, house: dict, grounds: dict, everyone: list[dict] | None = None) -> list[Finding]:
    """Per node: the counts of all its entries with legend items, on the SYM- sheets they cite, against the symbols
    of every legend kind those entries map to there. Fewer counted than drawn is a finding (two legend kinds mapped
    to one node, one of them left out). An entry over its own kinds is symbol_counts' finding, not this one.
    W1.100: an item another listed entry's node names is that node's kind, not this one's (`own_legend`)."""
    alle = everyone if everyone is not None else key_set.get("entries") or []
    entries = {e["id"]: own_legend(e, alle) for e in key_set.get("entries") or [] if e.get("legend")}
    by = defaultdict(list)
    for q in house.get("quantities") or []:
        e = entries.get(q.get("entry"))
        if e and _counts(q):
            by[str(e.get("node"))].append(q)
    out = []
    for node, qs in sorted(by.items()):
        sheets = sorted({str(r).partition(":")[0] for q in qs for r in q.get("refs") or []
                         if str(r).startswith("SYM-") and str(r).partition(":")[0] in grounds})
        if not sheets:
            continue
        mine = sorted({q["entry"] for q in qs})
        kinds = {s: set().union(*(_own_kinds(entries[i], grounds[s]) for i in mine)) for s in sheets}
        found = sum((grounds[s].get("totals") or {}).get(k, 0) or 0 for s in sheets for k in kinds[s])
        total = sum(q["value"] for q in qs) + sum(q["value"] for q, c in _moved(house, qs, set(mine), grounds)
                                                  if set(c) & set(sheets))
        if found and total < found - 1e-6:
            names = sorted({k for v in kinds.values() for k in v})
            out.append(Finding(mine[0], f"{node} ({', '.join(mine)}): symbols {found:g}, house {total:g}, citing "
                                        f"{', '.join(sheets)}: every legend kind mapped to it counts ({names}); "
                                        f"count each kind's symbols, or ask; never a count the drawings do not show"))
    return out


def room_sets_differ(key_set: dict, house: dict, nodes: dict) -> list[Finding]:
    """Per building: a room (storey, room) that a WC pan or shower count names and no basin count names, where the
    house counts basins by room. A question on a basin entry (or on none) naming the room settles it: asked. The
    finding goes to the basin entry; the check never adds a basin."""
    entries = {e["id"]: e for e in key_set.get("entries") or []}

    def node(q):
        return str(q.get("node") or (entries.get(q.get("entry")) or {}).get("node") or "")
    qs = [q for q in house.get("quantities") or [] if q.get("unit", "nr") == "nr"]
    basin_entries = sorted({q.get("entry") for q in qs if node(q) in BASIN_NODES}
                           | {i for i, e in entries.items() if e.get("node") in BASIN_NODES})
    basins = {(q.get("building"), q.get("storey"), norm(q.get("room"))) for q in qs
              if node(q) in BASIN_NODES and q.get("room")}
    if not basins:
        return []
    asked = " | ".join(norm(x.get("text") or x.get("question") or x.get("q")) for x in house.get("questions") or []
                       if x.get("entry") in (None, *basin_entries))
    fitted = defaultdict(set)
    for q in qs:
        if q.get("room") and node(q) in WC_NODES + SHOWER_NODES:
            fitted[(q.get("building"), q.get("storey"), norm(q.get("room")))].add(
                "WC pan" if node(q) in WC_NODES else "shower")
    out = []
    for (b, st, room), what in sorted(fitted.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        if (b, st, room) in basins or _says(asked, room):
            continue
        out.append(Finding(basin_entries[0] if basin_entries else None,
                           f"room {room!r} ({b or 'building'}, {st or 'storey'}): {' and '.join(sorted(what))} "
                           f"counted, no basin: WC room with no basin: count the basin drawn in it, naming the room, "
                           f"or ask (count or confirm); never a basin the drawings do not show"))
    return out


def _covers(e: dict, building, storey) -> bool:
    """The entry is listed for this building and storey ('all', or none given, covers every one)."""
    bs, ss = e.get("buildings") or [], e.get("storeys") or []
    return (not bs or building in bs or "all" in bs) and (not ss or storey in ss or "all" in ss)


def room_sets_unfitted(key_set: dict, house: dict) -> list[Finding]:
    """W1.102: a room the house counts a sanitary room set in (`room_set_item`, a room named, value over 0) is a
    drawn wet room whose fittings are implied (ADR 0079): for each fitting kind the key set lists for that building
    and storey, a count of that kind names the room (any value: 0 with its reason is an answer). A question does not
    settle it: the room is drawn, so its fittings are counted, one finding per kind on its first listed entry, naming
    every room left. The check never adds a count."""
    entries = [e for e in key_set.get("entries") or [] if e.get("outcome", "listed") == "listed"]
    by_node = {str(e.get("node")): e for e in reversed(entries)}          # a node's first listed entry
    by_id = {e.get("id"): e for e in entries}
    qs = house.get("quantities") or []

    def node(q):
        return str(q.get("node") or (by_id.get(q.get("entry")) or {}).get("node") or "")

    def where(q):
        return (q.get("building"), q.get("storey"), norm(q.get("room")))
    sets = {}
    for q in qs:
        if node(q) in ROOM_SET_NODES and q.get("room") and isinstance(q.get("value"), (int, float)) and q["value"] > 0:
            sets.setdefault(where(q), (q.get("room"), q.get("entry"), [str(r) for r in q.get("refs") or []]))
    out = []
    for kind, kind_nodes in SET_FITTINGS:
        listed = [by_node[n] for n in kind_nodes if n in by_node]
        if not listed or not sets:
            continue
        counted = {where(q) for q in qs if node(q) in kind_nodes and q.get("room")}
        left = [(k, v) for k, v in sorted(sets.items(), key=lambda kv: tuple(str(x) for x in kv[0]))
                if k not in counted and any(_covers(e, k[0], k[1]) for e in listed)]
        if not left:
            continue
        rooms = "; ".join(f"{room!r} ({b or 'building'}, {st or 'storey'}; room set {i}, refs {', '.join(refs[:3])})"
                          for (b, st, _), (room, i, refs) in left)
        out.append(Finding(listed[0]["id"],
                           f"{listed[0]['id']} ({listed[0].get('node')}): a sanitary room set is counted in "
                           f"{len(left)} room(s) and no {kind} count names them: {rooms}. A drawn en-suite or "
                           f"bathroom plainly holds its {kind} (ADR 0079, implied): count it per room, naming the "
                           f"room, 1 unless the plan draws more, basis 'implied by the room set, <room>', citing the "
                           f"room set's refs, and ask to confirm the type; if the plans show the room has none, count 0 "
                           f"naming the room and say why. A question alone does not settle a drawn room"))
    return out


def node_symbols_by_sheet(key_set: dict, house: dict, grounds: dict,
                          everyone: list[dict] | None = None) -> list[Finding]:
    """W1.113 (K48): per node and per SYM- sheet (a services plan is one storey, as a rule), the counts citing that
    sheet alone equal the symbols of the node's legend kinds there, within 0; a sheet that draws them and no count
    cites is short by all of them (a storey left out: the older checks read the cited sheets only). Only where the
    totals on the cited sheets agree (over or short there is `symbol_counts` and `node_symbols_short`'s finding,
    said once), where every count cites one SYM- sheet, and where every listed entry of the node is in `key_set`
    (one call's part: the rest of the node is counted in another call)."""
    alle = everyone if everyone is not None else key_set.get("entries") or []
    entries = {e["id"]: own_legend(e, alle) for e in key_set.get("entries") or [] if e.get("legend")}
    by = defaultdict(list)
    for q in house.get("quantities") or []:
        e = entries.get(q.get("entry"))
        if e and _counts(q):
            by[str(e.get("node"))].append(q)
    out = []
    for node, qs in sorted(by.items()):
        if any(x.get("id") not in entries for x in alle if x.get("node") == node and x.get("legend")
               and x.get("outcome", "listed") == "listed"):
            continue
        cites = [sorted({str(r).partition(":")[0] for r in q.get("refs") or []
                         if str(r).startswith("SYM-") and str(r).partition(":")[0] in grounds}) for q in qs]
        if not qs or any(len(c) != 1 for c in cites):
            continue
        mine = sorted({q["entry"] for q in qs})
        cited = sorted({c[0] for c in cites})
        syms = sorted(k for k in grounds if str(k).startswith("SYM-") and isinstance(grounds[k], dict))
        kinds = {s: set().union(*(_own_kinds(entries[i], grounds[s]) for i in mine)) for s in syms}
        drawn = {s: sum((grounds[s].get("totals") or {}).get(k, 0) or 0 for k in kinds[s]) for s in syms}
        got = {s: sum(q["value"] for q, c in zip(qs, cites) if c[0] == s)
                  + sum(q["value"] for q, c in _moved(house, qs, set(mine), grounds) if c == [s]) for s in syms}
        if not any(kinds[s] for s in cited) or abs(sum(got[s] for s in cited) - sum(drawn[s] for s in cited)) > 1e-6:
            continue
        off = [s for s in syms if abs(got[s] - drawn[s]) > 1e-6]
        if off:
            say = "; ".join(f"{s}: house {got[s]:g}, symbols {drawn[s]:g} of {sorted(kinds[s])}" for s in off)
            out.append(Finding(mine[0], f"{node} ({', '.join(mine)}): the totals agree but not sheet by sheet: {say}: "
                                        "count each sheet's own symbols on its own storey, citing that sheet, or "
                                        "ask; never a count the drawings do not show"))
    return out


def services_findings(key_set: dict, house: dict, nodes: dict, grounds: dict,
                      everyone: list[dict] | None = None) -> list[Finding]:
    """Every check, wet rooms first. Empty = the counts agree with the scan (or the scan holds nothing to check)."""
    return (wet_rooms_unserved(key_set, house, nodes, grounds) + room_sets_differ(key_set, house, nodes)
            + room_sets_unfitted(key_set, house)
            + symbol_counts(key_set, house, grounds, everyone)
            + node_symbols_short(key_set, house, grounds, everyone)
            + node_symbols_by_sheet(key_set, house, grounds, everyone))


def services_problems(key_set: dict, house: dict, nodes: dict, grounds: dict,
                      everyone: list[dict] | None = None) -> list[str]:
    """The findings as fix-turn text, the legend items not counted among them (W1.92) or folded into another node's
    entry (W1.100). `everyone`: every entry of the key set, where `key_set` holds one call's entries only."""
    return [f.text for f in services_findings(key_set, house, nodes, grounds, everyone)
            + legend_items_uncounted(key_set, house, grounds, everyone)]


# W1.92: no less than, per legend item. An entry may hold several legend items (twin socket, twin socket above
# worktop, USB socket); the house counted one and dropped the rest, and the per-kind checks above could not see it
# when the items' words differ from the sheet's legend (no kind matched, nothing compared).
STOP = frozenset({"and", "the", "with", "for", "from", "per", "each", "symbol", "symbols", "nr", "no"})


def _stem(t: str) -> str:
    """norm, each word's plural s taken off: 'twin sockets' says 'twin socket'."""
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in norm(t).split())


def _short(key: str) -> str:
    """W1.120: a sheet key's short form, its words holding a digit run together ('1G 2W switch' -> '1g2w', as a
    basis writes it: '1G2W 3'); '' when fewer than two such words."""
    ws = [w for w in norm(key).split() if re.search(r"\d", w)]
    return "".join(ws) if len(ws) >= 2 else ""


def _item_names(item: dict, sheets: list[dict]) -> list[str]:
    """The phrases that name one legend item: its words, its printed symbol, and the key and meaning of each sheet
    kind it matches (as `_own_kinds` matches them)."""
    names = {_stem(item.get("text")), _stem(item.get("symbol"))} | {_stem(a) for a in item.get("aka") or []}
    for sym in sheets:
        for k, m in _sheet_kinds(sym):
            if k in _own_kinds({"legend": [item]}, sym):
                names |= {_stem(k), _stem(m), _short(k)}
    names.discard("")
    return sorted(names, key=len, reverse=True)


def _own_words(item: dict, items: list[dict]) -> set[str]:
    """The words of an item no other item of the entry has ('worktop' of 'socket above worktop' beside 'socket at
    low level'); none when its words are all in a sibling ('twin socket' beside 'twin socket above worktop')."""
    words = set(_stem(item.get("text")).split())
    others = set().union(*(set(_stem(x.get("text")).split()) for x in items if x is not item))
    return {w for w in words - others if len(w) >= 3 and w not in STOP and not w.isdigit()}


def _named(texts: list[str], items: list[dict], sheets: list[dict]) -> set[int]:
    """Which items (by index) the texts name. Per text, the longest phrase first, taken out once found, so 'twin
    socket above worktop' never also names 'twin socket'; then an item's own words name it."""
    names = sorted(((nm, i) for i, it in enumerate(items) for nm in _item_names(it, sheets)),
                   key=lambda x: len(x[0]), reverse=True)
    own = [_own_words(it, items) for it in items]
    out: set[int] = set()
    for t in texts:
        t = f" {_stem(t)} "
        for nm, i in names:
            if f" {nm} " in t:
                out.add(i)
                t = t.replace(f" {nm} ", "  ")
        words = set(t.split())
        out |= {i for i, w in enumerate(own) if w & words}
    return out


def _undrawn(items: list[dict], sheets: list[dict]) -> set[int]:
    """W1.120: the items (by index) that match a kind of the cited sheets and of which those sheets draw no symbol:
    nothing to count ('NETWORK POINT' in the legend of each sheet, none drawn). An item matching no kind stays."""
    out = set()
    for i, it in enumerate(items):
        own = [(sym, _own_kinds({"legend": [it]}, sym)) for sym in sheets]
        if any(k for _, k in own) and not sum((sym.get("totals") or {}).get(k, 0) or 0 for sym, ks in own for k in ks):
            out.add(i)
    return out


def legend_items_uncounted(key_set: dict, house: dict, grounds: dict,
                           everyone: list[dict] | None = None) -> list[Finding]:
    """An entry with legend items whose counts cite a symbols sheet (SYM-<ref>): each item it holds is named by
    one of those counts (its basis or refs) or by a question (not one written by code). An entry with one item, or with
    no SYM- count, is left alone (nothing to tell apart, or nothing counted from the scan: other rules ask).
    W1.100 (K35): an item another listed entry's node names (`held_elsewhere`) is never asked for here; a count here
    naming it is a finding: that kind is counted in its own entry, never folded into this one."""
    alle = everyone if everyone is not None else key_set.get("entries") or []
    asked = [str(x.get("text") or x.get("question") or x.get("q") or "") for x in house.get("questions") or []
             if not str(x.get("by") or "").startswith("code")]
    asked += [str(r.get("question") or "") for r in house.get("results") or [] if r.get("question")]
    out = []
    for e in key_set.get("entries") or []:
        items = [x for x in e.get("legend") or [] if isinstance(x, dict) and (x.get("text") or x.get("symbol"))]
        if not items:
            continue
        qs = [q for q in house.get("quantities") or [] if q.get("entry") == e.get("id") and _counts(q)
              and any(str(r).startswith("SYM-") and str(r).partition(":")[0] in grounds for r in q.get("refs") or [])]
        if not qs:
            continue
        sheets = sorted({str(r).partition(":")[0] for q in qs for r in q.get("refs") or []
                         if str(r).partition(":")[0] in grounds and str(r).startswith("SYM-")})
        syms = [grounds[s] for s in sheets if isinstance(grounds[s], dict)]
        texts = [" ".join([str(q.get("basis") or "")] + [str(r).partition(":")[2] for r in q.get("refs") or []])
                 for q in qs]
        held = {i: h for i, x in enumerate(items) if (h := held_elsewhere(x, e, alle))}
        counted = _named(texts, items, syms)
        name = [items[i].get("text") or items[i].get("symbol") for i in range(len(items))]
        folded = sorted(i for i in held if i in counted)
        if folded:
            out.append(Finding(e["id"], f"{e['id']} ({e.get('node')}): legend items of another node counted here: "
                                        + "; ".join(f"{name[i]!r} is {held[i]['id']} ({held[i].get('node')})"
                                                    for i in folded)
                                        + ": take their symbols out of this count and count each in its own entry, "
                                          "or ask; never one kind folded into another's count"))
        if len(items) < 2:
            continue                                     # one item: any SYM- count of the entry counts it
        left = set(range(len(items))) - set(held) - counted - _named(asked, items, syms) - _undrawn(items, syms)
        if not left:
            continue
        got = [name[i] for i in range(len(items)) if i not in left and i not in held]
        miss = [name[i] for i in sorted(left)]
        elsewhere = (f" (not this entry's: {', '.join(f'{name[i]!r} in {h['id']}' for i, h in sorted(held.items()))})"
                     if held else "")
        out.append(Finding(e["id"], f"{e['id']} ({e.get('node')}): legend items not counted: {miss}; counted "
                                    f"from {', '.join(sheets)}: {got}{elsewhere}: count every legend item of this "
                                    f"entry's own kind: add each item's symbols into the count, naming each item in "
                                    f"the basis ('<item> 4 + <item> 11'), or ask naming the item; an item of "
                                    f"another node is counted in that node's entry, never here; never a count the "
                                    f"drawings do not show"))
    return out
