"""Cover every tag, row, printed build-up and printed site dimension a quantity depends on (W1.108, causes.md K45;
W1.116, K50): plain code, no model.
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
  ├─ roof_work_unmeasured G (W1.134, K61): a valley or abutment a roof plan sheet specifies (its spec items:
  │                       valley, valley lining, abutment, soaker, apron, step flashing) that no roof edge
  │                       quantity (roof_cover, m) cites and no flashing quantity names (a clause saying
  │                       "asked" does not count):
  │                       sent back naming the items; the house measures the runs from the roof plan or asks
  ├─ site_dims_unused     F (W1.116, K50): an external works run or area (fence, boundary wall, paving, tarmac,
  │                       kerb; m or m2) asked or assumed, while a site sheet's transcript prints dimensions next
  │                       to that item (a Dimensions line or a chain whose words name it): sent back quoting them;
  │                       printed figures only, never scaled off the drawing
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
rows, build-ups, site dimensions and roof work").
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


# ---------- F: external works from the site sheet's printed dimensions ----------

SITE_DIMS = "site sheet prints"          # in every F finding's text: the code question's kind is "dimension"
SITE_VIEW = re.compile(r"\bsite\b|external works|landscap", re.I)
NOT_SITE_VIEW = re.compile(r"existing|survey|topograph|detail|\bnts\b|elevation|section", re.I)
SITE_UNITS = {"m", "m2"}
SITE_ITEMS = ((re.compile(r"^fence\..*railing"), re.compile(r"railing|front boundary", re.I)),
              (re.compile(r"^fence\."), re.compile(r"fenc", re.I)),
              (re.compile(r"^bnd_wall\."), re.compile(r"\bwall|\bpiers?\b|front boundary", re.I)),
              (re.compile(r"^paving\..*(asphalt|tarmac)"), re.compile(r"tarmac|asphalt|\bdrive", re.I)),
              (re.compile(r"^paving\..*(kerb|edging)"), re.compile(r"kerb|edging|\bdrive|\bpaths?\b|patio", re.I)),
              (re.compile(r"^paving\."), re.compile(r"paving|patio|\bpaths?\b|terrace|\bdrive|tarmac", re.I)))
NUMBER = re.compile(r"(?<![\d.])\d{3,6}(?![\d.])")
DIM_ID = re.compile(r"\b(d\d+)\b")
SITE_QUOTES = 8                          # printed lines quoted per finding


def site_words(node_id: str):
    """The words a site sheet's dimension line or chain uses for this node's item; None: not an external works
    run or area this check reads."""
    return next((w for rx, w in SITE_ITEMS if rx.search(node_id)), None)


def is_site_view(f: dict, view) -> bool:
    """A proposed site or external works plan picture: never an existing or survey plan, a detail, an elevation or
    a section (a fence panel's 1830 is no run). A line naming no known view goes by the sheet's kind and title."""
    v = next((x for x in f.get("views") or [] if isinstance(x, dict) and x.get("id") == view), None)
    if v is None:
        words = str(f.get("title") or "")
        return str(f.get("kind") or "").lower() == "site" and not NOT_SITE_VIEW.search(words)
    words = f"{v.get('what') or ''} {v.get('title') or ''}"
    return bool(SITE_VIEW.search(words)) and not NOT_SITE_VIEW.search(words)


def _with_ids(text: str, f: dict, view) -> str:
    """A printed line with each figure's dimension id when one dimension of the view carries it: '27706 [d6]'."""
    dims = [d for d in f.get("dimensions") or [] if isinstance(d, dict) and (view is None or d.get("view") == view)]

    def tag(m):
        ids = [d.get("id") for d in dims if str(d.get("mm")) == m.group(0) and d.get("id")]
        return f"{m.group(0)} [{ids[0]}]" if len(ids) == 1 else m.group(0)
    return NUMBER.sub(tag, text)


def site_dims(sheets: dict, words) -> list[str]:
    """What the proposed site plans print next to an item (is_site_view): '<page> <view>: <line>' for each Dimensions line naming it,
    '<page>:<chain> (<along>): d1 553 + d2 1670 ...' for each chain whose words name it. The chain's parts are
    quoted, never summed: the house measures."""
    out = []
    for ref, f in sorted((sheets or {}).items()):
        if not isinstance(f, dict):
            continue
        dims = {d.get("id"): d for d in f.get("dimensions") or [] if isinstance(d, dict)}
        for c in f.get("chains") or []:
            if isinstance(c, dict) and is_site_view(f, c.get("view")) and words.search(str(c.get("along") or "")):
                parts = " + ".join(f"{p} {(dims.get(p) or {}).get('mm', '?')}" for p in c.get("parts") or [])
                over = f", overall {c['overall']} {(dims.get(c['overall']) or {}).get('mm', '?')}" \
                    if c.get("overall") else ""
                out.append(f"{ref}:{c.get('id')} ({c.get('along')}): {parts}{over}")
        for ln in f.get("dimension_lines") or []:
            if isinstance(ln, dict) and is_site_view(f, ln.get("view")) and words.search(str(ln.get("text") or "")) \
                    and NUMBER.search(str(ln.get("text") or "")):
                out.append(f"{ref} {ln.get('view') or ''}: {_with_ids(str(ln['text']), f, ln.get('view'))}".replace(
                    f"{ref} :", f"{ref}:"))
    return out


def _leans(q: dict, assumptions: set) -> bool:
    return bool({str(r) for r in q.get("refs") or []} & assumptions) or bool(ASSUMED.search(str(q.get("basis") or "")))


def site_dims_unused(key_set: dict, house: dict, nodes: dict, sheets: dict) -> list[Finding]:
    """F: an external works run or area (m, m2) with no quantity (asked) or resting on an assumption, while a site
    sheet prints dimensions whose words name its item. Sent back quoting them; the house measures from them or
    asks naming why they do not give it. Code never writes the quantity, and never scales the drawing."""
    ents = _listed(key_set, nodes, lambda e, n: n.get("unit") in SITE_UNITS and site_words(n["id"]) is not None)
    if not ents:
        return []
    assumptions = {a.get("id") for a in house.get("assumptions") or [] if isinstance(a, dict)}
    out = []
    for e in ents:
        qs = _quantities(house, {e["id"]})
        if qs and not all(_leans(q, assumptions) for q in qs):
            continue
        quotes = site_dims(sheets, site_words(e["node"]))
        if not quotes:
            continue
        how = "assumed" if qs else "asked (no quantity)"
        pages = sorted({x.partition(":")[0].partition(" ")[0] for x in quotes})
        first = DIM_ID.search("; ".join(quotes[:SITE_QUOTES]))
        cite = f"{pages[0]}:{first.group(1)}" if first else f"{pages[0]}:<dimension id>"
        out.append(Finding(e["id"], f"{e['id']} ({e['node']}): {how}, but the {SITE_DIMS} dimensions next to this "
                                    f"item ({', '.join(pages)}): " + "; ".join(quotes[:SITE_QUOTES])
                           + f": measure it from these printed figures (cite each dimension, e.g. {cite}), adding "
                             "only what no figure gives as an assumption; never scaled off the drawing; or ask "
                             "naming why the printed figures do not give it"))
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


# ---------- G: valleys and abutments a roof plan specifies (W1.134, K61) ----------

ROOF_WORK = {"valleys": re.compile(r"valley", re.I),
             "abutments": re.compile(r"abut|soaker|apron|step.?flash", re.I)}
ROOF_SHEET = re.compile(r"roof plan", re.I)
ROOF_WORK_NODE = "roof_cover.flashing_m"        # "flashings, aprons, soakers, upstands and valleys at junctions"
ASKED = re.compile(r"\bask|not measured|left out|excluded", re.I)


def roof_work_items(sheets: dict) -> dict[str, list[tuple[str, str]]]:
    """{kind: [(ref '<page>:<spec id>', text)]}: the valley and abutment items each roof plan sheet specifies."""
    out: dict[str, list] = {}
    for ref, f in sorted((sheets or {}).items()):
        what = " ".join([str((f or {}).get("title") or "")] + [str(v.get("what") or "") for v in (f or {}).get("views")
                                                               or [] if isinstance(v, dict)])
        if not ROOF_SHEET.search(what):
            continue
        for sp in (f or {}).get("specs") or []:
            if not isinstance(sp, dict) or not sp.get("id"):
                continue
            for kind, rx in ROOF_WORK.items():
                if rx.search(str(sp.get("element") or "")):
                    out.setdefault(kind, []).append((f"{ref}:{sp['id']}", str(sp.get("text") or sp.get("element"))))
    return out


def roof_work_unmeasured(key_set: dict, house: dict, nodes: dict, sheets: dict) -> list[Finding]:
    """G: a valley or abutment kind a roof plan specifies, with no roof edge quantity (roof_cover, unit m) citing one
    of its items, and no flashing quantity (the node that measures valleys and abutments) naming it outside a clause
    that says it was asked."""
    ents = _listed(key_set, nodes, lambda e, n: n["id"].startswith("roof_cover.") and n.get("unit") == "m")
    items = roof_work_items(sheets)
    if not ents or not items:
        return []
    qs = _quantities(house, {e["id"] for e in ents})
    host = next((e for e in ents if e["node"] == "roof_cover.flashing_m"), ents[0])
    named = _quantities(house, {e["id"] for e in ents if e["node"] == ROOF_WORK_NODE})   # an eaves basis saying
    # "the dormers meet the slope at valleys" measures no valley (F-012 r1): only the flashing entry names it
    out = []
    for kind, its in sorted(items.items()):
        refs = {r for r, _ in its}
        rx = ROOF_WORK[kind]
        said = (any(refs & {str(x) for x in q.get("refs") or []} for q in qs)
                or any(rx.search(c) and not ASKED.search(c) for q in named
                       for c in re.split(r"[.;]", str(q.get("basis") or ""))))
        if said:
            continue
        quote = "; ".join(f"{r} {t[:70]!r}" for r, t in its[:3])
        out.append(Finding(host["id"], f"{host['id']} ({host['node']}): the roof plan specifies {kind} ({quote}) and no "
                                       f"roof edge quantity measures them: measure each {kind[:-1]} run from the roof "
                                       f"plan's figures (cite the item, e.g. {its[0][0]}), or ask naming the figure "
                                       "missing; never a run the drawings do not show"))
    return out


def coverage_findings(key_set: dict, house: dict, nodes: dict, sheets: dict,
                      everyone: list[dict] | None = None) -> list[Finding]:
    """D1, D2, D3, E, F and G. Empty = every tag, row, build-up and printed site dimension a quantity depends on is
    cited or asked."""
    return (rwp_tags_uncited(key_set, house, nodes, sheets) + lintel_rows_uncited(key_set, house, nodes, sheets, everyone)
            + door_rows_differ(key_set, house, nodes, sheets, everyone)
            + buildup_depth_assumed(key_set, house, nodes, sheets) + site_dims_unused(key_set, house, nodes, sheets)
            + roof_work_unmeasured(key_set, house, nodes, sheets))


def coverage_problems(key_set: dict, house: dict, nodes: dict, sheets: dict,
                      everyone: list[dict] | None = None) -> list[str]:
    """The findings as fix-turn text (send back first)."""
    return [f.text for f in coverage_findings(key_set, house, nodes, sheets, everyone)]
