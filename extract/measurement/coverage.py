"""Cover every tag, row and printed build-up a quantity depends on (W1.108, causes.md K45): plain code, no model.
The W1.92 idea (every legend item counted or asked) applied to downpipe tags, door schedule rows and floor build-ups.
Domain code: no file, no model, no print.

```
coverage_findings(key_set, house, nodes, sheets, everyone) -> [Finding(entry, text)]
  ├─ rwp_tags_uncited     D1: the downpipe entries cite (<page>:tag/RWP) a sheet with as many RWP tags as the
  │                       fullest sheet: the same pipes show on plans, elevations and roof plans (plan pictures of
  │                       one sheet: the fullest; elevations: added), so the fullest sheet is the count
  ├─ lintel_rows_uncited  D2: every door/window schedule row in a masonry wall (its wall column names a thickness
  │                       a masonry spec prints, or brick/block) is cited by a lintel entry (the row, or the table
  │                       and the row's number in the basis); external rows (>= 250 mm) go to the ext_wall lintel
  │                       entry, internal rows to the int_wall one. The house's own question does not settle a
  │                       row code places in a masonry wall (F-012 r1 asked whether a wall a spec prints as
  │                       block was block): it is sent back, then asked by code
  ├─ buildup_depth_assumed E: a lowest floor dig or disposal (1.1.3, m3) resting on an assumption, citing none of
  │                       the floor build-up the sheets print (screed, insulation, beam ...): the printed layers
  │                       are summed, never a default depth
  └─ door_rows_differ     D3 (W1.113, K48): per storey, the internal door sets the house counts (int_door.*_none,
                          *_fdNN) equal the door schedule's internal rows, within 0: all doors, each fire rating
                          (FD30 rows vs *_fd30 nodes), and pairs (*_pair_* nodes vs rows printed as a pair or a
                          leaf 1200 mm wide or more). External: a wall at or over 250 mm, or a row an ext_door
                          count cites. A class the key set lists no entry for, or one whose entries sit in
                          another call, is not checked here
```

Each finding goes back to the house call once, as a fix turn (`house_calls.measure_entries`, soft: send back
first). One still there after the fix becomes a code question (`house8.coverage_questions`): never a number.
Rule 4: the check never adds a quantity itself. Thresholds and evidence: rules-register.md ("Coverage of tags,
rows and build-ups").
"""
from __future__ import annotations

import re

from extract.measurement.services import Finding
from extract.schedules import column_roles, normalise_tag, storey_of

RWP_TAG = re.compile(r"^\s*r\.?\s?w\.?\s?p\b", re.I)
DOWNPIPE = re.compile(r"downpipe")
TAG_REF = re.compile(r":tag/\s*r\.?\s?w\.?\s?p\b", re.I)     # a quantity citing the tags it counted: P001:tag/RWP
EXT_MIN_MM = 250            # a schedule row's wall at or over this is an external (cavity) wall
WALL_TOL_MM = 5             # a row's wall thickness matches a printed masonry size within this
MASONRY = re.compile(r"\b(brick|block|masonry)", re.I)
NOT_A_WALL = re.compile(r"floor|infill|beam|paving|paver|kerb|padstone|lintel", re.I)
NO_LINTEL = {"", "-", "--", "n/a", "na", "none", "no", "nil"}
FLOOR = re.compile(r"\b(ground floor|lowest floor|floor slab|ground slab|ground bearing|screed|beam and block|"
                   r"beam & block)", re.I)
UPPER = re.compile(r"first|second|upper|roof|intermediate|ceiling|loft|stair|paving|path|drive|drain|lift|external",
                   re.I)
LAYER = re.compile(r"screed|insulation|pir|beam|slab|hardcore|blinding|concrete|build.?up|void", re.I)
ASSUMED = re.compile(r"\bassum", re.I)
ROW_REF = re.compile(r"^(?P<page>[^:]+):(?P<table>[^/]+)/r(?P<row>\d+)$")
ROW_ID = re.compile(r"\b(\d?[A-Z]{1,3})\s?-?\s?(\d{1,3})\b")
RANGE = re.compile(r"\b(\d?[A-Z]{1,3})\s?-?\s?(\d{1,3})\s*(?:-|–|TO)\s*(?:\1)?\s?-?\s?(\d{1,3})\b")


def _listed(key_set: dict, nodes: dict, keep) -> list[dict]:
    return [e for e in key_set.get("entries") or [] if e.get("outcome") == "listed" and nodes.get(e.get("node"))
            and keep(e, nodes[e["node"]])]


