# 0057. Data dictionary built from take-offs; job key set before the house

Date: 2026-12-12. Status: **accepted as the design** (Florin, 12 Dec 2026, through the coordinator: build work
paused until the design is written as diagrams workers must follow). No code yet; each stage is built against
[the contract](../architecture/design/dictionary/README.md). Changes ADR 0055 (proposed) and keeps ADR 0056
(proposed, on hold) with one change.

## Context

- Most quantity errors come from merged element types (door types, facings) and whole-plan elements built from
  room areas, not from misreading drawings (house-depth note, 12 Dec: wrong element type 27.2 money points of the
  top 30 groups; storey or room missed 14.9).
- The node judge beat the old route (E42: lost 19, won 113 by line, p < 0.0001), but most firm lines land on
  "other" (F-011: 208 of 553 on a node). The v1 dictionary has about 30 nodes against hundreds of real items.
- ADR 0055 builds the job key set from the house, after it is measured, by regex on house ids. So the house decides
  what the job has, and the key set cannot catch what the house missed.
- Stages kept being built without one shared contract.

## Decision

```mermaid
flowchart LR
    lines[("8 work jobs + second firm<br/>every line, laptop")] --> dic[("dictionary.v2<br/>bottom-up, our words,<br/>NRM section numbers")]
    scan["scan (transcribe)"] --> ks["job key set<br/>from scan texts only<br/>types from schedules and codes"]
    dic --> ks --> frz[("frozen")]
    frz --> sc{"firm lines on the<br/>job's nodes >= 90%?"}
    sc -- yes --> house["house: only the<br/>key set's entries"] --> draft["draft: code lines,<br/>Claude words"] --> judge["node judge"] --> score
    sc -- no --> stop["fix the list"]
```

1. **Dictionary v2, bottom-up.** Built from the union of every line of the 8 work jobs (firm's and ours), then the
   second firm's 4 jobs. Claude proposes merges by meaning (NRM code > element > type > layer); code checks them.
   Our own words, NRM section numbers only; no firm text or names in git. `dictionary.v1.json` stays as released.
2. **Key levels:** NRM group > element > type > building > storey > room > layer. Type comes from the drawing's
   schedules and codes, never free words. The storey total is the sum of its rooms. Layer only for finishes and
   build-ups. One building at least.
3. **Job key set before the house.** Claude reads the scan texts only and lists what the job has, node by node.
   Code checks: every entry is a dictionary node, every schedule row is used once, counts equal the schedule;
   unknown is a question. Then it is frozen. A later stage never adds a node: it writes to a change log and the
   key set is rebuilt and logged.
4. **Every stage reads the key set.** The house measures only its entries; the draft writes one code line per entry;
   the judge's candidates are the job's entries; `query(job, node)` gives quantity and sources at any stage.
5. **Short circuit (evals).** Before measuring, the share of firm lines on the job's nodes must reach 90% (rules
   register). Below it, fix the list; no house, draft or judge. The firm's take-off tests a list, never builds one.
6. **Overfit guards.** Holdout coverage checked once, no tuning; the second firm is the second check.

### What changes in ADR 0055 (proposed, not rewritten)

| ADR 0055 | Now |
|---|---|
| key set scanned from the house (`keyset(house)`) | written by Claude from the scan texts, checked by code, before the house |
| node sources: house id regex, map measures, element kinds | the house fills key set entries; regex sources go |
| types from fixed templates (`{t}`, `{e}`, `{f}`) | from schedules and codes on the drawings |
| levels: group > element > node > storey > layer | adds type, building, room |
| frozen on house hash | frozen on scan + dictionary hash, with a change log |
| firm lines tagged by word overlap (`tag_firm`) | placed by the node judge only |

ADR 0055 becomes superseded in those points when this design is built; its draft v12 stays as a rung.

### ADR 0056

Kept: the model only places, code compares, 3 votes, memo, `judge_mode`. Changed: a line's candidates are the job's
key set entries in its group, not every node of the group. It stays on hold until dictionary v2 exists.

## Consequences

- Type errors are caught where they start: the schedule, before any measuring.
- The house can no longer decide alone what the job has; what it misses shows as an entry with no quantity.
- One more model step (the key set) and one more check per job. The short circuit saves house, draft and judge runs
  on a list that would score low anyway.
- Ten open questions in the contract (whole-plan elements vs sum of rooms first) must be answered before the
  house stage is built.
