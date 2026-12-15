# Measures: same house in, same quantities out (W1.34)

> Where am I: [map](../README.md) → [method](method.md) → **this page**.

The draft writer took house quantities freely: each house named and split its quantities its own way, and each
writer picked which ids to add. Robert's dot and dab came out 484 / 143 / 304 m2 in three drafts. The fix: fixed
names in the house, and code (not the writer) adds them up into each take-off quantity.

```mermaid
flowchart LR
    vocab[("house vocabulary<br/>extract/house_vocab.v3.json<br/>fixed ids per storey<br/>walls gross, openings apart")] --> house
    house["6 house v7<br/>fills the fixed ids<br/>(values only)"] --> meas
    map[("quantity map<br/>method/qty-map.v5.json<br/>measure = add - minus<br/>2.5, 3.1 net; 2.7 gross<br/>faces, split, layer")] --> meas
    meas["measures<br/>extract/measures.py<br/>code adds, per storey<br/>and in total"] --> writer
    cards[("NRM 1 cards")] --> writer
    writer["7 draft v9<br/>words lines, groups<br/>measures into lines"] --> apply
    apply["apply (code)<br/>quantity = sum of measures<br/>gross + each opening in working<br/>used twice: refused<br/>inside a measure: refused (E.O. kept)<br/>unused: own line"] --> csv[("takeoff.csv + key<br/>line_id, measures, layer<br/>gross.json")]
```

## Part a: the house vocabulary

One list of ids, the same on every job and every run (`{st}` = storey, `{t}` = internal wall type, `{e}` = external
facing type):

| Family | Ids | Parts add up to |
|---|---|---|
| wall linings | `wall_lining_dry_{st}`, `wall_lining_wet_{st}`, `wall_lining_other_{st}` (gross, v3); optional `wall_tiling_{st}` (net) | every lined wall face of the storey |
| openings (v3) | `wall_opening_dry_{st}`, `wall_opening_wet_{st}`, `wall_opening_other_{st}`, `wall_finish_opening_{f}_{st}`; expr lists each opening | the openings in those faces, once per face |
| external walls (v3) | `ext_wall_{e}_{st}` (gross), `ext_opening_{e}_{st}`; {e} from a fixed list (brick, render, block, stone, cladding, timber, other) | outer face of every external wall |
| ceilings | `ceiling_dry_{st}`, `ceiling_wet_{st}`, `ceiling_fire_{st}` | every ceiling of the storey |
| floor finishes | `floor_{wet,kitchen,living,bedroom,circulation,other}_{st}` | every finished floor of the storey |
| skirting | `skirting_dry_{st}`, `skirting_wet_{st}` | room perimeters less doors |
| internal walls | `int_wall_{t}_{st}`, {t} from a fixed list (block100, block140, block215, brick102, brick215, cavity, stud70, stud89, stud100, metalstud, other) | every internal wall of the storey |
| scheduled finishes (v2) | `wall_finish_{f}_{st}`, `ceiling_finish_{f}_{st}` (m2), `wall_trim_{f}_{st}`, `ceiling_trim_{f}_{st}` (m); {f} = finish schedule code (wf01) | a second split of the same walls and ceilings by finish, not added to them |

Parts never overlap; a part with nothing is 0. Why v2: on F-011 (a finish schedule) v1 had no place for finish types
and house v5 was told not to split further, so wall finishes, ceilings and trims were lost (E26). Why v3 (ADR 0050):
external walls and wall finishes are measured net of openings, so the house gives the gross and the openings apart
and code takes them off. Vocabularies v1, v2 and houses v5, v6 are kept. The house step (prompt `house.v7.md`,
`{VOCAB:v3}`; v6 uses v2, v5 uses v1; the interiors call, and in v3 the envelope call the external-wall ids) gets
the list from the file and fills values; code lists any it left out (`_meta.vocab.missing`): a question, never a
guess.

## Part b: the quantity map

`plugin/skills/draft-takeoff/method/qty-map.v5.json` (v1 to v4 kept; v5 = v4 plus the key, ADR 0052), in our own words, cites NRM 1 by sub-element only. Each
measure names its code, unit and which ids it adds and takes off, per storey. Examples:

| Measure | Code | Quantity |
|---|---|---|
| `ext_wall_{e}` | 2.5.1 | that facing, gross less its openings (v4) |
| `wall_plaster` | 3.1.1 | dry linings less their openings, plus wet linings above a part-height tiling (v4) |
| `wall_tiling` | 3.1.1 | `wall_tiling` if given, else the wet walls full height less their openings |
| `ceiling_dry`, `ceiling_wet`, `ceiling_fire` | 3.3.1 | that ceiling part |
| `floor_wet` ... `floor_other`, `skirting_dry`, `skirting_wet` | 3.2.1 | that part |
| `int_wall_{t}` | 2.7.1 | that wall type |
| `wall_finish_{f}`, `wall_trim_{f}` | 3.1.1 | that scheduled finish or trim, the finish less its openings when given |
| `ceiling_finish_{f}`, `ceiling_trim_{f}` | 3.3.1 | that scheduled ceiling finish or cornice |

Each measure has a whole-building key (`wall_plaster`) and one per storey (`wall_plaster.gf`). A measure with
openings taken off carries its gross and each opening (id, value, the house expr listing each opening): the line
shows them in `working` ("gross 200 less openings: wall_opening_dry_gf 12.5 (2*1.2*1.5+...) = 187.5"), and
`plain/gross.json` lists every such line for the second score view ([evals](evals.md)). Internal walls (2.7) stay
gross. An opening id not given is listed as missing (a question) and counts 0.

