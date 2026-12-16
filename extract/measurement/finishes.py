"""Wall finishes and ceilings against code's own geometry (W1.107, K44): plain code, no model. Compare, never measure.

W1.106 (F-012, same inputs twice): one run measured plasterboard finish 228 m2 (the inner face of the external walls
only) against 720 (every room; answer 758), ceiling paint 565 (the roof storey as its whole outline) against 429
(room areas; answer 422). The lining check fired, but only as a question after the house. Three checks, each a
send-back to the call that made the entry (once), then a code question if still off:

```
wall runs WR-<ref> (lining face m)  ── A. per storey, each coat family (base: board, finish, plaster; paint) of the
frame height of the storey                wall lining entries >= LINING_MIN x lining face x height (W1.123:
                                          each coat layer on its own: board, finish, plaster, paint)
printed room areas (plan sheet of   ── B. per storey, ceiling board family and ceiling paint within
  each storey, rooms with area)           [CEILING_BAND lo x rooms, hi x rooms x slope]; slope = the pitched roof
pitched roof parts (slope / plan)         parts' slope / plan, only on the top storey; paint = board within PAINT_TOL
code rooms RS-<ref>-Rnn, WR-<ref>/rN ── F. a wall lining quantity of a room code has sized cites that room, never an
  (perimeter, area, words)                assumed perimeter; an open side follows the wall runs (the code room)
entry rooms + code rooms / printed ── R. (W1.128, K58) a room a finish or skirting entry (m, m2) lists that no
  areas                                   quantity names, while code sized it or its area is printed
printed wet rooms (WC, en-suite,    ── G. (W1.123, K55) every printed wet room with an area is named by a
  shower, bath; with an area)             moisture-resistant ceiling quantity of its storey, when one is listed
                                    ── G walls (W1.127, K57) the same rooms named by a moisture-resistant wall
                                          board quantity of their storey, when one is listed; the named rooms'
                                          board >= WET_WALL_MIN x 4 x sqrt(printed area) x the storey's lowest
                                          height (a square: the least perimeter a room of that area can have)
```

Thresholds and evidence: architecture/design/rules-register.md ("Wall finishes and ceilings against code geometry").
"""
from __future__ import annotations

import re
from collections import defaultdict

from extract.keys import STOREYS

LINING_MIN = 0.8                 # W1.123: was 0.6 (the old WALL_RUN_BANDS["lining"]); per coat layer, not summed
CEILING_BAND = (0.9, 1.15)       # ceilings against the printed room areas (x slope factor on the top storey)
PAINT_TOL = 0.05                 # ceiling paint against ceiling board, storey by storey
LINING_FAMILIES = {"base": ("board", "finish", "plaster"), "paint": ("paint",)}
CEILING_FAMILIES = {"board": ("board", "finish", "whole"), "paint": ("paint",)}
ASSUMED_SIZE = re.compile(r"\b(perimeter|girth|depth|width|length|size)\b[^.;]{0,25}\bassum"
                          r"|\bassum\w*\s+(perimeter|girth|depth|width|length|size)\b", re.I)
RS_ROOM = re.compile(r"^RS-(.+)-R\d+$")
WET_ROOM = re.compile(r"\b(w\.?c|en.?suite|ensuite|shower|bath\w*|cloak\w*|toilet|wet room)\b", re.I)
MOISTURE = re.compile(r"moisture")
WET_WALL_MIN = 0.7               # W1.127 (guess): openings and a tiled band off the least wall area of the rooms
WET_BOARD = re.compile(r"moisture|wet area|wet room|\bmr\b|aqua", re.I)
NOT_FINISH_ROOM = re.compile(r"\b(lift|shaft|void|riser|duct|flue|chimney|aperture)\b", re.I)   # W1.128 (K58)
ROOM_UNITS = ("m", "m2")
WR_ROOM = re.compile(r"^WR-([^/:]+)/r\d+$")


