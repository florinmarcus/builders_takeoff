# Measures: same house in, same quantities out (W1.34)

The draft writer took house quantities freely: each house named and split its quantities its own way, and each
writer picked which ids to add. Robert's dot and dab came out 484 / 143 / 304 m2 in three drafts. The fix: fixed
names in the house, and code (not the writer) adds them up into each take-off quantity.

```mermaid
flowchart LR
    vocab[("house vocabulary<br/>extract/house_vocab.v1.json<br/>fixed ids per storey")] --> house
    house["6 house v5<br/>fills the fixed ids<br/>(values only)"] --> meas
    map[("quantity map<br/>method/qty-map.v2.json<br/>measure = add - minus")] --> meas
    meas["measures<br/>extract/measures.py<br/>code adds, per storey<br/>and in total"] --> writer
    cards[("NRM 1 cards")] --> writer
    writer["7 draft v8<br/>words lines, groups<br/>measures into lines"] --> apply
    apply["apply (code)<br/>quantity = sum of measures<br/>used twice: refused<br/>unused: own line"] --> csv[("takeoff.csv")]
```

## Part a: the house vocabulary

One list of ids, the same on every job and every run (`{st}` = storey, `{t}` = wall type):

| Family | Ids | Parts add up to |
|---|---|---|
| wall linings | `wall_lining_dry_{st}`, `wall_lining_wet_{st}`, `wall_lining_other_{st}`; optional `wall_tiling_{st}` | every lined wall face of the storey |
| ceilings | `ceiling_dry_{st}`, `ceiling_wet_{st}`, `ceiling_fire_{st}` | every ceiling of the storey |
| floor finishes | `floor_{wet,kitchen,living,bedroom,circulation,other}_{st}` | every finished floor of the storey |
| skirting | `skirting_dry_{st}`, `skirting_wet_{st}` | room perimeters less doors |
| internal walls | `int_wall_{t}_{st}` (block100, stud70 ...) | every internal wall of the storey |

Parts never overlap; a part with nothing is 0. The house step (prompt `house.v5.md`, the interiors call only) gets
the list from the file and fills values; code lists any it left out (`_meta.vocab.missing`): a question, never a
guess.

## Part b: the quantity map

`plugin/skills/draft-takeoff/method/qty-map.v2.json` (v1 kept), in our own words, cites NRM 1 by sub-element only. Each
measure names its code, unit and which ids it adds and takes off, per storey. Examples:

| Measure | Code | Quantity |
|---|---|---|
| `wall_plaster` | 3.1.1 | dry + wet linings - tiled; tiled = `wall_tiling` if given, else the wet walls full height |
| `wall_tiling` | 3.1.1 | tiled |
| `ceiling_dry`, `ceiling_wet`, `ceiling_fire` | 3.3.1 | that ceiling part |
| `floor_wet` ... `floor_other`, `skirting_dry`, `skirting_wet` | 3.2.1 | that part |
| `int_wall_{t}` | 2.7.1 | that wall type |

Each measure has a whole-building key (`wall_plaster`) and one per storey (`wall_plaster.gf`).

## The writer and code

- The writer (draft v8; v7 without the wet-floor rule) gets MEASURES with their values for its elements and HOUSE without the vocabulary ids. A
  line cites `measures` instead of `qty`; it may group measures of one unit (floor_living + floor_circulation when
  both are oak) and choose total or per storey.
- Map v2 marks a measure `alone` (wet-room floors): code moves it out of any line that groups it with others,
  into a line of its own (draft v8 says so too). Seen on F-007: kitchen + wet floors tiled together, 35 vs firm 13.
- Code (`measures.apply`): quantity = sum of the cited measures; a storey part cited twice: both lines lose the
  quantity and say why; `extra: true` lines (paint over the same plaster) do not use a measure up; a measure
  neither used nor in the writer's `skip` gets its own line (`auto: true`).
- A house without the vocabulary drafts as before (draft v5): nothing changes until house v5 is chosen.

## Scope and test

Walls, ceilings, floors and internal walls only (3.1.1, 3.2.1, 3.3.1, 2.7.1). Florin's ladder step 1 and 2 on
F-007: fixed house drafted 3 times before and after, then fresh houses; results in the
[experiment log](../../requirements/overnight-results.md). A second job waits for Florin's yes.
