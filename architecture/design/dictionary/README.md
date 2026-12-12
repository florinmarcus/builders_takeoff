# Data dictionary and job key set: the contract (W1.34, ADR 0057)

Status: **design, agreed by Florin on 12 Dec 2026 (through the coordinator). No code yet.** Every worker session
that builds a stage of the house route follows these pages. A stage that needs to break a rule here stops and asks;
it does not build around it. [Open questions](open-questions.md) are not decided: do not guess them.

Why: most quantity errors come from merged element types (door types, facings) and from whole-plan elements built
from room areas, not from misreading drawings (house-depth note, 12 Dec). The node judge beat the old route
(E42: lost 19, won 113, p < 0.0001), but most firm lines fell on "other" (F-011: 208 of 553 on a node): the
dictionary was about 30 nodes against hundreds of real items. And stages kept being built without one shared
contract. So: build the dictionary from real take-offs, decide WHAT a job has before anything is measured, and
make every stage read that one list.

## Files

| File | Holds | Who reads it |
|---|---|---|
| [model.md](model.md) | the data model diagram; rules for pointing at a node | every worker |
| [levels.md](levels.md) | key levels in order; fixed enums | every worker |
| [life.md](life.md) | node life: candidate to measured, question, not on job | key set, house, draft workers |
| [build.md](build.md) | the dictionary built bottom-up, dedupe, overfit guards | dictionary worker |
| [freeze.md](freeze.md) | freeze rule, change log, rebuild | key set, house, draft workers |
| [query.md](query.md) | `query(job, node)` at any stage | every stage, scorers |
| [migration.md](migration.md) | what stays, changes or goes in today's code; gaps today | every worker before touching code |
| [open-questions.md](open-questions.md) | questions not decided | Florin, coordinator; every worker |
| [stages/1-scan.md](stages/1-scan.md) | scan (transcribe): flow, inputs and outputs, rules, done | scan worker |
| [stages/2-keyset.md](stages/2-keyset.md) | job key set | key set worker |
| [stages/3-house.md](stages/3-house.md) | house | house worker |
| [stages/4-draft.md](stages/4-draft.md) | draft | draft worker |
| [stages/5-judge.md](stages/5-judge.md) | judge, with judge detail, wrong-job control, noise check | judge worker |
| [stages/6-score.md](stages/6-score.md) | score, with the 90% short circuit | score worker |

Find a topic: `python tools/where.py keyset` (also scan, house, draft, judge, score, dictionary, freeze, query).

## Decisions (Florin, 12 Dec 2026) and where each lives

1. Key levels, in this order: NRM group > element > type > building > storey > room > layer. [levels.md](levels.md).
2. Type comes from the drawing's schedules and codes, never free words. [levels.md](levels.md); [model.md](model.md) (`KeyEntry.type_source`); [stages/2-keyset.md](stages/2-keyset.md).
3. Room sits under storey; the storey total is the sum of its rooms, shown on top. [levels.md](levels.md); [query.md](query.md); [stages/3-house.md](stages/3-house.md).
4. A building level; single-building jobs have one. [levels.md](levels.md); [model.md](model.md) (`JobKeySet.buildings`).
5. Layer only for finishes and build-ups. [levels.md](levels.md); [model.md](model.md) (`Node.layer`).
6. Stage order: scan, job key set, house, draft, judge, score. "Stage flow" below; each file in [stages/](stages/).
7. The key set is written by Claude from the scan texts only, and checked by code (every entry a node, every schedule row used, counts match the schedule; unknown is a question). [stages/2-keyset.md](stages/2-keyset.md).
8. Freeze, and a rebuild through a change log. [freeze.md](freeze.md); [stages/2-keyset.md](stages/2-keyset.md), [stages/3-house.md](stages/3-house.md).
9. The house measures only the key set's entries, with sources. [stages/3-house.md](stages/3-house.md); [life.md](life.md).
10. The draft: code writes one line per entry; Claude writes words and questions only. [stages/4-draft.md](stages/4-draft.md).
11. The judge: the model places firm lines on a node or "other" (3 votes, memo); code compares; a wrong-job control and a noise check run beside it. [stages/5-judge.md](stages/5-judge.md).
12. The dictionary is built bottom-up from the 8 work jobs (firm's and ours), then the second firm's 4 jobs, deduped by meaning (Claude proposes, code checks); our words, NRM section numbers only. [build.md](build.md).
13. Holdout coverage checked once, coverage only, no tuning; the second firm is the second check. [build.md](build.md), "Overfit guards".
14. Short circuit: below 90% of firm lines on the job's nodes, stop and fix the list; the firm's take-off only tests a list. [stages/6-score.md](stages/6-score.md); rules register row.
15. Later, not now: the key set as the review file's first sheet, for the estimator to tick. "Later, not now" below; parking lot P136.

## Stage flow

```mermaid
flowchart TD
    pdf[("drawings, PDF")] --> scan
    scan["1 scan = transcribe (unchanged)<br/>Claude reads each page,<br/>one text per page"] --> st[("transcripts/&lt;ref&gt;.md")]
    st --> ks["2 job key set<br/>Claude reads the scan texts ONLY<br/>lists WHAT the job has, node by node<br/>types from schedules and codes"]
    dic[("dictionary.v2.json")] --> ks
    ks --> kc{"code checks<br/>every entry is a node<br/>every schedule row used<br/>counts = schedule"}
    kc -- fail --> ks
    kc -- unknown --> q[("questions")]
    kc -- pass --> frz[("keyset.json<br/>FROZEN")]
    frz --> sc{"short circuit (evals only)<br/>firm lines on the job's nodes<br/>at least 90%?"}
    sc -- no --> fix["stop: fix the list<br/>no house, draft or judge"]
    sc -- "yes, or no firm take-off" --> house
    frz --> house["3 house<br/>measures ONLY the key set's entries<br/>with sources"]
    house --> draft["4 draft<br/>code: one line per entry<br/>Claude: words and questions only"]
    draft --> judge["5 judge"] --> score[("6 score<br/>ledger")]
    house -. "a node not in the list" .-> cl[("change log")]
    draft -. "a node not in the list" .-> cl
    cl -. "rebuild key set, logged" .-> ks
```

What each stage reads from the key set and writes:

| Stage | Reads from the key set | Writes |
|---|---|---|
| 1 scan | nothing (it comes first) | one text per page, as transcribe does today |
| 2 job key set | the dictionary; the scan texts | `keyset.json`: entries (node, type code, buildings, storeys, rooms, expected count), schedule rows, questions; then frozen |
| 3 house | every entry | one or more house quantities per entry (building, storey, room, layer), each with sources; an entry it cannot measure becomes a question; a thing it finds that no entry holds goes to the change log |
| 4 draft | every entry and its house quantities | one code line per entry (and per storey or room when the entry is split); Claude adds words and questions only |
| 5 judge | the job's entries (the nodes the firm lines can fall on) | node placements of firm lines (laptop), groups, verdicts |
| 6 score | nothing new | ledger rows |

## Later, not now

- The key set as the first sheet of the review file, for the estimator to tick (parking lot P136).
