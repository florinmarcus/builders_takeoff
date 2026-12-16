# Stage 2: inventory (code: keyset)

Named Inventory by [ADR 0078](../../../../decisions/0078-the-stage-is-named-inventory.md) (Florin, 15 Dec 2026); the code, files
and this file's name still say `keyset` ("key set" in older records) until the code rename (parking lot P182).

> Where am I: [map](../../../README.md) → [method](../../method.md) → [dictionary contract](../README.md) → [stage flow](README.md) → **this stage**.

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: [model.md](../model.md), [levels.md](../levels.md) (ladder, axes), [life.md](../life.md),
[freeze.md](../freeze.md), [build.md](../build.md) (usual lists), [1-scan.md](1-scan.md).
**Read with:** [2-keyset-schema.md](2-keyset-schema.md) (the exact file, call and rules) and
[2-schedules.md](2-schedules.md) (schedule rows and tags, by code).
Next: [3-house.md](3-house.md) (after the short circuit in [6-score.md](6-score.md), evals only).

```mermaid
flowchart TD
    st[("transcripts/ + specs.json")] --> rows["code: schedule rows<br/>(2-schedules.md)"]
    st --> ks["2 Inventory (Claude)<br/>lists WHAT the job has, node by node<br/>types by the ladder, or to confirm<br/>assigns kind and used_by to rows"]
    rows --> ks
    dic[("dictionary.v2.json")] --> ks
    cl[("change log<br/>(rebuild only, once)")] -.-> ks
    ks --> kc{"code checks<br/>node, label on page,<br/>axes, rows assigned,<br/>counts = schedule"}
    kc -- fail --> ks
    kc -- pass --> frz[("keyset.json, FROZEN<br/>listed / question / not_on_job")]
```

## Inputs and outputs

| Reads | Writes |
|---|---|
| the dictionary; `transcripts/`, `specs.json`, code's schedule rows; on a rebuild only, the change log | `keyset.json` as in [2-keyset-schema.md](2-keyset-schema.md); then frozen |

Route order (W1.45): the scan's specs step reads spec documents whole (E58: `extract.keyset_specs --digest-only`,
right after `extract.specs`), so `specs.json` holds every spec page's items **before** the inventory is built and the
inventory's own specs calls read them. The `specs` rebuild rule (a pass on new items, merged into a frozen inventory)
is for an inventory frozen before the digest. Before W1.45 the route skipped the digest: F-012's cloud inventory had 47
test 1 "sheet not read" misses, all spec pages; the laptop, which ran it by hand, had 0.

## Changed 12 Dec after deep dive 2

- **N1: an unclear type never blocks measuring.** A thing the documents show, with no rung for its type, is
  `listed` with type `to_confirm` and a type question. The house measures it with sources; only the type is asked.
  `question` as an outcome is kept for usual items with no evidence at all.
- **N2:** code builds the schedule rows; Claude sets only kinds and `used_by` ([2-schedules.md](2-schedules.md)).
- **N3:** a type is the combination of its element's axes (doors: location class x fire rating). Rows that differ
  on an axis never share an entry.
