# Parking lot

Shortcuts and open gaps. Next free: P258 (`python tools/next_id.py p`). IDs are never reused. Remove a row when it
is done; move it to Dropped when it is stale, superseded or no longer wanted.

Every open row has a priority ([ADR 0069](../decisions/0069-parking-lot-priority-and-cap.md); the commit gate checks):

- `ship`: needed for the first customer ([production/README.md](../production/README.md)). At most 10, in order,
  most important first; one in means one done or moved down. Florin approves the list (none open since the clean slate, ADR 0095).
- `next`: quality and score work (the BIM route, rungs, evals).
- `later`: useful, no rush. The weekly sweep (`python tools/parking.py --stale`) lists `later` rows unchanged for 4
  weeks: they go to Dropped unless someone argues for them.

Each session starts with its brief, else the top `ship` row (`python tools/parking.py`).

| ID | Priority | Area | Shortcut or gap | Plan | Why this priority |
|---|---|---|---|---|---|
| P255 | next | bim | W1.228: `bim/reader/sheet_vectors.py` ignores a PDF's clip paths. On one plan of B-002 a coloured strip drawn once and clipped at its openings was read as one 14.8 m wall through two glazed screens. | Read clips with the outlines (PyMuPDF `get_drawings(extended=True)`) and cut each outline by its clip; a drawn sheet with a clipped strip first. | the scratch reading scans the paint instead; step 6 needs it |
| P256 | next | bim | W1.228: a stud wall drawn as three touching strips (board, stud, board) is found as its stud strip only, because the 15 mm boards are thinner than the finder's least wall. 11 of 17 runs were refused by `type-thickness` first. | The finder, or the bands step, joins touching strips of one colour into one wall. Reader core: Florin merges. | code looked again after each refusal and got them all; step 6 needs it |
| P257 | next | bim | W1.228: two drawings of one job give the same mark to two build-ups (another board). `type-twice` allows one type for each mark and use, so the second floor's type would be refused, or its walls held as the first type. | Decide in the design: a type belongs to its legend (mark, use and drawing), or a refusal asks which. | bites when a second plan of B-002 is read (step 5) |
| P241 | next | evals | Item-list gap (W1.200, F-012): 9 firm lines the drawings show have no node in `method/dictionary.v2.json` that fits, so they stay unscored: scaffold (m2 of elevation face), kitchen, utility, wardrobe and media-wall joinery (m of units), and 4 more of the same kinds. W1.204 (22 Dec): 10 nodes whose NRM 1 element exists are in `method/dictionary.v2.8.json`; the other 7 wait in P245 (an 8th, joint tape, was dropped as a double count). | Add nodes for scaffold (m2 face) and fitted joinery runs (m, by kind), with NRM 1 codes and NRM 2 sections (`method/nrm2-map.v1.json`); then re-run the team on those F-012 refs only, as a dated new version. | 9 of F-012's 11 unscored lines |
| P240 | next | evals | Spec choices as named variables, grilled with the estimator after the draft (Florin, 21 Dec): partition material, ironmongery spec, tanking extent and similar are open choices, today vague items or gaps. | Each open choice becomes one named answer stored once; every line that depends on it points to it; changing the answer updates every dependent line, and a check lists every line it touched, so the take-off stays consistent and grounded. Builds on the gaps of ADR 0106. | turns the key's gaps into the product's question loop |
| P224 | next | gates | ADR 0096 decision 5: nothing checks that a design names real code. A box's module or function may not exist; a rule id in a design may have no code or no must-refuse test; a code file may belong to no design; a design page may break the section order. Kept by review only. | A gates worker: plain-code check in `tools/gates.py` (push gate and CI): every rule id in a design's rules table is in code and in a test name; every file under a code path in `flows.md` is in its design's code map; design sections in the ADR 0096 order. | designs drift from code without it |
| P225 | next | gates | ADR 0096 decision 6, design first: the push review does not ask whether the code follows the design. | A gates worker: add the question "does the code follow the design (boxes, rule ids, code map)?" to the push review's prompt (a new `*.vN.md`), with the design pages of the changed code paths as input. | design first is not checked |
| P223 | next | bim | W1.162 survey: no work-set job draws walls as a solid black fill, the only wall style the drawing reader reads today (bim-reader.md step 2). 4 of 8 hatch walls by type, the rest use grey fill, layered lines or two heavy lines. The survey read style on one ground floor plan per job only. | Before the drawing reader meets a real job: generated drawings with hatched walls first (drawing-survey.md, recommendation), then teach the drawing reader those styles; read the other sheet kinds' style when they are generated. | the drawing reader reads 0 of 8 work-set jobs' wall style as drawn |
| P137 | next | evals | Stage 5 (judge) reports its wrong-job control and judge noise by hand (E78): the ledger has no column for either, and no gate refuses a ledger row that has no control beside it (5-judge.md, last three rows). | Before the next scored rung on dictionary v2: a ledger column for control and noise, and `evals.ledger` refusing a node-judge row without them | needed before the next scored rung |
| P122 | next | evals | Baselines live on the laptop only (`~/bt-eval-runs/notes-v4`): a lost laptop loses every comparison. ADR 0034 (accepted): pack each baseline's per-line verdicts into git: ids, NRM 1 codes, kinds, units, quantities and hashes, no text (golden numbers cleared by the firm, Florin 2026-12-06); `evals.compare` reads a pack. | Build the pack writer and its no-text test; pack notes-v4 and notes-v4-r2 (8 work jobs, ADR 0036) and the P121 vector run; let compare read packs. Open: backup of the ideal sets' text outside git, so new runs can be judged after a lost laptop (Florin decides where). | baselines only on the laptop: one loss loses every comparison |
| P146 | next | evals | The drawn tag (ADR 0060) can miss: 30 of 83 measured firm lines tagged not drawn are right in at least one baseline draft (E81; F-007 R4 and R29 in 8 drafts each). | Needs a check that stays blind to our drafts: a person (or a third prompt given every page) looks at those lines' pages; never mend a tag from a draft. | the drawn tag shapes the headline score |
| P17 | next | gates | The review record and the branch name are written by the session being reviewed, so a session set on cheating can forge a record or name its branch `claude/gates-*`. W1.13's GitHub review closed this; ADR 0072 (W1.48) removed it, so the gap is open again. | Until then the manager reads every diff before a merge. Fix: sign records with a key no session holds, or run the review where no session can touch it again. | open again since ADR 0072; only the manager's diff read stands between a forged record and main |
| P175 | next | evals | The holdout (F-003, F-006, F-010) is never tagged (ADR 0060), so it has no drawings-only set and cannot be scored at all now (ADR 0073, W1.51). | At the next milestone: tag the holdout blind, once, build its set, Florin approves the log, score it; never tune on it. | no milestone score is due yet |
| P183 | next | evals | W1.57 (ADR 0079): the line check prompt is now `drawn_tag.v2` (drawn, implied, not shown), proven on the synthetic bench only. The work jobs' tags and drawings-only sets are still from v1 (unsure kept, implied lines removed as not_drawn). | On the laptop: re-tag the 6 work jobs with `python -m evals.drawn` (v2), rebuild the drawings-only set, Florin reads the new removal logs and approves. | scores still use the v1 removal; no real job tagged with v2 yet |
| P179 | next | evals | Bands (W1.52, ADR 0074): `qty_compare compare` runs McNemar on money for within 25% only; the line bands have McNemar per band (10, 25, 50%), the money bands do not. | Same per-band McNemar on priced lines when Florin names the target band. | the verdict band is still 25% |
| P180 | next | evals | Bands (W1.52): `judge_node` and `totals` still print "quantity right" (within 25%) and other word labels; only the ledger, `money_right` and `qty_compare` print bands. | Move each printout to the band words of `judge_flow.BANDS`/`CUM_WORDS` when next touched. | views, not the headline |
| P190 | next | evals | W1.61 (ADR 0081): the judge leaves a pair only it can see (F-007: firm "remote switched socket" 5.8.2 against our single sockets whose basis says "controlled by the remote panel"; expected {remote panel + remote sockets: 1 + 3 = 4}). Code cannot: two candidates of 5.8.2 nr, so `code_pull` forces nothing (`tests/test_code_pull.py::test_c5_remote_panel_pair_is_left_to_the_judge_and_code_forces_nothing`). Also: the F-007 rescore with the family pull not yet run. | A judge prompt case on the prompt bench (ADR 0080): the match prompt reads our basis; then a new `flow_match.vN.md`. On the laptop: rescore the work jobs with `--pull` (family rule), wrong-job control with `--pull`, McNemar on within 10%. | the pair stays not found; the family rule's real gain unknown |
| P178 | next | loop | The headless review rubrics do not yet say that a report, doc or scorer quoting or computing a full-set score is fix first (ADR 0073); gate files change only on a `claude/gates-*` branch, so W1.51 could not add it. | Add two rubric lines on a gates branch: context (a full-set score quoted as a result), code (firm lines read around `evals.run.firm_takeoff`). | AGENTS.md, method.md and evals.md carry the rule; the scorers refuse the full set |
| P221 | next | bim | The checked BIM model (`bim/bimmodel`, W1.161 part A) is held in memory only; nothing saves it as an IFC file. The drawing reader still writes its own IFC file (`bim/reader/write.py`). | Part B: the drawing reader adds through `BimModel`; one IFC writer from the checked BIM model replaces the drawing reader's own, with a test that a refused wall never reaches the file. | needed before part B's wall quantity |
| P222 | next | bim | Check 3 compares the wall's axis length with a printed length the drawing reader must already have turned into an axis length (a printed external dimension is often to the outer face); dimension strings (check 7) are kept but tied to no wall. | When part B reads dimensions: a dimension string names the walls it measures and to which face; check 3 then reads it from there, with tests. | part B reads printed dimensions |
| P226 | next | bim | Real-plan run (W1.168): the drawing reader finds walls only as hatched closed rectangles; F-002 (solid grey fill) and F-009 (two heavy lines, no fill) give it no walls, F-005 (layered lines, grey fill) only 3, F-012 (hatched, but not as one closed outline per piece) none. | Code to find walls in the survey's other styles (solid or grey fill, layered lines, two heavy lines, hatch not bounded by one path), each red first on a generated sheet in that style, then a re-run of the real plans. | 4 of 8 real plans give no or almost no walls |
| P227 | next | bim | Real-plan run: cavity walls are read leaf by leaf (F-007, F-008, F-011: candidates 97 to 102 mm thick, refused for thickness; F-008 one 701 mm), so a wall is two candidates or none. | Join parallel leaves with a cavity between them into one wall (the wall key's build-up), red first on a generated sheet with two leaves. | most external walls on hatched real plans are refused for thickness |
| P228 | next | bim | Real-plan run: F-013 has no text layer (text drawn as outlines), so no scale is read and the drawing stops; 98 hatched shapes were found. | A scale from the drawn scale bar or from a dimension's ticks against its outline text (code), or a question to the estimator; then the plan at 45 degrees (hatch angle measured from the wall, not the page). | 1 of 8 real plans stops on the scale |
| P229 | next | bim | Real-plan run: dimension rows are paired wrongly on real sheets: 30 of 34 dimension strings offered were refused for chain-sum (F-007 23 of 25), so no printed length helps the walls. | Pair a chain to its overall by the dimension lines and their ticks, not by number rows alone; red first on a sheet with 3 tiers and a grid. | printed lengths never reach the BIM model validator on real plans |
| P233 | next | bim | W1.174: the pixel finder reads only filled walls (hatch, grey, solid) in a picture; a picture whose walls are two thin lines with white between gives nothing, and scans and hand sketches are untested (design: bim-reader.md, "Picture pages"). | Only if a real picture page needs it: the same style as TwoLineFinder (P232) on lines found in the pixels, tested on code-drawn pictures first. | generic: some firms will send only pictures; F-002 (solid grey) does not need it |
| P235 | next | bim | W1.174: the pixel finder's tolerances (`pixel_*`) were set on code-drawn pictures and the Duplex picture only; no real picture page has checked them, and a pixel at 150 dpi is 8.5 mm at 1:50. | The F-002 real run (W1.174) is the first check; picture twins of the vector work-set plans (rendered outside git) would add 7 real styles. | tuned on generated sheets only |
| P236 | next | bim | W1.177: the core (L1, the resolver) should read Band geometry and printed spans only, but clashes still rank by the number of finders agreeing (`len(band.finders)`), which reads finder ids. | When the clash rule next moves: rank by evidence counts carried on the Band as a number, set before the core; a failing test on hand-made Bands first. | the layering holds everywhere else; one known leak |
| P230 | next | bim | Real-plan run: no storey closes on any real plan (0 of 8), because walls are missed; check 1 then refuses every close. | Follows P226 and P227; re-run after each. | the headline stays at 0 closed storeys until walls are found |
| P233 | next | bim | W1.173 diagnosis: on F-008 three outside walls are found only as short pieces between windows, numbered one by one, never as one wall. A clean wall with windows (pieces on the same faces) already joins into one wall (generated guard test), so the real cause is not reproduced yet: likely pieces whose faces differ (a lining or reveal) by more than `same_line_m`. | Trace the drawn pieces of one such wall, reproduce their face offsets on a generated sheet (red), then fix in a finder or in data; joining across an opening in the resolver is ruled out. | 3 of 14 walls on F-008 |
| P232 | next | bim | Second real-plan run (W1.171): TwoLineFinder's wall weights ("every band but the lightest") keep almost every line on real sheets (the lightest band is a hairline), so it pairs hundreds of non-wall lines: found 659 against 118 counted, 0 of 8 storeys closed. A third change to the same rule hits the stop rule. | A design choice for the manager and Florin: the wall weight from evidence other than line weight alone (the heaviest band that bounds hatch or fill, layer names, the AI labeller on a tie, or the walls' own outer ring), designed and frozen before the next run. | the two-line finder invents most walls on real plans |
| P219 | next | bim | Picture PDFs (scans, pages with no vectors) give the code-first reader no shapes to pull, so it finds no candidates on them; on F-008, 13 of 40 pages are pictures (ADR 0094, decision 9). | A way to find candidates on picture pages (for example: raster lines turned into vectors by code, or the AI pointing at a crop and code measuring there), with a design doc and a pass mark written first, before the drawing reader meets a real job. | the drawing reader cannot read a third of F-008's pages |
| P243 | next | evals | Section 29 is now in the private NRM copy (add-nrm2 branch), and W1.205 added `floor_finish.skirting_paint_m` (by length, girth band) to the dictionary (2.9) and the NRM 2 map. Still open: B-002's gaps GSK (skirting paint) and GR34 (door frames) are settled by the standard only in a new version of its answer key. | Re-measure B-002's skirting paint by length on the new node and its door frame decoration by the section 29 rules, then rebuild B-002's key as a new version (team, geometry check, byte proof). | B-002 GSK, GR34 |
| P244 | next | intake | Job discovery stage (ADR 0109, proposed, Florin 22 Dec): before measuring, read the whole upload and confirm with the estimator what the job is, the drawing register (latest revisions), the missing drawings and the scope. Each answer-key session does this by hand today. | A separate manager and team, later: code first (fingerprints, title blocks, cross-references), then the AI as a lead plus 2 readers; the 10 job cards are the ruler. | every new job |
| P246 | next | bim | The BIM model holds storeys and wall heights (W1.207), but the IFC file does not: `bim/reader/write.py` writes the drawing reader's own walls (no height: a plan gives none), not the checked BIM model. | With P221 (one IFC writer from the checked BIM model): write each `IfcBuildingStorey` with its elevation and each wall's height (`Qto_WallBaseQuantities` Height, or a body), only for numbers that are not missing, with a test that a missing height writes no height. | the first wall area from the BIM model in a file |
| P247 | next | bim | A floor whose parts sit on different floor levels (a wing a step down) cannot close as one loop: `close_storey` refuses it (`floor-levels`, W1.211), so that floor has no centre line or outer girth. | Design first: what one loop over two floor levels means for wall heights and floor areas; then hold it, with must-refuse tests for a part that is really another floor. | the first work job whose sections show a stepped floor |
| P248 | next | bim | Every opening held in a wall is taken off the wall's area (W1.216). NRM 2 work section 14 gives a least size below which a void is not taken off; that limit is not applied, so a small opening (a vent, a meter box) would be deducted when NRM would leave it in. | Read the limit in the private NRM copy; add it as a named rule on the NRM quantities (W1.160), with a test each side of it. | W1.160 starts, or a work job with openings under about 1 m2 |
| P249 | next | bim | The BIM model does not hold which face of a wall is the outside one, so `total_wall_areas` (W1.216) sums each wall on its mean face (axis length x height). An outer-face total (facing brick, render) is a little larger at outside corners. | On a closed floor the loop gives the outside; add an outer-face area per external wall and a total, with a hand-worked test. | the first NRM quantity that is measured on the outer face (W1.160) |
| P245 | next | evals | 7 item-list nodes for no-node lines wait on NRM text (W1.204, 22 Dec): scaffold, hoarding, waste skip (group 9.2), basement excavation (1.1.4), basement tanking and external membrane (1.1.5), swim spa (5.13), plus NRM 2 sections 1, 5, 11, 19, 32, 38. Their codes are not in the private NRM text, so they are not guessed. Also (W1.205): soffit insulation (upper_floor.rigid_insulation, used by B-004) has no NRM 2 entry: the NRM 2 insulation section is not in the private copy. | Add the NRM 1 and NRM 2 text for those sections to builders_takeoff_nrm (Florin's copy); confirm each code by section number; then add the nodes as a new dictionary version and re-measure the lines (team plus geometry check). | F-009, F-011, F-012, F-013 no-node holes |
| P250 | later | bim | An arched opening is held as its rectangle to the crown, assumed with a question (W1.216): the area taken off is a little too big by the two corners above the arch. | Hold the springing height and the rise as Values; area of the true shape; the rectangle only when they are missing. | a work job where arched openings are more than about 2% of a wall line |
| P251 | later | bim | `wall-foot` (W1.219) looks at the storeys held when the wall is added. A storey of the same part added below afterwards is not checked against walls that already give a foot below their floor level, so that strip could be held twice. | On `add_storey`, refuse a storey that lies below a held wall with a foot below its floor in the same part, or check it at the close; with a must-refuse test. | a drawing reader adds storeys in any order, or a basement is added after the ground floor |
| P254 | later | gates | `push_args_problem` compares whole flag names, but git accepts short forms: `--del` is not refused where `--delete` is, so a session could delete its own remote branch. Found by reading the code, 26 Dec. (P252 and P253 are taken on an open branch.) | Refuse any prefix of a refused flag; a must-refuse test each. | gate hardening; no slip seen yet |
| P242 | later | evals | Drawing revisions (Florin, 22 Dec): when the architect issues a new set after the bid, we re-measure everything. | Find the delta between revision 1 and revision 2 of a job's drawings and re-measure only what changed. Test data: B-004's older revisions, left out by the lead's latest-revision pick; they stay in the firm's drawings folder in S3, never moved or deleted. | B-004 older revisions |
| P231 | later | bim | The real-plan counts are by eye, once, by one worker (F-002, F-008, F-009, F-013 marked low confidence in S3). | A second count by another person or session, blind to the first and to the drawing reader's results; disagreements settled before any change to the counts, with Florin's yes. | the counts are the denominator of the headline |
| P220 | later | ui | A job page for the estimator: drawings grouped by kind (floor plans, elevations and sections, roof plans, schedules), a progress bar and a status per drawing, and four counts on top (in progress, ready to check, done, needs your action). An idea seen in another product; our own words and design. | Design it when the route drafts a whole job and a firm needs to follow a run. | no UI until the route drafts a job |
| P218 | later | gates | ADR 0090 (accepted) keeps firm data in `parts.sqlite` files; `.gitignore` has `*.sqlite`, but the hook's `BLOCKED_EXT` (`tools/gates.py`) does not list `.sqlite` or `.db`, so `git add -f` would pass. | Add `.sqlite`, `.db` to `BLOCKED_EXT` with a test, when the parts stage is built. | no `.sqlite` written yet; needed before the build |
| P193 | later | evals | W1.65 (ADR 0081): the one-candidate pair needs the firm text to name our item (`judge_flow.names_item`, plain word match). A firm line naming our item in passing ("brickwork up to DPC" on a strip line) can still pair; a firm line naming the item in other words loses the pair. `WORD_ALIAS` holds one row (dpc ~ damp). | On the laptop: rescore the work jobs with `--pull`, list every `paired` and every one-candidate group refused by the word check; each wrong pair or lost same-item pair a golden case, then a `WORD_ALIAS` row or a rule change. | a wrong pair or a lost pair, unseen until a deep dive |
| P196 | later | evals | W1.66 (ADR 0081): `judge_flow.COMPOSITE_WORDS` names nine composite nodes by their parts, our own words from the dictionary, checked on synthetic T-L1-13 only. Wide words ("floor", "concrete", "roof") can name another item of the same sub-code and unit; item-unit rows make no quantity group today. | On the laptop: rescore F-002 and the work jobs with `--pull`; confirm the F-002 build-up pairs again and list every pair a composite word made; a wrong one a golden case, then the word out. | a wrong pair by a wide part word, unseen until a deep dive |
| P176 | later | evals | `approve` in `evals.drawn_set` records who read the removal logs, but any session can run it; nothing proves Florin read them (W1.51). | If it is ever misused: approval through a file only Florin writes, or his reply in chat logged by the manager. | the manager shows Florin the logs; the rule is in AGENTS.md |
| P177 | later | evals | The drawings-only set drops removed rows from an `.xlsx` sheet; a formula that pointed at them keeps its cached value, and Excel may ask to repair the file (W1.51). | Write the set as CSV per sheet if Excel use is ever needed. | only our reader reads the set |
| P2 | later | gates | The secrets check is a short list of patterns, not a full scanner. | Add a proper scanner in CI if the repo grows. | gate hardening; no slip seen yet |
| P7 | later | review file | No register file yet (ADR 0004, decision 9). | With the first firm pilot. | with the first firm pilot (ADR 0004) |
| P8 | later | review file | NRM 1 codes are checked for shape only, not against the NRM list in our private store. The example uses group-element codes. | Check against a code list kept outside git. | waits for the estimator's sessions (W2.4) |
| P10 | later | review file | Units (m, m2, m3, nr, item, t) and the basis words are our guess. | Estimator review session 2, question 2. | waits for the estimator's sessions (W2.4) |
| P15 | later | loop | Small gaps from review 1: next_id adr ignores git history; the secret check skips gates.py and its tests wholesale; "Next free" is typed by hand. | Loop engineer, after W1.8. | loop or tooling gap; no harm seen yet |
| P16 | later | gates | Bash writes to gate files are caught by shape (`>`, `sed -i`, `cp`, `rm`, `git checkout --`, `python -c`). A script file or `curl` to the GitHub API can still write; the commit gate, push gate and CI catch the commit, not the write. | Widen when a real slip shows up. | gate hardening; no slip seen yet |
| P18 | later | gates | CI accepts a `skipped` record without re-checking the skip rule, and checks no record on `main` (Florin's merge is the gate there). | Recheck the skip rule in CI with W1.13. | gate hardening; no slip seen yet |
| P20 | later | gates | The failed-review cap counts committed records. Before a push, a worker could rewrite local history to drop its `fix first` records. Once pushed, CI refuses changes to records. | Keep the count in GitHub with W1.13. | gate hardening; no slip seen yet |
| P21 | later | gates | A SyntaxError in `tools/gates_boot.py` itself still locks the session out (every hook call fails, Edit too). | Write the boot file to a temp path, `py_compile` it, then move it into place; or a CI-only test. | gate hardening; no slip seen yet |
| P22 | later | gates | The Principal-Review merge rule (push gate and CI) needs the reviewed `claude/gates-*` branch in `origin/` refs. The merging session must `git fetch origin claude/gates-<item>` first, or the push is refused. | Say it in the merge step of the brief template, or fall back to checking the merge's second parent only. | gate hardening; no slip seen yet |
| P25 | later | review file | W1.10 added required drawing fields (file, sha256, pages) but kept the schema name `review.v0`: no review file exists outside our tests yet. | Name a new schema version once "released" is defined (P12). | rename with P12 and P164 |
| P27 | later | take-off | Step 2 leaves `answers.json` in the job folder after saving, and the builder's spoken answers are summarised by Claude, not recorded word for word. | Decide with the estimator (W2.4) whether to keep, rename per version, or delete it. | older skill route; estimator decides |
| P29 | later | gates | `python3 -c` code that only reads a path under `reviews/` (or a gate path) is treated as a write and blocked. Safe, but a false positive. | Parse the code for open-for-write calls, or leave it: reads work with `cat`/`grep`. | gate hardening; no slip seen yet |
| P39 | later | gates | The merge gate (W1.22) checks the PR, then the merge runs: without `-f sha=<head>`, a commit pushed in between could be merged unchecked. | Make `-f sha=` required once ADR 0011's command is amended. | gate hardening; no slip seen yet |
| P55 | later | evals | Source check: "found" means half or more of the cited figures and labels are on the cited pages (MIN_SHARE 0.5). Worked figures cannot be told from misread ones by code. | Calibrate against the tester's manual marks (two Hertsmere checks so far); hand the leftovers to the judge. | eval detail; not on the scoring path now |
| P56 | later | evals | The PDF reader takes every glyph as 0.55 of the font size wide and does not read font widths; fake-bold text (each glyph drawn twice) comes out doubled. Numbers on 33 of 37 public pages match pdftotext. | Read /Widths if a firm's drawings need it; drop a glyph drawn twice in the same place. | eval detail; not on the scoring path now |
| P57 | later | evals | Tolerances (5% for m and m2, 10% for m3 and t, exact for nr and item) and words.json are our first guesses. | Tune with the estimator (W2.4) and version them with the golden set. | eval detail; not on the scoring path now |
| P75 | later | evals | The plain contestant stands in for the customer, but not exactly: he uses claude.ai with PDFs attached; ours is Claude Code headless, which reads PDFs through Read/pdftotext, and may still load the laptop's user-level CLAUDE.md, skills and plugins (no flag turns those off here). Its free-text sections are not mapped, so it pairs with any section; lines with units we cannot map are dropped before scoring (counted as unit_not_mapped). Only one prompt wording (v1), one run per job: no spread. | Run it on a clean user profile; compare once by hand with a claude.ai run on one job; run each job twice to see the spread. | eval detail; not on the scoring path now |
| P98 | later | method | The rule cards (ADR 0025) cover 60 codes: the map's 53 plus 1.1.2, 5.1.2, 5.4.4, 5.6.2, 7.3.1, 8.4.3, 8.8.1. They leave out NRM's percentage additions (testing, commissioning), most "details to be stated" lists, group 9 below summary level, and codes a house or extension job does not use (curtain walling detail, lifts, specialist services). Ground floor insulation sits in 1.1.3 on our guess (NRM does not name it there). | Add a card when a job needs a code that has none; read its line range on the laptop and restate it. | method gap; add when a job needs it |
| P99 | later | method | The own-words test compares each card only with the NRM text in its own line range, by 7-word runs; a phrase copied from another part of NRM, or a close paraphrase, is not caught. No person has read the cards against NRM yet. | An estimator reads the cards once against NRM on the laptop; widen the test to the whole text if it stays fast. | method gap; add when a job needs it |
| P105 | later | evals | Holdout job F-010 went to Eddie on 2026-12-03 for his own agent's test (Florin: "prepare it for edi"). Our agent is still never tuned on F-010, but his output on it must not feed back into our prompts or rules. | Score his F-010 output for comparison only; never read its lines while changing our skills. If that slips, swap F-010 for another job in the holdout (new ADR). | standing holdout rule; nothing to build |
| P123 | later | loop | The terminal tool (`mcp__terminal__run_in_terminal`) has no PreToolUse matcher, so a git push or a write to a gate file typed there skips the gate. Found in the P117 principal review, 2026-12-06. | Add it to the hook matcher with the PowerShell allowlist rule (reads only), or refuse it outright; test that a push there is blocked. | loop or tooling gap; no harm seen yet |
| P125 | later | loop | Windows path forms get past the gate's path check (`gates._rel`): `\\localhost\c$\...\tools\gates.py` and `\\?\C:\...` (Python 3.11+). Local only: CI still catches a committed gate-file change. Found in the P117 review, 2026-12-06. | Resolve UNC and `\\?\` forms to the drive path before comparing, or refuse them; test both. | loop or tooling gap; no harm seen yet |
| P126 | later | loop | git that runs a program or writes a file through config or a short option: `git -c diff.external=...`, `-c core.fsmonitor=...`, `git config diff.external` or `--file <gate file>`, `git archive -o`, `git format-patch -o` or `--output-directory`, `git bundle create`. Overlaps P16. Found in the P117 review, 2026-12-06. | Refuse config keys that name a program (diff.external, core.fsmonitor, core.pager, *.textconv, ...) and output options of archive, format-patch and bundle that land in the repo; tests for each. | loop or tooling gap; no harm seen yet |
| P129 | later | loop | This laptop has git 2.26.2; ssh commit signing needs git 2.34 or later, so `test_record_commit_signed_like_git_commit[True]` does not run here. Fix: install Git for Windows 2.34 or later (needs the user's own installer: winget is blocked for this account). | Florin installs git; the test then runs in the default suite | needs Florin to install git on the laptop |
| P130 | later | evals | An element-total view for the estimator (one size per NRM 1 element: layers once, splits add, the `size` rule of `evals/totals.py`) is not in the take-off file. Measured 8 Dec (W1.33 step 1): on the 4 Dec drafts it lifts closeness to the firm only 39% -> 43%, so it was not built. | Build it once steps 2 and 3 of W1.33 have closed more of the gap, if the estimator wants totals per element. | measured small gain; build if the estimator asks |
| P131 | later | evals | Quantities by group (`evals/qty_groups.py`) is a diagnostic only: one vote per NRM 1 group, grouping errors seen by eye (part of the building paired with the whole), not in the ledger, and a gap the documents cannot settle still counts as a miss. | Measure grouping noise (two runs), then decide whether it replaces qty ok on same pairs and how \"documents don't say\" items are scored. | diagnostic only |
| P153 | later | evals | A job's two judges run one after the other because they share flow-memo.json (d2 reuses d1's answers for a group whose shortlist is word for word the same). Run at once, the 6-job rung dry run drops from 86.5 to 79.3 min, but d2 would ask afresh where it now remembers: a change to the judge, not to speed only (13 Dec). | A judge change with its own rung (ADR 0036), if the 7 min matter | only 7 min a rung |
| P154 | later | loop | The full suite takes 26.5 min with 4 workers on the loaded laptop (13 Dec, 1,479 tests). 28 of the slowest 30 are test_gates.py and test_sync.py (24 to 61 s each): each builds real git repos, pushes and review runs, and the setup of several is 30 to 52 s. test_hook_watchdog_kills_children_and_blocks fails under load (its child's beat file not written in time) and passes alone (55 s); a run of it in another worktree leaked two endless child processes (killed). | A gates-branch item: one shared bare repo per session (fixture scope), marks to run gate tests apart, and the watchdog test waiting on its beat instead of a fixed time | test suite speed; gates-branch item |
| P166 | later | gates | W1.40's transition rule (`parking_judged`) skips a commit whose first parent has no parking-lot file at all, so a lot created from nothing is not judged at that commit (push review, 14 Dec). The tip and later commits are still judged. | Judge a commit whose parent has no lot as new format. | edge case: the lot always exists; the tip is judged |

## Dropped

Stale, superseded or no longer wanted. The ID stays taken.

| ID | Why dropped | Date |
|---|---|---|
| P19 | the integration branch is gone: PRs merge straight into main (manager or Florin) | 2026-12-17 |
| P30 | the integration branch is gone: PRs merge straight into main (manager or Florin) | 2026-12-17 |
| P32 | the integration branch is gone: PRs merge straight into main (manager or Florin) | 2026-12-17 |
| P33 | the integration branch is gone: PRs merge straight into main (manager or Florin) | 2026-12-17 |
| P40 | the integration branch is gone: PRs merge straight into main (manager or Florin) | 2026-12-17 |
| P43 | the integration branch is gone: PRs merge straight into main (manager or Florin) | 2026-12-17 |
| P164 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P100 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P114 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P104 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P12 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P9 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P101 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P163 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P167 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P168 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P169 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P170 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P151 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P119 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P135 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P121 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P145 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P143 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P150 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P139 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P160 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P172 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P194 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P195 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P191 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P182 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P165 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P173 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P174 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P200 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P201 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P186 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P188 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P204 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P206 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P205 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P203 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P212 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P213 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P209 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P207 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P214 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P217 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P215 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P211 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P202 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P197 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P192 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P3 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P5 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P6 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P34 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P35 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P36 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P37 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P38 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P44 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P46 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P47 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P48 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P49 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P50 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P51 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P52 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P59 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P60 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P66 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P67 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P68 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P71 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P72 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P73 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P85 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P86 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P87 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P81 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P89 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P90 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P92 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P95 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P96 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P97 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P102 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P103 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P106 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P110 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P111 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P112 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P113 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P115 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P136 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P144 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P147 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P152 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P171 | removed with the old route and plugin (ADR 0095, W1.152) | 2026-12-17 |
| P41 | the GitHub review it re-ran is gone (ADR 0072, W1.48) | 2026-12-14 |
| P42 | the CI reviewer it skipped is gone (ADR 0072, W1.48); the merge gate now needs the head's ship record | 2026-12-14 |
| P23 | older skill's measuring rule; the house route measures printed figures and the ruler (ADR 0044) | 2026-12-14 |
| P24 | NRM 1 2.5.1: no deduction for openings (P119 fix B dropped, ADR 0050) | 2026-12-14 |
| P26 | the evals score the house route; the older skill is not the scored route | 2026-12-14 |
| P31 | nothing to do: its own plan is None | 2026-12-14 |
| P54 | run noise done (ADR 0036, two drafts a side); a calibration table is not planned | 2026-12-14 |
| P58 | the evals run the house route, not takeoff.loop; the loop ran on the golden set 3 Dec (W2.7) | 2026-12-14 |
| P61 | word matcher superseded by the model judge (pair judge) | 2026-12-14 |
| P62 | superseded: the pair judge splits packages into pieces and sums by item | 2026-12-14 |
| P63 | word matcher superseded by the model judge | 2026-12-14 |
| P69 | loop run on the golden set 3 Dec (W2.7); the house route is the scored route | 2026-12-14 |
| P70 | decided: NRM 1 is the procedure (ADR 0030, AGENTS.md) | 2026-12-14 |
| P79 | the 4 Dec demo is done; the live page is the customer view | 2026-12-14 |
| P80 | the 4 Dec demo is done; the live page is the customer view | 2026-12-14 |
| P88 | re-run of the old loop; the house route is the scored route | 2026-12-14 |
| P82 | loop checklist; the house route uses dictionary v2 and the key set | 2026-12-14 |
| P83 | loop checklist; the house route uses dictionary v2 and the key set | 2026-12-14 |
| P84 | loop checklist; the house route uses dictionary v2 and the key set | 2026-12-14 |
| P107 | superseded by the pair judge (headline) and node judge (ADR 0056) | 2026-12-14 |
| P109 | log of 4-5 Dec house tuning; superseded by the method and the ledger | 2026-12-14 |
| P117 | duplicate of P129 (its only open part) | 2026-12-14 |
| P127 | limit changed since: pytest gets 1200 s (measured 12 Dec) | 2026-12-14 |
| P132 | superseded: count once is the pair judge's headline rule (method.md) | 2026-12-14 |
