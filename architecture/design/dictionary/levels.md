# Key levels and fixed enums

> Where am I: [map](../../README.md) → [method](../method.md) → [dictionary contract](README.md) → **this page**.

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [model.md](model.md). Codes and names here are made-up examples, not from any job.

## Key levels, in this order

```mermaid
flowchart LR
    g["NRM group<br/>2.8"] --> e["element<br/>2.8.1"] --> t["type<br/>flat entrance x FD30<br/>(location x fire)"] --> b["building<br/>B1 (aliases)"] --> s["storey<br/>plan sheet gf"] --> r["room<br/>gf.F2.bedroom"] --> l["layer<br/>finishes and<br/>build-ups only"]
```

| Level | Where it lives | Rule |
|---|---|---|
| NRM group, element | dictionary | NRM 1 section numbers only, never NRM text (rule 2). |
| type | dictionary (the list of types per element, with its **axes**) and inventory (`type.codes`, `type.axes`) | From the **type-source ladder** below. A type is the combination of its element's axis values (doors: location class x fire rating; walls: code or build-up). A thing no rung types is still listed, type `to_confirm`, with a type question (N1). |
| building | inventory | A list of buildings, each with its **aliases** (the names it has on different pages). Every job has at least one (`B1`). Groups 0, 8, 9 and over sit on the building `site`. |
| storey | inventory | The **plan sheet** a thing is drawn on, from the storey enum; the level printed on the sheet (half levels, split levels) is kept as a note. Roofs sit on storey `roof`. `all` = not split by storey (a node measured at building or job); `site` entries use `all`. |
| room | inventory | Under its storey. Room id = the drawing's room code; with no code, storey + unit (flat) + room name (`gf.F2.bedroom`). Where a node is measured at room level (`measured_at`, [model.md](model.md)), the storey total is the sum of its rooms, shown on top, never stored apart. Doors: storey, room optional. Outline elements: see [open question 1](open-questions.md). |
| layer | dictionary | Only for finishes (3.x) and build-ups (floor, wall, roof). Every other node has layer `whole`. |

## Type-source ladder (changed 12 Dec after deep dives 1 and 2: decision 2)

Take the first rung that exists. Each step cites the page (or spec item) and the **exact label**; code checks the
label is in the cited **page text**: the transcript file of a drawing page, or the text of one `specs.json` item.
A label found only under a transcript's `## Notes` is no rung.

1. A **project code** (a build-up or finish code such as FC-01, a wall type code; third-party codes printed on the
   drawings count).
2. A **schedule row and every axis column** of the element (doors: location class **and** fire rating, N3; others:
   material). The type is the combination.
3. A **spec item** (`spec_item`: cites the `specs.json` id, N4).
4. A **named build-up block, legend entry or detail title**, or a **plan label** (`plan_label`: a label or symbol
   under `## Tags and labels`, N4).
5. Else the type is `to_confirm` with a type question; the entry stays listed and is measured (N1).

Every entry also carries a **locator**: where the thing is drawn (tag, legend entry, hatch or label on a drawing
page), or a locator question. A code found only in the spec keeps the hatch that shows where it is drawn.

## Fixed enums (in `dictionary.v2.json`, once; code reads them from there, no second copy)

| Enum | Values |
|---|---|
| storeys | lg, gf, ff, sf, tf, 4f, roof, all (`roof` is new; `all` = not split by storey) |
| buildings | free ids per job (`B1`, `B2` ...) with aliases, plus the fixed `site` |
| layers | board, skim, plaster, paint, tile, screed, insulation, finish, whole, extra_over (as v1) |
| units | m, m2, m3, nr, kg, t, week, item (`item` is new; `other` entries use `item`, or `week` for prelims given in weeks) |
| faces | ext_wall, int_wall, wall_lining, wall_trim, floor, skirting, ceiling, ceiling_trim, roof, roof_edge, opening, foundation, slab, none |
| inventory outcomes | listed, question (usual items only), not_on_job (omitted or by others only) ([life.md](life.md)) |
| type status | confirmed, to_confirm |
| house outcomes | measured, question ([life.md](life.md)) |
| measured_at, line_at | room, storey, building, job |
| schedule kinds | door, window, finish, build-up, sanitary, me_legend, not_takeoff |
| type sources | code, schedule_column, spec_item, buildup_title, legend, detail_title, plan_label, usual (the ladder above; `usual`: [build.md](build.md)) |
| axes | location, fire, material, code (per element, in the dictionary) |
| entry flags | option, provisional |
| types | one closed list per element, written into the element (for example 2.8.1 internal doors: location class x fire rating; 2.5.1: by facing material). Built bottom-up ([build.md](build.md)). |
| kinds of source | measure (a map measure), house (house quantity ids), element (house elements, counted) |