- **N4:** spec items and plan labels are rungs; every entry carries a `locator` (where it is drawn) or a question.
- **N6:** usual entries stay questions, reported apart, and count toward no bar ([build.md](../build.md)).

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | read `transcripts/`, `specs.json` and code's rows only (and the change log on a rebuild) | `extract/keyset.py` `keyset_inputs()`; `test_keyset_reads_only_scan_outputs` | exists |
| Never | read the firm's take-off, past jobs or the house | same check | exists |
| Must | list every thing the documents show as a node or a `<group>.other` entry | `keyset.check_keyset`: an entry whose node is not in the dictionary fails (`test_node_not_in_dictionary`) | exists |
| Never | invent a node or a type | `check_keyset`: type axes not the node's (`test_type_axes_must_be_the_nodes`); rows that differ on fire or material on one entry (`check_axes`) | exists |
| Must | type by the ladder, citing page (or spec item) and exact label | `check_keyset`: a confirmed type whose label is not in the cited page text fails (`test_label_not_on_page_fails`) | exists |
| Never | take a type from `## Notes` only | `check_keyset` (`test_label_only_in_notes_fails`) | exists |
| Must | give an unclear type `to_confirm` plus a type question, and keep the entry listed | `check_keyset` (`test_to_confirm_needs_a_type_question_and_stays_listed`, `test_usual_only_as_question`) | exists |
| Must | give every entry a locator, or a locator question | `check_keyset`: neither fails (`test_locator_or_locator_question`) | exists |
| Must | keep rows that differ on an axis on different entries | `check_axes`: rows with different fire or material on one entry fail (`test_rows_that_differ_on_fire_never_share_an_entry`); location is a class Claude gives, so its printed text may differ | exists |
| Must | assign every take-off row once; a `not_takeoff` schedule has a reason | `check_keyset` (`test_every_row_assigned_once_and_only_code_rows`, `test_schedule_kind_and_not_takeoff_reason`) | exists |
| Must | match counts to the schedule (nr) | code sets `expect_count` from the rows (`fill_counts`); `check_keyset` fails a mismatch (`test_expect_count_is_its_rows`) | exists |
| Must | add usual items only as `question`, never with a quantity, never counted on a bar | `check_keyset` (`test_usual_only_as_question`, `test_no_quantity_in_a_key_set`) | exists |
| Never | force an unknown thing onto a near node | none in code (Claude's judgement); seen by the short circuit and the review | to build: review rubric line |
| Must | write `not_on_job` only for a thing the documents mark omitted or by others, with its page | `check_keyset` (`test_not_on_job_needs_a_page`) | exists |
| Must | put groups 0, 8, 9 and over on building `site`; every alias resolves to one building; `uses[]` cited | `check_keyset` (`test_site_groups_and_buildings`); uses cited by label check | exists |
| Must | freeze after the checks pass, with the output hash | `keyset.freeze` writes only when `check_keyset` is empty, with the output hash (`test_freeze_writes_once_only_when_checks_pass`) | exists |
| Never | write over a frozen inventory, except one rebuild per run | `keyset.freeze` refuses a second write except version 2 with a change-log hash; `keyset.verify` catches a hand edit | exists |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- On F-008 and F-012: every take-off schedule row assigned; every drawn thing listed (confirmed or to confirm).
- `keyset.json` frozen in its run folder with all hashes. It is a firm file: never in git.
- Needs dictionary v2 first ([build.md](../build.md)); see [open question 13](../open-questions.md).

## As built (12 Dec 2026, E44; `extract/keyset.py`, `extract/prompts/keyset.v1.md`, `tests/test_keyset.py`)

- `python -m extract.keyset OUT --job F-0xx` writes `OUT/keyset/keyset.v1-dictionary.v2/` (`keyset.json` frozen,
  `rows.json`, `calls.json`, `changelog.json`); a failing answer is sent back once with its problems, then written
  as `keyset.failed.json` and `problems.json`, never frozen.
- **Page text** for the label check: the transcript body without `## Notes` and without the json block, plus the
  json block's table cells, tags and rooms; for a spec item, its item, spec, applies-to and basis text. Labels match
  in lower case with spaces collapsed and markdown stars and quotes dropped.
- `to_confirm` entries may sit on any node of their element; their axes are not checked (the type is the question).
- An empty model answer (an API error, a usage limit) stops the run loudly: no code-only inventory.
- Short circuit: `evals/short_circuit.py` reads the dictionary build's firm placements (one node per firm line) and
  reports three shares: all lines, counted (allowances, running items, groups 9 to 13, options and provisional sums
  apart, as the build's coverage) and lines with a document source. The document-source mark uses
  `sources_map.schedule_kinds` with the inventory's schedule kinds (code rows of a take-off schedule); work sections
  and sheet kinds have no map yet, so that share covers schedule-typed elements only.

## The first round: small calls at once ([ADR 0063](../../../../decisions/0063-model-calls-small-stateless-parallel.md), [model calls](../../model-calls.md))

```mermaid
flowchart LR
    inp["scan: pages, rows, specs"] --> b["buildings call"] & s["sheets x 4 by NRM group<br/>0-1 | 2.1-2.6 | 2.7-4 | rest<br/>every page, its groups' dictionary"] & r["rows | specs calls"]
    b & s & r --> m["merge_split: one entry per node and building<br/>better type wins, listed beats question"]
    m --> sp["seen_pages: no cited sheet takes<br/>its call's page naming it"] --> ty["typewords"] --> tw["drop_general_twins: general entry goes<br/>beside a typed one, same element, unit, faces, layer"] --> ck["check, patch, freeze"]
```

Prompt `keyset.v2.md` (v1 stays). Tests `tests/test_split_calls.py`.

## Prompt v3: every storey's finishes (14 Dec 2026, W1.47)

Cloud baseline, 14 Dec: inventories left storeys without finishes (F-007: no floor finish entry at all; F-002: floor,
wall and ceiling finishes on the ground floor only), internal block walls not listed by hatch, ceilings on one
storey only.

```mermaid
flowchart LR
    v2["keyset.v2.md"] --> v3["keyset.v3.md = v2 + 2 rules"]
    v3 --> r9["9: each storey with rooms:<br/>3.1, 3.2, 3.3 entries,<br/>unstated: unspecified node,<br/>to_confirm + type question"]
    v3 --> r10["10: internal walls (2.7)<br/>by hatch, on every storey<br/>whose plan shows it"]
    r9 & r10 --> t1["test 1 storey check<br/>(unchanged)"]
```

- Same split calls, merge and typed answer as v2; only the prompt's words change. A finish not stated is a `listed`
  entry on the element's unspecified finish node, `to_confirm`, with a type question: test 1 counts listed entries
  only, so an outcome `question` would still be a miss.
- **Opt-in** until a rung says v3 is better (method point 7): `python -m extract.keyset OUT --job F-0xx --prompt
  extract/prompts/keyset.v3.md` writes `OUT/keyset/keyset.v3-<dictionary>/`, beside the v2 folder. Default stays v2.
- Test 1's storey check (`fillcheck.fill_check`, step 4) flags the F-002 and F-007 shapes already. Known gap: it
  takes each building's storeys from the inventory's own entries, not from the floor plans, so a storey that no entry
  names gets no finish miss; and no check compares internal wall (2.7) entries with the plan hatches per storey. The
  fix, storeys from the plan sheets and a 2.7 check per storey, is open (parking lot P172). Tests
  `tests/test_keyset_v3.py` (`test_test1_does_not_see_a_storey_no_entry_names` pins the gap).

## Prompt v4: finishes by type and layer, services by type (14 Dec 2026, W1.49)

Paid test of v3 on F-007: 48% to 55% quantity right. Left: about 9 lines lost to one generic finish per storey
(the firm splits by finish type and layer: screed, floor finish, skirting, wall tiling), and 5 services lines not
listed (sanitary appliances, heating, electrical fittings).

```mermaid
flowchart LR
    v3["keyset.v3.md"] --> v4["keyset.v4.md = v3 + 2 rules,<br/>rule 9's last sentence narrowed"]
    v4 --> r11["11: one entry per finish type and layer<br/>(3.1, 3.2, 3.3): screed, finish, skirting m,<br/>board, skim, paint, tiling m2"]
    v4 --> r12["12: one entry per services type, nr<br/>(5.1, 5.5, 5.6, 5.8; legend symbols<br/>of 5.7, 5.12 the same)"]
    v4 --> r9["9: unspecified finish node only when<br/>no page names a finish: to_confirm + type question"]
```

- Same split calls, merge, typed answer and output schema as v2 and v3; no parser change. The dictionary already
  has a node per type for every finish and services type the rules name (`tests/test_keyset_v4.py` pins them).
- Code already backs rule 9: `drop_general_twins` drops an unspecified entry beside a typed one of its element.
- **Opt-in:** `python -m extract.keyset OUT --job F-0xx --prompt extract/prompts/keyset.v4.md` writes
  `OUT/keyset/keyset.v4-<dictionary>/`. Default stays v2 until a rung says v4 is better (method point 7).
- Tests `tests/test_keyset_v4.py`: the file loads by the same path as v3; a hand-made v4 inventory (per type finishes
  and services, real dictionary) passes `check_keyset`, `conflicts`, `drop_general_twins` and test 1's storey check.

## As built: double counts (13 Dec 2026, E50)

Coordinator's order for Florin, after the rung-2 deep dive on F-008:

- `keyset.conflicts`: two listed area entries (m2) in different elements that name the same material at the same
  place (face where layers stack, building, storey) count it twice. The material comes from the node's type and
  id, never from its description, which names its neighbours ("wrap over sheathing").
- **Keeping one:** a whole build-up is kept over a part layer. Two whole build-ups conflict only when one is a
  composite that names all the other's materials and more (a rendered frame holds the frame); the composite is
  kept.
- `keyset.resolve_conflicts`, by code after the model: the other entry becomes outcome `question` with
  `counted_in: <kept id>` and an `other` question, "counted in X?". This extends the contract: outcome `question`
  was for usual items only. The check accepts `counted_in` only with a listed entry kept and its question asked.
- **Rebuilds:** each one is the next version, through the change log (`--general-rebuild`, `--conflict-rebuild`).
  `--conflicts` lists the double counts of a frozen inventory.
- **First run, 6 work jobs:** F-008 has 3: the softwood frame inside the rendered frame wall, and the acoustic and
  plasterboard ceilings under the board ceiling on frame. F-008 is now version 3. F-011 has 2 (ceilings). F-012,
  F-007, F-002 and F-009 have none.

### One item on twin nodes (15 Dec 2026, W1.63)

F-007: one drawn consumer unit sat on `power.consumer_unit_nr` (5.8.2) and `mains_dist.consumer_unit_nr` (5.8.1);
ours counted 2, the drawings 1. The dictionary holds the item in two elements. `keyset.twins` (called by
`conflicts`, so `resolve_conflicts` drops it the same way, any unit) finds two listed entries on twin nodes in one
building with storeys overlapping; the kept node's entry (the element NRM 1 places the item in) stays, the other is
"counted in X?". `check_keyset` refuses an inventory that still lists both, so freeze never takes one. Since W1.105
the pairs are the dictionary's own `twin_of` marks (`keyset.twin_pairs`; W1.99, ADR 0088): consumer unit (5.8.2 and
the distribution board, both kept on 5.8.1), lift as one sum (kept: per lift). Before, `keyset.py` held its own
`TWIN_NODES` with the consumer unit pair only. Nodes that only share a stem are often two items (power and lighting
cable): a new mark needs a tech golden case (`tests/test_tech_golden_w163.py`, `tests/test_tech_golden_w1105.py`).

Every path that checks resolves first (W1.69). `build` always did; `rebuild` did not, so a rule that adds a twin
(`rung5`, `legend25`: a power consumer unit from the services legend beside the listed 5.8.1 one) failed the check,
exit 2, nothing frozen, and the legend items stayed on the catch-all 5.8.other (F-007, 3 of 4 inventories). Now
`rebuild` calls `resolve_conflicts` after the rule (the dropped twin joins the change log's entries), and the
`specs` pass (`keyset_specs.merge_pass`) resolves before its check, so a new twin is counted in, not left out.
`legend_lumps` counts a legend row as owned when its item entry is "counted in" a listed twin, so the catch-all is
still counted in the item entries (`tests/test_tech_golden_w169.py`).

W1.83 (K27): an item owned through the entry itself (its twin counted in it) is held there, not elsewhere.
Before, on an inventory frozen with the twin already counted in, `lumps` and `legend25` retired the kept entry
"counted in" itself; the check (right as it is: a listed entry kept) refused both, exit 2. A `counted_in` never
names its own entry (`tests/test_tech_golden_w183.py`).

**W1.108 (15 Dec):** a new mark on the W1.105 rule. Dictionary 2.7 marks `roof_struct.fascia_soffit_m` a twin of `roof_cover.fascia_soffit_m` (NRM 1
2.3.2): F-012 listed the fascia on both, and the house measured one or both (r2 66.2 m twice). Case: `tests/test_tech_golden_w1108.py`.

### Two layers, and the house check (13 Dec 2026, E52)

Rung-3 deep dive, F-008: the same 2,874 m2 of wall board sat under the partition board (2.7.1) and the wall finish
(3.1.1), from the same 69 house quantities.

```mermaid
flowchart LR
    ks[("inventory")] --> c["conflicts: two layers,<br/>different elements,<br/>one names only the other's materials"]
    c --> r["keep the build-up's layer<br/>(lower NRM group);<br/>other: 'counted in X?'"]
    h[("house.json")] --> s["shared_quantities:<br/>same storey, room, value;<br/>different elements, same material"]
    s --> rep["report only (--conflicts --house)"]
```

- **Two layer entries** (neither a whole build-up) of different elements now conflict when one names only
  materials the other names. The build-up's layer is kept: the lower NRM group (a partition's board, 2.7, over a
  wall finish, 3.1), else the one naming more. Stairs (2.4) are left out: a stair soffit sits beside a room's
  ceiling, never on it.
- **House check**, `keyset.shared_quantities(house, dic)`: two entries of different elements, the same material
  family, whose m2 quantities are the same measurements (storey, room, value) for half or more of the smaller.
  Layers of one element (board, skim, paint) share areas by right and are never flagged. It reports; it changes
  nothing. `python -m extract.keyset OUT --job F-0xx --conflicts --house RUN/house.json`.
- **Run on 6 jobs:** F-008 e78 in e73 (now version 4). F-011 e277 in e270 and F-012 e108 and e201 in e99, plus
  F-012 roof insulation e58 in e44: listed, not re-frozen (see the log, E52). The house check on the 8 rung-2 and
  rung-3 runs finds only F-008 e73 and e78 (69 quantities, 2,753 and 2,874 m2).

### Two layers narrowed: a lining on other walls stays listed (15 Dec 2026, W1.98)

F-012 cause G: the wall finish board (3.1.1) became a question "counted in" the stud partition board (2.7.1), though
it was a lining on block walls (dry-lining). The lining was never listed: 3 firm lines lost.

```mermaid
flowchart TD
    p["two layers on a wall face<br/>(E52 pair)"] --> m{"drop's own words<br/>name masonry?"}
    m -- yes --> apart["both listed"]
    m -- no --> c{"shares a type code<br/>with the kept?"}
    c -- yes --> join["joined: 'counted in X?'"]
    c -- no --> s{"cites a masonry wall's<br/>page and label?"}
    s -- yes --> apart
    s -- no --> k{"cites the kept's place,<br/>or names stud / partition?"}
    k -- yes --> join
    k -- no --> b{"internal masonry walls<br/>in its building, its storeys?"}
    b -- yes --> apart
    b -- no --> join
```

- `keyset.on_other_walls(keep, drop, nodes, masonry)`: the test above, for two-layer pairs on a wall face only.
  Masonry walls: listed entries on whole `int_wall` or `ext_wall` nodes whose type or id names brick, block or
  masonry. Words: the node's type and id, the type's codes and label, never the description.
- `keyset.release_conflicts`: the `conflicts` rebuild first lists again an entry a double count made a question
  that the rule no longer pairs; its question goes, the questions are numbered anew, and one with no locator gets
  a locator question (which walls). Inventories frozen under the old rule are put right by the rebuild.
- F-008's pair (no internal masonry) stays joined. Tests: `tests/test_tech_golden_w198.py` (3 bug cases fail on
  main 0dc62f7, the release case one of them; 6 controls).