def _quantities(house: dict, ids: set) -> list[dict]:
    return [q for q in house.get("quantities") or [] if q.get("entry") in ids]


def _page(ref) -> str:
    return str(ref).partition(":")[0]


# ---------- D1: downpipe tags ----------

def rwp_tags(sheets: dict) -> dict[str, int]:
    """RWP tags per sheet: {page: count}, sheets with none left out. Plan pictures of one sheet show the same pipes
    (ground and first floor plans: the one with the most counts); elevations show a face each (they add up)."""
    out = {}
    for ref, f in (sheets or {}).items():
        plan = {v.get("id") for v in (f or {}).get("views") or [] if isinstance(v, dict)
                and re.search(r"\bplans?\b", f"{v.get('what') or ''} {v.get('title') or ''}", re.I)}
        on_plan, other = {}, 0
        for t in (f or {}).get("tags") or []:
            if isinstance(t, dict) and RWP_TAG.match(str(t.get("tag"))):
                if t.get("view") in plan:
                    on_plan[t["view"]] = on_plan.get(t["view"], 0) + 1
                else:
                    other += 1
        n = max(max(on_plan.values(), default=0), other)
        if n:
            out[ref] = n
    return out


def rwp_tags_uncited(key_set: dict, house: dict, nodes: dict, sheets: dict) -> list[Finding]:
    """D1: the downpipe entries' quantities cite a sheet holding as many RWP tags as the fullest sheet. One sheet
    shows every pipe; others show a part (the first floor plan: the main eaves' pipes, not the wings')."""
    ents = _listed(key_set, nodes, lambda e, n: DOWNPIPE.search(n["id"]) and n.get("unit") == "m")
    tags = rwp_tags(sheets)
    if not ents or not tags:
        return []
    qs = _quantities(house, {e["id"] for e in ents})
    cited = {p: tags[p] for p in {_page(r) for q in qs for r in q.get("refs") or [] if TAG_REF.search(str(r))}
             if p in tags}
    best = max(cited.values(), default=0)
    more = {p: n for p, n in sorted(tags.items()) if n > best}
    if not more:
        return []
    ids = ", ".join(f"{e['id']} ({e['node']})" for e in ents)
    return [Finding(ents[0]["id"], f"{ids}: RWP tags not cited: "
                    + ", ".join(f"{p} shows {n}" for p, n in more.items())
                    + f"; the downpipes cite {', '.join(f'{p} ({n})' for p, n in sorted(cited.items())) or 'no tagged sheet'}"
                    + ": measure a downpipe for every RWP tag of the sheet that shows the most, from its own roof part "
                      "to the ground (cite it, e.g. <page>:tag/RWP), or ask naming the tags left out; never a pipe "
                      "the drawings do not show")]


# ---------- D2: lintels over schedule rows ----------

def norm_id(s) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())


def ids_named(text: str) -> set[str]:
    """Opening numbers a text names: 'D01, D10', '1D-05', 'W-01 to W-11', 'D02-D07' (a range names each)."""
    t = str(text or "").upper()
    out = {m.group(1) + m.group(2).zfill(2) for m in ROW_ID.finditer(t)}
    out |= {m.group(1) + m.group(2) for m in ROW_ID.finditer(t)}
    for m in RANGE.finditer(t):
        a, b = int(m.group(2)), int(m.group(3))
        if a < b <= a + 60:
            w = len(m.group(2))
            out |= {m.group(1) + str(i).zfill(w) for i in range(a, b + 1)}
    return {norm_id(x) for x in out}


def masonry_sizes(sheets: dict) -> set[float]:
    """The wall thicknesses (mm) a masonry spec prints: 'block work walls 140', 'inner leaf 100mm block'; never a
    floor's infill block or a paver."""
    out = set()
    for f in (sheets or {}).values():
        for s in (f or {}).get("specs") or []:
            if not isinstance(s, dict):
                continue
            words = " ".join(str(s.get(k) or "") for k in ("element", "material", "text"))
            if MASONRY.search(words) and not NOT_A_WALL.search(str(s.get("element") or "")):
                out |= {float(x) for x in s.get("sizes_mm") or [] if isinstance(x, (int, float)) and 75 <= x < 250}
    return out


def _col(cols: list, rx: str) -> int | None:
    return next((i for i, c in enumerate(cols) if re.search(rx, str(c), re.I)), None)


