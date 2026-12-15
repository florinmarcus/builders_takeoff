# Data dictionary and job inventory: the contract (W1.34, ADR 0057)

> Where am I: [map](../../README.md) → [method](../method.md) → **dictionary contract**.

Status: **design, agreed by Florin on 12 Dec 2026 (through the coordinator). Dictionary v2 built 13 Dec (E44, [build.md](build.md)); stages 2 to 6 not built yet.** Every worker session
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
| [life.md](life.md) | node life: listed (type confirmed or to confirm), question, not on job; measured | inventory, house, draft workers |
| [build.md](build.md) | the dictionary built bottom-up, dedupe, overfit guards | dictionary worker |
| [freeze.md](freeze.md) | freeze rule, change log, rebuild | inventory, house, draft workers |
| [query.md](query.md) | `query(job, node)` at any stage | every stage, scorers |
| [migration.md](migration.md) | what stays, changes or goes in today's code; gaps today | every worker before touching code |
| [open-questions.md](open-questions.md) | questions not decided | Florin, coordinator; every worker |
| [reviews.md](reviews.md) | deep dive 1: every finding, file, done | coordinator, reviewers |
| [stages/README.md](stages/README.md) | the whole stage flow; what each stage reads and writes | every worker |
| [stages/1-scan.md](stages/1-scan.md) | scan (transcribe + spec digest): flow, inputs and outputs, rules, done | scan worker |
| [stages/2-keyset.md](stages/2-keyset.md) | job inventory | inventory worker |
| [stages/2-keyset-schema.md](stages/2-keyset-schema.md) | the exact `keyset.json`, run folder, call, rules | inventory worker |
| [stages/2-schedules.md](stages/2-schedules.md) | schedule rows and tags, read by code | inventory worker |
| [stages/3-house.md](stages/3-house.md) | house | house worker |
| [stages/4-draft.md](stages/4-draft.md) | draft | draft worker |
| [stages/5-judge.md](stages/5-judge.md) | judge, with judge detail, one placement per job, wrong-job control, noise check | judge worker |
| [stages/5-judge-compare.md](stages/5-judge-compare.md) | firm tagging, provisional lines, votes on sets, compare rules, exactly | judge worker |
| [stages/6-score.md](stages/6-score.md) | score, with the 90% short circuit | score worker |

Find a topic: `python tools/where.py keyset` (also scan, house, draft, judge, score, dictionary, freeze, query).

## Decisions (Florin, 12 Dec 2026) and where each lives