- Plain rebuild (reset to v1, the 28-rule chain): F-012 e99 and e267 listed again, nothing else changed; expected
  set v2 inventory 73/99 to 75/99 rows, firm lines R67, R71, R72 found. F-007 (runs-r7 old-v3): 34/51 kept; the
  old rule applied there would drop e136 (R18, R19). Risk: F-012 e267 (spec board) and e99 sit on one element; the
  house may measure both on the same walls (`shared_quantities` does not flag one element).

## As built: rung 5, drawn items the first inventories lumped (13 Dec 2026, E53)

Coordinator for Florin, rung-5 deep dive: only drawn items. Code `extract/keyset_rules.py`, rebuild rule `rung5`
(`python -m extract.keyset OUT --job F-0xx --rung5-rebuild`), tests `tests/test_keyset_rules.py`. Dictionary 2.3.

```mermaid
flowchart LR
    rows[("rows.json<br/>(schedules)")] --> d["doors: each row to the node of<br/>its fire rating and kind"]
    rows --> f["finishes: each row to the node<br/>of its finish (one per building)"]
    rows --> l["services legends: an entry per<br/>item no entry holds (rung legend)"]
    plans[("plan text")] --> s["sanitary: bath, basin, WC, tray<br/>from a lumped entry"]
    d & f & l & s --> ks[("inventory, next version")]
    ks --> chk["check_keyset +<br/>one door mark, one entry"]
```