def _key(name) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def storeys_of_sheets(wall_runs: dict) -> dict[str, str]:
    """Plan sheet ref -> its storey, from the vector wall runs (one storey a sheet; a picture sheet holding
    several storeys, WR-P002:gf, is left out)."""
    return {k[3:]: v["storey"] for k, v in (wall_runs or {}).items()
            if re.fullmatch(r"WR-[^/:]+", str(k)) and isinstance(v, dict) and v.get("storey")}


def printed_room_areas(facts: dict, wall_runs: dict) -> dict[str, dict]:
    """Per storey the printed room areas of its plan sheet (the scan's rooms with an area), {storey: {sheet, area_m2,
    rooms}}; a storey with two sheets takes the first."""
    out: dict[str, dict] = {}
    for ref, st in sorted(storeys_of_sheets(wall_runs).items()):
        rooms = [r for r in ((facts or {}).get(ref) or {}).get("rooms") or [] if _num(r.get("area_m2"))
                 and r["area_m2"] > 0]
        if rooms and st not in out:
            out[st] = {"sheet": ref, "area_m2": round(sum(r["area_m2"] for r in rooms), 2), "rooms": len(rooms),
                       "wet": [{"name": str(r.get("name")), "area_m2": r["area_m2"]} for r in rooms
                               if WET_ROOM.search(str(r.get("name") or ""))],
                       "printed": [{"name": str(r.get("name")), "area_m2": r["area_m2"]} for r in rooms]}
    return out


def _heights(frame: list[dict]) -> dict[str, float]:
    h: dict[str, float] = {}
    for f in frame or []:
        if f.get("kind") == "height" and _num(f.get("value")) and f["value"] > 0:
            h[f.get("storey")] = max(h.get(f.get("storey"), 0), f["value"])
    return h


def _sums(entries: dict, nodes: dict, quantities: list[dict], group: str, faces: str, families: dict):
    """{(family, storey): (sum, {entry ids})} of the m2 quantities of `entries` on `faces` nodes of `group`."""
    out: dict = defaultdict(lambda: [0.0, set()])
    for q in quantities or []:
        e = entries.get(q.get("entry"))
        n = nodes.get((e or {}).get("node")) or {}
        if (not e or n.get("faces") != faces or n.get("unit") != "m2" or str(n.get("group")) != group
                or not _num(q.get("value")) or q.get("storey") in (None, "all")):
            continue
        for fam, layers in families.items():
            if n.get("layer") in layers:
                s = out[(fam, q["storey"])]
                s[0] += q["value"]
                s[1].add(e["id"])
    return out


def lining_layers(entries: dict, nodes: dict) -> dict[str, tuple]:
    """W1.123: each coat layer of a family on its own ('base' when the key set holds one base layer; 'base board',
    'base finish' when it holds two). Summed, a board and a finish at 0.63 each passed as 1.27 (F-012 gf)."""
    have = {(nodes.get(e.get("node")) or {}).get("layer") for e in entries.values()
            if (nodes.get(e.get("node")) or {}).get("faces") == "wall_lining"}
    out = {}
    for fam, layers in LINING_FAMILIES.items():
        mine = [x for x in layers if x in have] or list(layers)
        out |= {fam: tuple(mine)} if len(mine) == 1 else {f"{fam} {x}": (x,) for x in mine}
    return out


