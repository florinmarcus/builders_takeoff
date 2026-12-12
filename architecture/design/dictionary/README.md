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
| [stages/README.md](stages/README.md) | the whole stage flow; what each stage reads and writes | every worker |
| [stages/1-scan.md](stages/1-scan.md) | scan (transcribe + spec digest): flow, inputs and outputs, rules, done | scan worker |
| [stages/2-keyset.md](stages/2-keyset.md) | job key set | key set worker |
| [stages/3-house.md](stages/3-house.md) | house | house worker |
| [stages/4-draft.md](stages/4-draft.md) | draft | draft worker |
| [stages/5-judge.md](stages/5-judge.md) | judge, with judge detail, one placement per job, wrong-job control, noise check | judge worker |
| [stages/6-score.md](stages/6-score.md) | score, with the 90% short circuit | score worker |

Find a topic: `python tools/where.py keyset` (also scan, house, draft, judge, score, dictionary, freeze, query).

## Decisions (Florin, 12 Dec 2026) and where each lives

1. Key levels, in this order: NRM group > element > type > building > storey > room > layer. [levels.md](levels.md).
2. Type comes from the drawing's own sources, never free words. **Changed 12 Dec after the deep dive (C2):** a type-source ladder: project code > schedule row and named column (doors: location first, then fire rating; else material) > build-up title, legend entry or detail title > question; each step cites the page and exact label. [levels.md](levels.md); [model.md](model.md) (`KeyEntry.type_source`); [stages/2-keyset.md](stages/2-keyset.md).
3. Room sits under storey; the storey total is the sum of its rooms, shown on top. [levels.md](levels.md); [query.md](query.md); [stages/3-house.md](stages/3-house.md).
4. A building level; single-building jobs have one. [levels.md](levels.md); [model.md](model.md) (`JobKeySet.buildings`).
5. Layer only for finishes and build-ups. [levels.md](levels.md); [model.md](model.md) (`Node.layer`).
6. Stage order: scan, job key set, house, draft, judge, score. [stages/README.md](stages/README.md); each file in [stages/](stages/).
7. The key set is written by Claude from the scan outputs only (`transcripts/` and `specs.json`, C1), and checked by code (every entry a node, every schedule row used, counts match the schedule; unknown is a question). [stages/2-keyset.md](stages/2-keyset.md).
8. Freeze, and a rebuild through a change log. [freeze.md](freeze.md); [stages/2-keyset.md](stages/2-keyset.md), [stages/3-house.md](stages/3-house.md).
9. The house measures only the key set's entries, with sources. [stages/3-house.md](stages/3-house.md); [life.md](life.md).
10. The draft: code writes one line per entry; Claude writes words and questions only. [stages/4-draft.md](stages/4-draft.md).
11. The judge: the model places firm lines on a node or "other" (3 votes, memo); code compares; a wrong-job control and a noise check run beside it. [stages/5-judge.md](stages/5-judge.md).
12. The dictionary is built bottom-up from the 8 work jobs (firm's and ours), then the second firm's 4 jobs, deduped by meaning (Claude proposes, code checks); our words, NRM section numbers only. [build.md](build.md).
13. Holdout coverage checked once, coverage only, no tuning; the second firm is the second check. [build.md](build.md), "Overfit guards".
14. Short circuit: below 90% of firm lines on the job's nodes, stop and fix the list; the firm's take-off only tests a list. **Changed 12 Dec after the deep dive (C3, C4):** both shares reported (lines with a document source; all lines); "fix the list" is one prompt or dictionary change run on all 8 jobs, never a hand edit; usual items enter only as questions; firm lines placed once per job against all dictionary nodes of their group; 90% stays a guess until measured. [stages/6-score.md](stages/6-score.md), [stages/5-judge.md](stages/5-judge.md); rules register row.
15. Later, not now: the key set as the review file's first sheet, for the estimator to tick. Parking lot P136.

## Deep dive, 12 Dec 2026 (`~/bt-ideal/handover/deep-dive-design.md`, laptop): every finding, accepted by Florin

| Finding | What changed | File | Done |
|---|---|---|---|
| C1 key set inputs | reads `transcripts/` + `specs.json` | [stages/1-scan.md](stages/1-scan.md), [stages/2-keyset.md](stages/2-keyset.md) | fixed |
| C2 type rule | type-source ladder, label checked on the page; decision 2 changed | [levels.md](levels.md), [stages/2-keyset.md](stages/2-keyset.md) | fixed |
| C3 90% bar | usual entries as questions; two shares; fix = one change on all 8 jobs; 90% a guess; decision 14 changed | [build.md](build.md), [stages/2-keyset.md](stages/2-keyset.md), [stages/6-score.md](stages/6-score.md), [rules register](../rules-register.md) | fixed |
| C4 judge candidates | all dictionary nodes of the group, once per job; code checks our key set | [stages/5-judge.md](stages/5-judge.md), [stages/6-score.md](stages/6-score.md), [migration.md](migration.md) | fixed |
| M1 outcome in a frozen file | key set: listed / question / not_on_job; house: measured / question; `query` joins | [life.md](life.md), [model.md](model.md), [query.md](query.md), [freeze.md](freeze.md) | fixed |
| M2 rebuild loop | change log a named input; version + 1 with its hash; one rebuild per run | [freeze.md](freeze.md), [stages/2-keyset.md](stages/2-keyset.md) | fixed |
| M3 schedules | kinds enum; later revision wins; tags normalised; plan tags counted by the house; house count off = question | [stages/2-keyset.md](stages/2-keyset.md), [stages/3-house.md](stages/3-house.md), [levels.md](levels.md) | fixed |
| M4 one node per firm line | a firm line may carry a set of nodes; code joins them | [model.md](model.md), [stages/5-judge.md](stages/5-judge.md) | fixed |
| M5 building and storey | building aliases; storey = plan sheet, level as a note; `site` building | [levels.md](levels.md), [model.md](model.md), [stages/2-keyset.md](stages/2-keyset.md) | fixed |
| M6 room level | `measured_at`, `line_at` per node; room id rule; storey `roof`; doors room optional | [levels.md](levels.md), [model.md](model.md), [stages/3-house.md](stages/3-house.md) | fixed (Q1 still open) |
| M7 `other` entries | allowed, `question` or listed `item`; flags option, provisional; item lines | [model.md](model.md), [stages/4-draft.md](stages/4-draft.md), [levels.md](levels.md) | fixed |
| m1 single type code | `type_codes[]`; `used_by` links rows | [model.md](model.md) | fixed |
| m2 merge check cannot run | moved to the first key sets | [build.md](build.md) | fixed |
| m3 holdout bar | written before the check; result to Florin, no change | [build.md](build.md), [open-questions.md](open-questions.md) (value: Q11) | fixed |
| m4 firm text | key set and change log are firm files; text-leak check on `what` | [freeze.md](freeze.md), [build.md](build.md), [stages/2-keyset.md](stages/2-keyset.md) | fixed |
| m5 draft split owner | `line_at` | [stages/4-draft.md](stages/4-draft.md) | fixed |
| m6 flow map row | checked: a file row beats a folder row (`gates.docs_for`) | [migration.md](migration.md) | fixed (no change needed) |
| m7 no self-check | this table | README | fixed |