- **Doors.** The schedule's fire column sets the rating (FD20, FD30, FD60, else none). The kind (riser, cupboard or
  store, flat entrance, communal, pair, pocket, an opening with no leaf) is read from the location, type and comment
  columns only (a pair: "pair", "double doors" or, since W1.105, "french door(s)": two leaves; K43), never from handing or opening sizes. When the row names only a room, the kind the inventory already
  holds stays, at the schedule's rating. A row moves to the entry of its node (a new one if the building has none);
  an entry left with no rows becomes a question, counted in the entry that took most of them. Each entry's codes are
  its rows' marks. New check: a door mark (as printed, not the normalised tag) in two listed 2.8 entries.
- **Floor finishes.** Each row of a finish schedule goes, by keywords, to its 3.2.1 node (vinyl, tiles, stone,
  timber, carpet, microcement, resin, matting, screed, paint); stair runners and unknown words stay where they were.
  The entry lists its finishes (`finishes`), one per distinct text, so a draft can write a line each.
- **Services legends.** Each item of a services legend row (legends printed as column pairs give one item a pair)
  is matched to a group-5 count node by its words: rare words weigh more, the node's own name three times, the
  item's head noun must be in the node's name when any node has it. Detail after a dash, bracket or preposition is
  left out, except (W1.100, K35) where it carries the whole name of a node of the head noun in the same family
  that the pick's name lacks: "socket outlets with integral USB charger socket" is a USB socket, not a twin socket. An entry is added only where no entry already holds that node in the building: rung `legend`, page and
  label from the legend, `legend` lists the rows and items, no rows (a legend row counts nothing), and a locator
  question: count the symbols per room on the plans. Scores 12 to 17: type to confirm. Under 12: no entry.
- **Sanitary.** Where a lumped sanitary entry exists, a count entry per kind the plans show a room for (bath,
  basin, WC, shower tray; no tray where a level shower or wet-room former is listed), type to confirm. Two or more
  kinds split: the lump becomes a question, counted in the first.
- **Rebuild** passes the scan inputs to a rule and records a new dictionary version in the change log and hash.

| Job | Version | Doors | Finishes | Legend | Sanitary | Exact | Element rule |
|---|---|---|---|---|---|---|---|
| F-002 | 2 | 0 | 0 | 0 | 0 | 9.4 to 9.4 | 81.1 to 81.1 |
| F-007 | 2 | 0 | 0 | 16 | 0 | 32.1 to 53.6 | 82.1 to 83.9 |
| F-008 | 5 | 0 | 0 | 0 | 4 (+ lump) | 18.0 to 22.0 | 36.0 to 42.0 |
| F-009 | 2 | 0 | 0 | 0 | 4 (+ lump) | 22.5 to 22.5 | 66.3 to 66.3 |
| F-011 | 3 | 6 | 7 | 2 | 0 | 67.4 to 67.4 | 82.4 to 82.4 |
| F-012 | 3 | 2 | 0 | 5 | 1 | 52.3 to 53.1 | 66.9 to 68.5 |

Short circuit, counted firm lines (%), before and after. Entries changed are counted per rule. F-011 shows no
gain: its firm lines were placed by the dictionary v2 build, before the FD20 nodes existed, so its FD20 door lines
sit on the FD30 node; the short circuit cannot see the new entries until the firm lines are placed again.

## Sheet kinds, and test 1: complete against the drawings (13 Dec 2026, E54)

Florin, through the coordinator: the inventory is filled sheet by sheet, and each kind of sheet says what it must
give. Test 1 checks that in plain code on any job, golden or not, before the short circuit (test 2) and long
before a house run. Code `extract/sheetmap.py` (the map), `extract/fillcheck.py` (the test), tests
`tests/test_fillcheck.py`.

```mermaid
flowchart LR
    pg[("pages.json<br/>every page")] --> k["sheet kind:<br/>transcript kind + title words"]
    k --> map["the map: groups each kind<br/>must yield, and where"]
    map --> t1["test 1: named misses"]
    ks[("inventory")] --> t1
    t1 -->|passes| t2["test 2: short circuit<br/>exact node on shown lines"]
    t2 -->|passes| house["house run"]
```