def lining_findings(ks: dict, nodes: dict, quantities: list[dict], frame: list[dict], wall_runs: dict) -> list[str]:
    """A: per storey with a vector lining face, each coat layer the entries measure on any storey against
    LINING_MIN x lining face x storey height (W1.123: layer by layer; was the family summed). A layer missing on a
    storey counts 0 there."""
    entries = {e["id"]: e for e in ks.get("entries") or []}
    sums = _sums(entries, nodes, quantities, "3.1", "wall_lining", lining_layers(entries, nodes))
    fams = {f for f, _ in sums}
    heights = _heights(frame)
    out = []
    for ref, st in sorted(storeys_of_sheets(wall_runs).items()):
        face = (wall_runs.get(f"WR-{ref}") or {}).get("lining_face_m")
        h = heights.get(st)
        if not face or not h:
            continue
        for fam in sorted(fams):
            v, ids = sums.get((fam, st), (0.0, set()))
            ref_m2 = face * h
            if v < LINING_MIN * ref_m2:
                ids = ids or {i for (f, _), (_, s) in sums.items() if f == fam for i in s}
                out.append(f"wall finishes on {st} ({fam}: {', '.join(sorted(ids))}) come to {v:.1f} m2; the code "
                           f"lining faces WR-{ref} give {face:.1f} m x {h:.2f} m = {ref_m2:.1f} m2, under "
                           f"{LINING_MIN:.0%}: every room's walls, both faces of each internal wall and the inner "
                           f"face of the external walls, are lined and decorated; measure room by room (perimeter x "
                           f"height less openings) from the code rooms (WR-{ref}/rN, RS-) and the printed chains")
    return out


def _top_storey(frame: list[dict]) -> str | None:
    sts = {f.get("storey") for f in frame or [] if f.get("kind") in ("outline_inside", "height")}
    sts = [s for s in sts if s in STOREYS and s not in ("roof", "all")]
    return max(sts, key=STOREYS.index) if sts else None


def slope_factor(frame: list[dict]) -> float:
    """The pitched roof parts' slope over plan (1.0 with none): a room in the roof has its ceiling up the rafters."""
    parts = [f for f in frame or [] if f.get("kind") == "roof_part" and f.get("roof") == "pitched"
             and _num(f.get("value")) and _num(f.get("slope")) and f["value"] > 0]
    plan, slope = sum(f["value"] for f in parts), sum(f["slope"] for f in parts)
    return slope / plan if plan and slope >= plan else 1.0


def roof_storey(frame: list[dict]) -> str | None:
    """The top storey, when the building has a pitched roof: the storey whose ceilings may follow the slope."""
    return _top_storey(frame) if slope_factor(frame) > 1.0 else None


def ceiling_findings(ks: dict, nodes: dict, quantities: list[dict], frame: list[dict],
                     room_areas: dict[str, dict], single_building: bool = True) -> list[str]:
    """B: per storey with printed room areas, the ceiling board family and ceiling paint within CEILING_BAND of the
    room areas (the top storey under a pitched roof: up to rooms x slope factor); paint within PAINT_TOL of board."""
    if not single_building or not room_areas:
        return []
    entries = {e["id"]: e for e in ks.get("entries") or []}
    sums = _sums(entries, nodes, quantities, "3.3", "ceiling", CEILING_FAMILIES)
    top, k = roof_storey(frame), slope_factor(frame)
    out = []
    for st, ra in sorted(room_areas.items()):
        rooms = ra["area_m2"]
        lo, hi = CEILING_BAND[0] * rooms, CEILING_BAND[1] * rooms * (k if st == top else 1.0)
        got = {fam: sums[(fam, st)] for fam in CEILING_FAMILIES if (fam, st) in sums}
        for fam, (v, ids) in sorted(got.items()):
            if not lo <= v <= hi:
                roof = f" x slope {k:.3f} (pitched roof over the top storey)" if st == top else ""
                out.append(f"ceilings on {st} ({fam}: {', '.join(sorted(ids))}) come to {v:.1f} m2; the printed room "
                           f"areas on {ra['sheet']} add up to {rooms:.1f} m2 ({ra['rooms']} rooms): expected "
                           f"{lo:.1f} to {hi:.1f} m2 ({CEILING_BAND[0]} to {CEILING_BAND[1]} x rooms{roof}). Measure "
                           f"each room's ceiling from its printed area, never the outline inside the walls (eaves "
                           f"voids, walls and stair wells are not ceilings); a sloping ceiling is its plan x slope")
        if "board" in got and "paint" in got:
            b, p = got["board"][0], got["paint"][0]
            if b and abs(p - b) > PAINT_TOL * b:
                out.append(f"ceiling paint on {st} ({', '.join(sorted(got['paint'][1]))}) is {p:.1f} m2, the ceiling "
                           f"board ({', '.join(sorted(got['board'][1]))}) {b:.1f} m2: paint covers the boarded "
                           f"ceilings, within {PAINT_TOL:.0%}; measure both from the same rooms")
    return out


