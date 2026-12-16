# 0090. A parts stage between inventory and house, its state in SQLite

Date: 2026-12-16. Status: **accepted** (Florin, 16 Dec 2026; manager's brief W1.140; Florin, 16 Dec: "Okay,
let's go to SQLite"). Not built: the proof test runs first. Design: [parts](../architecture/design/parts.md). Builds on [ADR 0089](0089-code-measures-room-finishes.md)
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

Reviewed in 4 rounds (16 Dec), each a findings commit and a fix commit; blockers (blocker or high) per round:
4 -> 2 -> 0 -> 0 open after each round's fix (round 4's one high was in the test text, fixed). The reviewer after
round 4: good enough for the proof test; another round adds no value. Detail and the review ledger: the design page.

1. **A new stage, PARTS, between Inventory and House.** Each listed entry gets its parts: what (a part kind from a
   fixed list for the node, with its anchor kind), where on the drawings (an anchor: one source row of the scan with
   a natural key, one anchor per thing, so the part key (entry, anchor) is the same in every run; never a frame
   id, an assumption or a pitch; a page only for the `unknown` part), how many (a count naming the thing counted, or a question), and the source of its size. **Code writes the parts
   where it holds the list** (rooms, schedule rows, wall runs, roof edges with code-made ids); the model lists only
   the other kinds, with no numbers.
2. **The house then measures one part at a time**: one `measure` per part, value = sign x count x the sum of its
   `term` products, each term the product of its `factor` rows; a factor reads its value from one source (a pitch
   as drawn gives the slope by code) or from a plain factor of its kind in the kinds file. A count-only node (`nr`,
   `item`) has no terms. A part it cannot measure is a question, never a guess (rule 4). Code measures where it has
   the geometry (ADR 0089); the model elsewhere.
3. **The state lives in SQLite**: one file per job run (`<out>/<job>/parts/<run>/parts.sqlite`), standard library
   `sqlite3`, no server. Tables are `STRICT` and append only (`recursive_triggers` on, so INSERT OR REPLACE is refused too); values finite and under 1e6. Built as
   `parts.sqlite.tmp`, one transaction per model answer, renamed at the end, never reopened for writing. The run row
   holds the keyset, dictionary, scan and kinds hashes, the model id and the code commit; `application_id` and
   `user_version` mark the file. The database enforces what it can; the stage's validator (named rules) the rest.
   A run with any problem is refused.
4. **Old JSON states are read, never written**: the frozen `keyset.json` (hash checked) loads into `entry`; the
   dictionary into `node`; the scan into `thing` (one drawn thing, its natural key) and `source` (its values,
   printed or measured by code from the scan's vectors). The model-built frame feeds nothing: its ids change per run.
   The model cites printed sources only; anything not printed is a question.
5. **`house.json` is built from SQLite** by code: `expr`, `refs` and `basis` written from the rows. Schema
   `house-results.v1` and the public API `takeoff.quantities` (`takeoff-house-api` v1.0.0) are unchanged, so
   builders_estimate does not break.
6. **Normal forms.** Every table is at least in second normal form: one value per cell, no lists, no packed ids,
   every number its own row with its own source, every non-key column on the whole key. Third normal form is the
   default; three exceptions are named in the design with their guards (code guidelines section 6).
7. **Runs compare on (entry, anchor)**, and only when the input hashes match; the kind and asked-vs-measured show.
8. **Proof before build.** The test in the design page (F-012 and F-007; e50 by name against a hand list, with a
   set edge tolerance, and within 10% of 98; model-listed items marked apart; control: today's house run twice)
   runs first, its pass marks set now. Fail = stop.
9. **Out of scope for v1:** NRM 1's second quantity (`also`); a line that needs one gets a second entry. Nodes in
   `kg` and `t` are a question in v1; `week` is count-only or a question.

## Not moved now

Scan, inventory (`keyset.json`), the house frame, draft, judge, review file and evals stay JSON and CSV. The house's
existing validator (`validate_house`) still runs on the exported `house.json`. No migration of old runs.

## Consequences

- A part is a row: code can check every part has a measure or a question, sources exist, counts match.
- Run 1 vs run 2 is one SQL query on (entry, anchor): a missing part shows before any number is read.
- The estimator sees parts, each with its page (the `basis` text is generated from rows, not written by the model).
- New: a prompt `parts.v1.md`, a typed task `list_parts`, a store module (the only code that opens SQLite).
- Cost: one more model call group per job (lists, no arithmetic); the measure calls get smaller.
- Risk: part kinds per node are a new list to keep. Kinds are our words, never NRM text (rule 2).
- `.sqlite` files hold firm data: never in git (`.gitignore` has `*.sqlite`; the hook gap is parking P218).