| Sheet kind | How it is known | Must yield (NRM 1 groups) | Where on the sheet |
|---|---|---|---|
| Floor plan | a plan with no other title | 2.4 stairs, 2.6 windows and external doors, 2.7 internal walls, 2.8 internal doors, 3.1 to 3.3 finishes, 5.1 sanitary | room labels, door and window tags, wall hatches |
| Services plan | a plan titled electrical, lighting, power, M&E, heating, plumbing, ventilation, fire alarm, data | 5 services | legend rows, symbols per room |
| Drainage plan | titled drainage or sewer | 5.3 disposal, 8.6 external drainage | manholes, runs, legend rows |
| Foundation plan | titled foundation or substructure | 1 substructure | dimensions, notes, build-up notes |
| Roof plan | titled roof | 2.3 roof, 2.5 where walls show | material and build-up notes |
| Site plan | site, landscape, external works | 8 external works | hatch legend, labels, areas |
| Section | transcript kind section | 1 substructure, 2.2 upper floors, 2.3 roof, 2.5 external walls | build-up notes |
| Elevation | transcript kind elevation | 2.5 external walls, 2.6 windows and doors, 2.3 roof | material notes per face |
| Detail | transcript kind detail | (the build-ups it details) | build-up notes |
| Schedule | transcript kind schedule; rows by schedule kind: door 2.6 and 2.8, window 2.6, finish 3, build-up 2 and 3, sanitary 5.1, services legend 5 | per row | schedule rows |
| Spec | specs.json items; a file named spec, work sections, scope of works, employer's requirements must be read | any group | spec items |
| Not ours | location plans, ground and site investigation, surveys, asbestos survey, CDM papers, planning papers, ecology reports, issue sheets and drawing lists, building control notes, concept issues | nothing; the reason is recorded | - |

Test 1 checks, each miss named (sheet, row, item, storey):

1. Every page of `pages.json` is read (a transcript or a spec item) or is not ours with a reason.
2. Every schedule row is in an entry, or its schedule is not a take-off schedule (its reason). A row held only by a
   catch-all (`.other`, a general node) is a miss.
3. Every services legend item is an entry, or not ours (a line, route or note); an item matching no node is a
   named dictionary gap.
4. Every storey of a building has floor (3.2), wall (3.1) and ceiling (3.3) finish entries. Storeys, not rooms:
   rooms are the house's.
5. Every facing an elevation names (brick, render, cladding, stone, flint, tile hanging, timber) has an external
   wall entry (2.5) that carries it.
6. Every sheet that must yield is the source of an entry, and each group its kind must yield has a listed entry.
7. Every listed entry cites a source sheet.

`python -m extract.fillcheck OUT --job F-0xx --json REPORT` (the report names sheets: laptop only).
Build-up notes have no fixed title in transcripts, so they are checked at sheet level (6).

**Enforced at the house (W1.44, 14 Dec).** Test 1 is a report at the inventory (the fill loop freezes inventories with
misses on purpose) and a gate at the house: `python -m extract.house8` runs it before any model call and refuses
an inventory with a miss, or with no test 1 result, exit 4, `test1.refused.json` in the house folder. To go on (a
research run), an accept file names every miss word for word with a reason: `--accept-test1 ACCEPT.json`
(`{"reason": ..., "misses": [...]}`); the house keeps it in `_meta.test1`. See [extract](../../extract.md).

### W1.59: four losses from the golden deep dive (15 Dec 2026, ADR 0066)

```mermaid
flowchart LR
    leg["legend item"] -->|"kind noun agrees<br/>(light, socket, switch)"| node["node"]
    node -->|"held by a legend entry<br/>for another kind"| join["join its legend<br/>(share stated)"]
    sheets["sheet kinds"] -->|"foundation plan"| run["1.1.1 run (m)"]
    sheets -->|"lean-to printed"| fl["abutment flashing<br/>2.3.2 (m)"]
    floor["unnamed floor finish"] -->|"floorsplit"| wd["per storey:<br/>wet rooms / the rest"]
    q["type-only question"] -->|"house"| m["measured,<br/>type to confirm"]
```

| Cause | Rule (code) | Test 1 miss | NRM |
|---|---|---|---|
| C1 a light on an aircon node | `pick_node`: a head naming light, socket or switch keeps to nodes of that family or carrying the word | - | 5.8 |
| C1 two kinds on one node, unstated | `legend_entries` joins the item to the legend entry holding its node (a locator question); test 1 | `legend item '...' on P (row): its node N is held by eN for another kind, not stated shared` | 5.8 |
| C7 run left out | test 1, sheet kinds | `foundation plan present: no 1.1.1 run entry (m)` | 1.1 |
| C7 flashing left out | test 1, a lean-to printed on a roof plan, section, elevation, plan or detail | `lean-to roof part abuts a wall: no abutment flashing entry (2.3.2 m)` | 2.3 |
| C13 one floor line | rebuild `floorsplit`: no finish named in the building, per storey wet and dry rooms (marks `<s> wet rooms`, `<s> dry rooms`), type to confirm | - | 3.2 |
| C6 a type question never measured | house: `to_measure` takes an entry kept as a question for its type only; a catch-all with key rows is a code question | - | 5.6, 5.8 |

The inventory prompt does not yet ask for the C7 elements (parking lot P191, prompt bench).

### W1.64: the unit an item is measured in (F-002 deep dive, 15 Dec 2026, ADR 0082)

| Cause | Rule (code) | Test 1 miss | NRM |
|---|---|---|---|
| R20 walls in m2 and nr only | test 1, printed dpc, tray, closer, coping, cavity barrier | `printed 2.5.1 m: '<word>' on <page>, no entry or question on a 2.5.1 node in m` | 2.5.1 |
| R6 alterations in nr, item, m2 only | test 1, printed toothing, chase, tie into existing; implied: new walls on an altered building | `printed 7.1.1 m: ...`; `new external walls meet an existing building: no junction entry (7.1.1 or 2.5.1 m)` | 7.1.1, 2.5.1 |
| R32 glazed roof, no flashing | test 1, a glazed roof with walls listed; printed flashing | `glazed roof meets a wall: no abutment flashing entry (2.3.2 m)` | 2.3.2 |
| R41, R42 one unnamed floor | `floorsplit` (C13) per storey; test 1, printed screed | `printed 3.2.1 m2: 'screed' ...` | 3.2.1 |
| R46 no skirting | test 1, each storey drawn with rooms; a painted skirting needs decoration | `skirting: storey <s> drawn with rooms, no skirting entry or question (3.2.1 m)` | 3.2.1 |
| R50 one wall finish line | draft (`keyed.room_kinds`): wet rooms and the rest apart | - | 3.1.1 |

The inventory prompt does not yet ask for these (P194, prompt bench).

### W1.73: finishes and skirting from the drawn rooms (causes K1a, K1b, K5b, 15 Dec 2026)

