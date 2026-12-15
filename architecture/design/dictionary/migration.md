# Migration: what stays, changes or goes

> Where am I: [map](../../README.md) → [method](../method.md) → [dictionary contract](README.md) → **this page**.

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.

| Today | Stays | Changes | Goes |
|---|---|---|---|
| `method/dictionary.v1.json` | the file, as released (v12 runs keep using it); enums | a new `dictionary.v2.json`: built bottom-up ([build.md](build.md)), adds type lists per element, usual lists per building use, `measured_at` / `line_at` per node, building and room levels, the enums of [levels.md](levels.md) (inventory and house outcomes, schedule kinds, storey `roof`, unit `item`) | the house-id regex `source` patterns, in v2 (the house writes node ids itself) |
| `extract/nodes.py` | `nodes()`, `other_node()`, `freeze()` idea (hashes), `query()` idea, `check_keyset()` idea | `keyset()` becomes the check of an inventory Claude writes from `transcripts/` and `specs.json` (not a scan of the house); `freeze()` keys on scan, dictionary and change-log hashes with a version (one rebuild per run); `query(job, node)` joins inventory + house results + house quantities + draft, sums up from `measured_at` | building the inventory from the house (`keyset(house)`); `tag_firm()` by word overlap (diagnosis only; the judge places firm lines) |
| `extract/keys.py` | fixed enums read from the dictionary; `problems(line)` | reads v2; the key gains type, building, room | the `{t}`, `{f}`, `{e}` free templates as the type (type now comes from the type-source ladder) |
| `extract/keyed.py` | `join_lines`, `house_line` refusals, `check_ks` (line off a node, instance unused or twice) | `ks_lines` writes one line per measured entry at the node's `line_at`, and one item line per `other` entry; `check_ks` reads inventory v2 and house results | `code_lines` per map measure (v11), once the house fills entries |
| `evals/judge_node.py` | place-only model step, 3 votes, memo, code compares, `judge_mode`; candidates = all dictionary nodes of the group (as today, C4) | a firm line may return a set of nodes (joined like our joined lines); one placement per job, shared by all drafts and the short circuit; then code checks the node against our inventory | - |
| `extract/transcribe.py`, `extract/specs.py` | as they are (the scan) | - | - |
| (new) `schedule_rows` | - | code reads schedule rows from the transcripts ([stages/2-schedules.md](stages/2-schedules.md)) | - |
| `extract/measures.py`, house vocab v3 | until the new house stage is built | the house fills inventory entries, not vocabulary ids | (later) the fixed vocabulary, once the house writes entries |
| `method/qty-map.v5.json` | as released (v11, v12 runs use it) | its measures become the "how to add" of nodes with a measure source in dictionary v2 (faces, split, layer kept) | (later) as a separate source of node ids |
| `qty-map` v6 | - | **not built** on this branch: proposed in the house-depth note (wall board = dry + wet gross less openings, tiling an extra layer). If built, it is a dictionary v2 layer rule (board and tile two layers of one wall node), not a new map | - |
| house prompt (`extract/prompts/house.v7.md`) | as released | a new version (`house.v8.md`) gets the frozen inventory's listed entries as its only list of what to measure, measures at each node's `measured_at`, writes building, storey, room per quantity and its own result file, counts plan tags with no schedule row; whole-plan elements per [open question 1](open-questions.md) | the vocabulary list `{VOCAB:v3}` as the list of what to measure |

Gaps today, named:

1. **The inventory is built after the house** (`keyset(house)`), from house ids by regex. It must come first, from
   the scan texts.
2. **Types come from free words and fixed templates** (`int_wall_{t}` list, door kinds by regex), not from the
   drawing's schedules: door types merged (F-008 rows 1, 3, 5), facings split by girth.
3. **No building or room level.** Whole-plan elements were built from room areas (F-008 2.2.1, F-011 attic floor).
4. **The dictionary is about 30 nodes**; firm lines mostly land on "other" (F-011 208 of 553 on a node).
5. **No schedule check**: nothing ties door and window counts to the schedule rows.
6. **No change log**: a frozen inventory can only be removed by hand.
7. **No short circuit**: house, draft and judge run on a list nobody tested.

Flow map (m6): `evals/judge_node.py` maps to [stages/5-judge.md](stages/5-judge.md) while `evals/` maps to
evals.md. The sync gate takes the most specific row (`tools/gates.py` `docs_for`: a file row beats a folder row),
so a change to `judge_node.py` needs the stage file. No change needed.