1. Key levels, in this order: NRM group > element > type > building > storey > room > layer. [levels.md](levels.md).
2. Type comes from the job's own documents, never free words. **Changed 12 Dec after deep dives 1 and 2 (C2, N3, N4):** a type-source ladder: project code > schedule row and every axis column (doors: location AND fire rating; else material) > spec item > build-up title, legend entry, detail title or plan label > `to_confirm`; each step cites the page or spec item and the exact label; a label only in notes fails. [levels.md](levels.md); [model.md](model.md) (`KeyEntry.type_source`); [stages/2-keyset.md](stages/2-keyset.md).
3. Room sits under storey; the storey total is the sum of its rooms, shown on top. [levels.md](levels.md); [query.md](query.md); [stages/3-house.md](stages/3-house.md).
4. A building level; single-building jobs have one. [levels.md](levels.md); [model.md](model.md) (`JobKeySet.buildings`).
5. Layer only for finishes and build-ups. [levels.md](levels.md); [model.md](model.md) (`Node.layer`).
6. Stage order: scan, job inventory, house, draft, judge, score. [stages/README.md](stages/README.md); each file in [stages/](stages/).
7. The inventory is written by Claude from the scan outputs only (`transcripts/` and `specs.json`, C1; schedule rows built by code, Claude only assigns them, N2), and checked by code (every entry a node, every schedule row used, counts match the schedule; unknown is a question). [stages/2-keyset.md](stages/2-keyset.md).
8. Freeze, and a rebuild through a change log. [freeze.md](freeze.md); [stages/2-keyset.md](stages/2-keyset.md), [stages/3-house.md](stages/3-house.md).
9. The house measures only the inventory's entries, with sources. [stages/3-house.md](stages/3-house.md); [life.md](life.md).
10. The draft: code writes one line per entry; Claude writes words and questions only. [stages/4-draft.md](stages/4-draft.md).
11. The judge: the model places firm lines on a node or "other" (3 votes, memo); code compares; a wrong-job control and a noise check run beside it. [stages/5-judge.md](stages/5-judge.md).
12. The dictionary is built bottom-up from the 8 work jobs (firm's and ours), then the second firm's 4 jobs, deduped by meaning (Claude proposes, code checks); our words, NRM section numbers only. [build.md](build.md).
13. Holdout coverage checked once, coverage only, no tuning; the second firm is the second check. [build.md](build.md), "Overfit guards".
14. Short circuit: below 90% of firm lines on the job's nodes, stop and fix the list; the firm's take-off only tests a list. **Changed 12 Dec after the deep dive (C3, C4):** both shares reported (lines with a document source; all lines); "fix the list" is one prompt or dictionary change run on all 8 jobs, never a hand edit; usual items enter only as questions; firm lines placed once per job against all dictionary nodes of their group; 90% stays a guess until measured. **Changed again after deep dive 2 (N5):** only firm lines whose every placed node is a listed entry (type confirmed or to confirm) count; usual questions are reported apart and never count; `other` placements are off the list; code sets the document-source mark from the scan. [stages/6-score.md](stages/6-score.md), [stages/5-judge.md](stages/5-judge.md); rules register row.
15. Later, not now: the inventory as the review file's first sheet, for the estimator to tick. Parking lot P136.

Taken 12 Dec after deep dive 2:

16. N1: an unclear type never blocks measuring: listed, type `to_confirm`, a question; the house measures it with sources. [life.md](life.md), [stages/2-keyset.md](stages/2-keyset.md), [stages/3-house.md](stages/3-house.md).
17. N2: code parses schedule rows from the transcripts (continuation pages, mis-headed tables); Claude only assigns rows; an unassigned row fails. [stages/2-schedules.md](stages/2-schedules.md).
18. N3: doors split by location AND fire rating (type axes). [levels.md](levels.md), [build.md](build.md).
19. N4: spec items and plan labels are type sources. [levels.md](levels.md), [stages/2-keyset-schema.md](stages/2-keyset-schema.md).
20. N6: usual lists stay a proposal; none counts toward any bar until built from more than the work set. [build.md](build.md), open question 12.
21. N7: the inventory's hash includes prompt and dictionary versions; a new version means a new inventory; a run is one folder. [freeze.md](freeze.md).
22. N8: tags match within a storey, floor prefix stripped (`W-05` on a first-floor plan = `1W 05`). [stages/2-schedules.md](stages/2-schedules.md).
23. N9: firm provisional sums and prelims are placed only on `9.other` (or a `9.x.other`), never on a measured node. [stages/5-judge-compare.md](stages/5-judge-compare.md).

## Deep dive 2, 12 Dec 2026 (`~/bt-ideal/handover/deep-dive-design-2.md`, laptop): every finding

Deep dive 1's table: [reviews.md](reviews.md). Partly-fixed items from deep dive 1 are closed by the N rows below.

| Finding | What changed | File | Done |
|---|---|---|---|
| N1 a question blocks measuring | listed + type `to_confirm` + question; the house measures it | life, levels, stages/2-keyset, stages/2-keyset-schema, stages/3-house | fixed |
| N2 schedule rows written by Claude | code builds rows (both table forms, continuation pages, mis-headed tables); Claude assigns only | stages/2-schedules, stages/2-keyset, model | fixed |
| N3 rung 2 takes one column | type axes; doors location AND fire; `check_axes` | levels, build, stages/2-keyset | fixed |
| N4 spec items, plan labels, locator | rungs `spec_item`, `plan_label`; page text defined; notes-only fails; locator per entry | levels, stages/2-keyset, stages/2-keyset-schema | fixed |
| N5 short-circuit edges | on the list = every placed node listed; usual apart; `other` off; document-source mark by code from the scan | stages/6-score, build (`sources_map`), rules register | fixed |
| N6 usual lists | stay a proposal (Q12); count toward no bar; `uses[]` per building, cited | build, stages/2-keyset, stages/2-keyset-schema, open-questions | fixed |
| N7 freeze blocks the fix path | prompt hash, model, output hash; run = one folder; new version = new folder | freeze, stages/2-keyset-schema | fixed |
| N8 floor prefix | match within a storey, prefix stripped | stages/2-schedules, stages/3-house | fixed |
| N9 firm tagging, provisional | tag step named; provisional and prelims to their bucket; wrong or no group re-placed against all nodes; `other` group rule | stages/5-judge, stages/5-judge-compare, stages/2-keyset-schema | fixed |
| N10 m1 vs merge check | axis rule, `check_axes` named | build, stages/2-keyset | fixed |
| N11 files that disagree | "every measured quantity in one line"; Q10 closed (ADR says on hold); score reads the inventory; noise = firm lines placed twice; control bar; storey `all` and `site`; `not_on_job` rule; unit `week`; faces and kinds listed; revision fallback | stages/4-draft, open-questions, stages/6-score, stages/5-judge, levels, stages/2-schedules | fixed |
| C1 partly | spec items have page text and a rung | levels | fixed |
| C2 partly | axes, spec and plan rungs, notes rule | levels | fixed |
| C3 partly | N5, N6 | stages/6-score, build | fixed |
| M2 partly | run defined, versions in hashes | freeze | fixed |
| M3 partly | code rows, prefix rule, pages joined, count per row | stages/2-schedules | fixed |
| M4 partly | set votes (2 of 3), cross-group by re-placing | stages/5-judge-compare | fixed |
| M5 gaps | storey of `site` and `all` | levels | fixed |
| M7 partly | unit `week`; `other` group rule; spec kinds mapped | stages/2-keyset-schema, levels | fixed |
| m1, m2 partly | N10 | build | fixed |
| m3 partly | bar written before; value is Q11 | build, open-questions | fixed (Q11 open) |
| m4 partly | `check_text_leak` named with a test | build | fixed |
| Context check, stage 2 (15 points) | exact file, run folder, call, column names, location class, storey, notes rule, `not_on_job`, spec kinds | stages/2-keyset-schema, stages/2-schedules, levels | fixed; point 15 (dictionary v2 first) is Q13 |
| Context check, stage 5 (13 points) | tag files, provisional, wrong and no group, set votes, memo key, files, compare rules, control pair and bar, noise | stages/5-judge-compare, stages/6-score | fixed |