Why `floorsplit` changed 0 entries on the r7 F-007 inventory: it left any building holding a listed entry on a
`FINISHES` node, and that list holds `floor_finish.sand_cement_screed` (and floor paint). W1.64 makes a printed screed
an entry, so a new build with a screed never split. Now a finish is named per storey and only by a node that is a
room's finish (`covers`: faces, unit, layer and material from the dictionary; a screed, membrane, backer board or
adhesive is a layer under the finish).

```mermaid
flowchart LR
    plans["proposed plans<br/>storey + rooms"] --> rf{"roomfinish<br/>per storey, per surface"}
    rf -->|"typed finish<br/>on the storey"| keep["left as it is"]
    rf -->|"none, or unnamed"| wd["wet rooms / the rest<br/>floor 3.2.1 m2, wall 3.1.1 m2,<br/>ceiling 3.3.1 m2, skirting 3.2.1 m"]
    wd --> q["type to confirm,<br/>a type question"]
    wd --> house["house: per room<br/>area; perimeter x height<br/>less openings; perimeter<br/>less door widths"]
    sk["painted skirting<br/>(timber, not named)"] --> deco["decoration 3.2.1 m2<br/>per storey"]
```

| Cause | Rule (code) | NRM |
|---|---|---|
| K1a a storey with rooms, no finish entry | rebuild `roomfinish`: per storey a proposed plan draws with rooms, floor, wall, ceiling and skirting entries on the unspecified nodes, marks `<s> wet rooms`, `<s> dry rooms`, the rooms listed | 3.1.1, 3.2.1, 3.3.1 |
| K1b one unnamed floor for all storeys | `floorsplit` and `roomfinish`: a screed no longer counts as a finish named; the unnamed entry gives up each storey split (retired, counted in the first new entry, when none is left) | 3.2.1 |
| K5b no skirting in m, no decoration | `roomfinish`: skirting per storey and room kind; a timber or unnamed skirting gets `floor_finish.skirting_paint_m2` per storey | 3.2.1 |

No finish type printed: the type is a question, the quantity still the drawn rooms' (rule 4). The house prompt already
measures room-level finish entries from WALL RUNS rooms (v15); no prompt change. The rule runs by
`python -m extract.keyset OUT --job F-0xx --rebuild roomfinish` (after `floorsplit` when both run). Cases:
`tests/test_tech_golden_w173.py`.

Room source (limit): the rooms are the names the plan prints, from the transcript's `rooms`, so a sheet with no CAD
layers still gives its entries. Their sizes are the house's: WALL RUNS rooms (CAD only), scaled room sizes (a text
layer), else the printed dimension chains and areas. On F-007 the plan has no CAD layers (the scan read 5 of 60 room
outlines), so its sizes rest on the chains; a room the house cannot size is a code question naming it and its sheet
(`house8.settle`, kind `room_size`), never a guess.

W1.80 (cause K24, NRM 3.1.1, 3.2.1, 3.3.1 by number): on F-007 (main 16fce92) `roomfinish` changed 0 entries on all
4 inventories. The sheet draws the ground and first floor plans together and its title names no storey, so
`drawn_storeys` (title only) gave none. Now `fillcheck.storey_rooms` reads the views too:

```mermaid
flowchart LR
    sheet["proposed floor plan<br/>with rooms"] --> v{"view titles name<br/>2+ storeys, or the<br/>title names none?"}
    v -->|"no"| t["title's storey:<br/>all its rooms"]
    v -->|"yes"| r["each room: its view's storey"]
    r -->|"room in no storey view"| q["question naming the sheet<br/>(test 1 miss until asked)"]
    t --> rf["test 1 storey checks,<br/>floorsplit, roomfinish"]
    r --> rf
```

A view of what exists or is taken down is not ours. A sheet whose title and views name no storey still shows none (as
W1.46). Cases: `tests/test_tech_golden_w180.py`.

W1.67 (ADR 0082): the junction miss needs a proposed sheet printing the joint (`junction_shown`), not 2.5 and 7.1
entries alone (F-008 false miss); a text-only page the scan classed as no drawing is skipped, not "not read" (F-012).

### W1.95: the type a page names for a room or a storey (cause K33, 15 Dec 2026)

The plain judge (ADR 0085) matches exact nodes, so an unnamed entry (floor, wall or ceiling finish, skirting, upper
floor structure or deck) loses the firm's typed line even where a page names the type. Rebuild rule `roomtype`, plain
code (the types are words in transcript tables and lines, so no prompt is needed; `roomfinish` ends with it):

```mermaid
flowchart LR
    src["room finishes schedule row<br/>(room column + floor, wall,<br/>ceiling, skirting column)"] --> st["statements:<br/>surface, typed node, page"]
    ln["tag, note, spec or section line<br/>(surface word + one type word)"] --> st
    st --> r{"per room of an unnamed<br/>entry: row naming it, else<br/>line naming it, else a line<br/>naming no room"}
    r -->|"one node"| t["typed entry per type and<br/>storey room kind, rooms listed<br/>(row or tag: confirmed; note:<br/>to confirm, question quotes it)"]
    r -->|"none, or two types"| u["room stays on the unnamed<br/>entry with its question;<br/>none left: retired"]
    up["section line: joist or deck<br/>(not ceiling, roof, garage)"] --> uf["upper_floor.not_stated(_board)<br/>takes the named node"]
```

| Cause | Rule (code) | NRM |
|---|---|---|
| K33 unnamed node where a page names the type | `roomtype`: a schedule row's room cell, else a line naming the room (`bedrooms` names each bedroom, `wet rooms` the wet rooms), else a line naming no room types the room's surface; a line naming a room the plans do not draw types nothing; two types for one surface type nothing | 3.1.1, 3.2.1, 3.3.1, 2.3 (upper floors) |

Never a guess: no type printed, the unnamed entry and its question stay. A schedule row is held once (the floor's
entry); the others cite it in `type.rows`. Cases: `tests/test_tech_golden_w195.py`. F-007 (w194 inventory, 15 Dec):
0 entries changed, inventory 35/55 firm lines found before and after: no transcript names carpet, floor tiles,
timber floor, chipboard, a joist type, wall tiling or a ceiling board; the only candidate, "Internal walls to
bathrooms ... ply ... plasterboard", names a room the plan spells "Bathoom", so it types nothing (P206).

### W1.97: implied companions (cause K32, ADR 0079 IMPLIED, 15 Dec 2026)

