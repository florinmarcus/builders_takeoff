# Domain model: contexts, words, aggregates (W1.34, 14 Dec 2026)

> Where am I: [map](../README.md) → [code guidelines](code-guidelines.md) → **this page**. Decision:
> [ADR 0068](../../decisions/0068-domain-driven-design.md) (accepted 14 Dec, with Florin's answers below). Florin,
> 14 Dec: "I want a domain driven design", small, not a cathedral. Code moves one context a step (section g).

What this page gives: the parts of the problem (contexts), one word per thing, the rules each part owns, and the
order to move code so each rule sits with its owner. It builds on the [code guidelines](code-guidelines.md)
(layers, one validator per state, [ADR 0067](../../decisions/0067-code-guidelines-and-early-validation.md)) and the
[dictionary contract](dictionary/README.md) (the data model, [model.md](dictionary/model.md)).

## a. Context map

Eight contexts. Seven hold domain rules; **model tasks** is the wall between the model and them.

```mermaid
flowchart LR
    subgraph firm["the firm's side"]
        rf["7 Review file<br/>review.vN.json<br/>(estimator)"]
    end
    dr["1 Drawings<br/>sheet, transcript,<br/>schedule row, scale,<br/>wall run, outline"]
    dic["2 NRM dictionary<br/>node, group,<br/>element, unit"]
    ks["3 Job scope<br/>= Inventory<br/>entry, type, building,<br/>storey"]
    me["4 Measurement<br/>= house<br/>quantity, source,<br/>assumption, question"]
    to["5 Take-off<br/>= draft<br/>line, flag, total"]
    ev["6 Evaluation<br/>firm line, match,<br/>score"]
    mt{{"8 Model tasks<br/>anti-corruption layer<br/>typed in, typed out"}}

    dic == "shared kernel:<br/>node id, unit, storey, enums" ==> ks
    dic == "shared kernel" ==> me
    dic == "shared kernel" ==> to
    dic == "shared kernel" ==> ev
    dr -- "upstream: scan files,<br/>conformist" --> ks
    dr -- "upstream: frame inputs<br/>(outlines, wall runs, tags)" --> me
    ks -- "upstream: frozen inventory<br/>(hash checked)" --> me
    me -- "upstream: house.json,<br/>published API<br/>takeoff.quantities" --> to
    ks -- "upstream" --> to
    to -- "translation: extract/review_file.py<br/>(ADR 0070)" --> rf
    to -- "upstream: takeoff.csv" --> ev
    ks -- "upstream: test 2" --> ev
    mt -. "typed answers" .- dr & ks & me & to & ev
```

| Relation | Upstream | Downstream | Kind | Today |
|---|---|---|---|---|
| node ids, units, storeys, enums | Dictionary | every other context | **shared kernel**: one file, `dictionary.v2.json`; changed only by a rebuild ([freeze](dictionary/freeze.md)) | read in 6 places (`extract/keys.py`, `extract/keyset.py`, `takeoff/quantities.py`, `evals/judge_node.py` ...) |
| scan files | Drawings | Inventory, Measurement | **conformist**: the inventory takes transcripts and rows as they are | `keyset.keyset_inputs`, `house8.sheet_context` read the scan folder themselves |
| frozen inventory | Inventory | Measurement, Take-off, Evaluation | **customer and supplier**, guarded by the output hash | `house8.load_keyset` + `keyset.verify` |
| house | Measurement | Take-off; other repos | **published language**: `takeoff.quantities` (ADR 0062) for other repos; `house.json` read raw inside the repo | draft reads raw dicts and trusts them: only a valid house is written (W1.36) |
| draft lines | Take-off | Evaluation | **conformist**: evals read `takeoff.csv` | `evals/judge_flow.py`, `evals/judge_node.py` |
| draft lines | Take-off | Review file | **anti-corruption layer**: `extract/review_file.py` (W1.42, ADR 0070) | `python -m extract.review_file OUT --job F-0xx` writes `review.v1.json`, checked by the review file's own validator; run by `extract.route` after draft v13 (W1.50) |
| model answers | the model | every context | **anti-corruption layer**: one typed function per task (ADR 0064) | inventory and house: `extract/keyset_calls.py`, `house_calls.py`; draft writer, judges, transcribe: still raw `call(prompt)` |

### Changes from the proposal, and why

1. **Drawings, not "scan" alone:** the context also owns what code reads off a sheet with no model (schedule rows,
   wall runs, outlines, roof plans, room sizes, scale). The inventory and the house both read these; they are facts of
   the drawings, not of either stage.
2. **Model tasks is not a domain context.** It owns no rule an estimator would name. It is a layer (code guidelines
   section 1) that each context uses. Shown as a hexagon, not a box.
3. **Dictionary is a shared kernel, not a stage.** Every context uses its ids and enums. It changes only by rebuild.
4. **The public API `takeoff.quantities` belongs to Measurement**, though it lives in `takeoff/`. It is the house's
   published language, not the review file's.
5. **Review file stays apart** (the firm's side, ADR 0001). The house route reaches it through one translator (W1.42).

## b. Ubiquitous language

One row per term. **New code** is the one name new and changed code uses ([code guidelines](code-guidelines.md),
section 2). ⚠ = a word used with two meanings today.

| Term | Meaning (estimator / NRM words) | Owner | Today's names | New code |
|---|---|---|---|---|
| job | one tender: its drawings, specs and take-off | all | `job`, `F-0xx`, `HouseJob`/`KeySetJob` (a task's inputs) | `job` |
| ⚠ sheet | one drawing page; its id is the page ref | Drawings | `sheet`, `page`, `ref`, `P019`; in `takeoff/quantities.py` `sheet` means the **drawing number** | `sheet` (id `page_ref`); `drawing_no` + `revision` for the title block |
| page ref | `P019`, or a part `P019:p6` | Drawings | `ref`, `page`, `refs` | `page_ref` |
| sheet kind | plan, elevation, section, services, drainage ... | Drawings | `kind` (scrapbook), sheet kind map | `sheet_kind` |
| ⚠ sheet role | source, check, duplicate, not ours | Inventory | `role`, `checks`, `sheets_dropped` | `sheet_role` |
| transcript | the words of one sheet, as read | Drawings | `transcripts/<ref>.md`, `texts` | `transcript` |
| scale | the stated scale, checked against the bar | Drawings | `scale`, `scale_check`, "blind sheet" | `scale`; a sheet with none: `is_blind` |
| schedule row | one row of a door, window or finish schedule, read by code | Drawings | `rows`, `ScheduleRow`, `rows.json`, `sch1.r12` | `schedule_row` |
| tag | a mark on a plan (`D1-03`), floor prefix stripped (N8) | Drawings | `tag`, `tags`, `plan tag` | `tag` |
| wall run, outline, roof plan, room size | lengths and areas code reads off CAD lines or the picture | Drawings | `WR-`, `OL-`/footprint/girth, `RP-`, `RS-`, `grounds` | `wall_run`, `outline`, `roof_plan`, `room_size` |
| spec item | one work item from the written documents | Drawings | `specs.json` `items`, "work items" | `spec_item` |
| NRM group | NRM 1 group, `2.8` | Dictionary | `group`, `_code_group`, `in_group` | `nrm_group` |
| element | NRM 1 element, `2.8.1` | Dictionary | `element`, `section` (draft v5 column) | `element` |
| ⚠ group | (1) NRM group; (2) the judge's joined lines; (3) a writer's or house call's share of groups | Dictionary / Evaluation / Model tasks | `group`, `node_groups`, `GROUPS`, `CALLS` (`sub`, `env`, `int`, `svc`) | (1) `nrm_group`; (2) `match_group`; (3) `call_part` |
| node | one kind of item in the dictionary: `int_door.flat_entrance` | Dictionary | `node`, `Node`, `nodes`, `dict_nodes` | `node` (id `node_id`) |
| other node | `<group>.other`: work no node holds | Dictionary | `other`, `other_node`, `is_item_entry` | `other_node` |
| unit | NRM 1's unit for the node (m, m2, m3, nr, item, week) | Dictionary | `unit` | `unit` |
| type | the job's own name for a kind (door type D1, facing brick B) | Inventory | `type`, `type.codes`, `mark`, `type_status` | `type` |
| ⚠ rung | (1) a step of the type-source ladder; (2) one experiment: one change, two drafts | Inventory / Evaluation | (1) `type.rung`; (2) rung, `extract/rung.py`, `_rung5`, `rung_layers` | (1) `type_source`; (2) `rung` |
| Inventory (code: keyset, keyset.json, extract.keyset, --keyset) | the stage between Scan and House, and its frozen list: across all pages, per building, every item of work the drawings show (dictionary item, building, storey, unit, where shown, type known or to confirm), before anything is measured. "Key set" in records before 15 Dec (ADR 0078) | Inventory | `keyset`, `ks`, `JobKeySet`, `keyset.json`, `extract.keyset`, `--keyset` | `inventory` (code rename: P182) |
| entry | one listed thing of the inventory, on one node | Inventory | `entry`, `e`, `KeyEntry`, `instance` (`nodes.instances`) | `entry` |
| ⚠ outcome | (1) inventory: listed, question, not_on_job; (2) house: measured, question | Inventory / Measurement | `outcome` for both | (1) `entry.listing`; (2) `result.outcome`; never a bare `outcome` |
| building, storey, room, layer | the key levels below type (levels.md) | Dictionary enums | `building`, `storey` (`gf`, `ff`, `all`), `floor`, `level`, `room`, `layer` | `building`, `storey`, `room`, `layer` |
| ⚠ level | (1) where a node is measured or lined (room, storey, building, job); (2) a storey ("ground level") | Dictionary | `measured_at`, `line_at`, `level`, `wrong_level`, `level_problem` | `measured_at`, `line_at`; never `level` for a storey |
| ⚠ key | (1) the seven key levels of a line; (2) the inventory; (3) the cells of ADR 0052; (4) the judge's line key | Take-off / Inventory / Evaluation | `key`, `keys.py`, `_key`, `key_check` | (1) `line_key`; (2) `key_set`; (3) `cells`; (4) `firm_ref` |
| house | the measurement of one frozen inventory: results, quantities, frame | Measurement | `house`, `house8`, `house.json` (`house-results.v1`); the older ADR 0028 house in `extract/house.py` | `house`; the older one `whole_house` |
| frame | the printed figures the house measures from (outlines, girths, heights) | Measurement | `frame`, `FR3`, `fvals` | `frame`, `frame_figure` |
| quantity | one measured value of one entry at its `measured_at` | Measurement | `quantity`, `q`, `HouseQty`, `h:<id>`, `cells`, `measures` | `quantity` |
| part | one piece of an entry's work, measured on its own: a valley, an apron, one room's walls (ADR 0090, accepted, not built) | Measurement | parts named only in the house's free-text `basis` | `part` (key: entry + anchor) |
| part kind | the fixed list of kinds a node's parts may take, in our words | Measurement | - | `part_kind` |
| anchor | where on the drawings a part sits: one thing from the scan with a natural key (a detail, schedule row, wall run, room, roof edge; a page only for the unknown part), the same in every run; never a frame id, an assumption or a pitch | Measurement | - | `anchor` |
| measure | the one measured value of one part: sign x count x the sum of its terms, by model or code (unit: the node's) | Measurement | one `expr` sum per entry | `measure` |
| thing | one drawn thing from the scan, by its natural key (page, item, row, or a roof edge's ends); its values are sources | Drawings | refs like `P349:d12` | `thing` |
| term | one product inside a measure (a girth is two terms) | Measurement | a bracket inside `expr` | `term` |
| kind factor | a plain factor a part kind always uses (an upstand's sides = 2), from the kinds file, never the model | Measurement | a bare number in `expr` | `kind_factor` |
| factor | one number of a term (length, width, height, depth, slope, factor): it reads one source or one kind factor; a count is the part's, with its own source | Measurement | a number inside `expr` | `factor` |
| parts store | the SQLite file of one job run (`parts.sqlite`, schema `parts.v1`) | Measurement | - | `parts store` (`extract/parts/store.py`) |
| ⚠ source | (1) a quantity's page refs and basis; (2) a sheet role; (3) a type source; (4) the "document source" mark in test 2 | Measurement / Inventory / Evaluation | `refs`, `basis`, `sources`, `source` | (1) `source` (`refs` + `basis`); (2) `sheet_role`; (3) `type_source`; (4) `drawn` |
| basis | how a quantity was measured: printed, scaled, vector, picture, assumed | Measurement | `basis` | `basis` |
| assumption | a value the house took without a printed figure, flagged on the line (rule 4) | Measurement | `assumptions`, `a1`, `house_assumed` | `assumption` |
| ⚠ question | what is missing; raised by inventory, house, code, frame or writer | each raiser | `questions`, `Question`, `by`, `kind` | `question`, with `raised_by` |
| ⚠ check | (1) a validator rule; (2) a sheet that cross-checks; (3) the house's check quantities; (4) a cheap test | all | `check_*`, `checks`, `split_checks`, test 1, test 2 | (1) `rule` in a `validate_*`; (2) `check_sheet`; (3) `cross_check`; (4) `test 1`, `test 2` |
| change log | a thing found outside the frozen list, for the next rebuild | Inventory | `changelog`, `changelog.json` | `change_log` |
| ⚠ draft | (1) the take-off the route writes; (2) one of a rung's two runs (d1, d2) | Take-off / Evaluation | `draft`, `draft.json`, `d1`, `d2`; schema field `draft.v5` on a v13 draft | (1) `draft`; (2) `draft_run` |
| line | one take-off row: words, unit, quantity, key | Take-off | `line`, `ln`, `code line`, `DraftLine`, `takeoff.csv` row | `line` |
| total row, item line | the row on top of a split entry; a no-quantity line for an `other` entry | Take-off | `total`, `t:<entry>`, `item`, `is_item_entry` | `total_row`, `item_line` |
| flag | assumed, option, provisional on a line | Take-off | `flags` | `flag` |
| ⚠ item | (1) an item line; (2) a spec item; (3) a usual item; (4) unit `item` | Take-off / Drawings / Inventory / Dictionary | `item`, `items`, `usual` | (1) `item_line`; (2) `spec_item`; (3) `usual_item`; (4) unit `item` |
| review file | the estimator's file, one version per round | Review file | `review.vN.json`, `header`, `sections`, `questions` | `review_file` |
| firm line | one line of the firm's own take-off | Evaluation | `firm`, `F-0xx` line, `ref`, `importer` rows | `firm_line` |
| ideal set | firm lines cleaned by logged rules | Evaluation | `ideal`, `IDEAL`, `bt-ideal/` | `ideal_set` |
| placement | a firm or our line put on one or more nodes (3 votes) | Evaluation | `placements`, `place`, `nodes` | `placement` |
| verdict | the judge's answer on a firm line: same, covers, ... | Evaluation | `verdicts`, `kind`, `covered` | `verdict` |
| score | quantity right, money right; headline = drawings only | Evaluation | `qty_right`, `money_right`, `headline` | `score` |
| ⚠ run | (1) one inventory or house folder; (2) an eval run folder `RUN` | Inventory / Evaluation | `run_folder`, `RUN`, `bt-eval-runs` | (1) `stage_folder`; (2) `eval_run` |
| BIM model | the building we build from the drawings: objects that know what they are (wall, room, door), their type and place (ADR 0094, proposed; Florin, 16 Dec) | Measurement | `house.json` (our own shape), "IFC" | `bim_model`; never "IFC" alone |
| IFC file | the open file format (ISO 16739) a BIM model is saved in; say it only when the file or format is meant | Measurement | `.ifc`, "IFC model" | `ifc_file` |
| CAD drawing (DWG) | lines and layers drawn in a CAD program, no objects; a PDF may be printed from one | Drawings | "CAD", "CAD PDF", `.dwg` | `cad_drawing` |
| model task | one typed call: inputs in, checked answer out | Model tasks | `run_task`, `*_calls.py`, `call(prompt)` | `task` |

## c. Aggregates and their invariants

One aggregate root per context. Its validator is the list of rules below (ADR 0067: one owner per state). **Where
today** gives `file:function`; ✗ marks a gap (no check, or the check sits with the wrong owner).

```mermaid
classDiagram
    direction LR
    class Scan {
        Drawings
        sheets, transcripts, spec items
        schedule rows, wall runs, outlines
    }
    class Dictionary {
        shared kernel
        groups, elements, nodes, enums
    }
    class KeySet {
        Job scope
        entries, schedules, questions, buildings, hashes
    }
    class House {
        Measurement
        results, quantities, frame, assumptions, questions
    }
    class Draft {
        Take-off
        lines, total rows, item lines, questions, key check
    }
    class ReviewFile {
        Review file
        header, sections, questions, version
    }
    class Judgement {
        Evaluation
        placements, verdicts, scores
    }
    Scan --> KeySet
    Dictionary --> KeySet
    KeySet --> House
    House --> Draft
    KeySet --> Draft
    Draft ..> ReviewFile : not built
    Draft --> Judgement
```

### Drawings: `Scan` (one job's scan folder)

| Rule | Where today |
|---|---|
| every page is read, or skipped with a reason | `extract/route.py` (page choices), `extract/transcribe.py` (`error: true`); ✗ no one validator |
| a transcript holds its sections and agrees with the text layer | `extract/validate.py`, `extract/recall.py` |
| schedule rows are built by code; a tag matches within its storey, prefix stripped | `extract/schedules.py` |
| a sheet with no scale gives no length, area or volume | `extract/house8.py:blind_sheet` ✗ (a Drawings fact checked in the house) |
| the scan has one hash | `extract/keyset.py:scan_hash` ✗ (owned by the inventory) |

### NRM dictionary: `Dictionary` (shared kernel)

| Rule | Where today |
|---|---|
| schema, enums written once | `extract/dictionary.py:check_schema`, `extract/dictbuild.py:enums` |
| one item, one node, in NRM 1's unit | `extract/dictionary.py:check_merges`, `extract/dictmerge.py` |
| a general node per element | `extract/dictgeneral.py:add_general` |
| no NRM text (rule 2) | `extract/dictionary.py:check_text_leak` |
| one hash | `extract/keyset.py:dict_hash` and `takeoff/quantities.py:dictionary_hash` ✗ (two copies) |

### Job scope: `KeySet` (one frozen `keyset.json`)

| Rule | Where today |
|---|---|
| every entry on a dictionary node or `<group>.other` | `extract/keyset.py:check_keyset` |
| a type cites its source label on the page; notes alone fail | `extract/keyset.py:check_keyset`, `_label_check`, `named_on` |
| type axes are the row's (doors: location and fire) | `extract/keyset.py:check_axes` |
| every schedule row used, or not ours with a reason; counts equal the schedule | `extract/keyset.py:check_keyset`, `fill_counts` |
| a node twice in one building only with distinct marks; no double count | `extract/keyset.py:conflicts` ✗ (reads houses: `shared_quantities(house)`) |
| outcome on the list; `not_on_job` cites a page | `extract/keyset.py:check_keyset` |
| frozen: the output hash matches; a new version is a new folder | `extract/keyset.py:freeze`, `verify`; again in `takeoff/quantities.py:keyset_output_hash` ✗ (copy) |
| complete against the drawings (test 1) | `extract/fillcheck.py`: a report at the inventory (the fill loop freezes with misses); a refusal at the house (`fillcheck.gate` in `house8.main`, exit 4, unless `--accept-test1` names each miss; W1.44) |
| a second inventory validator for the v12 route | `extract/nodes.py:check_keyset` ✗ (same name, other rules; called by the draft, `keyed.check_ks`) |

### Measurement: `PartList` (ADR 0090 accepted; not built)

One entry's parts and their measures, in `parts.sqlite`; the `House` becomes a view exported from it. Rules and
the store: [parts](parts.md). Every part has a measure or a question; a measure is the product of its factors, each with its own
source; an anchor is never a frame id; every table is in second normal form, third by default (three named
exceptions); the store is append only. Owner of the validator: the parts stage (`validate_parts`).

### Measurement: `House` (one `house.json` for one frozen inventory)

| Rule | Where today |
|---|---|
| measures only the inventory's listed entries | `extract/measurement/validate.py:result_on_listed_entry`, `quantity_on_listed_entry` |
| every listed entry has one result: measured or question | `validate.py:every_listed_entry_has_a_result`, `one_result_per_entry`, `outcome_on_list`, `question_has_text` |
| measured means at least one quantity; a quantity means measured | `validate.py:measured_has_a_quantity`, `quantity_means_measured` |
| every quantity has sources (refs and basis) and a number | `validate.py:quantity_has_sources`, `quantity_computes`; numbers grounded: `numbers_grounded` |
| unit is the entry's; level is the node's `measured_at`; storey on the list | `validate.py:unit_is_the_entry`, `level_is_the_node` (`level_problem`) |
| no two quantities on one key | `validate.py:one_quantity_per_key` |
| a count unlike the schedule is a question | `validate.py:count_is_the_schedule`; `house8.settle` raises it |
| a plan tag has a count or a question | `validate.py:plan_tag_has_count_or_question` |
| no quantity off a blind sheet | `validate.py:blind_sheets` (the blind pages from `house8.blind_sheet`, a Drawings fact) |
| every wet room on the room list has its services counts; a legend entry counts no more than its own kinds' symbols and merges no other kind (a doubt: fix turns, then a question; never a refusal; W1.55, ADR 0077) | `extract/measurement/services.py:wet_rooms_unserved`, `symbol_counts`; `house8.services_questions` |
| storeys add up to the building total | `takeoff/quantities.py:House._sum_problems` ✗ (only the public reader checks it) |
| the inventory it measured is the frozen one, unchanged | `extract/house8.py:load_keyset`, `build`; `takeoff/quantities.py:House._pair_problems` |
| **lost group**: no NRM group with 3+ measured entries and no answer at all | `extract/measurement/groups.py:lost_groups`, `validate.py:lost_group_problems` (W1.36; was the draft's) |
| groups answered only with questions are recorded | `extract/measurement/groups.py:groups_asked`; the draft reports it in `key_check` |
| which quantities rest on an assumption (the chain) | `extract/measurement/assumptions.py:house_assumed`; the draft reads it to flag lines |
| a house with problems is not used | `house8.build` runs `validate_house`; `house8.save` writes `house.failed.json`, no `house.json`, raises `HouseRefused` (W1.36); the draft trusts `house.json` |

Note: when the entry rules pass, every listed entry has a result, so the lost-group rule cannot fire on its own.
In the house's validator it is the group-level name for a failure the house already sees (W1.36).

### Take-off: `Draft` (one `draft.json` and its `takeoff.csv`)

| Rule | Where today |
|---|---|
| every line on a node or `<group>.other` | `extract/keyed.py:check_v13` (`off_node`), `check_ks` |
| every measured quantity in exactly one line | `extract/keyed.py:check_v13` (`unused`, `twice`, `stray`) |
| a line's quantity is the sum of its cells; per node equals the house total | `extract/keyed.py:check_v13` (`sum_wrong`, `query_disagrees`) |
| each line at its node's `line_at` | `extract/keyed.py:check_v13` (`wrong_level`), `v13_join` |
| each `other` entry one item line, no quantity | `extract/keyed.py:check_v13` (`item_entries_wrong`) |
| Claude writes no number; joins only within one element and unit | `extract/keyed.py:house_line`, `join_lines` |
| an assumed quantity is flagged on its line | `extract/keyed.py:check_v13` (`assumed_unflagged`) |
| a failed key check refuses the draft | ✗ `extract/draft.py:main_v13` writes the draft, then exits 2 |

### Review file: `ReviewFile` (one `review.vN.json`)

| Rule | Where today |
|---|---|
| schema, then the rules (sections, lines, questions) | `takeoff/review.py`, `takeoff/schema.py` |
| version N+1 from N and the builder's answers | `takeoff/step2.py`, `takeoff/review.py` (compare) |
| made from a house-route draft | `extract/review_file.py:translate` (ADR 0070), checked by `takeoff/review.py:validate` |

### Evaluation: `Judgement` (one judged job; headline only, [evals](evals.md))

| Rule | Where today |
|---|---|
| the split is fixed; never tune on holdout | `evals/ledger.py` (`set` column); ✗ no refusal |
| a firm line is placed once per job (memo) | `evals/judge_node.py:firm_placements` |
| a judge file says its mode | `evals/judge_flow.py:judge_mode`, `ModeError` |
| count once; two drafts a side; a job worse only beyond its noise | `evals/count_once.py`, `evals/compare.py:stable`, `mcnemar` |

### Model tasks (layer, not an aggregate)

| Rule | Where today |
|---|---|
| a task returns a checked answer or raises; at most 2 fixes | `extract/tasks.py:run_task`, `ModelAnswerError` |
| the cache key is function, prompt version, typed inputs | `extract/tasks.py` (`DirStore`, `ShaStore`) |
| the draft writer, judges and transcribe use the same form | ✗ still raw `call(prompt)` + `first_json` |

## d. Value objects

Small values, equal by value, checked when made (today they are plain dicts and strings; checks are spread out).

| Value | Valid when | Checked today in |
|---|---|---|
| `Quantity` (value, unit) | value a finite number; unit on the dictionary's list; never a number the model wrote in the draft | `measurement.validate` (`quantity_computes`, `unit_is_the_entry`), `keyed.house_line` |
| `Unit` | one of `enums.units` | `extract/keys.py:UNITS` |
| `NrmCode` | `2`, `2.8` or `2.8.1`; its group is its first two parts | `extract/dictionary.py:group_of` |
| `NodeId` | in the dictionary, or `<group>.other` | `keyed.check_ks`, `check_v13` |
| `Storey` | one of `enums.storeys` (`lg`, `gf`, `ff` ... `all`) | `extract/keys.py:STOREYS`, `takeoff/quantities.py:STOREYS` (copy) |
| `Level` (`measured_at`, `line_at`) | room, storey, building or job | `measurement.validate.level_problem`, `check_v13` |
| `PageRef` | `P\d+` or `P\d+:pN` | `takeoff/quantities.py:_PAGE` |
| `Source` (refs, basis) | at least one ref (a page or a frame, wall run, outline or spec id) and a basis | `measurement.validate` (`quantity_has_sources`, `numbers_grounded`, `ground`) |
| `Assumption` (id, what, value) | an id the house lists; cited by the quantities that rest on it | `house8.prefix_assumptions`, `keyed.house_assumed` |
| `TypeRef` (status, codes, type source, page, label) | status `confirmed`, `to_confirm` or `assumed`; source on the ladder; label on the page | `keyset.check_keyset`, `_label_check` |
| `Tag` | text with the floor prefix stripped (N8) | `extract/schedules.py` |
| `Flag` | `assumed`, `option`, `provisional` | `check_v13` (in part) |
| `Hash` | a sha256 hex | `keyset.output_hash`, `quantities.keyset_output_hash` (copy) |
| `Question` (raised by, kind, entry or node, page, text) | text not empty; kind on the list; never a number | `measurement.validate.question_has_text` (in part) |
| `Verdict` | same, covers, ... from the judge's list | `evals/judge_flow.py` |

## e. Repositories and edges

Domain code reads no file (ADR 0067). These are the edges that do the I/O.

| Context | Reads | Writes | Entry points (I/O) |
|---|---|---|---|
| Drawings | job PDFs: laptop, or `s3://…/takeoff/drawings/` (ADR 0042) | `OUT/pages.json`, renders, `scrapbook.json`, `transcripts/`, `specs.json`, `symbols/`, `roomsizes/`, `footprints/`, `wallruns/`, `roofplans/` | `extract/route.py`, `pages`, `scrapbook`, `transcribe`, `specs` mains |
| Dictionary | union of take-off lines (laptop), NRM 1 rule cards | `plugin/skills/draft-takeoff/method/dictionary.v2.json` (in git) | `extract/dictbuild.py`, `dictgeneral.py`, `dictmerge.py` mains |
| Inventory | scan folder, dictionary, `changelog.json` on a rebuild | `OUT/keyset/<prompt>-<dict>/keyset.json`, `rows.json`, `changelog.json`, `calls.json` | `python -m extract.keyset`, `extract.fillcheck` |
| Measurement | frozen `keyset.json` (hash checked), scan folder (frame inputs) | `OUT/house8/<inventory run>-house.vN/house.json`, `changelog.json` | `python -m extract.house8`; reader for other repos: `takeoff.quantities.load` |
| Take-off | `keyset.json`, `house.json`, dictionary, `specs.json` | `OUT/draft13/draft.json`; `RUN/F-0xx/plain/takeoff.csv`, copies of inventory and house, `questions.json` | `python -m extract.draft` |
| Review file | `review.vN.json` in the firm's job folder (firm's storage) | `review.vN+1.json`, `.md`, `.csv`, `.xlsx` | `python -m takeoff`, `takeoff/loop.py`, the plugin's skills |
| Evaluation | ideal sets: `~/bt-ideal/` or `s3://…/takeoff/bt-ideal/`; runs: `~/bt-eval-runs/` or `s3://…/takeoff/bt-eval-runs/` | judge files beside each run (laptop); `evals/scores.csv`, `evals/baselines/` (in git: numbers only, ADR 0034) | `evals.judge_flow`, `judge_node`, `ledger`, `compare`, `drawing_tags` mains |
| Model tasks | prompt files `extract/prompts/*.vN.md`, `evals/prompts/*.vN.md`; the answer cache (`--cache DIR`) | the cache; `calls.json` logs | `extract/llm.py`, `extract/slots.py` |

## f. Today vs target

Target: one package per context. Where a module becomes a package of the same name, imports stay as they are
(`extract/dictionary.py` → `extract/dictionary/__init__.py`). **⇄** = the module spans two or more contexts.

| Context | Today's modules | Target package |
|---|---|---|
| Drawings | `extract/pages.py`, `scrapbook.py`, `transcribe.py`, `validate.py`, `recall.py`, `specs.py`, `symbols.py`, `schedules.py`, `reports.py`, `roomsize.py`, `rooms.py`, `footprint.py`, `outline.py`, `roofplan.py`, `wallruns.py`, `wallpic.py`, `vectors.py`, `ruler.py`, `layermeaning.py`, `layercheck.py`; `evals/pdftext.py` | `extract/drawings/` |
| Dictionary | `extract/dictionary.py`, `dictbuild.py`, `dictgeneral.py`, `dictmerge.py`, `dictcover.py`, `keys.py` | `extract/dictionary/` |
| Inventory | `extract/keyset.py` ⇄, `keyset_rules.py`, `keyset_layers.py`, `keyset_specs.py`, `sheetmap.py`, `fillcheck.py`, `nodes.py` ⇄ | `extract/keyset/` |
| Measurement | `extract/measurement/` (validator, groups, assumptions: W1.36), `extract/house8.py` ⇄, `query.py`, `takeoff/quantities.py` ⇄ (public, stays at its import path); older route: `extract/house.py`, `measures.py` ⇄ | `extract/measurement/` (`takeoff.quantities` re-exports) |
| Take-off | `extract/draft.py` ⇄, `extract/keyed.py` ⇄ | `extract/draft/` |
| Review file | `takeoff/review.py`, `schema.py`, `files.py`, `step2.py`, `views.py`, `api.py`, `loop.py` ⇄, `loop_w27.py` ⇄ | `takeoff/` (stays; plugin copies, ADR 0013) |
| Evaluation | every `evals/*.py` but `pdftext.py`; `oracle.py` ⇄, `grill.py` ⇄ | `evals/` (stays) |
| Model tasks | `extract/tasks.py`, `llm.py`, `slots.py`, `keyset_calls.py`, `house_calls.py`; prompt building inside `keyset.py`, `house8.py`, `draft.py`, `evals/judge*.py` | `extract/tasks/` (each context's task functions sit in its own package, using it) |
| Entry points | `extract/route.py`, `rung.py`, `progress.py`, `trace.py`; `tools/night.py` | stay; they call stages |

Modules that span contexts, and what leaves each:

| Module | Its own job | Also does (moves out) |
|---|---|---|
| `extract/keyed.py` | Take-off: lines and the draft checks | ~~Measurement: `groups_missing`, `groups_asked`, `house_assumed`~~ (moved, W1.36); Inventory: `check_ks` calls `nodes.check_keyset`; older drafts v11, v12 |
| `extract/house8.py` | Measurement: build, check, settle | Drawings: `sheet_context`, `outlines`, `wall_runs`, `ground_report`, `schedule_tags`, `blind_sheet`; Model tasks: `prompt_parts`, `frame_prompt`, `entries_prompt` |
| `extract/keyset.py` | Inventory: merge, check, freeze | Drawings: `keyset_inputs`, `scan_hash`; Model tasks: `prompts`, `split_prompts`, `patch_prompt`; Measurement: `shared_quantities(house)` in `conflicts`; Dictionary: `dict_hash`, `dict_nodes` |
| `extract/nodes.py` | Dictionary: load, nodes | Inventory (v12): `keyset`, `check_keyset`, `freeze`; Evaluation: `tag_firm` |
| `extract/draft.py` | Take-off: `build_v13` | older route draft v5 and its review pass; the writer's model call inline (not ADR 0064); CSV output |
| `takeoff/quantities.py` | Measurement's published reader | copies of the inventory's and dictionary's hash functions |
| `extract/measures.py` | older house vocabulary (Measurement) | draft cells for the v9 to v12 drafts |
| `evals/oracle.py`, `grill.py` | Evaluation: the question loop | rewrite a house and redraw a draft (Measurement and Take-off work, done in evals) |
| `takeoff/loop.py`, `loop_w27.py` | Review file: the plugin's drafter loop | start `claude -p` (a model task); two near copies (tests import `loop_w27`) |

## g. Migration plan

Each step moves **one** context. Each step is "same output before and after": the full suite
(`uv run pytest -q`) and the tech golden replay (`uv run pytest -q -m techgolden`) pass unchanged, a replay of one
cached job gives byte-equal `keyset.json`, `house.json`, `draft.json` and `takeoff.csv`, and no score moves. A rule
that moves keeps its test; the test's import changes, its answer does not. No step renames a file field.

```mermaid
flowchart LR
    s1["1 Measurement<br/>House validator;<br/>lost group moves in"] --> s2["2 Take-off<br/>draft trusts the house;<br/>check_v13 split by rule"]
    s2 --> s3["3 Inventory<br/>one validator;<br/>nodes.py v12 apart"]
    s3 --> s4["4 Dictionary<br/>one hash, one enum read"]
    s4 --> s5["5 Drawings<br/>scan facts out of<br/>house8 and keyset"]
    s5 --> s6["6 Model tasks<br/>prompts out of stages;<br/>draft writer typed"]
    s6 --> s7["7 Evaluation and<br/>Review file: only<br/>after Florin's answers"]
```

| Step | What moves | Risk, and the guard |
|---|---|---|
| 1 Measurement (**done**, W1.36; this row is the plan, "as built" below the table) | `extract/measurement/validate.py`: `validate_house(ks, house, nodes, enums) -> list[Problem]`, a list of named rules: today's `check_house` rows, `blind_problems`, **`groups_missing` (the lost group) and `groups_asked` from `extract/keyed.py`**, and `house_assumed` (a house fact). `check_house` stays as a thin alias; `house8.build` records the same problems as today (the lost-group rule is run by the draft, through the house's validator, until step 2), so `house.json` is byte-equal. The storey-sum rule stays in `takeoff/quantities.py` this step (adding it to the house would change `_meta.problems`). | The draft today refuses by exit 3; it must keep doing so in this step (it calls the house validator's lost-group rule instead of its own). Guard: tech golden L3 (`tests/test_tech_golden_l3.py`), `tests/test_house8.py`, `tests/test_draft_v13.py` unchanged. |
| 2 Take-off | `check_v13` split into named rules (`validate_draft`). The draft already trusts the house (step 1 as built: `HouseIncomplete`, exit 3 and `--allow-lost` gone). Drop `key_check.groups_missing` and `lost_groups_allowed`, always empty since step 1, with their readers (P165). Older drafts (v5, v11, v12) move to a legacy folder untouched (Florin's answer 5). | Exit code 2 and the other `key_check` field names are read by `extract/rung.py` and evals: kept. Guard: replay byte-equal `draft.json` but the two dropped fields. |
| 3 Inventory | one `validate_key_set` (today `keyset.check_keyset`, `check_axes`); `nodes.check_keyset` (v12) renamed for what it does; `conflicts` gets shared quantities passed in, not a house. | Two validators with one name today: a caller may get the wrong one. Guard: `tests/test_keyset.py`, tech golden L2. |
| 4 Dictionary | one `dictionary_hash`, one `keyset_output_hash` (in their owners); `takeoff/quantities.py` imports or keeps a tested copy (the plugin needs the standard library only). | The public API is pinned (ADR 0062): its output must not change. Guard: `tests/test_public_api.py`. |
| 5 Drawings | `sheet_context`, `outlines`, `wall_runs`, `ground_report`, `schedule_tags`, `blind_sheet` from `house8.py`; `keyset_inputs`, `scan_hash` from `keyset.py`; into `extract/drawings/`. | Biggest move by lines. The house and inventory prompts read these views: a byte-equal prompt is the guard (cached answers replay only when the prompt is the same). |
| 6 Model tasks | prompt rendering out of `keyset.py`, `house8.py` into their task functions; the draft writer becomes a typed task (ADR 0064 says "later"). | A prompt that changes by one byte is a new method (method.md): rendering must be byte-equal. Guard: cache replay hits on every task. |
| 7 Evaluation, Review file | Evaluation: `evals/` split into two modules (firm lines; scoring), answer 2. Review file: the translator, P164 (W1.37). Not planned in detail yet. | none until planned |

**Step 1 as built (W1.36, 14 Dec).** Florin's answer 3 (refuse a house with problems) moved part of step 2 into
step 1: `validate_house` (`extract/measurement/validate.py`) holds every house rule, one named function each, the
lost group (`groups.py`) and the assumption chain (`assumptions.py`) with them; `house8.build` runs it and
`house8.save` refuses a failed house (`house.failed.json`, no `house.json`, `HouseRefused`, exit 2). The draft runs
no lost-group check (`HouseIncomplete`, exit 3, `--allow-lost` gone) and reports `groups_asked` from the house's
rule. `is_item_entry` moved to `extract/keyset.py` (an inventory fact; Measurement must not import Take-off). Same
output: `keyset.json`, `house.json`, `draft.json`, `takeoff.csv` byte-equal on the T-L3 and T-L3B replays (2 runs
each), the T-L2 house and the house8 fixture house (call-log order and the tmp-path house hash normalised: both
vary run to run before the change too). `key_check.groups_missing` and `lost_groups_allowed` stay, always empty
(P165).

Steps 1 and 2 pay off at once: the lost-group rule has one owner, and the draft stops re-judging the house. Steps 3
to 6 are worth doing only when that code is next changed (code guidelines: "no rewrite for its own sake").

## Open questions: Florin's answers (14 Dec)

1. **Draft to review file.** The house route ends at `takeoff.csv`; the estimator's `review.v1.json` comes only
   from the plugin loop. **Answer: later, as its own shipping item, P164 (W1.37).** Then put
   first on the ship list (14 Dec) and built in W1.42 (`extract/review_file.py`, ADR 0070); wired into `extract.route`
   in W1.50; the plugin running the route is left (P164). (P136, the inventory as the review file's first sheet, is near it.)
2. **Evaluation as one context or two?** **Answer: one package `evals/`, two modules inside:** firm lines (ideal
   sets, drawn tags) and scoring (match and score).
3. **A house with problems.** **Answer: refused, fail early.** The failed house is kept as `house.failed.json` for
   the deep dive; no `house.json` is written. So in step 1 the draft trusts `house.json` at once.
4. **Package names.** **Answer: `extract/measurement/`** (and `extract/draft/` for Take-off): imports and the
   `extract` name stay.
5. **Older routes** (whole house, drafts v5 to v12, `measures.py`, `nodes.py` inventory). **Answer: move to a legacy
   folder untouched; delete when no score row needs them.** Not part of step 1.
