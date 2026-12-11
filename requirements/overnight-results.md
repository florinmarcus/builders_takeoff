# Overnight results (running log, 2026-12-06)

One row per experiment. Numbers and ids only. Each row says what was run, what it was compared to, and the decision.
Evidence lives on the laptop under `~/bt-eval-runs/` (E2, E3: `~/bt-eval-runs/ade-f009/`). Firm text never goes here.

## Experiments

| # | Experiment | Compared to | Jobs | Result | Decision | Status |
|---|---|---|---|---|---|---|
| E0a | Holdout baseline, house route (current code) | none (first holdout score, milestone) | F-003, F-006, F-010 | routes done (all three, 05:03 UTC). Judge restarted 06:18 UTC, running; first run stopped partway. | baseline | running |
| E0b | Plain prompt, customer style (`evals/prompts/plain.v1.md`) | house v4 (2026-12-05, 8 work jobs, same judge) | 8 work jobs | **Plain mean coverage 33%** (per job: F-002 16, F-005 29, F-007 55, F-008 26, F-009 31, F-011 34, F-012 63, F-013 11). House v4 mean 85% (F-002 78, F-005 86, F-007 98, F-008 80, F-009 74, F-011 86, F-012 91, F-013 84). House noise rerun 82%. Plain qty ok 43% mean, unpaired ours 70%. | **KEEP house route** (plain is worse on all 8 jobs, gap ~50 points vs noise ~3 mean, up to ~13 per job) | done |
| E1 | Inventory of uncovered firm lines | n/a | 8 work jobs | 233 lines | n/a | done |
| E2 | Why our m² run short on matched lines (no spend; 264 m² groups, both v6 drafts, 24 worst read by eye) | draft v6 matched-line closeness (m² 62-65%) | 8 work jobs | 17 distinct worst cases: 10 judge or ruler (one firm line per layer or room linked to one of ours), 7 real short (storey, wall or roof area missing). Groups with several firm lines: 39% of the m² loss, ours vs biggest firm line ~1.05-1.18. Two quick fixes tried: firm lines filtered by NRM code 63%→63%; layers counted once 63%→64%. F-009: storey floor areas are read (house.json `gia_m2`) but the draft does not use them (screed 375 vs 1127). | **PARK** quick fixes. Next: draft uses storey floor area; judge-side grouping. | done |
| E3 | Outside reader test: LandingAI ADE (dpt-2), one sheet, consent for this sheet only | our route on the same sheet (F-009 P003, run rs1) | F-009, 1 page | 3 credits (3¢), 11 s, 11 boxes. Floor-area table and title block read right; same numbers we already had. Plan: one text description, about 12 rooms, no areas, no per-room boxes. Ours: 17 rooms, 12 with m² and perimeter, 5 open-plan as questions. | **SKIP** (adds nothing on plans; also against rules 5 and 10 for the product). No more jobs. | done |
| E4 | Small rooms 4-8 m2 measured (wet rooms rough, others presumed + one question) | same code, old 8 m2 cut (sa runs) | 6 (F-002, 007, 008, 009, 011, 012), 2 drafts a side | Firm lines won 7, lost 6; matched closeness ~70% both. Rules register, step 1. | **KEEP** (harmless, more honest); not a score lever | done |
| E5 | Oracle v1 (ADR 0038): house questions answered, then a new draft. Expert = Claude as estimator with sheet images; firm = the firm's take-off (ceiling) | small-room drafts (sm runs) | same 6, 2 a side | Closeness 70% → expert 72%, firm 78% (F-002 64→98). Lines: expert +13/-4, firm +29/-0 (p<0.01). Ceiling far under 90: of 133 far-off groups in the firm drafts, 95 had the firm's figure in the answers but the draft kept its own (it sees a value, not that it is the estimator's), 15 used and still off, 23 never asked. Expert $2-5 a job-run, firm under $1.20. | **CHANGE** how answers reach the take-off (E6) | done |
| E6 | Oracle v2: each answer names the house figure it corrects; code swaps it and recomputes the same draft (no model) | sm runs | same 6, 2 a side | Firm answers: closeness 70% → 74%, all 6 jobs up (F-009 74→84, F-012 62→68); lines unchanged (a swap adds no lines). Deterministic. Still far under 90: the house does not ask about what it measured only in part (F-011 internal walls: asked only which partitions are blockwork). | **KEEP** the swap. Next: the house asks a question for every figure it measured in part (the P119 fix D figures) | done |
| E7 | The questions, worked backwards (no draft, about $1.10): (a) each house question graded alone by what its firm answer does to closeness, same verdicts (no judge noise); (b) for the 97 biggest far-off groups, Opus writes the one question that would have closed it, its house figure, and why the house missed it | sm runs, firm answers v2 | same 6 | (a) 586 questions (2 runs): 48 help (8%), 41 move a figure for no gain, 164 answered but move no figure the draft uses, 333 not answerable from the firm's take-off (design detail: storey heights, foundation depth, what is under the extension). Helpful ones ask a whole-building figure the draft uses (finishes per room, window and door counts, block or stud, light fittings); best one alone +4.7 points. (b) By gap area (m2): measured in part 51%, assumed 19%, firm splits or style (no question helps) 24%, drawing lacks it or not measured 5%. 69 of 97 topics were already asked, but as a spec or detail question, not "give the figure". | **CHANGE** the house's question rule: one question per figure it measured in part or assumed, naming the figure id, its value and what it covers, asking for the number. Expect the m2 "in part" gap (about 6,700 m2 on 6 jobs) to be the lever | done |
| E8 | The grill (Florin's idea, ADR 0038): one question at a time, top down (the story, the big figures, then the gaps biggest first), with the grilling wording (Matt Pocock, MIT, `evals/prompts/grill_asker.v1.md`); at the end the asker lists the changes, the estimator confirms or corrects, code swaps them into the same draft (`evals/grill.py`). Firm answers; 15 questions cap | sm runs; E6 (old questions + swap) | same 6, 2 a side | Closeness 70% → **79%** (E6: 74%), all 6 jobs up: F-002 64→81, F-009 74→89, F-012 62→76, F-007 83→87, F-011 69→74, F-008 66→69. Lines about the same (won 6, lost 3; a swap adds no lines). $5.70-12.30 a job-run, about $105 in all. F-008 held back: the firm gives whole-building totals, the house holds per storey, so the answer became new work and did not reach the draft. | **KEEP** the grill as the question loop. Next: an answer may name several house figures and code scales them to the total (F-008); then the expert arm (realistic) | done |
| E9 | Holdout check, milestone (Florin's ship list, blocker 4): current route, judge v2, one draft | E0a house holdout 2026-12-07 | F-003, F-006, F-010 | Coverage 84% -> **87%** (F-003 79->80, F-006 100->98, F-010 73->82); qty ok on same pairs 32% -> 45%; same 64% -> 61%; unpaired ours 68% -> 67%. Target 95% not met. Qty ok is per same pair, so splits on either side count as misses: on 6 work jobs (sm-r1) 244 of 688 same pairs had different units and 157 differed over 2x, mostly room splits against our one line | Read only, nothing tuned on it | done 11 Dec |
| E10 | Who is right on the big gaps (Florin, 11 Dec): totals by item (`evals.qty_groups`), then a blind referee (Opus with the job's documents and rendered tiles, neither number shown) on the 21 biggest gaps, 4 per job | firm take-off as truth | 6 work jobs (sm-r1) | Grouped totals: 34% within tolerance, 57% within 25%, median ratio 1.0. Referee: documents back ours 4, firm 2, neither 9 (closer to ours 5, firm 4), cannot be measured 6 (heights, foundation depth, tiling extent, door sizes, paving layout). Referee noisy: two runs of one item gave 250 and 173 m2. Two of the 21 were grouping errors (a part paired with the whole; ground and roof membranes) | **PARK** as a score. Lesson: the firm's take-off is not the truth on big gaps; most big gaps are missing information, which is a question for the estimator | done 11 Dec |
| E11 | The firm's whole workbooks (Florin, 11 Dec): every sheet of 11 jobs surveyed; measurements behind "item" lines read in where they exist (golden v2: F-002 74 -> 98 lines, F-009 99 -> 106, every value checked against its cell, 628 read, 0 rejected); then every line sorted by kind (ADR 0048) | golden v1, same drafts (sm-r1, sm-r2) | 6 work jobs | Hidden measuring only in F-002 and F-009; F-006/7/8 summaries equal their measuring-tool sheets summed; the rest were full bills already. Kinds: F-007, F-008 all measured; F-011 424 measured, 78 package, 51 allowance; F-002 47/30/15/6 running; F-009 55/40/1/10. Headline (measured + package) vs old coverage: +0 to +5 points per job. F-002 differs most between its two drafts: 45% and 75% (old 48%, 72%) | **KEEP** the kinds as the headline (ADR 0048). Lesson: the low F-002/F-009 scores are mostly draft noise and real misses, not allowance or site lines | done 11 Dec |
| E12 | Judge v3 as a fixed workflow (packages into pieces, match per piece, 3 votes, second pass in the whole take-off) and the misses sorted into four buckets; golden v3 = v2 plus the firm's headings on F-011 lines (sheet and block headings) and its section column on F-012 (Florin checked a sample, 11 Dec) | judge v2 on golden v2 | 6 work jobs, 2 drafts | Same draft judged 3 times: F-002 moves 1 to 4 points (old judge 3). Headings: F-011 measured found 71% -> 80%. Second pass: 53 of 92 sorter 'we have it' on F-011 were filed under another NRM 1 group. After both: headline F-002 66/62, F-007 93/93, F-008 70/82, F-009 70/70, F-011 90/90, F-012 89/91. Misses 307 -> 177: we have it 33, drawn and missed 20, not on drawings 117, firm's extra 7 | **KEEP** judge v3 and golden v3. Lesson: two thirds of what we miss is not on the drawings (questions), the drawn misses are few and mostly taking out what exists | done 11 Dec |
| E13 | Stricter drawings check before a miss leaves the score (Florin, 11 Dec: the firm's take-offs are end-of-job versions, work from outside the drawings is not our miss): each piece sorted 'not on drawings' or 'firm's extra' is checked on the full readings of up to 4 picked pages; only 'not shown' leaves the score, in doubt it stays | E12 word-search sort | 6 work jobs, draft 1 | 123 pieces checked: shown 14, implied 78, not shown 31. Found against the drawings: F-002 68%, F-007 95%, F-008 81%, F-009 78%, F-011 90%, F-012 88% (against everything 65/93/70/68/89/87) | **KEEP** the check; the E12 lesson was wrong: most misses are drawn or implied by the drawings (much of it consequential work: strip out, take out, make good), so they are draft fixes, not questions | done 11 Dec |
| E14 | Is the score true? (Florin, 11 Dec: the numbers look too good.) Wrong-job test: each golden judged against another job's draft (F-002/F-009, F-007/F-008, F-011/F-012 swapped). By eye: 22 random 'found' matches. Then two new numbers: found and measured (not on our provisional sums or no-quantity lines), and quantity right (the firm's measured lines whose item group total is within 25%, step 8) | judge v3 'found' | 6 work jobs, 2 drafts | Wrong draft 'found': 51 to 86% (F-008 86% against 70/82% right). By eye 17 of 22 matches right, 3 only named by our provisional sums. Found and measured, right drafts: F-002 51/50, F-007 82/80, F-008 48/62, F-009 55/54, F-011 86/82, F-012 86/87. Quantity right, right drafts vs wrong: F-002 14/5 vs 0, F-007 54/54 vs 4, F-008 16/18 vs 0, F-009 22/30 vs 0, F-011 29/19 vs 23, F-012 35/37 vs 25 | **KEEP** quantity right as the headline and the wrong-job test as a standing check. Lesson: 'found' is mostly generic (any house names the same work); quantities are the real gap, and on F-011 our quantities barely beat another house's | done 11 Dec |

## Conclusions

- **E0b (plain vs house), 22:54 UTC, Measured.** The plain prompt covers 33% of firm lines on the work set. House v4 covers 85%, and its rerun 82%. Plain is lower on every job. Decision: KEEP the house route. Caveat: plain was run once per job, so its own noise is not measured; the gap is far larger than the house noise band, so this does not change the decision.
- **Step 2-3 (labels), Measured:** all 233 uncovered firm lines are labelled in `labels.csv` (laptop). Label counts: needs count check 91, needs expert answer 85 (after 6 F-005 sheet checks moved to count check, 7 Dec), format: firm lump vs our split 43, quantity differs: check 10, our mistake candidate 2, format: heading row 2. The rule-based "our mistake" default of 166 is retired; it was a Hypothesis. Count checks still open: 85 (per-job split to be recounted from labels.csv; earlier estimate 39/27/7/6/4/3/1 summed to 87).
- **Holdout (E0a):** route for F-003 still running since 21:14 UTC, F-006 and F-010 not started. No holdout score yet.

## Investigation log: uncovered firm lines (Dec 2026, working notes)

Why this log exists: the next person to pick this up needs to know how we got to the labels and what we ruled out.

Approach, in order:
1. Inventory: 233 firm lines with no same or covering line in our house draft (8 work jobs). Holdout (F-003, F-006, F-010) not read, by rule.
2. Label each line against our draft text, then against the drawings. Labels: needs count check, needs expert answer, our mistake candidate, quantity differs: check, format (firm lump vs our split, heading row).
3. Drawing checks: render at 200 dpi; crop at 400 dpi where text is small. Only the sheets named in the evidence column were rendered.
4. Text search: the drawing sets are pre-extracted to text (per job, under `text\<job>\`). Search by item wording, then confirm on the sheet.
5. Repeat-quantity rule (two firm lines in one job with the same quantity): tested, does not separate gaps from normal repeats. Not used as a flag.

Found so far:
- F-002 R65: real miss in our draft (WC and en-suite shown on plans; no sanitary line). Our mistake candidate.
- F-012 R118: real miss in our draft (driveway block paving area not in our draft). Our mistake candidate.
- F-011, R417, R422, R396, R440/R446 scope: several items trace only to an interior concept document (a suggestion of finishes, not a drawing). Labelled as scope questions for the expert.
- F-013 steel lines R95–R98: the layout sheet and the structural specification have no section sizes or beam lengths. Not measurable from the folder. Needs the structural calculation or beam schedule.
- F-009: cornices, coffer and several scope items have no drawing source in the sheets seen. Expert question list in `expert-questions-F-009.md` (laptop).

Judge: a quality check of the judge's own variance was started. Two old runs of the same F-002 transcript gave different drafts (126 vs 150 lines), so drafting noise is large. The check is not finished; no judge conclusion yet.

Open items: 87 count checks; F-013 electrical layout not in the folder (R231, R232); holdout not scored.

## Area gaps (m2), 11 Dec 2026 (session area-why, PARK: next rung a second job, with a yes)

sm-r1-g3: 138 firm m2 groups have m2 on both sides; 82 are outside 25%. Of the 20 biggest, by inspection of our
other lines in the same job: about 13 are splits or grouping (our other lines close the gap, or the firm lists one
area twice in a group), 3-4 are reading misses, 2 are scope the drawings do not set. No firm error found.

Checked on the drawing: F-007 1st floor 100 block, ours 12.0 vs firm 44.7 m2; the plan shows about 17 m of that
hatch (x 2.422 = ~41 m2), the house took one wrong 4.9 m run. F-012 internal block, ours 137.9 vs firm 269.7 m2;
the plans show far more hatched block than the house took (no FF 100, no SF walls). Cause in both: the transcript
lists the wall key text but not which wall carries which hatch.

Cheap test, `transcribe.v4.md` (adds a Walls list: each wall run, its key type by fill, its printed length), three
plan sheets, not wired into the route: F-007 FF block 15.9 m (x 2.422 = 38.5 m2, firm 44.7: within 25%; was 12.0),
GF block 20.6 m (x 2.635 = 54.3, firm 57.5). F-012 GF and FF: no better (100 and 140 hatches look alike; 11 runs
with no length). Done (Florin's yes): one job (F-007) through house and draft with v4.
F-007, all 7 sheets with v4, then house, draft, judge_flow: quantity right 64% (36/56), vs 57% and 62% for
sm-r1-g3 and sm-r2-g3; m2 lines 11/21 (8 and 11). The two block wall lines are now right (ours 101.9 vs firm 102.2;
were 12 and 64 to 73). Other m2 lines flip both ways between drafts, so one draft is inside the noise.
F-012 sheet level, plain code: its PDFs keep a 'HATCH BLOCK' layer; strips split by thickness give 140 ~50 m and
100 ~26 m over three floors (~186 m2), ours 138, firm 270. Only F-012 of the golden jobs has such a layer: parked.
F-007 ground floor grade: cross-hatch is 7.3N on the key; the v4 transcript said 3.6N (wrong, no score effect).
Second job (Florin's yes; sheet tests first): F-002 has no measured wall lines, F-009 plans show no wall key, so
F-011 (GA plans with a key). v4 on its three GA plans only, then house and draft. House internal walls vs firm, m2:
100 block 153.4 -> 28.1 (firm 28.0); 215 block 59.4 -> 75.1 (68.0); GF stud 0 -> 63.3 incl. 57.2 "type not shown,
priced as stud" (51.0); FF stud and buttress 123.3 -> 109.6 (111.6); SF attic walls 74.2 -> 45.9 (130.5, worse).
Job quantity right 31% (sm 31%, 33%): flat, and noisy until the draft writer is steadier (session draft-stable).
F-007 below DPC (firm 23.3, ours 43.4 a leaf in both houses): the drawing prints no foundation depth; left.

## Known so far (not yet results)

- Plain prompt on F-007, 3 Dec: 32% coverage. Our single pass the same day: 12%. Not the current route.
- House route, F-007, house v4: 98% coverage. Plain on the current code: not run until E0b.

## Conclusion rule

Each experiment ends with one of: KEEP, SKIP, PARK (from `overnight-goal.md`, section 4). The line of evidence
(numbers, noise band, job list) is written beside the decision. A conclusion with no numbers is not written.