def _names(q: dict, grounds: dict) -> str:
    """Everything a quantity says about its room: its room, its basis, its room refs and the words of the code rooms
    it cites, as one key string."""
    words = [str(q.get("room") or ""), str(q.get("basis") or "")]
    for r in q.get("refs") or []:
        r = str(r)
        words.append(r.partition(":room/")[2])
        g = (grounds or {}).get(r) or {}
        words += [str(g.get("name") or "")] + [str(w) for w in g.get("words") or []]
    return " ".join(_key(w) for w in words if w)


def wet_ceiling_findings(ks: dict, nodes: dict, quantities: list[dict], room_areas: dict,
                         grounds: dict | None = None) -> list[str]:
    """W1.123 G (K55): per storey, every printed wet room (WC, en-suite, shower, bath, cloaks) with an area is named
    by a moisture-resistant ceiling quantity, when the key set lists one: as many quantities naming it as rooms of
    that name. A room left out is sent back; the house measures it from its printed area or asks why it is dry."""
    entries = {e["id"]: e for e in ks.get("entries") or [] if e.get("outcome", "listed") == "listed"
               and (nodes.get(e.get("node")) or {}).get("faces") == "ceiling"
               and (nodes.get(e.get("node")) or {}).get("unit") == "m2" and MOISTURE.search(str(e.get("node")))}
    if not entries:
        return []
    out = []
    for st, ra in sorted((room_areas or {}).items()):
        wet = ra.get("wet") or []
        if not wet:
            continue
        said = [_names(q, grounds) for q in quantities or [] if q.get("entry") in entries and q.get("storey") == st]
        left, seen = [], {}
        for r in wet:
            k = _key(r["name"])
            seen[k] = seen.get(k, 0) + 1
            if sum(1 for t in said if k and k in t) < seen[k]:
                left.append(r)
        if left:
            out.append(f"moisture-resistant ceilings on {st} ({', '.join(sorted(entries))}) leave out printed wet "
                       f"rooms on {ra['sheet']}: " + ", ".join(f"{r['name']} {r['area_m2']:g} m2" for r in left)
                       + ": measure each wet room's ceiling from its printed area (cite the room, e.g. "
                         f"{ra['sheet']}:room/{left[0]['name']}), or ask naming why that room is not a wet room")
    return out


def wet_wall_entries(ks: dict, nodes: dict, quantities: list[dict]) -> dict[str, dict]:
    """W1.127: the listed moisture-resistant wall board entries (faces wall_lining, m2, layer board or extra over):
    the node says so (its id or its `what`: wet area board, moisture), or a special board extra over (int_wall's
    `stud_partition_extra_over`) that the house uses as one: every room the entry lists is a wet room, or a quantity's
    basis says moisture or wet area (F-012: the WC, en-suites and shower room went there, the rest to the 3.1 node)."""
    out = {}
    for e in ks.get("entries") or []:
        n = nodes.get(e.get("node")) or {}
        if (e.get("outcome", "listed") != "listed" or n.get("faces") != "wall_lining" or n.get("unit") != "m2"
                or n.get("layer") not in ("board", "extra_over")):
            continue
        rooms = [str(r) for r in e.get("rooms") or []]
        said = [str(q.get("basis") or "") for q in quantities or [] if q.get("entry") == e.get("id")]
        if (WET_BOARD.search(f"{e.get('node')} {n.get('what') or ''}")
                or (n.get("layer") == "extra_over" and ((rooms and all(WET_ROOM.search(r) for r in rooms))
                                                        or any(WET_BOARD.search(b) for b in said)))):
            out[e["id"]] = e
    return out


