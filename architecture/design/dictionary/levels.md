# Key levels and fixed enums

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [model.md](model.md).

## Key levels, in this order

```mermaid
flowchart LR
    g["NRM group<br/>2.8"] --> e["element<br/>2.8.1"] --> t["type<br/>flat entrance<br/>(code D03)"] --> b["building<br/>B1"] --> s["storey<br/>gf"] --> r["room<br/>R0.04"] --> l["layer<br/>finishes and<br/>build-ups only"]
```

| Level | Where it lives | Rule |
|---|---|---|
| NRM group, element | dictionary | NRM 1 section numbers only, never NRM text (rule 2). |
| type | dictionary (the list of types per element) and key set (`type_code`) | Comes from the drawing's own schedules and codes: the door schedule's use column, build-up and finish codes such as FC-01 (codes in this contract are made-up examples, not from any job). **Never from free words** in a note or a title. A code with no dictionary type is a question. |
| building | key set | Every job has at least one (`B1`). Multi-building jobs list each. |
| storey | key set | From the fixed storey list. |
| room | key set | Under its storey. **The storey total is always the sum of its rooms**; the total is shown on top, never stored apart. (See [open question 1](open-questions.md) for whole-plan elements.) |
| layer | dictionary | Only for finishes (3.x) and build-ups (floor, wall, roof). Every other node has layer `whole`. |

## Fixed enums (in `dictionary.v2.json`, once; code reads them from there, no second copy)

| Enum | Values |
|---|---|
| storeys | lg, gf, ff, sf, tf, 4f, all (as v1) |
| layers | board, skim, plaster, paint, tile, screed, insulation, finish, whole, extra_over (as v1) |
| units | m, m2, m3, nr, kg, t, week (as v1) |
| faces | as v1 |
| outcomes | candidate, measured, question, not_on_job (candidate is new: see [life.md](life.md)) |
| types | one closed list per element, written into the element (for example 2.8.1 internal doors: by the schedule's use; 2.5.1: by facing material). Built bottom-up ([build.md](build.md)). |
| kinds of source | measure, house, element (as v1) |
