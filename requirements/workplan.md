# Work plan

Item IDs: `W<area>.<n>`. The manager edits this file. Finished items are removed (git keeps them).
Next free: see `python tools/next_id.py w`.

## Area 1: first draft take-off

| ID | Item | Who | State |
|---|---|---|---|
| W1.1 | Repo set-up: README, rules, context, architecture, loop, hooks, plugin skeleton | manager | done |
| W1.2 | Research: public UK take-off and BoQ samples, typical length, NRM 1 vs NRM 2 ([findings](../research/takeoff-samples.md)) | helper agent | done |
| W1.3 | Test inputs: 11 public planning jobs with scaled, readable drawings, copied to our private store | planning-harvest stream C | done |
| W1.4 | ADR 0004: two steps, review file, confidence, versions (proposed) | manager | done |
| W1.7 | Review file v0: JSON schema, version check, Markdown and spreadsheet makers ([design](../architecture/design/review-file.md)) | manager | done |
| W1.8 | Review loop: fail-closed gates, CI checks, headless review runner, push and Stop gates, SessionStart, blocked take-off outputs ([ADR 0005](../decisions/0005-team-and-review-loop.md)) | loop engineer | done |
| W1.5a | Standard-library review file check ([ADR 0006](../decisions/0006-one-core-two-hosts.md)), proved in the Claude app with a runtime test kit (P9) | tester | done; Florin to run TRY-IT |
| W1.5 | Draft take-off skill v0: one test job (Hertsmere 26/1654/HSE), end to end; W1.10 first ([brief](briefs/W1.5.md)); tester measures blind ([brief](briefs/W1.5-blind.md)) | take-off builder, tester | done (merged 92f09cf) |
| W1.10 | Source tracing in the review file: drawing file, sha256, pages; stricter "scaled" rule ([ADR 0005](../decisions/0005-team-and-review-loop.md) s5) | take-off builder (part 1 of W1.5) | done |
| W1.14 | Step 2 skill v0: review the draft with the builder, save v2 ([brief](briefs/W1.14.md)) | take-off builder | in progress |
| W1.15 | Eval design (outer loop): [ADR 0007](../decisions/0007-evals-outer-loop.md) (accepted) | manager, principal engineer | done |
| W1.16 | Eval runner and scorer on Florin's laptop: importer, matcher, scorer, source check by retrieval, runner ([ADR 0017](../decisions/0017-evals-run-on-florins-laptop.md), [brief](briefs/W1.16.md)) | tester | in progress |
| W1.17 | Scripted builder and step 2 scorer ([ADR 0007](../decisions/0007-evals-outer-loop.md)) | tester | after discovery (W2.4) |
| W1.13b | Finish W1.13 on a new branch: delete-job fixes, forgery gap, Claude review of PRs into main ([brief](briefs/W1.13b.md)) | loop engineer | done |
| W1.22 | Andrei merges a green PR into main; merged branch deleted ([ADR 0011](../decisions/0011-manager-merges-to-main.md), [brief](briefs/W1.22.md)) | loop engineer | done (PR #1 merged by Florin) |
| W1.23 | A merge that adds no gate change (GitHub's PR merge on main) passes the gate-file rule ([ADR 0011](../decisions/0011-manager-merges-to-main.md), [brief](briefs/W1.23.md)) | loop engineer | done |
| W1.24 | Take-off core as a library, v0.1.0: public API, API test, CHANGELOG ([ADR 0013](../decisions/0013-takeoff-core-as-a-library.md), [brief](briefs/W1.24.md)) | take-off builder | done |
| W1.25 | ([brief](briefs/W1.25.md)) Release workflow (ADR 0013) and uv packaging ([ADR 0014](../decisions/0014-uv-for-python-packaging.md)): uv.lock, pinned uv, CI on uv, wheel with uv build | loop engineer | in progress |
| W1.26 | Early compaction made safe: 200k for workers, threads file per role, compact instructions, hooks ([brief](briefs/W1.26.md)) | loop engineer | after W1.25 |
| W1.18 | Action log: every tool call and hook, with the model; summary in review records; report tool ([ADR 0009](../decisions/0009-action-log.md), proposed) | loop engineer | after W1.13 |
| W1.19 | Several sources per line; visible disagreements become questions; self-contained skills ([brief](briefs/W1.19.md)). From the first source-confirmed check: 90% (9 of 10) | take-off builder | done |
| W1.20 | Measure what the figures give even when the spec is missing; 3-run noise check on Hertsmere ([brief](briefs/W1.20.md)) | take-off builder | done |
| W1.21 | Compare every opening between plan and elevation (patio door missed 3 of 3) ([brief](briefs/W1.21.md)) | take-off builder | done |
| W1.12 | Specs sync: code map (index.py, where.py; not committed), C4 workspace.dsl, flow docs, blocking sync gate (hashes, no renderer) ([ADR 0005](../decisions/0005-team-and-review-loop.md) s4) | loop engineer | done |
| W1.13 | Claude review in GitHub on pull requests to main ([ADR 0005](../decisions/0005-team-and-review-loop.md) s3a); plus push-alone, brief lookup, merged-branch deletion ([ADR 0008](../decisions/0008-delete-merged-branches.md), accepted), signed records; CLI not the action ([ADR 0010](../decisions/0010-ci-review-with-the-cli.md)) | loop engineer | done |
| W1.11 | NRM 8-word-run hash list from the private copy, for the commit gate (ADR 0005, S8) | loop engineer | after W1.8 |
| W1.9 | Measurement rules per section, our own words, citing NRM section numbers | rules writer | after the first Hertsmere run |
| W1.6 | Run v0 on five test jobs; list what fails | stream | later |

## Area 2: the firm's side

| ID | Item | Who | State |
|---|---|---|---|
| W2.1 | Discovery: what a pilot firm keeps in its cloud folder (read-only, with consent); questions for the estimator | manager | next |
| W1.27 | Take-off from a planning job: "Start take-off" on the jobs card, planning connector in, Google Drive out, rough costs on request ([ADR 0031](../decisions/0031-takeoff-from-a-planning-job.md), [brief](briefs/W1.27.md), [design](../architecture/design/planning-takeoff.md)) | take-off builder | in progress (demo 4 Dec) |
| W1.28 | Judge and house-route speed: judge retries and parallel votes, process-pool render, parallel scrapbook batches, transcription retry for empty sheets, progress file (no change to scores in the quality check) | evals / extract | done (7 Dec) |
| W1.29 | Gap investigation on uncovered firm lines: classes, grouped questions for the user, count checks still open ([gap-classification](gap-classification.md), [overnight-results](overnight-results.md), [business-questions-draft](business-questions-draft.md)) | evals | in progress (7 Dec) |
| W1.30 | Eval ledger rows from 6-7 Dec runs (scores.csv, plain and house holdout) and the MarkItDown-for-drawings research notes (reports/, research_notes/). Ids and numbers only (ADR 0034). | evals | done (7 Dec) |
| W1.31 | Docs in step with the eval and house-route code (judge retries and parallel votes, worker counts, progress.json); ADR 0038 grill simulator accepted (beta: developer sample check) | evals | done (7 Dec) |
| W1.32 | Test skips: machine gaps fixed (Windows root store for the certificate test; Python 3.9 found via uv); live and public-data tests opt-in (deselected, not skipped); git 2.34 gap logged as P129 | loop | done (7 Dec) |
| W1.33 | Close the totals gap one change at a time (Florin, 8 Dec): step 1 layers once, step 2 CAD lengths into the house, step 3 the ruler (W1.34); yardstick `evals.totals` ([brief](briefs/W1.33.md)) | extract / evals | step 1 measured 8 Dec, small gain, not built (P130); step 1b 9 Dec: missing quarter split by stage; step 2 on hold; partial measuring known (P119); ruler calibrated on F-009 dimension lines (median 0.4%); blind test on undimensioned rooms 10 of 12 within 5%; ruler being built (W1.34) (brief, "Where we are") |
| W1.34 | Now the whole key set route ([method](../architecture/design/method.md)): dictionary v2, job key set, cheap tests, house, draft v13, judge; where.py enforced. First: the ruler: measure drawn elements with no printed figure from the sheet scale (picture-only drawings); marked scaled from the drawing; no scale is a question ([ADR 0044](../decisions/0044-the-ruler-house-may-use-spans-read-by-scale.md), proposed) | extract | building test first on real sheets (9 Dec): scale check passes; wall finder: 5 proven, 2 unproven, 5 found nothing (next) |
| W1.35 | Night run: `tools/night.py`, a manager that decides alone, workers, plain loop ([ADR 0039](../decisions/0039-night-manager-decides-alone.md), [night plan](night-2026-12-08.md)) | loop | built 8 Dec; first run on the laptop the night of 8 Dec |
| W1.41 | Production blocker 2: the live page runs with no hand steps. Done when the plugin writes the trace to the page and reads answers back with no one copying, a test runs a question round trip, and a person has tried it once in Claude Desktop (P100). Bridge A or B: [ADR 0071](../decisions/0071-the-live-page-reads-the-job-folder-itself.md) (accepted) | plugin | built 14 Dec (option A, Florin): page reads the job folder, `pytest -m ui` round trip passes; a person must still try it in Claude Desktop (P100) |
| W1.71 | The error-analysis loop in git: frozen ruler, stage score, findings register ([ADR 0084](../decisions/0084-error-analysis-loop.md), [design](../architecture/design/improvement-loop.md)) | manager | done (docs, 15 Dec) |
| W1.72 | Stage score: inventory, house, draft against the drawings-only firm lines; plain code, deterministic. The ruler for every fix after it. Stage: all. Done: same files give the same number twice; F-007 and F-012 scored | evals | built (`python -m evals.stage_score`, tests synthetic); F-007 and F-012 to score by the manager |
| W1.73 | Finishes and skirting from room sizes on every storey; type a question when not printed (the old route of 8-11 Dec did this). Stage: inventory, house. Causes K1a, K1b, K5b. Done: stage score up on F-007 and F-012, none worse | extract | after W1.72 |
| W1.74 | Symbol counts by kind: one count per symbol kind. Stage: house. Cause K9. Done: stage score up on F-007 and F-012, none worse | extract | after W1.72 |
| W1.75 | Inventory fix turn on test 1 misses: the misses go back to the inventory call once. Stage: inventory. Causes K5a, K5c, K5e. Done: stage score up on F-007 and F-012, none worse | extract | after W1.72 |
| W1.76 | Internal wall type split: block vs stud. Stage: inventory, house. Cause K6. Done: stage score up on F-007 and F-012, none worse | extract | after W1.72 |
| W1.77 | External walls gross per NRM 1 2.5.1 (openings not deducted), net in `also`. Stage: draft. Convention (ADR 0084 point 9). Done: stage score up on F-007 and F-012, none worse | extract | after W1.72 |
| W1.78 | Recheck the legend-node fixes after W1.69. Stage: inventory. Causes K10, K11. Done: stage score up on F-007 and F-012, none worse, or the causes reopened | extract | after W1.72 |
| W1.79 | Stage score ruler fixes: inventory needs the item, house layers not summed with the whole, routing by compound and room words, draft pull a flag ([tech golden](../architecture/design/tech-golden.md) S1-S4) | evals | done (PR #49) |
| W1.82 | Stage score ruler fixes from the W1.79 rerun: a general node covers its sub-element, two-letter item words, aliases (batten, wc, ufh, coats, architrave, iron fencing, water points, fire-rated door), word forms (-ing, -ies, item tail), the item word decides over place words (tech golden T1-T6) | evals | done (synthetic; real rerun by the manager) |
| W1.86 | Expected set (ADR 0085): the firm's drawings-only take-off rewritten once in our terms (node + building + storey + unit + quantity) by two independent model runs, a code diff, a verifier on the disputed lines, a code sum, Florin's approval per job; a plain judge joins our inventory, house and draft on that key (no words, no aliases) | evals | built (synthetic, bench records); first real job by the manager |
| W1.80 | Storeys from the views on a sheet: a sheet that draws several storeys gives each storey and its rooms (test 1 storey checks, `floorsplit`, `roomfinish`); a room in no storey view is a question. Stage: inventory. Cause K24 (W1.73 changed 0 entries on F-007). Done: synthetic case; F-007 rebuild adds the storey entries | extract | after W1.73 |
| W2.2 | Plugin install guide for a firm's laptop | stream | later |
| W2.3 | Estimator review session 1, before discovery ([questions](estimator-review.md)) | Florin, manager | Thursday |
| W2.8 | Golden builder: read the firm's golden files into the laptop golden folder ([ADR 0031](../decisions/0019-read-golden-files-into-laptop-folder.md)) | take-off builder | in progress |
| W2.8 (b) | Tracing for the Dropbox map: run log, status command, refuse an empty or unfinished map ([brief](briefs/W2.8.md)) | take-off builder | done |
| W2.7 | Drafter and reviewer loop, up to 3 rounds, logged ([ADR 0018](../decisions/0018-drafter-reviewer-loop.md), [brief](briefs/W2.7.md), [design](../architecture/design/takeoff-loop.md)) | take-off builder | done; real runs on the golden set 2026-12-03. A second build of the same loop from the other branch is kept as `takeoff/loop_w27.py` |
| W2.6 | Mock firm Dropbox and staged rehearsal: seed, scan, classify, score, tune, read ([ADR 0016](../decisions/0016-mock-firm-dropbox-rehearsal.md), [brief](briefs/W2.6.md)) | take-off builder | done |
| W2.5 | Dropbox map for discovery: read-only listing, registry, rules, questions ([ADR 0015](../decisions/0015-discovery-dropbox-map.md), [brief](briefs/W2.5.md)) | take-off builder | done |
| W2.4 | Estimator review session 2, after discovery; new ADR from the answers | Florin, manager | after W2.1 |

## Area 3: quality

| ID | Item | Who | State |
|---|---|---|---|
| W3.1 | Eval: compare a draft with an estimator's own take-off, element by element | evals | later |