def _low_heights(frame: list[dict]) -> dict[str, float]:
    h: dict[str, float] = {}
    for f in frame or []:
        if f.get("kind") == "height" and _num(f.get("value")) and f["value"] > 0:
            h[f.get("storey")] = min(h.get(f.get("storey"), f["value"]), f["value"])
    return h


def wet_wall_findings(ks: dict, nodes: dict, quantities: list[dict], room_areas: dict, frame: list[dict],
                      grounds: dict | None = None) -> list[str]:
    """W1.127 G walls (K57): per storey, every printed wet room (G's finder) is named by a moisture-resistant wall
    board quantity, when the key set lists one (as many quantities as rooms of that name); the quantities naming them
    come to at least WET_WALL_MIN x their least wall area (4 x sqrt(printed area) x the storey's lowest frame height).
    Sent back in the call, then a code question; code never writes the number."""
    entries = wet_wall_entries(ks, nodes, quantities)
    if not entries:
        return []
    heights = _low_heights(frame)
    ids = ", ".join(sorted(entries))
    out = []
    for st, ra in sorted((room_areas or {}).items()):
        wet = ra.get("wet") or []
        if not wet:
            continue
        mine = [(q, _names(q, grounds)) for q in quantities or [] if q.get("entry") in entries
                and q.get("storey") == st and _num(q.get("value"))]
        left, named, seen = [], [], {}
        for r in wet:
            k = _key(r["name"])
            seen[k] = seen.get(k, 0) + 1
            (left if sum(1 for _, t in mine if k and k in t) < seen[k] else named).append(r)
        if left:
            out.append(f"moisture-resistant wall board on {st} ({ids}) leaves out printed wet rooms on {ra['sheet']}: "
                       + ", ".join(f"{r['name']} {r['area_m2']:g} m2" for r in left)
                       + ": measure each wet room's walls (perimeter x height less openings; cite the room, e.g. "
                         f"{ra['sheet']}:room/{left[0]['name']}), or ask naming why that room is not a wet room")
        h = heights.get(st)
        keys = {_key(r["name"]) for r in named}
        if not named or not h:
            continue
        got = sum(q["value"] for q, t in mine if any(k and k in t for k in keys))
        least = sum(4 * r["area_m2"] ** 0.5 for r in named) * h
        if got < WET_WALL_MIN * least:
            out.append(f"moisture-resistant wall board on {st} ({ids}) in the printed wet rooms "
                       f"({', '.join(r['name'] for r in named)}) comes to {got:.1f} m2; their walls are at least "
                       f"{least:.1f} m2 (4 x sqrt(printed area) x height {h:.2f} m: a square room), under "
                       f"{WET_WALL_MIN:.0%}: board every wall of each wet room, perimeter x height less openings, "
                       f"or ask naming the walls left out and why")
    return out


PRINTED_AREA = re.compile(r"(\d+(?:\.\d+)?)\s*m(?:²|2)", re.I)
JOIN_TOL = 0.15       # W1.139 (K62), a guess: a vector room's traced area within 15% of the area printed in it


def _printed_in(words) -> float | None:
    """The area a room label prints inside a vector room ('Area: 17.1m²' among its words), if one."""
    m = PRINTED_AREA.search(" ".join(str(w) for w in words or []))
    return float(m.group(1)) if m else None