The model lists what pages name, not what they imply: a site wall with no footing, a buried pipe with no trench
(W1.96 cause A: F-012 10 firm lines, F-007 6). Rule `implies`, plain code after the model, reads a small table beside
the dictionary (`plugin/skills/draft-takeoff/method/implies.v2.json`, v1 kept as released; a file of its own, so the dictionary hash and
every frozen inventory stay as they are).

```mermaid
flowchart LR
    p["listed parent<br/>(site wall eN)"] --> t{"implies.v1 row"}
    t --> h{"building holds the companion<br/>or an unless node?"}
    h -->|"yes"| n["nothing"]
    h -->|"no"| c["companion listed<br/>type to confirm<br/>question: implied by eN (node)<br/>no quantity"]
    c --> house["house measures it,<br/>or asks (rule 4)"]
```

| Parent | Companion | NRM |
|---|---|---|
| masonry site wall | dig, concrete footing, spoil away | 8.4.2 |
| buried water pipe | its trench | 8.7.1 |
| wet UFH, on the storeys with a joisted floor | grooved UFH board | 2.2.1 |
| ground floor external walls, no foundation base held | strip foundation (type a question) | 1.1.1 |
| ground floor structure, no insulation, topping or screed held | floor build-up | 1.1.3 |
| reduced level dig | spoil away (or kept: the question) | 1.1.3 |
| window | window board | 2.6.1 |
| water fitting | cold water point | 5.4.2 |
| gas supply | gas point | 5.9.2 |
| wall hung WC | duct panel, unless a boxing is held | 5.1.1 |
| shower tray (W1.105) | shower screen | 5.1.2 |
| bath frame, panel or taps (W1.105) | the bath | 5.1.1 |
| wet room fitting (shower, level shower, wet room former, bath), on storeys with boarded ceilings (W1.105) | moisture-resistant ceiling board, unless its extra over is held | 3.3.1 |
| wet room fitting, on storeys with boarded walls (W1.105) | wet area wall board extra over, unless tile backer board is held | 3.1.1 |

One companion entry per row and building, citing every parent; site groups go on `site`, the rest in the parent's
building (the main one for a parent on site). Table rows, reasons and evidence: rules register, "Implied
companions". Run: `python -m extract.keyset OUT --job F-0xx --rebuild implies`. Cases:
`tests/test_tech_golden_w197.py`. Proof (no model): F-012 inventory found 73 to 81 of 99 rows, F-007 34 to 37 of 51,
ours only unchanged.

W1.105 (causes K41, K42): rows I13 to I16 (`tests/test_tech_golden_w1105.py`). Proof (no model, rebuild `rung5` then
`implies` on the W1.104 inventories): F-012 firm lines found 93 to 101 of 113 (K41 R68 R75 R80 R81, K42 R105 R107,
K43 R91 R92), ours only 291 kept; F-007 40 of 55 kept, ours only 99 to 101 (I15, I16 on its shower and bath: no firm
line, IMPLIED by ADR 0079).

W1.110 (cause K46): an implied entry cites its parents' sheets. On main it copied the first parent's type page only;
a parent citing its sheet by `page` (a wall from a plan), a schedule row or a legend row left the companion with no
sheet, and test 1 said "entry eN has no source sheet" (W1.109: F-007 I15 moisture ceiling board), so the house
refused the inventory unless the miss was accepted by hand. Now the rebuild (`keyset_implies._parent_pages`, one place
for every row) takes each parent's type, locator, page, row and legend pages, in that order, once each: the first is
the companion's type page, all are kept in `implied.pages`; the reason still reads "implied by eN (node)". Test 1 is
unchanged and stays strict for every other entry. Case: `tests/test_tech_golden_w1110.py` (all 16 rows, a parent by
page and by schedule row). Replay (plain code, no model; the W1.105 inventories, implied entries stripped and rule
`implies` rerun, test 1 on the W1.103 scan folders): F-007 test 1 misses 7 to 4 (no source 3 to 0: I6, I7, I15),
F-012 3 to 3 (no source 0, before and after).

### The fill loop (13 Dec 2026, E54 onwards)

Florin, through the coordinator: the inventory is the work; houses wait. Each loop: test 1 and test 2 on all 6
work jobs, pick the biggest cause of misses, make one general fix (a rule by code, a prompt version or a dictionary
node) naming the sheet kind and rule it changes, re-freeze, keep it only if no job drops. Rule:
`python -m extract.keyset OUT --job F-0xx --rebuild RULE`.

Test 2 target: exact node on `named` firm lines (evals design, drawing-only view), 90% on each job.

| Fix | Sheet kind, rule | F-002 | F-007 | F-008 | F-009 | F-011 | F-012 |
|---|---|---|---|---|---|---|---|
| start (v5) | - | 33.3 | 55.1 | 22.7 | 48.3 | 67.7 | 57.5 |
| 1 `layers` (E55) | floor plan, section, detail, notes, schedule: a finish layer named beside its surface is an entry | 33.3 | 63.3 | 27.3 | 51.7 | 70.7 | 57.5 |
| `lumps` (E56) | services plan legend: each symbol counted once (a guard, not a score fix) | 33.3 | 63.3 | 27.3 | 51.7 | 70.7 | 57.5 |
| 3 `specs` (E58) | spec documents: every page read, the inventory's specs stage on the new items | 33.3 | 63.3 | 27.3 | 51.7 | 70.7 | 57.5 |
| `sources` (E59) | every sheet kind, rule 4: a listed entry citing no sheet gets the page printing its node's words, else it is a usual-item question | 33.3 | 61.2 | 27.3 | 51.7 | 70.7 | 57.5 |
| 4 `parts` (E60) | section, elevation, detail, notes: wall parts (padstone, coping, lintel, chimney, cavity tray and closer, DPC, weep vent, ties) and ceiling systems named on a line are entries; a line naming two surfaces gives a layer for each | 33.3 | 61.2 | 27.3 | 51.7 | 74.5 | 58.8 |

