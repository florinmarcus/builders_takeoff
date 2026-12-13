# 0053. The counting mode is recorded with every score, and the ledger carries the target

Date: 2026-12-12. Status: **proposed** (W1.34, scorer fix step 2a; coordinator brief after the principal review of
12 Dec). Builds on ADR 0030 (ledger), ADR 0033 and 0036 (compare), ADR 0052 (count once behind a flag).

## Context

The principal review found that one draft could show 119 or 139 lines right (F-011 v7-1) depending on which command
ran last: `judge_flow` writes plain sums, `qty_compare rescore --once` overwrites the same file in place, and nothing
in the file says which. `money_right`, `scorecard` and `qty_compare compare` read whatever is saved. The ledger
(`scores.csv`, Florin's page "Take-off scores") holds judge v2 coverage only; quantity right and money right, the
60/60 target, were in no ledger.

## Decision

```mermaid
flowchart LR
    jf["judge_flow (plain)"] --> f[("judge-flow.json score<br/>count_mode, count_rules,<br/>tags_rules")]
    rs["qty_compare rescore [--once]"] --> f
    f --> lf{"load_flow(mode)<br/>refuses: none, other mode,<br/>other rule hashes"}
    lf --> mr["money_right, scorecard,<br/>money_weights, compare"]
    mr --> led[("scores.csv quantity rows<br/>qty_right, money_right,<br/>count_mode, hashes")]
```

1. Every score in `judge-flow.json` carries `count_mode` (`plain` or `once`); in once mode also `count_rules` (hash of
   the counting rule as written in `evals/count_once.py`) and `tags_rules` (the job's `area-tags.json` rules hash).
2. Every reader of saved groups goes through `judge_flow.load_flow`, which refuses a file with no mode recorded,
   with another mode than asked, or, in once mode and given the golden folder, with other rule hashes than today's.
   `qty_compare compare` refuses a side that mixes modes or rule hashes (`--mode-a`, `--mode-b` name what each side
   must be) and reports both sides' mode and hashes; the two sides may differ, as a before/after must. Old files are stamped by
   rescoring them (`qty_compare rescore`, no model).
3. `scores.csv` gains `qty_lines`, `qty_right`, `money_right`, `count_mode`, `count_rules`, `tags_rules`. Quantity
   rows (`python -m evals.ledger add-qty`) have no coverage columns and are shown apart, per mode. An older header is
   rewritten in place (old rows keep their values).

## Consequences

- Plain and once scores can no longer pass for each other; a change to the counting or tag rules makes old once
  scores refuse until rescored.
- The ledger now holds the 60/60 target, filled for 12 Dec (E36): sm drafts plain 30% / 27%, once 32% / 28%.
- Files written before this record no mode and must be rescored before money_right, scorecard or compare read them.