def join_printed(rooms: list[dict], room_areas: dict | None) -> None:
    """W1.139 (K62): a printed room (its label and printed area on the storey's plan) joins the vector room (WR-)
    whose words print that same area and the label's first word, when the traced area is within JOIN_TOL of the
    printed one. The vector room takes the printed name first, so a quantity naming the room finds its perimeter.
    Rooms of one name (EN-SUITE x4) join each by its own printed area; which bedroom each serves is not guessed."""
    for st, ra in (room_areas or {}).items():
        printed = [r for r in ra.get("printed") or [] if _num(r.get("area_m2"))]
        for r in rooms:
            a, words = r.get("printed_in"), r.get("label_words") or ""
            if r["storey"] != st or a is None or not _num(r.get("area_m2")):
                continue
            hit = [p for p in printed if abs(p["area_m2"] - a) < 0.051 and _key(str(p["name"]).split()[0]) in words]
            if len(hit) == 1 and abs(r["area_m2"] - a) <= JOIN_TOL * a:
                r["names"] = [_key(hit[0]["name"])] + r["names"]
                r["joined"] = {"name": hit[0]["name"], "printed_m2": a}


def code_rooms(grounds: dict, wall_runs: dict, room_areas: dict | None = None) -> list[dict]:
    """Rooms code sized: RS-<ref>-Rnn (named) and WR-<ref>/rN (its words), each with a perimeter; storey from the
    sheet's wall runs when known. W1.139: with the printed room areas, a WR room joins its printed room
    (`join_printed`) and answers to the printed name."""
    sheet_st = storeys_of_sheets(wall_runs)
    out = []
    for k, v in (grounds or {}).items():
        if not isinstance(v, dict) or not _num(v.get("perimeter_m")) or v["perimeter_m"] <= 0:
            continue
        if m := RS_ROOM.match(str(k)):
            names = [_key(v.get("name"))]
        elif m := WR_ROOM.match(str(k)):
            words = [w for w in v.get("words") or [] if re.fullmatch(r"[A-Za-z][A-Za-z/&'()-]*", str(w))
                     and w.lower() not in ("area", "area:")]
            names = [_key(" ".join(words))] + [_key(w) for w in words if len(w) > 2]
        else:
            continue
        out.append({"id": k, "names": [n for n in names if n], "storey": sheet_st.get(m.group(1)),
                    "perimeter_m": v["perimeter_m"], "area_m2": v.get("area_m2"),
                    "printed_in": _printed_in(v.get("words")) if WR_ROOM.match(str(k)) else None,
                    "label_words": " ".join(_key(w) for w in v.get("words") or [])})
    join_printed(out, room_areas)
    return out


def perimeter_findings(ks: dict, nodes: dict, quantities: list[dict], grounds: dict, wall_runs: dict,
                       room_areas: dict | None = None) -> list[str]:
    """F: a wall lining quantity naming a room code sized (one code room by that name on its storey) whose basis
    assumes the room's size and cites no code room: measure it from the code room."""
    entries = {e["id"]: e for e in ks.get("entries") or []}
    rooms = code_rooms(grounds, wall_runs, room_areas)
    out = []
    for q in quantities or []:
        e = entries.get(q.get("entry"))
        n = nodes.get((e or {}).get("node")) or {}
        if not e or n.get("faces") != "wall_lining" or n.get("unit") != "m2" or not q.get("room"):
            continue
        if not ASSUMED_SIZE.search(f"{q.get('basis') or ''} {q.get('expr_in') or ''}"):
            continue
        rk = _key(q["room"])
        hits = [r for r in rooms if r["storey"] in (None, q.get("storey"))
                and any(nm == rk or (len(nm) > 2 and rk.endswith(nm) and nm == r["names"][0]) for nm in r["names"])]
        if len(hits) != 1 or set(q.get("refs") or []) & {r["id"] for r in rooms}:
            continue
        r = hits[0]
        out.append(f"{e['id']} ({e['node']}) {q['room']} on {q.get('storey')}: its size is assumed, but code sized the "
                   f"room: {r['id']} perimeter {r['perimeter_m']:.2f} m, area {r.get('area_m2')} m2. Measure the "
                   f"perimeter from it and cite it; where the room is open to another (no wall), the open side "
                   f"follows the wall runs: the code room's perimeter, once for the joined space")
    return out


