# Work plan

Item IDs: `W<area>.<n>`. The manager edits this file. A finished item is removed once its result is on a results or design page and what it left open is in the parking lot (git keeps the row). Next free:
`python tools/next_id.py w`. Since the clean slate ([ADR 0095](../decisions/0095-clean-slate-for-the-bim-model-route.md))
only items for the BIM-model route, the scoring and the gates stay here.

## Roadmap to the pilots ([ADR 0112](../decisions/0112-both-pilot-firms-first.md))

Both pilot firms, in this order. The lists stay with us until there is something functional; only then does an estimator at a
firm look (Florin, 26 Dec).

| Step | What a firm gets | For | State |
|---|---|---|---|
| 1 | a rough list: outside walls and their openings, one job | first firm | done on F-013 (26 Dec), by the prototype ([result](../architecture/results/first-lists.md)) |
| 2 | inside walls, rooms, inside doors, wall type and status | both | **in progress**: all built, rooms and inside doors under their marks (the grid); the first complete list, F-007, is W1.276 |
| 3 | wall, floor and ceiling finishes, from the rooms | both | not designed |
| 4 | floors, roof, foundations and the rest | first firm | not designed |
| 5 | one live tender with each firm | both | after the holdout score |

## The grid: every piece on every practice job

One loop for every piece, and what "functional" means: [ADR 0116](../decisions/0116-what-functional-means-and-one-loop-for-every-piece.md).
Updated after every run. `yes`: run, result in the row's page. `-`: not run. `n/a`: not in that job's scope.

