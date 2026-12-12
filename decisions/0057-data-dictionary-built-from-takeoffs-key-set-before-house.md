# 0057. Data dictionary built from take-offs; job key set before the house

Date: 2026-12-12. Status: **proposed** (the design Florin agreed on 12 Dec 2026, through the coordinator: build work
paused until the design is written as diagrams workers must follow; amended the same day after a deep dive on
F-008 and F-012, every finding accepted by Florin, and again after a second deep dive, Florin's decisions
N1 to N11). No code yet; each stage is built against
[the contract](../architecture/design/dictionary/README.md). Changes ADR 0055 (proposed) and keeps ADR 0056
(proposed, on hold) with additions.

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
    scan["scan (transcribe + spec digest)"] --> ks["job key set<br/>from transcripts + specs.json only<br/>types by the ladder"]
    dic --> ks --> frz[("frozen")]
    frz --> sc{"placed firm lines on the<br/>job's nodes >= 90%?<br/>two shares"}
    sc -- yes --> house["house: only the<br/>key set's entries"] --> draft["draft: code lines,<br/>Claude words"] --> judge["node judge"] --> score
    sc -- no --> stop["fix the list"]
```

1. **Dictionary v2, bottom-up.** Built from the union of every line of the 8 work jobs (firm's and ours), then the
   second firm's 4 jobs. Claude proposes merges by meaning (NRM code > element > type > layer); code checks them.
   Our own words, NRM section numbers only; no firm text or names in git. `dictionary.v1.json` stays as released.
2. **Key levels:** NRM group > element > type > building > storey > room > layer. Type comes from the type-source
   ladder (amended after both deep dives): project code > schedule row and every axis column (doors: location AND
   fire rating; else material) > spec item > build-up title, legend entry, detail title or plan label >
   `to_confirm` with a question; each rung cites the page or spec item and the exact label; never words in
   general notes. Each entry has a locator (page, what, label). Each node says where it is measured and written
   (`measured_at`, `line_at`); at room level the storey total is the sum of its rooms. Layer only for finishes and
   build-ups. Buildings with aliases, plus `site`; storey = plan sheet; storey `roof`.
3. **Job key set before the house.** Claude reads `transcripts/` and `specs.json` only and lists what the job has,
   node by node, as `listed` (type confirmed or `to_confirm`), `question` (usual items only) or `not_on_job`. An
   unclear type never blocks measuring: the entry is listed with type `to_confirm` and a question, and the house
   measures it with sources. Code parses schedule rows from the transcripts (continuation pages, mis-headed
   tables, tags matched within a storey); Claude only assigns rows; code checks every entry is a dictionary node
   (or a `<group>.other` item entry), every take-off row is assigned once, counts equal the schedule. Then it is
   frozen; its hash covers scan, dictionary, prompt, model and change log. A later stage never adds a node: it
   writes to a change log; one versioned rebuild per run, in a new run folder, reads it.
4. **Every stage reads the key set.** The house measures only its listed entries and writes its own results
   (`measured` or `question`); the draft writes one code line per entry at `line_at`; the judge places firm lines
   once per job against all dictionary nodes of their group (a set of nodes when a line spans several; firm
   provisional sums and prelims only on `9.other` / `0.other`), then code checks them against the key set; `query(job, node)` joins the key set and the house results.
5. **Short circuit (evals).** Before measuring, the share of firm lines whose every placed node is a listed entry
   must reach 90% (rules register; a guess until measured), reported for lines with a document source (set by
   code from the scan) and for all lines; usual questions are reported apart and never count. Below it, fix
   the list by one prompt or dictionary change run on all 8 jobs, never by hand; no house, draft or judge. Usual
   items per building use enter only as questions, and no usual list counts until built from more than the work
   set. The firm's take-off tests a list, never builds one.
6. **Overfit guards.** Holdout coverage checked once, no tuning; the second firm is the second check.

### What changes in ADR 0055 (proposed, not rewritten)

| ADR 0055 | Now |
|---|---|
| key set scanned from the house (`keyset(house)`) | written by Claude from `transcripts/` and `specs.json`, checked by code, before the house |
| node sources: house id regex, map measures, element kinds | the house fills key set entries; regex sources go |
| types from fixed templates (`{t}`, `{e}`, `{f}`) | from the type-source ladder |
| levels: group > element > node > storey > layer | adds type, building, room |
| frozen on house hash, outcome `measured` inside | frozen on scan, dictionary and change-log hashes with a version; no measured outcome inside |
| firm lines tagged by word overlap (`tag_firm`) | placed by the node judge only |

ADR 0055 becomes superseded in those points when this design is built; its draft v12 stays as a rung.

### ADR 0056

Kept: the model only places, code compares, 3 votes, memo, `judge_mode`, and the candidates (every dictionary node
of the line's group; the first version of this ADR said the job's key set, dropped after the deep dive: it biased
placements and broke the memo). Added: one placement per job, shared by all drafts and the short circuit; a firm
line may sit on a set of nodes, joined like our joined lines; after deep dive 2, a node is kept when 2 of 3
votes name it, a line placed in the wrong group or none is placed again against all nodes, and firm provisional
sums go to the `other` bucket only. It stays on hold until dictionary v2 exists.

## Consequences

- Type errors are caught where they start: the schedule, code or build-up title, before any measuring.
- The house can no longer decide alone what the job has; what it misses shows as an entry with no quantity.
- One more model step (the key set) and one more check per job. The short circuit saves house, draft and judge runs
  on a list that would score low anyway.
- Open questions in the contract (outline elements first) must be answered before the house stage is built.