def schedule_rows(sheets: dict, ext_masonry: bool) -> list[dict]:
    """Door, window and opening schedule rows in a masonry wall that take a lintel: {page, table, row (1-based),
    id, wall (mm or None), external}. A row with no wall column, or a wall the code cannot place, is left out."""
    sizes = masonry_sizes(sheets)
    out = []
    for ref, f in sorted((sheets or {}).items()):
        for t in (f or {}).get("tables") or []:
            cols = [str(c) for c in t.get("columns") or []]
            if not re.search(r"door|window|opening", f"{t.get('title')} {' '.join(cols[:1])}", re.I):
                continue
            wc, lc = _col(cols, r"wall"), _col(cols, r"lintel")
            if wc is None:
                continue
            for i, row in enumerate(t.get("rows") or [], 1):
                if not isinstance(row, list) or not row or not norm_id(row[0]):
                    continue
                if lc is not None and lc < len(row) and str(row[lc]).strip().lower() in NO_LINTEL:
                    continue
                cell = str(row[wc]) if wc < len(row) else ""
                mm = re.search(r"(\d{2,3})\s*(?:mm)?\b", cell)
                wall = float(mm.group(1)) if mm else None
                if wall is not None and wall >= EXT_MIN_MM:
                    if not ext_masonry:
                        continue
                    external = True
                elif MASONRY.search(cell) or (wall is not None and any(abs(wall - s) <= WALL_TOL_MM for s in sizes)):
                    external = False
                else:
                    continue
                out.append({"page": ref, "table": t.get("id"), "row": i, "id": str(row[0]).strip(),
                            "wall": wall, "external": external})
    return out


def _cites_row(r: dict, qs: list[dict]) -> bool:
    for q in qs:
        refs = [str(x) for x in q.get("refs") or []]
        if f"{r['page']}:{r['table']}/r{r['row']}" in refs:
            return True
        if (f"{r['page']}:{r['table']}" in refs or any(_page(x) == r["page"] for x in refs)) \
                and norm_id(r["id"]) in ids_named(f"{q.get('basis') or ''} {q.get('expr') or ''}"):
            return True
    return False


def lintel_rows_uncited(key_set: dict, house: dict, nodes: dict, sheets: dict,
                        everyone: list[dict] | None = None) -> list[Finding]:
    """D2: every schedule row in a masonry wall is cited by a lintel entry of its side (ext_wall lintels: rows at
    or over EXT_MIN_MM; int_wall lintels: the rest). A row cited by any lintel entry is covered."""
    ents = _listed(key_set, nodes, lambda e, n: "lintel" in n["id"] and n["id"].split(".")[0] in ("ext_wall",
                                                                                                    "int_wall"))
    if not ents:
        return []
    alle = everyone if everyone is not None else key_set.get("entries") or []
    ext_masonry = any(e.get("outcome") == "listed" and str(e.get("node", "")).startswith("ext_wall.")
                      and MASONRY.search(str(e.get("node"))) for e in alle)
    rows = schedule_rows(sheets, ext_masonry)
    all_qs = _quantities(house, {e["id"] for e in ents})
    out = []
    for e in ents:
        external = e["node"].startswith("ext_wall.")
        mine = [r for r in rows if r["external"] == external]
        left = [r for r in mine if not _cites_row(r, all_qs)]
        if not left:
            continue
        say = ", ".join(f"{r['id']} ({r['page']}:{r['table']}/r{r['row']}, wall {r['wall']:g} mm)"
                        if r["wall"] is not None else f"{r['id']} ({r['page']}:{r['table']}/r{r['row']})" for r in left)
        out.append(Finding(e["id"], f"{e['id']} ({e['node']}): schedule rows in masonry walls no lintel count cites: "
                                    f"{say}: count a lintel over each (cite the row, e.g. "
                                    f"{left[0]['page']}:{left[0]['table']}/r{left[0]['row']}), or ask naming the row "
                                    "when its wall is not masonry; never a lintel the drawings do not show"))
    return out


# ---------- E: depth from the printed build-up ----------

def buildup_items(sheets: dict) -> list[tuple[str, str]]:
    """The lowest floor's printed layers: (ref '<page>:p<n>', text), from sheet specs naming a ground floor or slab
    and a layer (screed, insulation, beam ...) with a printed size; never an upper floor or roof."""
    out = []
    for ref, f in sorted((sheets or {}).items()):
        for s in (f or {}).get("specs") or []:
            if not isinstance(s, dict) or not s.get("id"):
                continue
            el, words = str(s.get("element") or ""), f"{s.get('element') or ''} {s.get('text') or ''}"
            if FLOOR.search(el) and not UPPER.search(el) and LAYER.search(words) and s.get("sizes_mm"):
                out.append((f"{ref}:{s['id']}", str(s.get("text") or el)))
    return out