| Piece | F-002 | F-005 | F-007 | F-008 | F-009 | F-011 | F-012 | F-013 | B-002 | B-004 |
|---|---|---|---|---|---|---|---|---|---|---|
| Outside walls, windows, outside doors (prototype) | - | - | yes | yes | yes | - | yes | yes | n/a | n/a |
| Heights found by code (W1.230) | - | - | yes | yes | prints few | - | yes | no readable text | - | - |
| Walls by length, this reader, two readings of 17 known floors against an AI count or our calibrated lengths ([W1.268](../architecture/results/inside.md#result-of-the-walls)): within 10% outside 11 / 11 of 12 floors (first firm), 3 / 3 of 5 (B-004); inside 12 / 11 of 12, 5 / 5 of 5; **the outside ring closes on 3 / 4 of 12 and 0 / 0 of 5** | a picture, not readable | yes | yes | yes | yes | yes | yes | not run, no readable text | not run since W1.232 | yes |
| Partitions by type (W1.228) | - | - | - | - | - | - | - | - | one floor | - |
| Rooms: **not passed: 48% / 50% sure on six unread floors, 58% / 60% on the four with lines, mark 80%; two areas wrong with no flag** ([W1.264](../architecture/results/inside.md#result-of-the-second-fresh-run)), both questions since [W1.265](../architecture/results/inside.md#result-of-a-second-space), and 67% / 69% on the four with [W1.266](../architecture/results/inside.md#result-of-layered-walls), no longer blind; before that 71% on four others ([W1.249](../architecture/results/inside.md#result-of-the-fresh-run)); stopped by the loop's own rule, two rounds without a gain (W1.232; run blind in W1.236; now with two looks of the AI, open lines ended, rooms that rest on one marked, wall ends run on, [W1.246](../architecture/results/inside.md#result-of-ends-run-on); then [W1.248](../architecture/results/inside.md#result-of-one-word-one-slit) on B-004; unchanged by [W1.247](../architecture/results/inside.md#result-of-outside-corners)): held as sure, reading 1 / 2, mark 80%; floor and ceiling on B-002 only | - | yes, 50% / 50% | yes, 82% / 82% | yes, 65% / 60% | yes, 83% / 83% | yes, 93% / 100% | yes, 77% / 77% (tuned on); first floor 92% / 92% | - | one floor, tuned on; not run since W1.232 | middle floor 95% / 90%; ground floor 81% / 81% (both known beforehand) |
| Inside doors: **not passed, 77% / 80% (79.7%) on eight floors it was not first built on, mark 80%** ([W1.260](../architecture/results/inside.md#result-of-the-dashed-swings)); **fresh run on six unread floors: 67% / 63% found, printed widths 79.7%, nothing wrong with no flag** ([W1.264](../architecture/results/inside.md#result-of-the-second-fresh-run)); the known floors, found in the right wall, reading 1 / 2 | - | ground, 42% / 42% | ground, 100% / 100% (built on) | ground 100% / 100%; first 75% / 85% | ground, 75% / 75% | ground 75% / 75%; first 44% / 44% | ground 90% / 90%; first 89% / 89% | - | - | four floors (built on): 53% / 53% (basement, failed), 97% / 93%, 94% / 94%, 92% / 92% |
| Finishes from rooms | - | - | - | - | - | - | - | - | - | - |

<a id="next"></a>
Next, in order (27 Dec):

1. join the front door (W1.274: a folder of PDFs in, the sheets, storeys and scale found) to the list (W1.276), so one command goes
   from folder to list, with the questions asked as they arise (P276);
2. bays left out in silence (P303), and other wrong areas with no question;
3. the same whole run on the second firm's two practice jobs (ADR 0116's order again);
4. wall heights, design first (P294); with it, matching each height the level finders find to its wall ([whole job,
   heights](../architecture/design/bim-reader-job.md#5-heights), left open by W1.230);
5. a job never seen, once Florin has one. Scanned plans (P219) come after.

## Area 1: the BIM-model route and its scoring

| ID | Item | Who | State |
|---|---|---|---|
| W1.270 | How far we can trust the AI count that rooms and doors are scored against: planted mistakes, and a sample for a person; measuring only | developer | part A done (27 Dec), known floors: a fresh AI session caught 49 / 52 of 54 planted mistakes; on the real count 5 of 896 rooms and doors are wrong, all in one job, and the drawing reader misses the same 5; the manager decides if the count is corrected (P309). Part B waits for Florin: [result](../architecture/results/evals.md#how-far-we-trust-the-count), [brief](briefs/W1.270.md) |
| W1.151 | Drawing reader: PDF drawings to a BIM model, saved as an IFC file ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md), [drawing reader](../architecture/design/bim-reader.md)) | developer | in progress (increment 2: walls on the generated Duplex plans) |
| W1.152 | Clean slate: remove the old route, the old plugin and the night run; docs, ADRs and lists cleaned ([ADR 0095](../decisions/0095-clean-slate-for-the-bim-model-route.md)) | principal engineer | in progress (17 Dec) |
| W1.159 | Always-valid BIM model: one add API; every add checked by plain code and refused with a reason (a door in a wall and narrower than it, wall ends join, rooms close and match the printed area, a storey's room areas sum to its floor area) ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md) decision 5) | developer | next: add contract and wall checks 1 to 7 built (W1.161 part A, [bim model](../architecture/design/bim-model.md)); doors, windows, rooms not yet |
| W1.167 | The drawing reader's look-again rounds tested on tiny sheets; a refused dimension string asks a question; the score of our BIM model against the original (rules frozen first), run on the Duplex ground floor ([ADR 0098](../decisions/0098-drawing-to-bim-model-first.md)) | developer | in progress |
| W1.160 | Quantities from the BIM model: plain code from geometry under our NRM-based measuring rules, one named rule per quantity, each with its source ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md) decision 4) | developer | next: not built, no design doc yet; after W1.159 |
| W1.86 | Expected set ([ADR 0085](../decisions/0085-expected-set-in-our-terms.md)): the firm's drawings-only take-off rewritten once in our terms, approved by Florin, then the static answer key | developer | built on invented jobs; first real job next |
| W1.16 | Eval runner and scorer on Florin's laptop ([evals](../architecture/design/evals.md)) | manager | built; no default drafter until the BIM route drafts |
| W1.11 | NRM 8-word-run hash list from the private copy, for the commit gate (ADR 0049) | developer | later |

## Area 3: quality

| ID | Item | Who | State |
|---|---|---|---|
| W3.1 | Eval: compare a draft with an estimator's own take-off, element by element | developer | later |

## Area 4: how we work

| ID | Item | Who | State |
|---|---|---|---|
| W4.4 | The roles written down: manager, developer, reviewer; developers are separate sessions ([ADR 0117](../decisions/0117-three-roles-developers-are-separate-sessions.md)). Documents only, nothing enforces them | developer | done (27 Dec): [brief](briefs/W4.4.md). Waits for Florin's yes: the start hook prints the role, and a developer cannot merge (a gates change) |
| W4.5 | The task contract written down: hand-off, develop, test and evaluate, verify with one fresh review ([ADR 0119](../decisions/0119-the-task-contract.md)). Documents only | developer | done (27 Dec): [brief](briefs/W4.5.md). Waits for Florin's yes: any new automatic check (a gates change). |
| W4.8 | Part B and C of W4.6: shorter pages, one page a pull request; a word-count test; the trial with two paper tasks | developer | in progress (27 Dec): steps 1 (PR #204), 4 (as W4.9, PR #205) and 5 (PR #206) done; this change is the handover and this page. Left: AGENTS.md, the word-count test, the trial; steps 2 and 3 wait for W1.274 and W1.276: [brief](briefs/W4.8.md) |
