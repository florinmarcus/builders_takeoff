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
| 2 | inside walls, rooms, inside doors, wall type and status | both | **in progress**: all built. Rooms: [38% right on eight unseen houses](../architecture/results/blind-test.md), 68% on known ones: the scale (W1.335), then room edges (W1.336) and names (W1.337); then a second blind test. Inside doors: about two in three found on unseen floors, the weak spot (W1.328). Answers that take a false wall out: W1.327 |
| 3 | wall areas and wall finishes, from one height a storey | both | **started**: areas where a height was read on a sheet (W1.293, W1.295); most walls that wait stand beside a room with no height (P351). How we measure: [one page](../architecture/design/measuring.md). Heights off the sheets as a step of the product: W1.332. What the walls are made of: W1.333 |
| 4 | floor build-ups; windows, outside doors and outside walls; the roof | first firm | **started in part**: windows and outside doors W1.339; the stair and its opening (W1.326) failed on new houses (W1.340) and was mended on them (W1.345), so the rooms do not use it before a new blind test; outside walls so far by hand, now W1.331; the roof, every one of them assumed until a person says yes, W1.341; floor build-ups: the areas only, what they are made of was tried and stopped (W1.333) |
| 5 | drawings that are pictures; foundations, kitchens and the rest, by money | both | not started; pictures and altered houses parked until new houses drawn as lines are finished (Florin, 29 Dec) |
| 6 | one live tender with each firm | both | after the holdout score |

Beside the steps: the draft take-off, laid out for an estimator (W1.322).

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
**All the work left, in eight epics: [epics](epics.md)** (Florin, 30 Dec: one `main` first, the second measurement right after). What the person sees: [the user journey](user-journey.md). The manager brings the table below in line.

**Now (30 Dec, [ADR 0213](../decisions/0213-a-measurement-is-done-by-five-rules-and-measured-two-ways.md), after [ADR 0212](../decisions/0212-one-run-with-human-gates-before-more-reading-rules.md)): the measurements first, by [five rules](../architecture/design/measurements.md). No new reading rules.** In this order:

| | Item | What | State |
|---|---|---|---|
| 1 | W1.452 | Bring in the finished measurements, [branch by branch](saved-branches.md): rooms and stairs of the joined version first (`claude/saved-w1.431-joined`), then heights, windows and doors | rooms and stairs: PR 297, floor area [10.5% to 4.7% gross on 13 known houses](../architecture/results/fresh-measure.md#floor-area-30-dec); cut ceilings and window heights (W1.437): in work; the rest waits its turn |
| | W1.462 | Landings and halls the AI calls a stair are counted again, or asked (rule of `claude/saved-w1.404-stair-and-void`) | next of the bringing in; its score is written down whatever it says |
| | W1.469 | At the first stop the run proposes the schedules it found (after W1.446) | not started |
| | W1.468 | A floor whose stairs step fails is still listed, in doubt (P1141) | in work |
| | W1.466 | Florin's eye as the judge: 38 rooms where our outline and the AI measure differ or agree, not knowing which is which, then one whole house | drawn by the tester; after Florin's trial. Then the reference is mended, all houses scored again, and a decision record says whose word ranks first |
| | W1.467 | Sharper doubts, judged by two numbers together: of the wrong floor, how much is caught (98%, must not fall); of the right floor, how much is doubted (must fall). A doubt says why, and goes when something proves the size; one no longer asked stays in the draft as a note; no cut-off. Where the sheet itself prints stair or void, the total only says what it leaves out: "in doubt" is for the AI's label alone. P1137 belongs in it | after W1.466; starts from [the table of doubts](../architecture/results/fresh-measure.md#doubts-30-dec) |
| | W1.464 | Each floor read twice inside the single run, and the two compared | not started |
| 2 | W1.456 | The second measurement as a part of the product: one written way of working, one shape for its result, the comparing | not started |
| 3 | W1.457 | All known houses measured again on that one version, both ways; net and gross | after 1 and 2 |
| 4 | W1.458 | The prototype middle (`proto/w1232/`, `proto/w1272/`) turned into product code, no number changed | after 3 |
| 5 | W1.451 | [The single run](../architecture/design/run.md) with its three human gates | on `main` since 30 Dec; [two real houses went through](../architecture/results/first-real-run.md); still to come: the second reading of a floor (W1.464) |
| 6 | W1.453 | Four houses nobody has opened, public drawings only; marks fixed before | after 5 |
| 7 | W1.454 | The timed test: an estimator checks our draft on two houses and measures two by hand on screen, then swaps. Keep this way at half the time or less on three of four, with no more unflagged error | after 6; Florin finds the estimator |

The pieces below wait for that test; their order stands ([28 Dec](../decisions/0125-the-order-of-work-by-money.md)). Shares of a whole job, rough ([how](../architecture/results/money.md)); today's
rooms and inside doors are about 13% at best. One order for every firm: the scope of a job, not the firm, decides which pieces run on it:

| | Piece | Share | Rows |
|---|---|---|---|
| 1 | One command from a folder of PDFs to the list: the front door (W1.274, W1.290) joined to the list (W1.281, W1.289), questions asked as they arise and by money. **It starts with the job's scope**: which kinds of work are in this job; the rest is ruled out, shown, and not read ([ADR 0126](../decisions/0126-the-job-decides-what-is-read.md)) | none itself: every job then gets a list | P244, P276, P340, P325 |
| 2 | Wall heights, small: one printed floor to ceiling height a storey, for inside wall areas and wall finishes. **First, by hand**: height x the lengths we hold, less doors, against our calibrated areas, on five jobs whose every storey is read; fewer than three within 10%: stop, and say why. Outside walls stay "gross, windows not taken off" | 14%; over half where the job is mostly inside walls | P294, P316, P269 |
| 3 | Floor build-ups, ground and upper: areas we mostly have; what each is made of is one question a floor type | 9% | P321, P323, P289 |
| 4 | Windows and outside doors, from schedules and elevations; then outside walls net of them | 8% + 7% | P324, P249, P227 |
| 5 | The roof, from the roof plan and one section | 12% | none yet |
| 6 | Drawings that are pictures, or whose letters are lines: two of the ten jobs give nothing today. Before any live tender | those jobs whole | P219, P271 |

Beside them, as it comes up: the same whole run on the second firm's two practice jobs (with piece 2), and a job never seen, once Florin has one. A bay left out (P303)
becomes a question.

## Area 1: the BIM-model route and its scoring

| ID | Item | Who | State |
|---|---|---|---|
| W1.270 | How far we can trust the AI count that rooms and doors are scored against: planted mistakes, and a sample for a person; measuring only | developer | part A done (27 Dec), known floors: a fresh AI session caught 49 / 52 of 54 planted mistakes; on the real count 5 of 896 rooms and doors are wrong, all in one job, and the drawing reader misses the same 5; the manager decides if the count is corrected (P309). Part B waits for Florin: [result](../architecture/results/evals.md#how-far-we-trust-the-count), [brief](briefs/W1.270.md) |
| W1.160 | Quantities from the BIM model: plain code from geometry under our NRM-based measuring rules, one named rule per quantity, each with its source ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md) decision 4) | developer | next: W1.277 and W1.278 build part of it |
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
| W4.8 | Part B and C of W4.6: shorter pages, one page a pull request; a word-count test; the trial with two paper tasks | developer | in progress (27 Dec): steps 1 (PR #204), 4 (as W4.9, PR #205) and 5 (PR #206) done; step 6: handover and this page (PR #207), then AGENTS.md. Left: steps 2 and 3, the word-count test, the trial, once W1.274 and W1.276 are in: [brief](briefs/W4.8.md) |
| W4.10 | Biggest money first: principle 9, its detail on the questions page, ADR 0124; the code is P340 | manager | done (28 Dec) |
| W4.11 | The whole effort ranked by money: [where the money is](../architecture/results/money.md), the order above, the parking lot | manager | done (28 Dec) |
| W4.12 | [Discovery](../architecture/design/discovery.md) gets a design page; every agent's answer says where it stands (AGENTS.md, rule 8) | manager | done (28 Dec) |
| W4.13 | A result a person has checked on the drawing becomes the calibrated number: [the rule](../architecture/design/golden-set.md#a-person-checked-it); the code is P343 | manager | done (28 Dec) |
| W1.292 | The small house with a person's twelve answers: [the result](../architecture/results/first-lists.md#the-small-house-with-a-persons-answers-w1292-28-dec-2026) | manager | done (28 Dec) |
| W1.293 | A printed height, given with its sheet, makes wall areas on the list ([brief](briefs/W1.293.md)) | developer | done (28 Dec): PR #221 |
| W1.294 | Whole houses beside our calibrated take-offs: [the result](../architecture/results/first-lists.md#whole-houses-beside-our-calibrated-take-offs-w1294-28-dec-2026) | developer | done (28 Dec): PR #225 |
| W1.295 | Each inside wall takes its height from the rooms on its two sides, and waits alone ([brief](briefs/W1.295.md)) | developer | done (28 Dec): PR #222 |
| W1.296 | The night's results, first half: [floors, walls, doors, doubts](../architecture/results/fresh-measure.md) | developer | done (28 Dec): PR #223 |
| W4.14 | The build of a calibrated take-off takes a person's check ([brief](briefs/W4.14.md)) | developer | done (28 Dec): PR #220 |
| W4.15 | Three answers of Florin in the designs: the scope is asked once and saved, heights by eye on any house, big doubts first (ADR 0130 to 0132) | developer | done (28 Dec): PR #224 |
| W1.298 | The questions asked by money, small ones shown as marks (P340) | developer | stopped (28 Dec) at mark (a): 16.3 places asked a floor, the mark was 4; not merged: [the result](../architecture/results/night-28-dec.md#questions-by-money-w1298-stopped) |
| W1.299 | One limit for a wall whose status nobody has said (P347): [tried twice, stopped twice](../architecture/results/outside-and-openings.md) | developer | accepted by Florin (29 Dec), with its questions ([ADR 0135](../decisions/0135-a-wall-whose-status-is-asked-about-may-be-as-thick-as-an-old-one.md)): PR #228 |
| W1.300 | Windows and outside doors, from the drawings to the list: a design on paper | manager | running (28 Dec) |
| W1.301 | The night's results, second half: [windows, outside walls, wall areas, naming drawings](../architecture/results/outside-and-openings.md) | developer | this change (28 Dec) |
| W1.302 | A doubt holds back only the numbers it can change, is said once, and what we lost is not asked of a person: three steps | developer | stopped (28 Dec) at two "fix first"; not merged; W1.304 in its place |
| W1.303 | The roof, from the drawings to the list: a design on paper, and its tests | manager | design done, not built (28 Dec); reading roof plans stopped at its marks on known and on unseen roofs, closed: [the result](../architecture/results/night-28-dec.md#roofs-r15-w1303-r17-r18b-the-simple-way-stopped-twice-closed) |
| W1.304 | W1.302 without its third step: [the numbers](../architecture/results/night-28-dec.md#needless-doubts-r14-w1302-w1304) | developer | written, not merged (29 Dec): one test asked for by the review is on a local commit; waits for a new review |
| W1.305 | A stair we did not find puts its doubt where the stair can be, not on every room | developer | done (29 Dec): PR #227, all five marks hold on six known houses, [the numbers](../architecture/results/night-28-dec.md#the-stairs-rule-r20-w1305-built-on-main) |
| W1.307 | A door the AI says is in another wall is asked about, never dropped ([brief](briefs/W1.307.md)) | developer | done (29 Dec): PR #229 |
| W1.308 | The list says where a door's size is from, and no doubt is lost ([brief](briefs/W1.308.md)) | developer | done (29 Dec): PR #230 |
| W1.309 | A refused answer of the AI is asked for once more ([brief](briefs/W1.309.md)) | developer | done (29 Dec): PR #232, accepted by Florin with 43 lines for a mark of 25 |
| W1.310 | A printed scale holds for the paper it is printed for ([brief](briefs/W1.310.md)) | developer | done (29 Dec): PR #231 |
| W1.311 | How we measure, on one page beside NRM 2; a "do not scale" sheet is measured (ADR 0134) ([brief](briefs/W1.311.md)) | developer | this change (29 Dec) |
| W1.316 | The door schedule's printed sizes are read with words beside them, or under a heading we do not know ([brief](briefs/W1.316.md)) | developer | done (29 Dec): PR #239 |
| W1.313 | Holes in floors and ceilings by NRM 2: a stair, a lift, a void (ADR 0137) ([brief](briefs/W1.313.md)) | developer | done (29 Dec): PR #236 |
| W1.312 | The reader stops with "not supported": pictures, by code ([brief](briefs/W1.312.md)) | developer | done (29 Dec): PR #235 |
| W1.315 | A door the schedule names and the plan shows no swing for, offered at its tag (after W1.314) | developer | stopped by its own mark (29 Dec): 4 of 7 marked places offered, 5 were needed; PR #237 closed, not merged |
| W1.317 | The draft take-off, laid out for an estimator | developer | stopped (29 Dec) at two "fix first"; W1.322 in its place |
| W1.318 | Windows and outside doors from the plan into the BIM model, by place (ADR 0141) ([brief](briefs/W1.318.md)) | developer | stopped (29 Dec) at two "fix first": 148 of 156 openings held in a wall with the right tag on five known houses, 8 only listed; W1.325 carries it on |
| W1.319 | "No, that is no wall" takes the wall out (P325); the floor in a doorway (P382) ([brief](briefs/W1.319.md)) | developer | stopped (29 Dec) at two "fix first"; W1.327 carries it on |
| W1.320 | The stair and its opening, found on the plan (P321) | developer | stopped by its own mark (29 Dec): 20 of 23 flights found, 12 of 18 outlines within 10%, twice; W1.326 tries another way |
| W1.321 | [Blind test](../architecture/results/blind-test.md) of the drawing reader on eight unseen new houses, beside the five known ones, code frozen | reviewer | done (29 Dec): **fitted to the known houses**, 38% of rooms right against 68%; the scale alone cost four houses |
| W1.322 | W1.317's step with no doubt lost | developer | done (29 Dec): PR #242; run on six real houses, 1,345 lines, none lost; hard to use as it is: W1.334 |
| W1.323 | Each planning job delivered is checked before the blind test: is it the kind we asked for? | reviewer | eight of twelve new houses fitted (29 Dec); the next set waits |
| W1.324 | The three kinds of jobs and the planning drawings' place in S3 on the design pages; the red team's findings on overfitting | manager | done (29 Dec): PR #240 |
| W1.325 | W1.318's openings, its open review points mended: 148 of 156 held on five known houses, the mark is 95% | developer | stopped (29 Dec) at two "fix first", on one design page: 151 of 156 held on the five known houses; W1.339 brings it in |
| W1.326 | Stairs, second way: code finds the stair, the AI says by id what its lines are, code measures (ADR 0143) ([brief](briefs/W1.326.md)) | developer | done (29 Dec): PR #246: all four marks hold in two readings on five known houses, [the numbers](../architecture/results/inside.md#result-of-the-stairs); on five new houses it failed: W1.340 |
| W1.327 | W1.319 brought to main with its one open fault mended: "no, that is no wall" (ADR 0142), and the floor in a doorway ([brief](briefs/W1.327.md)) | developer | done (29 Dec): PR #243 |
| W1.328 | Inside doors drawn without a usual swing: two jambs and a sign (P386, P292, P298) ([brief](briefs/W1.328.md), ADR 0144) | developer | stopped (29 Dec) at two "fix first", one real bug and one missing test; one mark missed: of the doors missed before 55% / 61% found, 70% needed; W1.344 brings it in |
| W1.329 | The six steps say where we are | manager | done (29 Dec): PR #241 |
| W1.330 | The roof: slopes, their true area and their edges, sides picked by line id (ADR 0145) ([brief](briefs/W1.330.md)) | developer | stopped (29 Dec) at two "fix first", both on docs in the last one; W1.341 brings it in. Two of four marks hold on six known roofs ([the numbers](../architecture/results/roofs.md)), so the AI's picks are a guess until a person says yes or picks the sides (P457) |
| W1.331 | Outside walls: the ring closes on more floors, and a wall gets its outer face area (P289, P249, P350) ([brief](briefs/W1.331.md)) | developer | done (29 Dec): PR #255; the ring closes on 7 and 6 of ten known floors, from 3 and 2, the mark is 7 |
| W1.332 | Ceiling heights and storey levels off the job's sheets, by id (P294, P316, P269) | developer | started (29 Dec) |
| W1.333 | What floors, walls and ceilings are made of, off the job's printed words | developer | stopped by its own mark (29 Dec): 10 of 17 floors read whole, 85% needed; 113 of 124 layers right |
| W1.334 | The draft take-off says each question once; no doubt from a "do not scale" note (P375) | developer | done (29 Dec): PR #245 |
| W1.335 | The scale of each drawing on a sheet, proved on its own lines ([brief](briefs/W1.335.md)) | developer | done (29 Dec): PR #254; marks (a), (b) and (e) missed, [the numbers](../architecture/design/bim-reader-job.md#page-scale); Florin said yes to the merge, PR #254 |
| W1.336 | Rooms joined, split or cut at an open line | developer | started (29 Dec) |
| W1.337 | Room names not read, a whole home's label taken as a room, a wall refused for 11 mm | developer | done (29 Dec): PR #247; the uneven wall went to W1.346 |
| W1.338 | The blind test on a results page; what we measure for any result, net and gross, found by `where.py` | manager | done (29 Dec): PR #244 |
| W1.339 | W1.325's windows and outside doors brought to main, and every page that still called them not built put right ([brief](briefs/W1.339.md)) | developer | done (29 Dec): PR #249: 151 of 156 held on five known houses, 10 asked, [the numbers](../architecture/results/outside-and-openings.md#windows-and-outside-doors-second-half-w1325); on no list yet (P412); nothing proven on a new house |
| W1.340 | Stairs tried on houses not used for them, then joined to the rooms reading ([brief](briefs/W1.340.md)) | developer | stopped by its own mark (29 Dec): 20 of 33 flights, 4 of 22 outlines sure, one of them wrong with no question, [the numbers](../architecture/results/inside.md#result-of-the-stairs-on-new-houses); not joined |
| W1.345 | Every stair in a place, its corners and its whole row; no silent stair (ADR 0154) ([brief](briefs/W1.345.md)) | developer | done (29 Dec): PR #256; all six marks hold on the 25 known floors, 33 of 40 outlines sure and right as drawn, runs and not staircases (the count is W1.352), [the numbers](../architecture/results/inside.md#result-of-the-stairs-mended); a blind test on new houses comes next |
| W1.341 | W1.330's roof brought to main, its design page put right against the code, and a missing side no longer hides a slope left out ([brief](briefs/W1.341.md)) | developer | done (29 Dec): PR #250 |
| W1.342 | The pages say where we are after the stairs | manager | done (29 Dec): PR #248 |
| W1.343 | W1.332's ceiling heights and storey levels brought to main | developer | done (29 Dec): PR #257 |
| W1.344 | W1.328's inside doors brought to main: a leaf drawn twice is one leaf, and the wall's own ends as jambs are tested ([brief](briefs/W1.344.md)) | developer | done (29 Dec): PR #252 |
| W1.346 | A wall whose faces are slightly uneven is held at its average, marked assumed, with one question a storey | developer | done (29 Dec): PR #262 |
| W1.347 | A refused part of a roof no longer hides a slope left out (P562) ([brief](briefs/W1.347.md)) | developer | done (29 Dec): PR #258 |
| W1.348 | A missed mark goes to Florin as pictures before the piece stops (ADR 0156) | manager | done (29 Dec): PR #259 |
| W1.349 | W1.336's rooms brought to main: a line on the floor never splits an open room | developer | started (29 Dec) |
| W1.350 | A fall is no scale; a scale given by a person wins over a weak sign on the sheet, with the doubt said ([brief](briefs/W1.350.md), ADR 0157) | developer | done (29 Dec): PR #263 |
| W1.351 | A height worked out from two levels needs a word for the ceiling | developer | started (29 Dec) |
| W1.352 | One staircase for each floor climbed, all its runs together, counted once though two plans draw it (Florin, 29 Dec) | developer | not started; after W1.353 |
| W1.353 | Where an upper plan stands on the plan below (P430) | developer | parked (29 Dec): four reviews said fix first; what is built and its fault: P720 |
| W1.354 | A wall within drawing noise of a thickness limit is not refused | developer | started (29 Dec) |
| W1.355 | Our own closed outline is the number on the list; a printed area is a check and a note, also under a sloping roof (Florin, 29 Dec; ADR 0160) | developer | started (29 Dec); after W1.349 |
| W1.356 | An inside wall that ends at a labelled opening runs on through it, so the door in it is found | developer | started (29 Dec) |
| W1.357 | What we compare with: our own independent measure, not the printed number (ADR 0160) | manager | done (29 Dec): PR #260 |
| W1.358 | What the reading holds, the list keeps: a named landing or hall stays on the floor and ceiling lists, assumed and asked; the totals say what is set aside | developer | started (29 Dec) |
| W1.359 | A sign of a door with no held wall under it: a wall that was missed | developer | a look first; after W1.356 |
| W1.360 | A drawing that stops for its scale: what on the sheet could settle it | developer | a look first (29 Dec) |
| W1.361 | Do the heights read become wall areas on the list? | developer | looked at (29 Dec): yes, but 39% of the inside wall metres get one; W1.363 to W1.366 come from it |
| W1.362 | An AI answer the code cannot read is asked for once more, never a crash | developer | not started; after W1.351 |
| W1.363 | The area of the outside walls on the list, before and after openings | developer | started (29 Dec) |
| W1.364 | An inside wall with one side's height known takes it, assumed and asked | developer | started (29 Dec) |
| W1.365 | Why the outside walls close less often on fresh readings than on the saved ones | developer | a look first; after W1.364 |
| W1.366 | A room called sloping with one printed height: which one stands | developer | a look first; after W1.362 |
| W1.372 | A stair comes off the floor of the room it is drawn in ([brief](briefs/W1.372.md)) | developer | stopped (29 Dec): two reviews said fix first; goes on as W1.393 |
| W1.393 | The same, with one question for all rooms and stairs that touch (ADR 0169) ([brief](briefs/W1.393.md)) | developer | built, waiting for the tester's floor areas: [so far](../architecture/results/inside.md#result-of-the-stairs-opening) |