| `merge` (E61) | dictionary 2.4: one item, one node (unit twins merged, NRM 1's unit kept) | 33.3 | 61.2 | 27.3 | 55.2 | 82.8 | 77.5 |
| same unit after E61 | firm line's unit equals the node's NRM 1 unit | 33.3 | 61.2 | 27.3 | 48.3 | 68.9 | 56.2 |

From E61, test 2 has two columns: covered (exact node) and covered in the same unit. A firm line in another unit
than NRM 1's stays a known gap: the procedure is NRM 1, not the firm's habit (coordinator, 13 Dec 2026). Counted
firm lines in a non-NRM unit: F-002 13, F-007 1, F-008 0, F-009 19, F-011 111, F-012 27 (171; 68 of them a lump
sum where NRM 1 counts).

| 5 `items` (E63) | plan, section, detail, notes, spec item: named items (duct panels, wall-hung WCs, shower screens, stud partitions, boxing, loft quilt, timber balustrades, access panels) | 33.3 | 61.2 | 27.3 | 51.7 | 74.7 | 60.0 |
| `finishrows` (E64) | finishes schedule: a row on a catch-all goes to the node its words name, else the unspecified finish to confirm; a key or setting-out row is not ours. Sheets not ours: copyright notice, invoice, planting palette | 33.3 | 61.2 | 27.3 | 51.7 | 74.7 | 60.0 |

| `openings` (E65) | schedules, elevations: every window and door entry cites its schedule rows or its drawn tags, with a count and an area (width x height); a typed entry takes the rows of an unstated one of its element | 33.3 | 61.2 | 27.3 | 51.7 | 74.7 | 60.0 |
| 2.4 again (E65) | `merge`, `also` after `openings`; covered | 33.3 | 61.2 | 27.3 | 55.2 | 83.1 | 78.8 |
| same unit (E65) | gate: at least the E64 number on every job: passed | 33.3 | 61.2 | 27.3 | 51.7 | 75.8 | 63.8 |

| `legend25` (E66) | services legend: dictionary 2.5 (call point, control gateway nodes; `aka` words), the match skips a generic head noun (light, fitting, unit, point, system, outlet), reads item-unit nodes, and drops pipe colours and circuits as routes | 33.3 | 63.3 | 27.3 | 51.7 | 75.8 | 63.8 |

The E66 row is same unit; covered: 33.3, 63.3, 27.3, 55.2, 83.1, 78.8. Test 1 "legend no node" 0 on every job.

| sheet passes (E67 to E70) | title skips (survey reports, existing, proposal images); `finishplans`; `openingsheets`; `citeservices`, `citesections`, `citeviews`: a sheet that shows an entry's item is cited on it (`cited`), traceability only | 33.3 | 63.3 | 27.3 | 51.7 | 75.8 | 63.8 |

After E70 test 1 misses: F-002 6, F-007 4, F-008 3, F-009 0, F-011 2, F-012 0; sheets no entry cites 66 to 3.

Sheet roles (E71, Florin: no sheet is ignored). Every sheet is one of:
- a **source** of an entry;
- a **check** (`checks` on the entry): another view of the same item, measured again by the house to confirm the
  quantity, a mismatch flagged for the estimator; a planning image checks the type (materials) only;
- a **duplicate**, dropped with the sheet it repeats (`sheets_dropped`): same kind and title, most words shared;
- **not ours**, by its file's reason.
Survey reports, existing sheets and planning images are their own kinds: a drainage survey sources or checks 8.6, an
existing sheet sources 0.2 and 7.1 (strip-out, alteration) and checks the rest, a planning image checks materials.

Report pages (E72, `extract/reports.py`, plain code): drainage and asbestos surveys and a ground report's summary
pages are read by their text layer into `reports.json`. A drainage survey sources or checks 8.6, an asbestos survey
0.2, a ground report checks the foundations (1.). A report serves as one document: its pages that name no entry
check with the pages that do. Other documents skipped by file name stay skipped, logged "no quantities, judged by
title" (CDM, planning papers, concept, building control, ecology, drawing lists): they are not drawings.

Existing works (E73, rule `existing`): note lines on an existing sheet that say what goes name 0.2 or 7.1 nodes;
with none, rooms that change between existing and proposed plans give one strip-out entry to confirm, the proposed
plan its check. No quantity from the room list.

Usual, legend and opening types (E80). A usual item is one no line on the sheets names: a transcript or notes line, a key or legend row holding the node's head noun and one qualifier names it, and then it is listed, citing that page, its type to confirm (rule `named`); the build fails a usual entry a line names. A legend row counts symbols, so its entry sits on an nr node; only an item no nr node takes (a system, an area) keeps another unit; an outlet row goes to the outlet node, not the equipment (rule `legendnr`). Windows and doors are counted by type, as NRM describes enumerated items: one entry per type, the schedule's type column, else rows alike but for mark, room and comments, else each drawn tag (rule `pertype`, `type.mark`). The mark column is the one headed ref, reference, mark, tag, code, no., number or id, with or without door, window or opening before it ("Door Ref", "Window Reference", "Door No."; P141, tech golden L2): a mark column missed made every row its own type. Code types what the sheets print (P142, tech golden L3): after the model, before `general_to_confirm`, an entry on a general node moves to the typed node of its element that one short printed line names with the element's face, the layers as entries of their own (rule `typewords`, in `build` and as a rebuild); a label confirms the type, a note leaves it to confirm with a question quoting the note. So the same sheets give the same nodes, whatever the model chose.

Dictionary 2.4 is live again from E65. Firm lines in a non-NRM unit (known gap): 13, 1, 0, 18, 84, 19.

Sanitary room sets (11 F-011 lines) are not added: the firm prices a room's appliances as one sum, NRM 1 counts each
appliance, and the inventory lists each. A room set beside them would count twice.

E62, the guard's other half: where the drawings give an item in a twin's unit too, the entry carries a second
quantity, `also` (rule `also`, `extract/keyset_rules.py`). Gate: same unit must reach the pre-merge exact score on
every job. It did not: same unit F-009 51.7 (equal), F-011 72.5 against 74.5 (windows: the firm counts them, NRM
measures area, and our window entry cites a spec item, not a sheet; the rest are lump sums), F-012 62.5 against
58.8. **Dictionary 2.4 rolled back**: 2.3 and the pre-merge inventories are live again. The merge code, rule `also`
and the same-unit column stay for a later try.

`sources` dropped F-007 by one line: an entry the model listed with no sheet behind it matched a firm line. It is
kept: rule 4 comes before the score (coordinator, 13 Dec 2026).

Exact node, % of named lines (3, 49, 22, 29, 396, 80 lines). Fix 1, `extract/keyset_layers.py`: a sheet line with a
surface word (wall, partition, lining; floor; ceiling, soffit; suspended or MF ceiling) and a layer word
(plasterboard, moisture or fire board, skim, plaster, paint, tiles, carpet, vinyl, timber floor, screed, tanking)
gives that layer's node, where the building has none; confirmed when the words are on the page as printed, else to
confirm, citing the page.