def buildup_depth_assumed(key_set: dict, house: dict, nodes: dict, sheets: dict) -> list[Finding]:
    """E: a lowest floor dig or disposal (element 1.1.3, m3) resting on an assumption and citing no printed layer
    of the floor build-up, while the sheets print one."""
    ents = _listed(key_set, nodes, lambda e, n: n.get("element") == "1.1.3" and n.get("unit") == "m3")
    items = buildup_items(sheets)
    if not ents or not items:
        return []
    refs_of = {r for r, _ in items}
    assumptions = {a.get("id") for a in house.get("assumptions") or [] if isinstance(a, dict)}
    out = []
    for e in ents:
        for q in _quantities(house, {e["id"]}):
            refs = {str(r) for r in q.get("refs") or []}
            if refs & refs_of:
                continue
            leaned = sorted(refs & assumptions)
            if not leaned and not ASSUMED.search(str(q.get("basis") or "")):
                continue
            quote = "; ".join(f"{r} {t[:90]!r}" for r, t in items[:4])
            out.append(Finding(e["id"], f"{q.get('id')} ({e['node']}): a depth assumed ({', '.join(leaned) or 'basis'}) "
                                        f"where the sheets print the floor build-up: {quote}: take the depth as the "
                                        "sum of the printed layers below finished floor (cite each), adding only "
                                        "what no sheet prints as an assumption; or ask naming the layer missing"))
    return out


# ---------- D3: door sets against the door schedule rows (W1.113, K48) ----------

DOOR_SET = re.compile(r"^int_door\.[a-z_]+_(none|fd\d+)$")     # a door set counted per leaf or pair, by fire rating
FIRE = re.compile(r"\bfd\s?-?(\d{2,3})(?!\d)", re.I)      # FD30, FD 30, FD-60, FD30S (smoke seals)
PAIR = re.compile(r"\bpairs?\b|\bdouble\s(leaf|leaves|doors?)\b|\bfrench\s(doors?|pair)\b|\bleaves\b", re.I)
PAIR_MIN_MM = 1200          # a door leaf (the Size column) this wide or wider is a pair


def door_tables(sheets: dict):
    """(page, table) of every door schedule: titled door and not window (a window schedule may head its first column
    'Door No.'), or untitled with a door first column."""
    for ref, f in sorted((sheets or {}).items()):
        for t in (f or {}).get("tables") or []:
            title, cols = str(t.get("title") or ""), [str(c) for c in t.get("columns") or []]
            if re.search(r"window", title, re.I):
                continue
            if re.search(r"door", title, re.I) or (not title.strip() and cols and re.search(r"door", cols[0], re.I)):
                yield ref, t


def door_rows(sheets: dict) -> list[dict]:
    """Every door schedule row: {page, table, row (1-based), id, storey, wall (mm or None), fire ('fd30', 'none', or
    None: no fire column), pair}. Storey: the level column, else the tag's storey prefix, else the title."""
    out = []
    for ref, t in door_tables(sheets):
        cols = [str(c) for c in t.get("columns") or []]
        roles = column_roles(cols)
        wc = _col(cols, r"wall")
        sc = next((i for i, c in enumerate(cols) if re.search(r"\bsize\b|\bleaf\b", c, re.I)
                   and not re.search(r"op(e)?n|struc", c, re.I)), None)
        for i, row in enumerate(t.get("rows") or [], 1):
            if not isinstance(row, list) or not row:
                continue
            cell = (lambda k: str(row[k]) if k is not None and k < len(row) else "")
            tag = cell(roles.get("tag", 0)).strip()
            if not norm_id(tag):
                continue
            st = storey_of(cell(roles.get("level"))) or normalise_tag(tag)[1] or storey_of(t.get("title"))
            mm = re.search(r"(\d{2,3})\s*(?:mm)?\b", cell(wc))
            fire = None
            if "fire" in roles:
                m = FIRE.search(cell(roles["fire"]))
                fire = f"fd{int(m.group(1))}" if m else "none"
            leaf = re.match(r"\s*(\d{3,4})", cell(sc))
            pair = bool(PAIR.search(" ".join(str(c) for c in row))) or bool(leaf and int(leaf.group(1)) >= PAIR_MIN_MM)
            out.append({"page": ref, "table": t.get("id"), "row": i, "id": tag, "storey": st,
                        "wall": float(mm.group(1)) if mm else None, "fire": fire, "pair": pair})
    return out