## The key from draft to score (v5, ADR 0052)

```mermaid
flowchart LR
    m[("map v5 measure<br/>faces: ceiling<br/>split: use<br/>layer: whole")] --> cell["cell<br/>ceiling_dry.ff = 120"]
    cell --> line["draft line<br/>cells, layer, line_id"]
    line --> csv[("takeoff.csv<br/>section, description, quantity, unit,<br/>line_id, measures, layer")]
    csv --> q["evals.count_once.query<br/>faces x storey x layer"]
```

- **faces**: what surface or run a measure measures: `ceiling`, `wall_lining`, `wall_trim`, `floor`, `skirting`,
  `ceiling_trim`, `int_wall`, `ext_wall`. Two measures with the same faces on one storey are parts of it (dry and
  wet ceilings) or the same faces cut another way (finish codes).
- **split**: `use` (dry, wet, other; wall or facing type) or `finish_code` (`{f}` families). Parts of one split add
  up; the two splits cover the same faces.
- **layer**: one word from a fixed list in the map: board, skim, plaster, paint, tile, screed, insulation, finish,
  whole, extra_over. A line takes the writer's word when it is on the list; an `extra` line takes the word its
  description names (paint, sealer); else its measures' own layer.
- **line_id**: `m:` + its cells + `/` + layer for a keyed line (stable between drafts of one house), `h:` + a short
  hash of section and description otherwise; a repeat gets `#2`.
- The `measures` column lists each cell with its value (`ceiling_dry.gf=80; ceiling_dry.ff=70`): a total key is
  written as its storeys, so every cell has a storey.
- **A line inside a measure** (`measures.inside`): a line priced from a house id whose expression is already a term
  inside a cited measure (same NRM 1 group) loses its quantity: the sloped attic ceiling was its own line and again
  inside `ceiling_dry_sf`. An extra-over line (E.O.) keeps its quantity as a part of that cell (layer extra_over),
  never as more area.

## The writer and code

- The writer (draft v9: v8 plus finish-code lines; v7 without the wet-floor rule) gets MEASURES with their values for its elements and HOUSE without the vocabulary ids. A
  line cites `measures` instead of `qty`; it may group measures of one unit (floor_living + floor_circulation when
  both are oak) and choose total or per storey.
- Map v2 marks a measure `alone` (wet-room floors): code moves it out of any line that groups it with others,
  into a line of its own (draft v8 says so too). Seen on F-007: kitchen + wet floors tiled together, 35 vs firm 13.
- Code (`measures.apply`): quantity = sum of the cited measures; a storey part cited twice: both lines lose the
  quantity and say why; `extra: true` lines (paint over the same plaster) do not use a measure up; a measure
  neither used nor in the writer's `skip` gets its own line (`auto: true`).
- A house without the vocabulary drafts as before (draft v5): nothing changes until house v5 is chosen.

### Draft v11: code writes the measured lines (ADR 0054)

```mermaid
flowchart LR
    meas["measures"] --> code["code lines (extract/keyed.py)<br/>one per measure, whole building"]
    code --> w["writer v11<br/>words / extra / other work"]
    w --> m["merge"] --> chk["key check + coverage.json"]
```

| Who | Writes |
|---|---|
| code | every measure's line: section, unit, quantity, cells, key (kind measure, faces, storeys, layer), line_id |
| writer | `words` per line_id; `extra` items over a code line (layer from the fixed list; code copies the quantity); `lines` for other work, `qty` = house ids joined by + or - or null |
| code | other work keyed as house cells (`q:<id>`, kind house, faces none); a number, * or /, an unknown id or an id inside a measure: no quantity, and why |
| code | `key_check` in draft.json (keyed share of lines with a quantity, unkeyed lines, unused measures); `coverage.json` per NRM 1 card, and vocabulary gaps (sloped ceilings) |

The fixed key values (kinds, faces, storeys, layers, units) live in `extract/keys.py`. Chosen with
`python -m extract.draft OUT --run RUN --job F-0xx --review --prompt draft.v11.md`.

### Draft v12: the data dictionary and the job inventory (ADR 0055)

```mermaid
flowchart LR
    dic[("dictionary.v1.json")] --> scan["nodes.keyset(house)"] --> ks[("keyset.json, frozen")]
    ks --> code["code lines (keyed.ks_lines)<br/>one per measured instance"] --> w["writer v12<br/>words / joins / extra / other / questions"]
    w --> m["merge_ks"] --> chk["check_ks"]
```

| Node source | Instance key | Example |
|---|---|---|
| map measure | `ceiling_dry` (cells `ceiling_dry.ff`) | walls, ceilings, floors, skirting |
| house ids by pattern | `q:<house id>` | roofs, eaves, hips, foundations, sloped ceilings |
| house elements by kind | `e:<element id>` (each element's count) | windows, external and internal doors, rooflights |

Every node ends `measured`, `question` or `not_on_job` with a reason. `query(rows, node)` gives a node's quantity
and sources from the inventory, the draft lines or tagged firm lines. Chosen with
`python -m extract.draft OUT --run RUN --job F-0xx --review --prompt draft.v12.md`.

Next (ADR 0057, design only): the inventory moves before the house, built from the scan texts; the
[data dictionary contract](dictionary/README.md) is what workers build to.

## Scope and test

Walls, ceilings, floors, internal and (v4) external walls only (2.5.1, 2.7.1, 3.1.1, 3.2.1, 3.3.1). Florin's ladder step 1 and 2 on
F-007: fixed house drafted 3 times before and after, then fresh houses; results in the
[experiment log](../../requirements/overnight-results.md). A second job waits for Florin's yes.
