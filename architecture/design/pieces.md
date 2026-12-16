# Pieces: the scan builds the building, piece by piece (proposed design, W1.144)

> Where am I: [map](../README.md) → [method](method.md) → **this page**. Status: **proposed** (ADR 0091). Not built.
> Under test: W1.143 counts whether every drawing item fits a space or an element, on every job.

Written from Florin's walk-through of 16 Dec 2026 on the box house (tech golden T-L3, page 1). Nothing here is built.

## 1. The gap Florin found

Today the scan copies each page as loose lists: dimensions, tags, rooms, specs. Nothing links them. On the box house
plan, `d1 10000` measures the outside of the walls, `W1` is a hole in a wall, `p1` (cavity wall) describes the walls,
`p3` (slab) describes the room's floor. The scan stores none of those links. The inventory and the house join them
later, in the model's head, and join them differently each run. That is where semantics are lost.

Proof it matters: F-012 lead flashing (e50), same inputs, 89 m in run 1 and 55 m in run 2, answer 98 m
(S3 `takeoff/bt-cloud/runs-w1135/`).

Also found in the walk-through: the parts design (ADR 0090) has no place for specs or tags in its `thing` table.

## 2. The idea

The scan says which **building pieces** each page shows. Each piece has an id that stays the same on every page it
appears on. Each page adds **facts** to a piece, and every fact keeps its page.

```mermaid
flowchart LR
    p1["page 1: plan"] -- "length 10 m, opening W1" --> w["piece: rear external wall, GF"]
    p2["page 2: elevation"] -- "height 2.4 m, brick" --> w
    p3["page 3: section"] -- "build-up: brick, cavity, block" --> w
    p4["page 4: schedule"] -- "W1 1200 x 1200" --> o["piece: opening W1"]
    o -- "in" --> w
```

## 3. Two families of pieces (general, not one room)

| Family | What | Holds |
|---|---|---|
| **Space** | a room, hall, landing, garage, loft | its finishes: floor, wall, ceiling, skirting |
| **Element** | wall run (external, internal, party), opening (window, door, rooflight), floor slab, upper floor, roof slope, roof edge (ridge, hip, valley, eaves, verge, abutment), foundation, stair, fitting, service point or run, drain, external works | its build-up, size, type |

Plus a fixed set of **not a piece**: title block, general note, site and location, legend, revision box.

Rules:
- The families follow the NRM 1 elements, so they fit any house, not one room.
- A window is two things: a hole in a wall run (the wall's deduction) and a unit (an item of its own). Its size comes
  from the schedule.
- A page can show many spaces, or part of one. Pieces are per building, not per page.
- A thing that fits no family is `unknown` plus a question, never a guess. Unknowns are logged; the families grow
  only with Florin's yes.

## 4. Box house, page 1, as pieces

| Piece | Family | Facts from page 1 (source) |
|---|---|---|
| open plan room | space | floor: 150 concrete slab, screed (note 2); ceiling: plasterboard and skim (note 4); height 2400 (note 4) |
| external wall, 4 runs | element | outside 10000 x 8000 (d1, d3); inside 9400 x 7400 (d2, d4); cavity, brick outer, block inner, 300 (note 1) |
| W1 W2 (bottom), W3 W4 (top) | element, opening | in its wall run (tag position); size: see drawing 004 |
| D1 (bottom), D2 (right) | element, opening | in its wall run; size: see drawing 004 |
| title block, scale bar | not a piece | scale 1:100 |

## 5. Where it sits in the route

```mermaid
flowchart LR
    scan["scan<br/>pages to pieces + facts"] --> inv["inventory<br/>items of work on pieces"] --> dims["dims<br/>(was: parts)"] --> sq["squaring<br/>(was: house)"] --> draft["draft"]
```

Words, from the quantity surveyor's method (Florin: the scan itself is a machine step, not how a surveyor works):
- **item**: one kind of work, one spec, one building, one storey: the take-off line (was: entry).
- **dim**: one measured piece of an item, pointing to the drawing it came from (was: part).
- **squaring**: multiply out each dim, add them up (was: house).

## 6. What stays, what changes

Stays: dictionary, NRM rules, scores and judge, checks, tech golden, the house API output.
Changes: what the scan stores (pieces and facts, not loose lists); the inventory reads pieces; ADR 0090's `thing`
table becomes pieces and facts, so the SQLite design is redone on this before any build.

Proposed next (ADR 0094, W1.151): pieces become objects of a BIM model, saved as an IFC file (space = `IfcSpace`;
wall, door, window = `IfcWall`, `IfcDoor`, `IfcWindow`; in = `IfcRelVoidsElement` + `IfcRelFillsElement`), and code
measures from that BIM model.

## 7. Open questions

1. Does the split hold? W1.143 measures it on every job (both firms, holdout counted only).
2. Matching the same piece across pages: by tag, grid line, name, or position. How often is it unclear?
3. Who names pieces: code (vectors, text layer) or the model (transcribe)? Both, with code checking the model.
4. Building regs: a connector would back the implied items at the inventory (W1.142); none exists yet.
5. The scan gap (W1.142): `extract/recall.py` exists but is not in the route.