def _eid(i: str) -> tuple:
    return len(str(i)), str(i)                   # e96 before e206


def _door_class(node: str) -> tuple[str, bool]:
    m = DOOR_SET.match(node)
    return (m.group(1) if m else ""), "_pair_" in node


def door_rows_differ(key_set: dict, house: dict, nodes: dict, sheets: dict,
                     everyone: list[dict] | None = None) -> list[Finding]:
    """D3: per storey, the house's internal door-set counts equal the schedule's internal rows, within 0, for all
    doors, each fire rating and pairs. Per storey only when every row and every count has one (a count on 'all'
    compares the totals)."""
    ents = _listed(key_set, nodes, lambda e, n: bool(DOOR_SET.match(n["id"])))
    rows = door_rows(sheets)
    if not ents or not rows:
        return []
    alle = [e for e in (everyone if everyone is not None else key_set.get("entries") or [])
            if e.get("outcome") == "listed" and DOOR_SET.match(str(e.get("node") or ""))]
    mine = {e["id"] for e in ents}
    ext_qs = _quantities(house, {e["id"] for e in _listed(key_set, nodes, lambda e, n: n["id"].startswith("ext_door."))})
    inside = [r for r in rows if not ((r["wall"] is not None and r["wall"] >= EXT_MIN_MM) or _cites_row(r, ext_qs))]
    fires = sorted({r["fire"] for r in inside if r["fire"] not in (None, "none")})
    classes = [("all internal doors", lambda f, p: True, lambda r: True)]
    classes += [(f"fire rated {k.upper()}", (lambda k: lambda f, p: f == k)(k), (lambda k: lambda r: r["fire"] == k)(k))
                for k in fires]
    classes += [("door pairs", lambda f, p: p, lambda r: r["pair"])]
    out = []
    for label, of_node, of_row in classes:
        ce = [e for e in ents if of_node(*_door_class(e["node"]))]
        if not ce or any(e["id"] not in mine for e in alle if of_node(*_door_class(e["node"]))):
            continue
        cr = [r for r in inside if of_row(r)]
        qs = [q for q in _quantities(house, {e["id"] for e in ce}) if isinstance(q.get("value"), (int, float))]
        by_storey = all(r["storey"] for r in cr) and all(q.get("storey") not in (None, "all") for q in qs)
        for st in sorted({r["storey"] for r in cr} | {q.get("storey") for q in qs}) if by_storey else ["all"]:
            rs = [r for r in cr if not by_storey or r["storey"] == st]
            sq = [q for q in qs if not by_storey or q.get("storey") == st]
            got = sum(q["value"] for q in sq)
            if abs(got - len(rs)) < 1e-6:
                continue
            left = [r for r in rs if not _cites_row(r, sq)]
            ids = ", ".join(sorted((e["id"] for e in ce), key=_eid))
            say = ", ".join(f"{r['id']} ({r['page']}:{r['table']}/r{r['row']})" for r in left) or "none"
            out.append(Finding(min((e["id"] for e in ce), key=_eid),
                               f"{ids} (door sets): {label} on {st}: the door schedule lists {len(rs)} internal rows, "
                               f"the house counts {got:g} ({got - len(rs):+g}); rows no such count cites: {say}: "
                               "count one door set per row of its kind and storey (cite the row, e.g. "
                               f"{(left or rs or cr)[0]['page']}:{(left or rs or cr)[0]['table']}/r"
                               f"{(left or rs or cr)[0]['row']}), or ask naming the row; never a door the drawings "
                               "do not show"))
    return out


def coverage_findings(key_set: dict, house: dict, nodes: dict, sheets: dict,
                      everyone: list[dict] | None = None) -> list[Finding]:
    """D1, D2, D3 and E. Empty = every tag, row and build-up a quantity depends on is cited or asked."""
    return (rwp_tags_uncited(key_set, house, nodes, sheets) + lintel_rows_uncited(key_set, house, nodes, sheets, everyone)
            + door_rows_differ(key_set, house, nodes, sheets, everyone)
            + buildup_depth_assumed(key_set, house, nodes, sheets))


def coverage_problems(key_set: dict, house: dict, nodes: dict, sheets: dict,
                      everyone: list[dict] | None = None) -> list[str]:
    """The findings as fix-turn text (send back first)."""
    return [f.text for f in coverage_findings(key_set, house, nodes, sheets, everyone)]
