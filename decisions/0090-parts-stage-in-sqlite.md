# 0090. A parts stage between inventory and house, its state in SQLite

Date: 2026-12-16. Status: **proposed** (manager's brief W1.140; Florin, 16 Dec: "Okay, let's go to SQLite").
Not built. Design: [parts](../architecture/design/parts.md). Builds on [ADR 0089](0089-code-measures-room-finishes.md)
(code measures room finishes), [ADR 0067](0067-code-guidelines-and-early-validation.md) (one validator per state),
[ADR 0068](0068-domain-driven-design.md) (domain model), [ADR 0062](0062-public-house-quantities-api.md) (house API).
Evidence: S3 `takeoff/bt-cloud/runs-w1135/` (houses F-012 r1, r2; CODE-MEASURE, CODE-MEASURE-2, ROOM-LIST).

## Context

The inventory says *what* to measure: one entry (id, node, type, page, building, storey, unit). The house returns
*one* quantity per entry: a long `expr` sum, one flat `refs` list, and a free-text `basis` that names the parts.
Florin: "too much of a jump between the state of inventory and house".

F-012, entry e50 (`roof_cover.flashing_m`), answer 98 m:

| | Parts (from `expr`; kinds in our words) | Value |
|---|---|---|
| run 1 | valley 3.25, cheek step 11.96, junction 18.44, apron to wall 33.89, upstand 21.00 | 88.5 m |
| run 2 | upstand 21.00, cheek step 10.29, dormer apron 2.00, apron to wall 18.44, valley 3.26; main valleys asked | 55.0 m |

The 33.89 m apron is in run 1 only. The same 18.44 m face is a "junction" in run 1 and an "apron" in run 2, and
it is frame `FR31` in run 1 but `FR27` in run 2. No part is a stored state, so no code can check a part, and two
runs cannot be compared part by part. The same holds for room finishes: noise on 8 of 22 F-012 finish lines
(CODE-MEASURE).

## Decision (proposed)

1. **A new stage, PARTS, between Inventory and House.** For each listed entry the model lists its parts: what (a
   part kind from a fixed list for the node), where on the drawings (an anchor: one source row of the drawings, never a frame face), how
   many (a count, or a question), and the source of its size. **No numbers measured.** Code checks the list.
2. **The house then measures one part at a time**: one `measure` row per part (value, unit, measured by `model`
   or `code`), its value the product of its `factor` rows: one row per number, each with its own source. Code measures where it has the geometry (ADR 0089); the model elsewhere.
   A part it cannot measure is a question, never a guess (rule 4). An entry has 1..* parts; a part has exactly one
   measure or one question; a measure has 1..* factors (database diagram: the design page).
3. **The state lives in SQLite**: one file per job run (`<out>/<job>/parts/<run>/parts.sqlite`), standard library
   `sqlite3`, no server. The database enforces what it can (foreign keys, NOT NULL, CHECK, triggers); the stage's
   validator (named queries) enforces the rest. A run with any problem is refused.
4. **Old JSON states are read, never written**: the frozen `keyset.json` (hash checked) loads into `entry`; the scan's
   pages and schedule rows and the house frame load into `source`.
5. **`house.json` is built from SQLite** by code: one quantity per entry and level, `expr` = the parts' factors, `refs`
   = their sources, `basis` written by code from the parts. Schema `house-results.v1` and the
   public API `takeoff.quantities` (`takeoff-house-api` v1.0.0) are unchanged, so builders_estimate does not break.
6. **Normal forms.** Every table is at least in second normal form: one value per cell, no lists, no packed ids
   (`P349:d12` is split into page and item on load), every number its own row with its own source, every non-key
   column on the whole key. Third normal form is the default; the one exception (`measure.value`, a product SQLite
   cannot aggregate) is named in the design with its guard (code guidelines section 6).
7. **Proof before build.** The cheap test in the design page runs first, with its pass mark set now. Fail = stop.

## Not moved now

Scan, inventory (`keyset.json`), the house frame, draft, judge, review file and evals stay JSON and CSV. The house's
existing validator (`validate_house`) still runs on the exported `house.json`. No migration of old runs.

## Consequences

- A part is a row: code can check every part has a measure or a question, sources exist, counts match.
- Run 1 vs run 2 is one SQL query on (entry, part kind, anchor): a missing part shows before any number is read.
- The estimator sees parts, each with its page (the `basis` text is generated from rows, not written by the model).
- New: a prompt `parts.v1.md`, a typed task `list_parts`, a store module (the only code that opens SQLite).
- Cost: one more model call group per job (lists, no arithmetic); the measure calls get smaller.
- Risk: part kinds per node are a new list to keep. Kinds are our words, never NRM text (rule 2).
- `.sqlite` files hold firm data: never in git (`.gitignore` has `*.sqlite`; the hook gap is parking P218).