def finish_room(name) -> bool:
    """W1.128 (K58): a lift, shaft, void, riser, duct, flue or aperture is no room a finish or skirting is measured
    in (F-012: the GARTEC LIFT in a skirting paint entry's rooms)."""
    return bool(str(name or "").strip()) and not NOT_FINISH_ROOM.search(str(name))


def rooms_left(e: dict, quantities: list[dict]) -> list[str]:
    """W1.128: the finish rooms of a room entry (m or m2) no quantity names. A one-room entry whose quantity names
    no room covers its room; a count or item entry's rooms are where its items are, never a size (empty)."""
    rooms = [r for r in e.get("rooms") or [] if finish_room(r)]
    if not rooms or not quantities or str(e.get("unit") or "") not in ROOM_UNITS:
        return []
    if len(e.get("rooms") or []) == 1 and any(not q.get("room") for q in quantities):
        return []
    got = [_key(q.get("room")) for q in quantities]
    return [r for r in rooms if not any(_key(r) and _key(r) in g for g in got)]


def room_ground(name: str, storey, grounds: dict, wall_runs: dict, room_areas: dict) -> str | None:
    """What code holds for a room by name on its storey: a code room (RS-, WR- room: perimeter, area) and a printed
    area; None when neither."""
    k = _key(name)
    said = []
    for r in code_rooms(grounds, wall_runs, room_areas):
        if r["names"] and r["names"][0] == k and r["storey"] in (None, storey):
            said.append(f"{r['id']} perimeter {r['perimeter_m']:.2f} m, area {r.get('area_m2')} m2")
            break
    ra = (room_areas or {}).get(storey) or {}
    for r in ra.get("printed") or []:
        if _key(r.get("name")) == k:
            said.append(f"printed {r['area_m2']:g} m2 on {ra.get('sheet')}")
            break
    return "; ".join(said) or None


def room_list_findings(ks: dict, nodes: dict, quantities: list[dict], grounds: dict, wall_runs: dict,
                       room_areas: dict) -> list[tuple[str, str]]:
    """W1.128 (K58): a room a finish or skirting entry lists (m, m2) that no quantity names while code sized it or
    the plan prints its area: (entry, text naming the ground). Sent back, then a code question; never a number."""
    out = []
    for e in ks.get("entries") or []:
        n = nodes.get(e.get("node")) or {}
        if e.get("outcome", "listed") != "listed" or n.get("unit") not in ROOM_UNITS:
            continue
        qs = [q for q in quantities or [] if q.get("entry") == e["id"]]
        st = (e.get("storeys") or [None])[0]
        for r in rooms_left({**e, "unit": n.get("unit")}, qs):
            g = room_ground(r, st, grounds, wall_runs, room_areas)
            if g:
                out.append((e["id"], f"{e['id']} ({e['node']}): {r} on {st} is in this entry's rooms but no "
                                      f"quantity names it, and code holds its size ({g}): measure it from that "
                                      f"(cite it), or ask naming why the room takes none"))
    return out


def finish_findings(ks: dict, nodes: dict, quantities: list[dict], frame: list[dict], grounds: dict,
                    room_areas: dict, single_building: bool = True) -> list[str]:
    """A, B, G (ceilings and walls), F and R (W1.128: a listed room code sized, left out) on one set of quantities
    (a call's own, or a whole house)."""
    wr = {k: v for k, v in (grounds or {}).items() if re.fullmatch(r"WR-[^/]+", str(k))}
    return (lining_findings(ks, nodes, quantities, frame, wr)
            + ceiling_findings(ks, nodes, quantities, frame, room_areas, single_building)
            + wet_ceiling_findings(ks, nodes, quantities, room_areas, grounds)
            + wet_wall_findings(ks, nodes, quantities, room_areas, frame, grounds)
            + perimeter_findings(ks, nodes, quantities, grounds, wr, room_areas)
            + [t for _, t in room_list_findings(ks, nodes, quantities, grounds, wr, room_areas)])
