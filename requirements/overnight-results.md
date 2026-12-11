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

## Known so far (not yet results)

- Plain prompt on F-007, 3 Dec: 32% coverage. Our single pass the same day: 12%. Not the current route.
- House route, F-007, house v4: 98% coverage. Plain on the current code: not run until E0b.

## Conclusion rule

Each experiment ends with one of: KEEP, SKIP, PARK (from `overnight-goal.md`, section 4). The line of evidence
(numbers, noise band, job list) is written beside the decision. A conclusion with no numbers is not written.
