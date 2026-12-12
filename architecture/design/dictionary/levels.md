# Key levels and fixed enums

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [model.md](model.md). Codes and names here are made-up examples, not from any job.

## Key levels, in this order

```mermaid
flowchart LR
    g["NRM group<br/>2.8"] --> e["element<br/>2.8.1"] --> t["type<br/>flat entrance<br/>(Location column)"] --> b["building<br/>B1 (aliases)"] --> s["storey<br/>plan sheet gf"] --> r["room<br/>gf.F2.bedroom"] --> l["layer<br/>finishes and<br/>build-ups only"]
```

| Level | Where it lives | Rule |
|---|---|---|
| NRM group, element | dictionary | NRM 1 section numbers only, never NRM text (rule 2). |
| type | dictionary (the list of types per element) and key set (`type_codes[]`) | From the **type-source ladder** below. Words in general notes are never a type source. A thing no rung types is a question. |
| building | key set | A list of buildings, each with its **aliases** (the names it has on different pages). Every job has at least one (`B1`). Groups 0, 8, 9 and over sit on the building `site`. |
| storey | key set | The **plan sheet** a thing is drawn on, from the storey enum; the level printed on the sheet (half levels, split levels) is kept as a note. Roofs sit on storey `roof`. |
| room | key set | Under its storey. Room id = the drawing's room code; with no code, storey + unit (flat) + room name (`gf.F2.bedroom`). Where a node is measured at room level (`measured_at`, [model.md](model.md)), the storey total is the sum of its rooms, shown on top, never stored apart. Doors: storey, room optional. Outline elements: see [open question 1](open-questions.md). |
| layer | dictionary | Only for finishes (3.x) and build-ups (floor, wall, roof). Every other node has layer `whole`. |

## Type-source ladder (changed 12 Dec after the deep dive: decision 2)

Take the first rung that exists. Each step cites the page and the **exact label**; code checks the label is in the
cited page text.

1. A **project code** (a build-up or finish code such as FC-01, a wall type code; third-party codes printed on the
   drawings count).
2. A **schedule row and a named column**. Doors: the Location column first, then the fire-rating column. Others:
   the material column.
3. A **named build-up block, legend entry or detail title**.
4. Else a **question**.

## Fixed enums (in `dictionary.v2.json`, once; code reads them from there, no second copy)

| Enum | Values |
|---|---|
| storeys | lg, gf, ff, sf, tf, 4f, roof, all (`roof` is new) |
| buildings | free ids per job (`B1`, `B2` ...) with aliases, plus the fixed `site` |
| layers | board, skim, plaster, paint, tile, screed, insulation, finish, whole, extra_over (as v1) |
| units | m, m2, m3, nr, kg, t, week, item (`item` is new: for `other` entries, [model.md](model.md)) |
| faces | as v1 |
| key set outcomes | listed, question, not_on_job ([life.md](life.md)) |
| house outcomes | measured, question ([life.md](life.md)) |
| measured_at, line_at | room, storey, building, job |
| schedule kinds | door, window, finish, build-up, sanitary, me_legend, not_takeoff |
| type sources | code, schedule_column, buildup_title, legend, detail_title, usual (the ladder above; `usual`: [build.md](build.md)) |
| entry flags | option, provisional |
| types | one closed list per element, written into the element (for example 2.8.1 internal doors: by location; 2.5.1: by facing material). Built bottom-up ([build.md](build.md)). |
| kinds of source | measure, house, element (as v1) |
