"""Wall finishes and ceilings against code's own geometry (W1.107, K44): plain code, no model. Compare, never measure.

W1.106 (F-012, same inputs twice): one run measured plasterboard finish 228 m2 (the inner face of the external walls
only) against 720 (every room; answer 758), ceiling paint 565 (the roof storey as its whole outline) against 429
(room areas; answer 422). The lining check fired, but only as a question after the house. Three checks, each a
send-back to the call that made the entry (once), then a code question if still off:

```
wall runs WR-<ref> (lining face m)  ── A. per storey, each coat family (base: board, finish, plaster; paint) of the
frame height of the storey                wall lining entries >= LINING_MIN x lining face x height
printed room areas (plan sheet of   ── B. per storey, ceiling board family and ceiling paint within
  each storey, rooms with area)           [CEILING_BAND lo x rooms, hi x rooms x slope]; slope = the pitched roof
pitched roof parts (slope / plan)         parts' slope / plan, only on the top storey; paint = board within PAINT_TOL
code rooms RS-<ref>-Rnn, WR-<ref>/rN ── F. a wall lining quantity of a room code has sized cites that room, never an
  (perimeter, area, words)                assumed perimeter; an open side follows the wall runs (the code room)
```

Thresholds and evidence: architecture/design/rules-register.md ("Wall finishes and ceilings against code geometry").
"""
from __future__ import annotations

import re
from collections import defaultdict

from extract.keys import STOREYS

LINING_MIN = 0.6                 # the old WALL_RUN_BANDS["lining"]: doors, windows and wet walls take the rest
CEILING_BAND = (0.9, 1.15)       # ceilings against the printed room areas (x slope factor on the top storey)
PAINT_TOL = 0.05                 # ceiling paint against ceiling board, storey by storey
LINING_FAMILIES = {"base": ("board", "finish", "plaster"), "paint": ("paint",)}
CEILING_FAMILIES = {"board": ("board", "finish", "whole"), "paint": ("paint",)}
ASSUMED_SIZE = re.compile(r"\b(perimeter|girth|depth|width|length|size)\b[^.;]{0,25}\bassum"
                          r"|\bassum\w*\s+(perimeter|girth|depth|width|length|size)\b", re.I)
RS_ROOM = re.compile(r"^RS-(.+)-R\d+$")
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
            out[st] = {"sheet": ref, "area_m2": round(sum(r["area_m2"] for r in rooms), 2), "rooms": len(rooms)}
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


def lining_findings(ks: dict, nodes: dict, quantities: list[dict], frame: list[dict], wall_runs: dict) -> list[str]:
    """A: per storey with a vector lining face, each coat family the entries measure on any storey against
    LINING_MIN x lining face x storey height. A family missing on a storey counts 0 there."""
    entries = {e["id"]: e for e in ks.get("entries") or []}
    sums = _sums(entries, nodes, quantities, "3.1", "wall_lining", LINING_FAMILIES)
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


def code_rooms(grounds: dict, wall_runs: dict) -> list[dict]:
    """Rooms code sized: RS-<ref>-Rnn (named) and WR-<ref>/rN (its words), each with a perimeter; storey from the
    sheet's wall runs when known."""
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
                    "perimeter_m": v["perimeter_m"], "area_m2": v.get("area_m2")})
    return out


def perimeter_findings(ks: dict, nodes: dict, quantities: list[dict], grounds: dict, wall_runs: dict) -> list[str]:
    """F: a wall lining quantity naming a room code sized (one code room by that name on its storey) whose basis
    assumes the room's size and cites no code room: measure it from the code room."""
    entries = {e["id"]: e for e in ks.get("entries") or []}
    rooms = code_rooms(grounds, wall_runs)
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


def finish_findings(ks: dict, nodes: dict, quantities: list[dict], frame: list[dict], grounds: dict,
                    room_areas: dict, single_building: bool = True) -> list[str]:
    """A, B and F on one set of quantities (a call's own, or a whole house)."""
    wr = {k: v for k, v in (grounds or {}).items() if re.fullmatch(r"WR-[^/]+", str(k))}
    return (lining_findings(ks, nodes, quantities, frame, wr)
            + ceiling_findings(ks, nodes, quantities, frame, room_areas, single_building)
            + perimeter_findings(ks, nodes, quantities, grounds, wr))
