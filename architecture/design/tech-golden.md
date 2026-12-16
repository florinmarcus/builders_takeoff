# Technical golden set: synthetic jobs with known answers (design, W1.34)

> Where am I: [map](../README.md) → [method](method.md) → **this page**.

Status: **L1, L2, L3 and L3B built** (13 and 14 Dec 2026, W1.34): `tests/test_tech_golden_l1.py`, `tests/test_tech_golden_l2.py`,
data under `tests/tech_golden/`; L3: `tests/tech_golden/l3/`, `tests/test_tech_golden_l3.py`. Each level is built and reviewed on its own.

The business golden set (the firm's jobs, on the laptop) tells us whether we are **good**. It cannot tell us whether
our code is **right**: its answers are a person's take-off, with habits, double counts and work not on the
drawings. This set is the opposite. Small jobs we invent, where every answer is known exactly, so a wrong number
can only be a bug.

```mermaid
flowchart LR
    subgraph git["in git: synthetic, no firm data"]
        l1["L1 judge and score<br/>invented lines, known %<br/>plain code, seconds"]
        l2["L2 inventory and house logic<br/>mocked transcripts<br/>plain code, seconds"]
        l3["L3 box house PDF<br/>drawn by code at test time<br/>full route with Claude, minutes"]
    end
    subgraph laptop["laptop: the firm's jobs (ADR 0030)"]
        work["work set<br/>6 jobs scored"]
        hold["holdout<br/>milestones only"]
    end
    l1 --> l2 --> l3 --> work --> hold
```

## The three levels

| Level | What it proves | Inputs | Runs | Time | Pass |
|---|---|---|---|---|---|
| L1 | the scorer counts right: count once, units, storeys, tolerance, wrong-job control, McNemar | invented firm lines, our lines, and the judge's verdicts given (no model) | `pytest -m tech_l1`, in every pytest run and the push gate | about 4 s | every case gives its exact planted score |
| L2 | the inventory and house code: schedule rows, legend, finishes per storey, questions instead of guesses | mocked transcripts, canned model answers | `pytest -m tech_l2`, in every pytest run and the push gate | about 8 s | entries, counts and questions exactly as planted |
| L3 | the whole route end to end: scan, inventory, house, draft, judge | a tiny PDF drawn by code; stored runs (transcripts and the model's answers) | replay: `pytest -m tech_l3`, in every pytest run; live: `pytest -m "live and tech_l3"`, opt-in, on the laptop | replay under 1 s a run; live about 7 min | every quantity within its tolerance, no line missing, no guess unflagged |

Nothing of a firm's is in this set: the line text is our own generic words, the jobs are numbered `T-xxx` (never
`F-0xx`), and the L3 PDF is never committed (the gate blocks `.pdf`): code draws it the same bytes each time, and its hash is
stored. Both levels together:
`pytest -m techgolden`. The scorer's readers find jobs by `evals.run.JOB_RE` (`F-` and three digits), so an L1 case
is written to a temp folder named `F-9xx` (an invented range, never a firm's id); its id in git stays `T-L1-xx`.

## L1: judge and score, plain code

Each case is a JSON job under `tests/tech_golden/l1/`: firm lines (with NRM code, unit, quantity, area tags, money
share), our lines, and the matches a pair judge would give. `tests/tech_golden/l1.py` writes them where the scorer
reads them (ideal set, `nrm-tags.json`, `kind-tags.json`, `area-tags.json`, weights, our `takeoff.csv`) and saves the
matches as the judge's own memo (`flow-memo.json`, keyed as `judge_flow.match` keys a piece), so
`judge_flow.judge_job` runs whole with a model call that fails the test if it is ever made. Then
`qty_compare.rescore` (plain, once, each with and without the storey join), `money_right.job_money`,
`ledger.qty_rows` and, for the McNemar case, `qty_compare.compare` and `evals.compare`. The planted score is the
headline mode (pair judge, count once); every other mode is asserted beside it.

```mermaid
flowchart LR
    case[("T-L1-xx.json<br/>firm lines, our lines,<br/>given verdicts")] --> sc["the real scorer<br/>judge_flow, count_once,<br/>qty_compare, compare"]
    sc --> got["score"]
    exp[("planted score<br/>and trap")] --> eq{"equal?"}
    got --> eq
    eq -- no --> bug["scorer bug:<br/>the trap names it"]
```

The item tolerance is the code's (`judge_flow.qty_right`): an item group is right when our total is within 25% of
the firm's, bound included. The 5% m2 tolerance (`score.TOLERANCE`) is the pair check beside it (`qty_ok`).

| Case | Planted score (once) | Trap | A scorer bug it catches | Other modes asserted |
|---|---|---|---|---|
| T-L1-01 | 100% | tolerance edge: items exactly 25% over and 25% under (right); the twin 25.1% over (75%). Pair check: 4.9% off ok, 5.1% not | the bound read as < not <=, per line not per item; pair tolerance the wrong way | all modes 100%; money 1.0, twin 0.6 |
| T-L1-02 | 75% | unit mismatch: windows m2 (firm) against ours in nr with a sourced `also` m2; door linings m (firm) against our nr; one firm `item` line | `also` ignored (then 50%), a unit gap as our loss, an item line in the base | money 0.7895, different unit 0.2105 |
| T-L1-03 | 50% | storey split: firm ceilings per storey; our GF, FF and "all" lines in one item. Firm skirting for the whole house paired with our GF line only | the "all" line counted on top of the storeys; the storey join (ADR 0059) joining wrong | plain 0%, plain+join 25%, once+join 75% |
| T-L1-04 | 25% | double count: the firm writes one wall twice, inner and outer leaf, against our one cavity wall | count once not applied (plain gives 0%) | plain 0% |
| T-L1-05 | 0% | wrong job: another, smaller house's draft; the judge finds every kind of work | found (100%) taken for right | every mode 0% |
| T-L1-06 | 50% | generic node (node judge): half the items sit only on `ext_wall.general_m2`, `int_wall.unspecified` | the generic-node rule (E49, E79) not applied | plain 50%; ledger mode `node-once` |
| T-L1-07 | 75% | rule 4 guess: one right quantity rests on an assumed trench width. Draft v13 flags it; stripped of its flag, `keyed.check_v13` refuses the line | an unflagged assumed line passing the draft check. The score does not read flags: rule 4 is enforced at the draft | all modes 75% |
| T-L1-09 | 100% with `--pull`, 50% without | split sockets: firm 8 nr (5.8.2); the judge pairs our 2 nr line, our 6 nr line of 5.8.2 is in no group; our cable (5.8.2, m) too. Control: a smaller house's 1 nr paired, 7 nr unmatched | the item compared on a part of our count (over 50%); a line of another unit pulled; the wrong-job control rising unseen (0% to 50% with the pull; `control_rises` flags it) | mode `once+pull`, money 1.0; a node-judge file refused |
| T-L1-10 | 100% with `--pull`, 0% without (ADR 0076's rule: 33%) | same sub-code, other item: firm towel rails 3 (5.6.1), shower 3 (5.1.2), floor build-up 20 m2 (1.1.3). Ours: towel rail 2 (paired) + towel warmer 1 (5.6.2), radiators 6 (5.6.1); shower tray 2 (paired) + level shower 1, screen 1 (5.1.2); build-up 18.5 m2 unpaired, the firm group has none of ours. Control: another box house, towel rail 1, tray 1 paired; radiators 9, screens 2, build-up 42 m2 unmatched | a pull by sub-code (radiators into the towel rails: 8 against 3; the screen as the shower); a family member left out; one clear candidate left not found; the wrong-job control lifted (ADR 0076's rule: 0% to 33%; this rule: 0%) | mode `once+pull`, `code_pulls` 2, `code_pairs` 1, money 1.0; control 0% plain and with `--pull` |
| T-L1-11 | with `--pull`: within 25% 2/3, 1 not found (old code: within 50% 3/3) | one candidate, other item: firm strip foundation 77.45 m (1.1.1), ground floor build-up 37.0 m2 (1.1.3), upper floor insulation 60 m2 (2.2.1), the judge pairs none. Ours, each the one candidate of its sub-code and unit: a DPC 104.45 m on `ext_wall.dpc_m` (2.5) written under 1.1.1; build-up 32.4 m2 (`low_floor.build_up_m2`); insulation 48 m2 (`upper_floor.mineral_wool_insulation`) | a one-candidate pair on code and unit alone (the DPC as the strip foundation, 34.9% off); a rule so tight that same-item pairs are lost | `code_pairs` 2 (B1, INS), never the DPC |
| T-L1-12 | with `--pull`: within 25% 2/3, 1 not found (W1.63 code: within 50% 3/3) | T-L1-11 in the real F-007 v3 shape: our DPC 104.45 m on `fnd.dpc_m`, which the dictionary places in 1.1.1, the firm strip foundation's own sub-code and element; build-up 32.4 vs 37.0 m2 (1.1.3), floor insulation 48 vs 60 m2 (2.2.1) | a one-candidate pair on the same element and sub-code but another item; a word check so tight that same-item pairs are lost | `code_pairs` 2 (B1, INS), never the DPC |
| T-L1-13 | with `--pull`: within 10% 1/3, within 25% 2/3, 1 not found (W1.65 code: 0 pairs, 3 not found) | a composite node named by its parts: firm 1.1.3 m2 "slab on hardcore and blinding, DPM, insulation, screed" 37.0 (no "build"); firm 2.1.5 m2 timber frame wall panels 120 (no "kit"); firm strip foundation 77.45 m. Ours: build-up 32.4 (`low_floor.build_up_m2`), kit 115 (`timber_frame.kit_m2`), DPC 104.45 m (`fnd.dpc_m`, 1.1.1) | a word check that knows only a composite node's stem word (F-002 build-up lost); an alias so wide the DPC pairs the strip; a word table that joins two "system" nodes | `code_pairs` 2 (B1, TF), never the DPC |
| T-L1-08 | p 0.0391 | McNemar: 10 firm lines, two drafts a side; B wins 8, loses 1; one line flips between A's own drafts | a wrong exact p (2 x 10 / 512), a flip counted as a change, noise not from A's two drafts | `qty_compare.compare` by cluster and by line, `evals.compare` (judge v2), ledger rows |

## L2: inventory and house logic on mocked transcripts

One invented job, `T-L2` (`tests/tech_golden/l2/T-L2/`), as the scan would leave it: nine page transcripts, the
job's page list, and the model's answers saved as files (`keyset-answer.json`, `house-answers.json`), so the code
runs with no model: `extract.keyset.build` (one canned call), freeze, the rebuild rules `rung5`, `sheetroles`,
`citeviews` through `keyset.rebuild`, `extract.fillcheck` (test 1), `evals.drawing_tags` on invented firm placements
(test 2), and `extract.house8.build` (canned frame and entries calls).

```mermaid
flowchart TD
    tr[("mocked transcripts<br/>door schedule: 7 doors, 3 types<br/>services legend: 5 items<br/>finish schedule: 4 rows, 2 storeys<br/>one plan with no scale")] --> rows["extract.schedules<br/>rows by code"]
    rows --> ks["extract.keyset<br/>with a canned answer"]
    ks --> fc["extract.fillcheck<br/>(test 1)"]
    ks --> h["house checks<br/>with a canned house"]
    fc --> e1{"misses named:<br/>the legend item left out"}
    h --> e2{"no scale: a question,<br/>never a number"}
    ks --> e3{"3 door entries,<br/>expected counts 3 + 2 + 2"}
```

| Planted | Expected (asserted) |
|---|---|
| door schedule of 7 doors in 3 types over 2 pages (`D06` on the continuation page, `1D07` with a storey prefix); the canned inventory lumps the cupboard doors with the room doors | `rung5` splits them: `int_door.room_none` 3 (`1D07` on ff by its prefix), `room_fd30` 2, `cupboard_or_store_none` 2, each with its marks |
| a services legend of 5 items; the canned inventory lists 4 and leaves the fifth on the catch-all `5.8.other` | test 1 names it ("held only by catch-all"); after `rung5` a `power.fused_spur_nr` entry with a locator question, and test 1 has no miss but the skirting on gf and ff (W1.64, ADR 0082: rooms drawn, no skirting named or listed) |
| a room finish schedule of 4 rows over 2 storeys | floor, wall and ceiling finish entries on each storey; without the ceiling entry test 1 names both storeys |
| a garden room sketch with no scale and no figures | the house answers a question for the entry it sources, no quantity; a number read off it must be refused (xfail, P138) |
| a repeat view of the ground floor (furniture layout) | its role is check (stair, partitions), never a source |
| a canned inventory that cites a label only found in a page's notes | `check_keyset` fails it, by name, and freeze refuses it |
| test 2 on 12 invented firm lines | v1 named 9, exact 7, same unit 6; after the rules exact 9, same unit 8; one unit gap (windows in nr); the floor tiles and emulsion are named on the finish schedule (P140) |

### L2 rule cases (`tests/test_tech_golden_l2_rules.py`)

One case per inventory rebuild rule, through `keyset.rebuild` (the change log path), on T-L2 with one planted edit.

| Rule | Planted | Expected (asserted) |
|---|---|---|
| `pertype` | the door schedule's marks headed "Door Ref" | 4 door entries by size and rating, marks 1D07 and D01, codes per type (P141) |
| `named` | two usual items frozen; a notes line then names the manifold | the manifold listed on that page, type to confirm, type and locator questions; the fire seal stays usual |
| check (E80) | a usual item a notes line already names | the build fails it by name; never frozen |
| `legendnr` | the downlight legend row on an item node (strip lighting) | moved to `lighting.downlight_nr`; the item entry retired into it |
| `finishrows` | a setting-out datum row on the finish schedule, on the catch-all | `rows_not_ours` with its reason; the catch-all a question |
| `also` | none (the canned inventory) | brick and partitions also in m, windows and clay tiles also in nr; doors and WC none |

Not yet a case: the drawn flag (drawings-only headline, ADR 0060): its code (`evals/drawn.py`) is not merged.

### Bugs L2 found (strict xfail, parking lot)

| Id | Where | What |
|---|---|---|
| P138 (fixed) | `extract/house8.py` | a quantity read off a sheet with no scale and no figure was kept (only figures of 3 or more digits are grounded, and ungrounded figures sit in `_meta`). Now `measurement.validate.blind_sheets` (blind pages from `house8.blind_pages`; W1.36): a measured quantity whose every source is such a sheet fails the call (2 fixes in its own session, then `ModelAnswerError`: the job's house stage fails, ADR 0064); 0 of about 5,000 real v13 quantities hit it (rules register) |
| P139 | `extract/keyset_rules.py` `cite_views` | a sheet checks an entry when the node's words are on it, type values included ("room", "none"): the garden room sketch checks the room doors; "Timber stair" checks the timber floor |
| P141 (fixed) | `extract/keyset_rules.py` `MARK_COL` | rule `pertype` missed a mark column headed "Door Ref" (also "Door No.", "Window Reference" on real jobs), so the marks became type cells and every door its own type, named by its row id. Found by the new pertype case; F-012 real schedules: 29 doors in 29 types, true 18 |
| P140 (fixed) | `evals/drawing_tags.py` `sheet_words` | test 2 showed a finish schedule's groups but never read its words, so a finish named only there was "not named". Now each inventory schedule's pages count for the groups its kind shows |

L1 found no scorer bug.

### T-L2-W: the wall-picture reader (built, W1.34 house v14)

A 1:50 ground floor plan drawn by code as `extract.wallpic.read` would leave it (no PDF, no model):
`tests/tech_golden/l2/tl2_wallpic_plan.py` draws it and computes its known runs; `test_tech_l2_wallpic.py` runs
`wallpic.from_data` on it. Each trap is a bug the reader had on a real flattened plan.

| Planted | Expected |
|---|---|
| crossed and one-way hatched block walls, a stud wall with board lines | each run by kind within 50 mm |
| the stud wall's faces broken in three, its board lines one long line each | still a stud wall (no midpoint judging) |
| two stud walls 200 apart, a radiator by one face | two walls, never one wide one or a third across the gap |
| a dimension with ticks and extension lines beside a furniture edge; a fitting with three diagonals | not walls |
| two masonry leaves side by side inside the outline | one cavity wall, `separating`, not two partitions |
| a key with a swatch per row, away from the plan | each kind takes its key row; the swatches are not a plan |
| W1.60 key-4 page (`tests/test_wallpic.py`): two storeys 10 x 8 m; key of 4 rows (brick and block A one-way hatch, block B crossed, stud board), the stud row's words over 2 lines, a Comments cell under the key | 4 key rows (wrap joined, Comments none); `kinds_ambiguous` `["hatch"]`, the FF hatch run `ambiguous` and the plan's doubt asks; runs by kind per storey within 0.1 m |

## L3: a box house drawn by code, through the full route

One small house, `T-L3`, drawn as a vector PDF by a script at test time: plan, four elevations, one section, a
door and window schedule, all at 1:100 with a scale bar and printed dimensions.

```mermaid
flowchart LR
    gen["tests/tech_golden/l3/draw.py<br/>writes T-L3.pdf to a temp folder"] --> scan["1 scan"] --> ks["2 inventory"] --> house["3 house"] --> draft["4 draft"] --> judge["5 judge vs<br/>the known take-off"]
    known[("T-L3 known take-off<br/>in git, computed by code")] --> judge
    judge --> pass{"every line found,<br/>within tolerance,<br/>no unflagged guess?"}
```

The house: 10 x 8 m outside, one storey 2.4 m to the ceiling, 300 mm cavity walls, 4 windows of 1.2 x 1.2 m, 2 doors
of 0.9 x 2.1 m, a flat roof, strip foundations shown on the section. The known answers are computed by the same
script from the same numbers, so drawing and answer cannot drift:

| Item | Known answer (from the script) |
|---|---|
| external wall girth (centre line) | 2 x (9.7 + 7.7) = 34.8 m |
| external wall area, gross | 34.8 x 2.4 = 83.52 m2 |
| openings | windows 4 x 1.44 = 5.76 m2; doors 2 x 1.89 = 3.78 m2 |
| external wall area, net of openings | 83.52 - 9.54 = 73.98 m2 |
| windows, doors | 4 nr; 2 nr |
| floor area inside the walls | 9.4 x 7.4 = 69.56 m2 |
| roof (flat, to the outside face) | 10 x 8 = 80 m2 |

**As built (13 Dec, W1.34).** `tests/tech_golden/l3/draw.py` draws the four sheets with PyMuPDF (plan with
outside and inside dimensions and notes, four elevations, section A-A with the build-up notes, the door and window
schedule) and computes `KNOWN` from the same numbers. It draws the same bytes every time (no dates, no random file
id), so a stored hash checks it.

```mermaid
flowchart LR
    draw["draw.py"] -- "hash" --> h[("pdf.sha256")]
    draw --> live["live: pages, transcribe,<br/>inventory, house, draft<br/>(Claude, records answers)"]
    live -- "--store" --> fx[("tests/fixtures/tech-golden/l3/run-N<br/>transcripts, pages.json, answers.json")]
    fx --> replay["replay: inventory, house, draft<br/>today's code, answers by prompt hash"]
    replay --> cmp["compare with KNOWN<br/>node by node"]
```

- **Replay** (default, markers `techgolden` and `tech_l3`): each stored run's transcripts and the model's answers,
  keyed by the sha256 of each prompt, go through today's inventory, house and draft code. No model, under a second a
  run. A prompt that changed is not in the record: the test fails "prompt changed: record again".
- **Drawing** (marker `extract`, needs PyMuPDF): the generator's PDF hash must equal `pdf.sha256`, else
  "regenerate". The PDF itself is not in git: the generator and its hash are.
- **Live** (markers `live`, `extract`): `python -m tests.tech_golden.l3.run OUT --runs 2` runs each run's whole route
  in its own process and records; `--store` copies the record into the fixtures; `--replay` replays them.
- **Compare**: every node the house measures an item on must hold the known value within 5% (m, m2) or exactly (nr),
  node by node, since a layered element carries the area on every layer.

The roof is drawn over the walls to their outside face, no parapet: the pilot drawing said "behind a 150 mm
upstand", the house read a parapet and gave the inside area, so the drawing was made to say what the known answer
means.

**Results (13 Dec).** Four live runs on the same drawing, every one 7 of 7 known items right, every step exit 0, no
house problem.

| Item | Known | Recorded run 1 (node: value) | Recorded run 2 | First pair, run 2 |
|---|---|---|---|---|
| foundation, centre line | 34.8 m | concrete strip 34.8 | strip 34.8 | general 34.8 |
| external wall, net | 73.98 m2 | brick 76.86 (outer face), cavity insulation 73.96, block 72.06 (inner face) | the same | general 76.86 |
| windows | 5.76 m2, 4 nr | pvcu 5.76; 4 rows | the same | the same |
| doors | 2 nr | external 2 | external 2 | external 2 |
| floor | 69.56 m2 | slab, DPM, insulation, screed 69.56 each | the same | build-up 69.56 |
| roof | 80 m2 | single ply 80, insulation 80 | the same | unspecified 80 |

Misses, each classed (Florin: software with a few model layers):

| Miss | Stage | Class | What the model got, what it should have returned |
|---|---|---|---|
| first pair run 2: 6 of 9 entries on general nodes though every type is printed (P142) | inventory | model layer, now caught by code | the section's build-up notes; it should have listed brick, block, slab... It returned general nodes. Fixed by rule `typewords`: code types what a short printed line names, so the same sheets give the same nodes |
| recorded run 2: block leaf centre line "250" not printed (P143) | house | model layer, caught by the grounding check | the 300 cavity wall and 100 block figures; it should have written 300 - 100/2. The quantity is right |
| external wall measured on each leaf's face, the design's answer on the centre line (3.9%) | house | none: within tolerance, each leaf on its own face is right | |
| live 7 min against a 5 min target (P144) | loop | the inventory call (140,000 characters, 98 s) and the house frame call (84 s) | |

Times: replay under a second a run (L1, L2 and L3 files together 19 s); live 429 s wall for two runs in parallel
(pages 29 s, transcribe 92 s, inventory 100 s, house 140 s, draft 50 s; the stages wait on each other).

**P142 case:** `test_l3_p142_...` keeps the first pair's run 2 inventory and transcripts
(`tests/fixtures/tech-golden/l3/p142/`): `typewords` on them leaves only the ceiling general (no finish is printed),
and a second pass changes nothing.

What L3 proves that L1 and L2 cannot: the real prompts and the real model read a real drawing. It is the only level
that costs a model run, so it runs once per rung candidate, not on every push.

## L3B: a bigger house, for the groups the box house never met (14 Dec, W1.34)

Rung 6 refused 4 of 8 houses for a "lost group" that was a group answered all with questions (internal walls,
paving, service mains: not dimensioned). The box house has one storey and no external works, so it could not catch
that. `T-L3B` (`tests/tech_golden/l3/draw_big.py`, the same runner with `--job T-L3B`, fixtures in
`tests/fixtures/tech-golden/l3b/`) adds those groups, and one group the drawings show but never dimension.

```mermaid
flowchart LR
    d["draw_big.py: 7 sheets<br/>2 floor plans, elevations, section,<br/>schedule, site plan 1:100,<br/>landscape sketch NOT TO SCALE"] --> route["scan, inventory,<br/>house, draft"]
    route --> m["known items:<br/>within 5% / exact"]
    route --> q["fence group:<br/>questions, no quantity"]
    q --> dr["draft written<br/>(groups_asked, not refused)"]
```

| Group | Drawn | Known |
|---|---|---|
| 1, 2.5, 2.6 | 10 x 8 m, two storeys, cavity walls 5400 high, 8 windows, 2 doors, strip foundation | girth 34.8 m; net wall 172.62 m2; windows 11.52 m2, 8 nr; doors 2 nr |
| 1.1, 2.2, 2.3 | ground slab, first floor softwood joists and chipboard, flat roof | 69.56 m2; 69.56 m2; 80 m2 |
| 2.4 | one timber stair | 1 nr |
| 2.7 | ground 100 block wall, first stud partition, each 7400 long, 2400 high, dimensioned | 17.76 m2 each |
| 8.2 | stone slab patio on the site plan, 6000 x 3000 | 18 m2 |
| 8.6, 8.7 | foul drain 12000 between 2 inspection chambers; water main 15000; lengths printed | 12 m, 2 nr; 15 m |
| 8.4 | boundary fence on a sketch NOT TO SCALE, no figure | the whole group questions (`groups_asked`); the draft is still written |

Since W1.44 the house runs test 1 first. The box houses' inventories have test 1 misses (work their drawings do not
have: a floor plan's stair, doors, finishes, services), so each stored run keeps `test1-accepted.json` beside its
answers: those misses, word for word, with the reason. W1.46 renamed the storey finish misses (`storey gf: no wall finish`) in the four accept files; the same gaps, none added, no services miss. The replay passes it to the house (`--accept-test1`); any
other miss refuses the house. A live record writes the file from that run's test 1, for review before `--store`.

Pass: every known item within 5% (m, m2) or exact (nr) node by node, the fence entries all questions with
no quantity, 8.4 in `groups_asked`, the draft exit 0. Since W1.36 (ADR 0068 step 1) the lost-group rule is the
house's: the replayed house with 8.4's questions taken away fails `validate_house` and is kept as
`house.failed.json`, no `house.json`.

**Results (14 Dec, cloud).** Two live runs, about 190 s each: 15 of 15 known items right in both; the three fence
entries questions with no quantity, 8.4 in `groups_asked`, `groups_missing` empty, the draft written (the old guard
would have refused both). The first pair found two gaps in the drawing, not the route, fixed before the record:

| Miss (first pair) | Class | Fix |
|---|---|---|
| foundation 42.2 m against 34.8: the house put the internal block wall on a strip of its own (34.8 + 7.4) | drawing silent | the section says the strip is under the external walls only, internal walls on the slab |
| the gate counted, 1 nr, off the sketch's words "one timber gate": a printed count is allowed, but then 8.4 was not all questions | case design | the gate taken off the sketch, so the group is the rung 6 case |

**Through the route (W1.50).** `tests/test_route_end_to_end.py` runs the stored T-L3 and T-L3B run-1 through
`extract.route` itself (inventory, test 1, house, draft, review file; each stage's `main` in the test's process on the
recorded answers): both reach a `review.v1.json` that passes its check, and a rerun runs no stage again. Two stops:
T-L3B with no accept file stops at test 1 (exit 4, the 7 misses as questions, no house); T-L3B with group 8.4's
answers taken from the house stops at the house (exit 2, `NRM group 8.4 lost` as a question, no draft).

## L3S: the services counts of a box house against its scan (15 Dec, W1.55, ADR 0077)

No drawing and no live record: the scan's room sizes (`RS-P001`, `RS-P002`) and symbol counts (`SYM-P003`) and the
svc call's answers are written by hand in their stage forms (`tests/fixtures/tech-golden/l3s/`), replayed by a fake
model through `house_calls.measure_entries`. Known: 5 wet rooms; 8 one gang switches, 4 two gang, 2 dimmers.

T-L3S2 (W1.60, `tests/test_tech_golden_l3s2.py`, written inline): box A, one storey 10 x 8 m, two socket legend
kinds on the twin socket node (6 above worktop, 4 at low level), the house answering 4; box B, two storeys, GF hall,
WC 1.6 x 1.7 m, kitchen, FF 2 bedrooms, 2 en-suites, "WC x2, Sink x2" on the FF, a wetroom shower note in the GF
WC, the house giving 2 basins (en-suites only). Known: 10 sockets; 2 basins drawn, the GF WC asked.

## T-W192: every legend item an entry holds counted (15 Dec, W1.92, ADR 0087)

`tests/test_tech_golden_w192.py`, written inline: box, one storey, 10 x 8 m; entry e1 on the twin socket node holds
"Twin socket", "Twin socket above worktop", "USB socket"; the symbols sheet SYM-P001 prints its legend in other
words (13A switched double ...: 4, 11, 3), so no kind check matches. The svc answer, written by hand, counts 1. Known:
the 2 dropped items named in the fix turn; still dropped, the house refused; all 3 counted or asked: quiet.

## T-W1139: a printed room joins its vector room (16 Dec, W1.139, K62)

`tests/test_tech_golden_w1139.py`, written inline. ff plan P002 with printed rooms BEDROOM 1 17.1, BEDROOM 4 12.1,
EN-SUITE 3.8, EN-SUITE 9.2, BEDROOM 2 29.8 and vector rooms printing the same label word and area. Known: four
joins (both EN-SUITEs, each by its area), BEDROOM 2's vector room (70.3 traced) not joined; a BEDROOM 1 wall finish
on an assumed perimeter is sent back naming WR-P002/r1 (16.30 m); "EN-SUITE (BED 1)" is not matched by guess;
quiet when the quantity cites the code room or no printed areas are given.

## T-W1134: valleys and abutments a roof plan specifies (16 Dec, W1.134, K61)

`tests/test_tech_golden_w1134.py`, written inline. P001 a roof plan specifying valley linings (p1) and soakers and
abutments (p2); entries flashing and eaves. The wrong answer (F-012's shape): flashing = an apron, "main roof valleys
asked"; eaves "the dormers meet the main slope at valleys". Known: valleys sent back on the flashing entry naming
P001:p1, then a code question kind `roof_edge`; abutments covered by the apron; the right answer (valley runs citing
p1) quiet; no roof plan or no roof edge entry quiet. Control: D3 adds a door class over split entries (one pair entry
missing: sent back naming D02).

## T-W1130: implied rows v2: wall tiles where the job tiles, heating controls (16 Dec, W1.130, K59)

`tests/test_tech_golden_w1130.py`, written inline. B1 gf and ff: a shower tray on ff (P002), a wall-hung WC on gf and
ff, wet UFH on gf. Known: with a floor tile entry, the tray implies wall tiles on ff citing P002; with no tile finish
anywhere, one `other` question and no entry (a rerun adds none); wall tiles held: quiet; the UFH implies a controls
item on gf; controls, a general heating sum, a programmer, a room thermostat or a zone controller held: quiet (F-007 shape); v1's I12 duct panel per wall-hung WC still fires, a plain
WC none. v2 keeps v1's rows in order and adds I17, I18.

## T-W1128: room-size questions only where a size is measured (16 Dec, W1.128, K58)

`tests/test_tech_golden_w1128.py`, written inline. gf rooms KITCHEN, HALL, CHANGING ROOM (code sized RS-P001-R03
6.48 m2, printed 5.8), STORE, LIFT; entries radiators (nr, KITCHEN and HALL, one untagged total), a one-room garage
ceiling insulation (m2, untagged), skirting paint (m2, all five rooms; CHANGING ROOM and STORE left out). Known: no
question on the radiators or the garage; the changing room sent back and asked naming RS-P001-R03 and the printed
5.8; the store the bare question; the lift never; every room named: quiet. Inventory: `room_kind` gives a lift,
aperture, riser, shaft or void 'none' and `roomfinish` lists no GARTEC LIFT.

## T-W1123: wall linings layer by layer; printed wet rooms in the moisture ceiling (16 Dec, W1.123, K55)

`tests/test_tech_golden_w1123.py`, written inline on the T-W1107 bench (gf lining face 60 m x 2.5, ff 40 m x 2.4;
printed rooms gf WC 4 m2, ff BATH 6 m2). Entries: wall board, wall finish, wall paint, moisture-resistant ceiling.
The wrong answer: gf board, finish and paint 100 m2 each (0.67 x 150; summed board and finish 1.33), the bath left
out of the moisture ceiling. Known: each layer sent back on gf naming it (base board, base finish, paint), the bath
named with its printed area; two en-suites need two quantities; one base layer keeps the label "base"; still there,
code questions (`wall_runs`, `finishes`), never a number. Controls: every room lined (gf 0.87) and every wet room
named are quiet; no moisture entry or no printed rooms: quiet.

## T-W1127: printed wet rooms in the moisture-resistant wall board (16 Dec, W1.127, K57)

`tests/test_tech_golden_w1127.py`, written inline on the T-W1107 bench (gf height 2.5, ff 2.4; printed rooms gf WC
4 m2, ff BATH 6 m2; least walls WC 20 m2, BATH 23.5 m2). Entries: wall finish, wet area board extra over. The wrong
answers: the bath walls left out; 10 m2 in the WC (0.5 of its least walls). Known: the bath named with its printed
area; the WC under 70%; two en-suites need two quantities; still there, a code question (`finishes`), never a
number. Controls: every wet room boarded (0.85, 0.81) is quiet; 0.70 on the bath quiet, 0.698 not; no MR wall item
or no printed rooms: quiet; the F-012 split (WC and bath on the special board extra over, basis moisture board) is
quiet; a fire board extra over in a hall is not MR wall board.

## T-W1100: a legend kind counted on its own node (15 Dec, W1.100, K35)

`tests/test_tech_golden_w1100.py`, written inline: one storey; e1 on the twin socket node holds "Double switched
socket outlet at low level", "... above worktop", "Double switched socket outlets with integral USB charger socket";
e2 USB socket, listed, no legend. SYM-P001: low level 1, above worktop 11, USB 35. Known: the legend rule picks the
USB node for the USB item; e1 counting 47 (USB folded in) is sent back naming e2, still there, refused; e1 12 and
e2 35: quiet.

## T-W1102: a counted room set's fittings (15 Dec, W1.102, ADR 0079)

`tests/test_tech_golden_w1102.py`, written inline: two storeys; GF hall, WC, kitchen; FF bedrooms 1 and 2, en-suites
1 and 2 (room sizes RS-P001, RS-P002). Key set: WC pan, basin, basin tap, shower valve, room set. The svc answer,
written by hand, counts a room set in each en-suite and a WC pan in the GF WC only, and asks per room for the rest.
Known: each en-suite 1 WC pan, 1 basin, 1 basin tap, 1 shower valve. Expected: a doubt per kind naming both
en-suites (never the GF WC), sent back; a fix counting them per room is quiet; still left, a count question by code.

## T-W1114: ask or measure, the same in every run (16 Dec, W1.114, K49)

`tests/test_tech_golden_w1114.py`, written inline: one building, gf and ff. Wall lining layers board, finish (board
plus skim), skim and paint (3.1.1, faces wall_lining) measured on 3 rooms (40, 30, 35 m2), a stud partition board
(2.7.1). Sanitary: a shower valve, basin and WC counted in a shower room (gf) and 2 en-suites (ff). The wrong answer
(F-012 r1's shape): the finish asked "overlaps e1 (board) and e3 (skim)"; one tray (gf), screens, cold and waste
points asked. Expected after `resettle`: the finish measured 105 m2 on the board's quantities, layer finish, its
question gone; trays, screens, cold and waste points sent back, then code questions naming the counted parents and
the rooms (waste points leave the WC out, cold points take it), no count written. Controls: the right run (r2's
shape) quiet; a partition board asked against the wall board (two elements) stays asked; a question with no overlap
words stays; a wet room former takes its room out of the trays question; no counted shower, no tray or screen
question; a level shower and its valve are one fitting (F-007); a second replay changes nothing. The svc call with a
fake model: the short answer sent back once naming e11 and its rooms, a second short answer accepted, the right
answer quiet.
## T-W1122: the roof frame against a wall-line roof plan (16 Dec, W1.122, K54)

`tests/test_tech_golden_w1122.py`, written inline: one building, RP-P004 measured on the wall line (100 m2, 40 m),
pitched 60 deg all round, a printed 0.3 m overhang. The right frame: FR1 plan 112.36 (the wall line plus the overhang
band); the wrong frame (F-012's shape): FR1 80 plus a flat crown FR2 of 20 on a guessed figure, together the wall
line. Entries: gutter and fascia at the overhang (42.4 m) against a gutter of 34 m. Known: the wrong frame sent back
once in the roof frame call naming C (100.0 m2, 40.0 m x the overhang) and D (FR2, a2); still wrong, code questions
kind `roof_frame`, no figure changed; the old note ("add no overhang") is checked too; a roof-edge plan, a crown on
printed figures (D quiet, C still asks) and a part subtracting the roof plan are not; the gutter short of 0.95 x 40 m
asked (kind `roof_edge`) and sent back once in the entries call; the right frame and runs quiet (main's old check
asked the right frame). A storey height of 0.018 m (F-012 r2 FR24's expression) sent back once in the plan frame
call, still there a code question kind `frame`; 2.129 m quiet.

## T-W1121: roof layers against the frame's roof parts (16 Dec, W1.121, K53)

`tests/test_tech_golden_w1121.py`, written inline: one building, FR1 pitched 60 deg plan 50 m2 (slope 100), FR2 flat
plan 20 m2. Entries: rigid insulation, VCL, battens, single ply, lead, gutter. The right run: insulation 100 on FR1,
VCL 120 on FR1 and FR2, battens 100, single ply 18.8; the wrong run (F-012's shape): insulation 70 on FR1, VCL on FR2
only, battens on plan (50). Known: the wrong run sent back once naming e1 (70 vs 90 to 110), e3 (50) and the VCL
missing from FR1; still wrong, code questions kind `roof_layer`, the numbers stand; over the band (160 vs 120) sent
back too; the right run, a layer split over two quantities, a layer citing no part, lead and the gutter: quiet; no
VCL entry: B silent.

## T-W1116: external works from the site plan's printed dimensions (16 Dec, W1.116, K50)

`tests/test_tech_golden_w1116.py`, written inline. One transcript P010 (kind site): v1 a proposed site plan 1:200,
v2 a fence detail NTS, v3 an existing site plan. Its Dimensions lines: the fence runs 20000 (d1) and 8000 (d2), the
drive 9000 (d3) x 6000 (d4), the front boundary chain c1 (d5 4000 + d6 3000); the fence panel 1830 (d7, detail) and
an existing fence 15000 (d8, v3). The wrong answer, written by hand: fence and drive asked "not dimensioned", the
boundary wall 3 m assumed. Known: the printed runs. Expected: the fence, wall and drive each sent back once quoting
their lines or chain with the ids (the chain never summed; the detail and the existing plan never quoted), then a
code question kind `dimension`; a gate count and a roof kerb never asked; the right answer (from d1 to d6) quiet;
no line naming the item, or no site plan: quiet. The house prompt does not carry the lines (`trim`).

## T-W1125: a companion held on another storey widens that entry, never a twin (16 Dec, W1.125, K56)

`tests/test_tech_golden_w1125.py`, written inline. A shower tray on ff (P004), a screen entry on gf only: I13 widens
the gf screen entry to gf and ff (id kept, `widened` names I13, the tray and P004, an `other` question asks), and the
inventory check finds no node twice; a second rebuild changes nothing. Controls: no screen entry at all, a new ff
screen entry as before; I6 with its `unless` foundation base held on ff only, the strip foundation (another node)
still gets its own gf entry.

## T-W1120: legend rows read as legend items; a companion on the parents' storeys (16 Dec, W1.120, K52)

`tests/test_tech_golden_w1120.py`, written inline. Two services sheets SYM-P003 (gf), SYM-P004 (ff), each printing
one legend as a table (me_legend rows sch1, sch2; the data point once with a ' - MEDIA PLATE' tail and no tag):
twin socket, twin socket high level, data point, network point (none drawn), 1G 2W and 2G 1W switches (tags
'switch' and '2'), downlight, CO detector, boiler, underfloor heating. Entries hold the rows only, no `legend`. The
right house (written as a house writes it: '1G2W 2', 'by the boiler', 3 downlights moved 'in e5', UFH in m2 citing
the sheet) is quiet; high level sockets left out, or a data count moved between the sheets, is sent back. I13: a
screen entry on gf, trays on ff: the rebuild adds an ff screen, the house check sends the gf screen entry back to
ask naming ff and its rooms; a screen on both storeys, or trays with their screens: quiet. Control: one FD30 class
split over three entries is summed per storey by D3. Wiring: `house8.load_keyset` fills the items from `rows.json` beside the frozen key set (unchanged; none there: as it is); a catch-all counts its legend rows once.

## T-W1113: counts equal the schedule rows and legend symbols of their kind (16 Dec, W1.113, K48)

`tests/test_tech_golden_w1113.py`, written inline. P001 a door schedule (Level, Size, Wall thickness, Fire rated
columns): D01 300 mm external, D02 FD30 gf, D03 gf, D04 FD30 gf 1500 wide (a pair), 1D01 FD30S ff, 1D02 ff, D05 no wall
(an external door count cites it); P002 a window schedule headed 'Door No.'; SYM-P003 (gf) 3 data points, SYM-P004
(ff) 2. The right answer counts each row once on its storey and kind: quiet. Known: an FD30 row left out, a pair
counted as a leaf, a count on the wrong storey (totals agree), an uncited external row: each sent back naming the
row, the storey and the gap, then a code question, never a number; a count on `all` compares totals; a class with an
entry in another call is left to the whole house; a legend entry's rows give no expect_count (one call's part, with
no schedule kinds, keeps it); a data count moved between the two sheets, or one sheet left out, is sent back; a total
off on the cited sheets is said once, by the older check.

## T-W1110: an implied entry cites its parents' sheets (15 Dec, W1.110, K46)

`tests/test_tech_golden_w1110.py`, written inline. Every row of `implies.v1.json` (I1 to I16) fired by one parent on
its first parent node, ground floor (a site wall or water main on `site`), citing P007 only by `page`, or only by
schedule row R1 on P008; a row with `on` gets a boarded entry on P009. Expected: one companion citing P007 (P008),
read by test 1's own `_sources`; three walls citing P004, P003 + R1, P004 give pages P004, P003, P008 in order; a
listed entry citing nothing is still a test 1 miss.

## T-W1108: one item one entry; every tag, row and build-up cited (15 Dec, W1.108, K45)

`tests/test_tech_golden_w1108.py`, written inline. C: a fascia listed on `roof_cover.fascia_soffit_m` and
`roof_struct.fascia_soffit_m`, one building: the second becomes a question counted in the first; two buildings: both
stay. D1, D2, E, sheets: P001 two plan pictures with 3 RWP tags each, P002 front and rear elevations with 3 and 2;
P003 a door schedule (D01 300 mm, D02 140, D03 100, D04 125, D05 no wall) and specs (140 block, 100 block inner
leaf, 100 timber studs, a ground floor build-up 65 + 100 + 150, floor infill blocks 440 x 215 x 100). The wrong
answer, written by hand: downpipes from P001 (3), lintels over D01 and D02 (D03 asked "add if 100 block"), the
floor disposal at 0.30 assumed. Known: P002 shows 5; D03 is in a 100 block wall; the printed build-up. Expected: one
finding each, sent back once, then a code question; the right answer is quiet.

## T-W1107: wall finishes and ceilings against code geometry (15 Dec, W1.107, K44)

`tests/test_tech_golden_w1107.py`, written inline: gf and ff, ff a room in a pitched roof (slope / plan 1.25). Wall
runs gf lining face 60 m x 2.5, ff 40 m x 2.4; printed rooms gf 50 m2, ff 40 m2; code rooms WR-P001/r1 lounge
(perimeter 18), RS-P002-R01 bedroom 1 (perimeter 14.2). The int answer, written by hand: the right run measures room
by room (finishes gf 133, ff 120.5; ceilings 50 and 46, paint the same); the wrong run (F-012 r1's shape) takes the
inner face of the external walls (gf 60, ff 50.4), the ff ceiling as its outline (70), and bedroom 1 on an assumed
perimeter. Known: the wrong run sent back once naming A (base and paint, gf and ff), B (ff board and paint: 36 to
57.5 m2) and F (bedroom 1: RS-P002-R01, 14.20 m); still wrong, code questions, never a refusal; paint 40 against board
46: sent back alone; the right run quiet, and the communal check on the roof storey no longer asks against the
outline; two buildings: B silent.

## Golden bug register (ADR 0066)

Every bug a golden-set run finds gets a case here that fails on the old code and passes on the new. A rung's deep
dive is done when its bugs have rows. Seeded 14 Dec; the audit of older golden bugs (14 Dec) added its rows and the backlog below.

| Bug | Found on (job, rung) | Stage | Case | Test |
|---|---|---|---|---|
| W1.139 (K62): printed rooms had no code perimeter: vector rooms carried the label and printed area among their words, but code matched by the whole word string; 873/995 m2 of F-012 wall finish could not be held to a room | F-012 W1.135 houses, W1.136-W1.138 evidence, 16 Dec (no firm line moves by itself) | house | T-W1139 | `tests/test_tech_golden_w1139.py` (5 cases; all fail on main 223fe27, the controls by the new argument) |
| W1.134 (K61): flashing 46.6 m both runs against 98: the valleys the roof plan specifies (P349 p9, p19) measured by neither run, one asked, one naming them in an eaves basis only | F-012 W1.124 houses, W1.133 diagnosis, 16 Dec (1 line: R60) | house | T-W1134 | `tests/test_tech_golden_w1134.py` (6 cases; 5 fail on main 9c9b7cd, the D3 control passes on both) |
| W1.130 (K59): no rule implied wall tiles in wet rooms or heating controls: F-007 R20 R21 (87.3 + 18.8 m2) and F-012 R140 (1 item) not found, no entry | F-007, F-012 runs-w1124, W1.129 diagnosis, 16 Dec (3 lines) | inventory | T-W1130 | `tests/test_tech_golden_w1130.py` (9 cases; 4 fail on main b791735, the 5 controls pass on both) |
| W1.128 (K58): the W1.73 room-size question asked count entries (doors, sockets, detectors: rooms are where the items are) and one-room entries measured with no room tag: 43 of 53 questions false (F-007 36/38, F-012 17/16); a room code sized asked as unsized; a lift in a skirting entry's rooms | F-007 and F-012 W1.124 houses, W1.126 diagnosis, 16 Dec (no firm line blocked) | inventory, house | T-W1128 | `tests/test_tech_golden_w1128.py` (7 cases; all fail on main ec8e24c) |
| W1.122 (K54): the roof plan's wall line (184.7 m2, 66.2 m) was called the eaves outline, "add no overhang"; both runs forced the main roof's parts to it and carved a flat crown out of it on a guessed figure (51.4, 28.7 m2) where the roof plan draws ridges and slopes: pitched slope 171.5 / 200.7 against 262; the gutter 57.6 m against the wall line's 66.2 (answer 75); the old roof plan check asked the right frame | F-012 W1.117 houses r1 and r2, 16 Dec (R56, R131; R54, R55 through the frame) | scan to house (roof plan note), house (frame) | T-W1122 | `tests/test_tech_golden_w1122.py` (13 cases; on main af4eade 10 fail by behaviour (the right frame too: main's old check asks it), the 3 controls pass) |
| W1.120 (K52): F-012 holds its services legend as rows, so every symbols check (W1.55, W1.60, W1.92, W1.113) was blind there (29 entries; P210); I13 took a gf screen entry as held for the ff trays and the implied check skipped ff (F-007 R32 1 vs 5) | F-012, F-007 W1.117 houses r1 and r2, W1.119 gap list, 16 Dec (SVC, SAN: R32) | inventory, house | T-W1120 | `tests/test_tech_golden_w1120.py` (13 cases; 8 fail on main 52d7a69, 5 controls pass on both) |
| W1.127 (K57): the moisture-resistant wall line R68 (answer 225) came out 60 / 22 on the 3.1 wet area board; no check held the MR wall board to the printed wet rooms (W1.123 G: ceilings only). Replay: the WC, en-suites and shower room are on the 2.7.1 special board extra over in both runs, so the check is quiet on the real houses | F-012 W1.124 houses r1 and r2, 16 Dec (1 line: R68) | house | T-W1127 | `tests/test_tech_golden_w1127.py` (8 cases; all 8 fail on main 78dc22e) |
| W1.125 (K56): W1.120 made I13 per storey; on F-007 the rebuild added a second screen entry (e164, ff) beside e76 (gf), and the inventory check refused it (one node twice in B1): `--rebuild implies` failed | F-007 W1.117 inventory r1, rebuild `implies` on main 78dc22e, 16 Dec | inventory | T-W1125 | `tests/test_tech_golden_w1125.py` (4 cases; on main 78dc22e the widening case fails, the others pass) |
| W1.123 (K55): wall finish and paint 659/711 against 758/850, gf board, finish and paint 0.61-0.67 x the code lining faces x height while W1.107 A summed board and finish (1.27-1.34 against 0.6) and stayed quiet; the moisture ceiling took the sf shower room in one run only (73 / 31 against 50) | F-012 W1.117 houses r1 and r2, W1.119 cause CEIL, 16 Dec (7 lines: R67, R71, R72, R100; R75, R80, R81) | house | T-W1123 | `tests/test_tech_golden_w1123.py` (9 cases; 8 fail on main af4eade, the A control passes on both) |
| W1.121 (K53): the frame gave each roof part its plan and pitch and code its slope, yet the rigid insulation came to 148.5 m2 on parts of 171.5 (r1) and 57.4 on parts of 36.9 (r2), and the VCL lay on the flat parts only while the insulation lay on the pitched ones; no check held a roof layer to the parts it cites | F-012 W1.117 houses r1 and r2, 16 Dec (2 lines: R54, R55) | house | T-W1121 | `tests/test_tech_golden_w1121.py` (10 cases; on main 52d7a69 4 fail by behaviour (the call never sent back), 1 on the new module's import, the 5 controls pass) |
| W1.114 (K49): same inputs, r1 asked the wall finish as an overlap with its own board and skim (left out: R67, R71, R72 not found; r2 611 m2), and counted 1 tray and asked screens, cold and waste points where r2 counted them per drawn shower room (R104, R105, R134, R136) | F-012 W1.109 houses r1 and r2, 16 Dec (7 lines) | house | T-W1114 | `tests/test_tech_golden_w1114.py` (12 cases; on main f9ce1fe the 5 bug cases fail by behaviour (one: the svc call sent back once, fake model), 3 controls on the new module's import, 4 controls pass) |
| W1.116 (K50): the house asked "not dimensioned" for the fence, drive and paving and assumed the front boundary wall (10-11 m) while the site plan's transcript prints the fence runs (27706 + 11459 + 2954 = 42.1 vs 44) and the front chain (27.5 vs 28); the JSON dimensions carry no label, the Dimensions lines saying which run is the fence never reached the house | F-012 W1.109 houses r1 and r2, W1.115 side finding, 16 Dec (5 lines: R116, R117, R119, R123, R124) | scan to house, house | T-W1116 | `tests/test_tech_golden_w1116.py` (10 cases; 7 fail on main f9ce1fe, the 3 controls pass on both) |
| W1.113 (K48): no check held door counts to the door schedule per storey and kind; the symbols checks read only the cited SYM- sheets (a storey left out was silent); a legend entry's expect_count summed its legend rows (F-012: 22 false 'the schedule N' count questions per house, data outlets 'the schedule 15' for 8 drawn) | F-012, F-007 W1.109 houses r1 and r2, W1.112 gap list, 16 Dec (18 lines: COUNT and SVC causes) | house | T-W1113 | `tests/test_tech_golden_w1113.py` (16 cases; fail on main f9ce1fe: no `schedule_count`, `door_rows`, `node_symbols_by_sheet`) |
| W1.111 (K47): W1.100's held_elsewhere gave the strip light item to `fnd.strip_m` (one word, 1.1) and the external PIR wall light to the internal wall light; the house asked instead of counting (R40 2, R41 4: within 10% to not found) | F-007 W1.109 houses r1 and r2, 15 Dec (2 lines: R40, R41) | house | T-W1111: batten with 'Strip light fitting' beside fnd.strip_m; ext wall light beside wall light; control: the W1.100 USB item still on the USB socket | `tests/test_tech_golden_w1111.py` (4 cases; 3 fail on main 79a3537, the control passes on both) |
| W1.109: a dig disposal's one quantity rested on a bare depth guess; `unprinted_depth_guesses` withdrew it and set the result to question with no text, so `validate_house` refused the whole house ('question with no text') | F-012 house r2, W1.109 noise runs, 15 Dec (1 line: R21) | house | `_depth_house`: e1 trench volume on a bare guess, every quantity withdrawn | `tests/test_house8.py::test_w1109_an_entry_whose_every_quantity_is_withdrawn_is_a_question_with_text` (fails on main 9bf5956) |
| W1.110 (K46, W1.109): an implied entry whose parent cited its sheet by `page` cited no sheet; test 1 "entry eN has no source sheet", the house refused the inventory | F-007 main 9bf5956 (e163, I15), W1.109, 15 Dec | inventory | T-W1110 | `tests/test_tech_golden_w1110.py` (34 cases; 33 fail on main 9bf5956, the strict control passes) |
| W1.108 (K45, W1.106 checks C, D): one fascia on two nodes (r2 66.2 twice); downpipes from one sheet's RWP tags (5 of 11: 25.1 vs 43.5 m); lintels left out over the 100 mm block doors (9 vs 13); the floor disposal at an assumed depth where the sheets print the build-up (76 vs 172 m3) | F-012 W1.103 house r1 vs r2, W1.106 diagnosis, 15 Dec (4 lines: R51, R132, R43, R18) | inventory, house | T-W1108 | `tests/test_tech_golden_w1108.py` (17 cases; fail on main 69350b1: no `coverage` module, no fascia mark) |
| W1.107 (K44): the same inputs gave plasterboard finish 228 against 720 m2 (answer 758: one run took the inner face of the external walls only) and ceiling paint 565 against 429 (answer 422: the roof storey as its outline); the lining check only asked after the house, ceilings had no check against the rooms, and the communal check asked the right roof storey answer toward the outline | W1.103 noise run, W1.106 diagnosis, F-012, 15 Dec (5 lines: R67, R71, R72, R100, R101) | house | T-W1107: gf and ff, ff in a pitched roof; the wrong run (outer faces, outline ceiling, an assumed perimeter where code sized the room) against the right run | `tests/test_tech_golden_w1107.py` (11 cases; on main 69350b1, 7 fail by behaviour (the right-run control too: main's communal check asks it toward the outline), 2 on the new module's import; the bench numbers and the two-building control pass on both) |
| W1.105 (K40, K41, K42, K43; W1.104 gap list): the inventory's twins were its own one-pair list, not the dictionary's `twin_of` marks (a lift per lift and as one sum, a distribution board beside the consumer unit, both listed); a boarded wet room got no moisture-resistant ceiling or wall board; a shower tray no screen; a bath frame no bath; a door row saying "french door" one leaf | F-012 v33 and F-007 v31 inventories (plain rebuild on main 68a4fac), W1.104, 15 Dec (F-012: R68 R75 R80 R81 R91 R92 R105 R107 R146 R147) | inventory | T-W1105: a lift on both nodes and two boards on one storey (and in another building, another storey: apart); a shower room with boarded walls and ceilings (controls: WC and basin only, nothing boarded, the board already held); a shower tray and a bath frame (control: a bath already counted); door rows: french door, French doors, double doors, pair of doors (controls: single leaf, a store, no rating) | `tests/test_tech_golden_w1105.py` (14 cases; 10 fail on main a4964cb, the 4 controls pass) |
| W1.102 (K37): the house counted a sanitary room set in each of 4 FF en-suites, then no WC pan, basin, basin tap or shower in them, and asked per room (WC 6 -> 2, shower valve 6 -> 2, basin and basin tap 6 -> a question); the question settled the wet room check | W1.94b splice, F-012, 15 Dec (4 lines: R103, R106, R108, R109) | house | T-W1102 | `tests/test_tech_golden_w1102.py` (6 cases; the 3 bug cases fail on main 9648465, the 3 controls pass on both) |
| W1.100 (K35): the legend rule cut an item at "with" and put "socket outlets with integral USB charger socket" on the twin socket entry, a USB socket entry listed; W1.92 then made the house count it there: twin sockets 1 to 47 (expected 10), the USB symbols counted twice | F-007 W1.94b splice (runs-w194b), 15 Dec (1 line: R49) | inventory, house | T-W1100: 3 socket items on the twin socket entry, a USB socket entry beside it; the answer folds USB in (47); control: 12 and 35 | `tests/test_tech_golden_w1100.py` (6 cases; fails on main 8568a1f: no `held_elsewhere`, and the pick gives the twin socket) |
| W1.98 (K34, F-012 cause G): the two-layer rule (E52) made the wall finish board a question counted in the stud partition board, though it lined block walls (dry-lining); the lining was never listed | F-012 inventory v29, W1.96 causes, 15 Dec (3 lines: R67, R71, R72) | inventory | a stud partition and its board (code WT-1) beside a cavity wall (brick, block) on detail D1 and internal block walls; a finish citing D1 and a spec finish naming no wall: both listed; a finish naming dry-lining: listed; controls: no masonry (F-008's shape), a finish sharing the code, the place, or naming partitions: joined; block walls on other storeys or buildings: joined; an inventory frozen under the old rule: the conflicts rebuild lists the finish again, with a locator question | `tests/test_tech_golden_w198.py` (9 cases; the 3 bug cases, release included, fail on main 0dc62f7) |
| W1.101 (K36): grounding split refs at ':' so a storey-keyed picture wall run (WR-P002:ff) was "cites unknown sheet WR-P002"; the int call took 2 fix turns and dropped its wall run cites | F-007 house, W1.94 and W1.94b, 15 Dec (call `_meta`: int attempts 0 to 2) | house | T-W1101: one sheet with no CAD layers, plans gf and ff (WR-T02:gf 12 m, WR-T02:ff 9 m stud); right keys pass with no fix turn; a bare WR-T02 resolves by the quantity's storey; a storey with no key, or a wrong key, is sent back naming both keys and the fix stands; controls: vector WR-<ref>, rooms, SYM- and page refs as before | `tests/test_tech_golden_w1101.py` (7 cases; all fail on main 8568a1f) |
| W1.97 (K32, W1.96 cause A): a listed item that plainly needs another (a site wall its dig, footing and spoil; a buried pipe its trench; wet UFH on joists its grooved board; ground floor walls a foundation; a beam and block floor its build-up; a window its board; water fittings cold water points; a gas supply gas points) got no entry: no rule derived companions | F-012 runs-w184 v2 inventory, F-007 r7 old-v3 inventory, W1.96 diagnosis 15 Dec (F-012 10 lines, F-007 6) | inventory | T-W197: a two-storey bench house, front brick site wall, buried water pipe, wet UFH on gf (screed) and ff (I-joists), brick and block external walls with no foundation, beam and block ground floor, plastic windows, basin and WC, gas pipework; controls: every companion already held, a parent kept as a question, UFH on a screed only | `tests/test_tech_golden_w197.py` (8 cases; all fail on main 0dc62f7: no rule `implies`, no table) |
| W1.93 (K31, W1.89 cause C): the house took one wall runs thickness class per wall type and dropped the rest (F-012: 160 to 250 and over 250 mm, 27 m; block 91 vs 270, stud 82 vs 133); a thick internal wall counted as external; cq36 only asked | F-012 house v15, W1.89 diagnosis, 15 Dec (7 lines); F-007 split wrong | house | T-W193: a two-storey core and a single-storey wing, gf runs 100 stud 20, 140 block 12, 215 block 8, 300 spine 6 m; ff stud 14, block 6 m; answers by hand: one class only, one class per type (F-012's shape), the spine wall on the external wall entry, every class (control), doors 15% off (control); wall runs 30 m against rooms giving 46 m (a code question, never a refusal), and a control that agrees | `tests/test_tech_golden_w193.py` (9 cases; the 6 bug cases fail on main c254a98) |
| Lost group: a group answered all with questions refused the draft | F-007 d1 2.7, F-007 d2 8.7, F-012 d1 and d2 8.2; rung 6 (E91) | draft (the rule is the house's since W1.36) | T-L3B, the fence on a sketch NOT TO SCALE (8.4); the same house with 8.4's answers taken away is refused at the house | `tests/test_tech_golden_l3.py::test_l3b_replay_measures_every_known_item_and_only_asks_on_the_sketch`, `::test_l3b_a_house_that_lost_the_sketch_group_is_refused_at_the_house`, `tests/test_measurement.py::test_a_group_answered_all_with_questions_is_not_lost_and_is_recorded` |
| W1.55: the house counted 4 wet rooms where the room list shows 5 (5.1.1, 5.1.2, 5.6.1 at 4 against 5), and counted other switch kinds into the switch entry (5.8.3: 37 against 29) | F-007 deep dive, inventory v3, 15 Dec | house | T-L3S: 5 wet rooms (kitchen, utility, WC; bathroom, en-suite, a label not sized) and a lighting legend of three switch kinds; the svc answer, written by hand, counts 4 rooms and merges the 2 gang switches. The old rules pass it; the new check sends it back (fix turn naming the room and both numbers), and asks a count question if it stays; the house stays valid | `tests/test_tech_golden_l3s.py::test_l3s_old_house_rules_pass_the_missed_wet_room_and_the_merged_switches_silently`, `::test_l3s_the_svc_call_is_sent_back_and_its_fix_stands`, `::test_l3s_still_wrong_after_the_fixes_is_a_question_not_a_refusal`, `tests/test_measurement_services.py` |
| W1.92: an entry held 3 socket legend items; the house counted 1 and dropped the rest (twin sockets 1 vs 10); the kind checks matched no sheet kind and stayed quiet | house-short survey, F-007 draft13, 15 Dec (cause F, 1 line) | house | T-W192: 3 socket items in one entry, the sheet's legend in other words, the answer counts 1; control: all 3 counted, or 2 counted and 1 asked | `tests/test_tech_golden_w192.py::test_w192_one_of_three_legend_items_counted_is_a_house_problem_naming_the_two_dropped`, `::test_w192_the_svc_call_is_sent_back_naming_the_dropped_items_and_its_fix_stands`, `::test_w192_still_dropped_after_the_fixes_is_refused_never_a_count_by_code`, `::test_w192_control_every_item_counted_or_asked_is_quiet` |
| W1.59 C1: a PIR wall light matched to an aircon unit (on "external"); two socket kinds on one node, test 1 passed as "node already listed" | F-007 deep dive, 15 Dec (2 lines) | inventory, test 1 | box 10 x 8 m, a legend of 3 kinds: sockets above worktop (6), at low level (4), PIR wall light (2) | `tests/test_tech_golden_w159.py::test_c1_a_pir_wall_light_goes_to_a_lighting_node_never_aircon`, `::test_c1_b_test1_fails_a_kind_on_a_node_another_kind_holds_unstated`, `::test_c1_b_the_inventory_states_the_share_and_the_house_sums_both_kinds` |
| W1.59 C6: a type question (`heating.general_m2`, wet or electric) never measured; a catch-all with 10 key rows silent | F-007 deep dive, 15 Dec (1 line) | house | the test_house8 box with a 5.6 type question entry (80.0 m2 inside) and a `5.8.other` holding 10 legend rows, a fake model | `tests/test_tech_golden_w159.py::test_c6_a_type_question_is_measured_to_confirm_and_a_catch_all_is_never_silent`, `::test_c6_a_missing_figure_stays_a_question` |
| W1.59 C7: a foundation plan with no run entry (1.1.1 m); a glazed lean-to with no abutment flashing (2.3.2 m) | F-007 deep dive, 15 Dec (2 lines) | inventory (test 1) | box with a foundation plan and a roof plan printing a 4 m glazed lean-to against the 10 m wall | `tests/test_tech_golden_w159.py::test_c7_sheets_that_imply_an_element_are_misses_when_it_is_left_out`, `::test_c7_no_foundation_plan_and_no_lean_to_ask_for_nothing` |
| W1.67: test 1 false misses: the junction rule fired on a 2.5 and a 7.1 entry with no joint printed (J1); text-only spec appendix and scope pages named "sheet not read" (D1) | F-008 (1 miss), F-012 (47), test 1 on the saved inventories, 15 Dec | inventory (test 1) | box: an extension, an opening formed in an existing internal wall, no joint printed; an A4 text page beside a drawing sheet, a scanned page with no text and an unclassed page | `tests/test_tech_golden_w167.py` |
| W1.64: by unit (F-002): 2.5.1 and 7.1 held in other units only, the m items lost (R6, R20); a glazed roof and walls, no flashing (R32); a screed printed, the floor on the unnamed node (R41, R42); no skirting (R46); the wall finish of wet rooms summed with the rest (R50) | F-002 deep dive, 15 Dec (8 lines) | inventory (test 1), draft | a 4 x 3 m extension on an existing house: section prints dpc, tray, screed; plan prints toothing; a glazed roof; rooms kitchen, dining, WC. Draft: wall finish 88 m2 over 5 rooms, 18 m2 wet | `tests/test_tech_golden_w164.py::test_w164_old_inventory_by_unit_is_named_six_times`, `::test_w164_the_entries_in_the_unit_each_rule_needs_hold_every_gap`, `::test_w164_a_painted_skirting_needs_its_decoration`, `::test_w164_nothing_printed_and_no_old_house_asks_for_nothing`, `::test_w164_a_line_saying_no_new_work_is_no_printed_item`, `::test_w164_r50_the_draft_keeps_the_wet_rooms_wall_finish_apart` |
| W1.79: the stage score's ruler wrong: inventory coverage on NRM code and unit only (a DPC covered a strip foundation, a floor finish covered skirting, ridge and hip covered an abutment flashing); house layers summed with the whole (stud partition plus insulation 210.83 vs 87.96; floor plus board); routing by text missed compounds ("brickwork"), sent a whole ceiling line to a 12 m2 board layer, a basin line to the bath on a room word | first real stage score, F-007 and F-002, 15 Dec | ruler (stage score) | invented lines and houses on dictionary nodes: S1 four wrong covers and two controls, a 3.3.2 vs 3.3.1 ceiling; S2 stud 90 + insulation 90 + block 31, joists 50 + board 50; S3 brick, block, cavity insulation 100 each, a ceiling 226.94 + board 12, WHB 3 and bath 1; S4 the draft's pull flag | `tests/test_tech_golden_w179.py` (11 cases, all fail on W1.72; an unknown dictionary layer is refused) |
| W1.82: the stage score's ruler, four more from the W1.79 rerun: an unspecified floor finish read carpet and vinyl lines missing; "WC" below the minimum word length; a strip light not a batten luminaire; a flashing line read another unit through the glazed roof it abuts (place words named the item) | W1.79 rerun on saved runs, 15 Dec | ruler (stage score) | invented lines on dictionary nodes: T1 carpet 40 and vinyl 12 m2 on floor_finish.unspecified_finish, a roof structure not a covering, house grouping; T2 WC, W.C., toilets; T3 strip light, fluorescent; T4 flashing to glazed roof, a ceiling control; T5 underfloor heating, coats, architrave, iron fencing, water points, fire-rated door; T6 trenching, turfing, gullies, sandstone, and words that stay whole | `tests/test_tech_golden_w182.py` (23 cases; every bug case fails on W1.79, the controls pass on both) |
| W1.87: the expected set's first real build: supply + install lines of one item summed (2 + 2 = 4; gate 1 + 1); two options for one drive summed; one item's fire doors on a general and a specific node, agreed and unchecked; a wall below DPC and internal blockwork on one node, agreed and unchecked; an m3 line with width x depth printed left unit_differs | the second work job's expected set, first build, 15 Dec (shapes only) | ruler (expected set) | invented T-EX02 (`evals/bench_expected.py` LINES2): Juliet balcony supply / install, gate supply / fit, option A / B drive, FD30 single, FD30 pair, flush doors, cavity wall below DPC, internal blockwork, wall board, moisture board to walls and ceiling, a 600 x 225mm strip in m3 | `tests/test_tech_golden_w187.py` (18 cases; 17 fail on W1.86, the one-dimension guard passes on both) |
| W1.87 rule 7: a line in another unit than its node with no dimension printed left unscored (a foundation wall in m2 on an m node) | Florin, 15 Dec, from the same build | ruler (expected set) | invented T-EX03 (`evals/bench_expected.py` LINES3, PAGES3): foundation cavity wall m2 (height 750 on the section only), slab m3 (150mm on the section), hardcore m3 (no depth on any page) | `tests/test_tech_golden_w187.py` (the 5 rule 7 cases; all fail on the first W1.87 commit) |
| W1.99: a firm line priced per point (lighting points, power points) put on the point node while our inventory lists the kinds; one item on two twin nodes (distribution board vs consumer unit, lift nr vs item) | F-012 inventory deep dive W1.96, causes B and D (shapes only) | ruler (expected set) | invented T-EX04 (`evals/bench_expected.py` LINES4, PAGES4): lighting points 10, power points 9, a consumer unit, a distribution board | `tests/test_tech_golden_w199.py` (12 cases; all fail on main before W1.99) |
| W1.73 K1a, K1b, K5b: a storey with rooms and no finish entry; a printed screed made `floorsplit` change 0 entries (r7 F-007); no skirting in m, no decoration | r7 F-007 rebuild, findings register 15 Dec (15 lines) | inventory | two storeys, no finish words: gf kitchen 20, living 24, WC 2 m2; ff bedrooms 14 and 12, bathroom 6, landing 5 m2; r7 shape: unnamed floor over all, screed gf and ff, wall and ceiling board, timber skirting | `tests/test_tech_golden_w173.py::test_w173_every_storey_with_rooms_gets_its_finishes_and_skirting_wet_and_dry`, `::test_w173_a_printed_screed_no_longer_stops_the_floor_split`, `::test_w173_roomfinish_on_the_r7_shape_splits_the_floor_and_adds_the_skirting_decoration` and 5 more |
| W1.80 K24: the storey read from the page title only; F-007 draws ground and first floor on one sheet whose title names no storey, so `roomfinish` changed 0 entries and test 1 checked no storey finish | F-007 on main 16fce92, 4 inventories (manager brief W1.80, 15 Dec) | inventory, test 1 | one sheet 'Proposed Plans', views 'Proposed Ground Floor Plan' (kitchen, living, WC) and 'Proposed First Floor Plan' (bedrooms 1 and 2, bathroom); a store in a section view, a shed in no view, a lounge in an existing plan; control: one storey per sheet | `tests/test_tech_golden_w180.py::test_w180_two_storeys_on_one_sheet_give_both_storeys_with_their_rooms`, `::test_w180_roomfinish_adds_entries_for_both_storeys_each_with_its_own_rooms`, `::test_w180_a_room_in_no_storey_view_is_a_question_naming_the_sheet_never_a_guess`, `::test_w180_control_one_storey_per_sheet_still_reads_the_title` and 3 more |
| W1.95 K33: an unnamed finish, skirting or upper floor entry where a finishes schedule, note or section names the type; a note naming a room the plan spells otherwise read as storey-wide | F-007 plain judge, 9 lines not found (manager brief W1.95, 15 Dec) | inventory | two storeys, gf kitchen, living, WC, ff bedrooms 1 and 2, bathroom, landing: a room finishes schedule (carpet, porcelain tiles, engineered oak); landing untyped; 'Bathroom walls: ceramic wall tiling'; 'Ceilings: 12.5mm plasterboard and skim'; '22mm chipboard flooring on C24 softwood joists' with a garage ceiling joist line; 'allow for tiling', 'carpet or timber'; 'walls to shower rooms ... plasterboard' with no shower room drawn; 'Skirting to bedrooms: 100mm timber ogee' | `tests/test_tech_golden_w195.py` (9 cases; 7 fail on main 0dc62f7, the two never-a-guess controls pass on both) |
| W1.81 K25, K26: a services key typed `not_takeoff` (twin socket, shaver socket, wall light, external light: no node, no miss); no skirting in m, test 1 quiet | real F-007 inventories on main 16fce92, 15 Dec (5 lines) | inventory (test 1) | one plan with rooms kitchen, living, WC: a key of 4 items typed not_takeoff; drainage notes and a drainage line key typed not_takeoff (controls); a plan titled "Proposed Plan" with no skirting; a storey with the skirting decoration only | `tests/test_tech_golden_w181.py::test_k25_a_key_typed_not_takeoff_with_four_items_is_a_miss`, `::test_k25_a_real_not_takeoff_schedule_stays_quiet`, `::test_k26_a_plan_with_rooms_and_no_storey_in_its_title_needs_skirting`, `::test_k26_a_skirting_decoration_alone_is_no_skirting_in_m`, `::test_k26_a_house_with_skirting_passes` and 1 more |
| W1.83 K28: test 1 false miss: an elevation key typed `not_takeoff` whose items other entries already hold, flagged "holds N take-off items" | real inventory, manager brief W1.83 (15 Dec) | inventory (test 1) | the W1.81 key of 4 items, held by an entry on the node, a question on the node (W1.84: was the NRM item), holding the row, and a question holding the legend line; control: a catch-all holds nothing | `tests/test_tech_golden_w181.py::test_k28_a_key_whose_items_other_entries_hold_stays_quiet`, `::test_k28_only_the_items_no_entry_holds_count` |
| W1.84 K28 tightened: W1.83 let any entry on the same NRM item code (x.y.z) hold a key item; a real services key typed `not_takeoff` (44 items) was quiet: twin and shaver sockets held by single, USB sockets and spurs (5.8.2), downlights and wall lights by point and pendant entries (5.8.3) | real inventory, manager brief W1.84 (15 Dec, 5 firm lines) | inventory (test 1) | a key of twin socket, shaver socket, downlight, wall light typed not_takeoff; entries on single socket, USB socket, pendant point only; control: own-node entries and a cited row hold | `tests/test_tech_golden_w184.py::test_w184_sibling_nodes_of_the_same_nrm_item_hold_no_key_item`, `::test_w184_own_node_or_a_cited_row_still_holds` |
| W1.75 K5a, K5c, K5e: test 1 named the missing foundation run and abutment flashing but nothing repaired them (r7 F-007: 3 of 4 inventories still no run, house refused); a printed sill was never named (2.6.1 m) | r7 F-007, findings register 15 Dec (K5a, K5c, K5e) | inventory (fix turn) | bench houses T-FX01 (strip foundation, lead flashing, stone sill printed) and T-FX02 (foundation "design by engineer", glazed roof, window board), frozen inventories with the misses planted; stub model answers, no live call | `tests/test_tech_golden_w175.py::test_w175_the_fix_turn_adds_the_run_the_flashing_and_the_sill_and_test1_clears_them`, `::test_w175_a_bad_entry_is_refused_and_the_miss_stays`, `::test_w175_a_glazed_roof_alone_is_no_flashing_evidence`, `::test_w175_an_implied_item_no_page_prints_becomes_a_question`; part 2 (T-FX03, house and garage, two storeys): `::test_w175_two_buildings_and_no_buildings_given_is_refused`, `::test_w175_two_storeys_and_no_storeys_given_is_refused_for_a_sill` and 20 more |
| W1.59 C13: no finish named, one floor line per storey; the firm prices the wet-room floor apart | F-007 deep dive, 15 Dec (1 line) | inventory | first floor: bedrooms 12 and 14, en-suite 4, landing 6 m2: wet 4, dry 32 | `tests/test_tech_golden_w159.py::test_c13_no_finish_named_splits_each_storey_into_wet_rooms_and_the_rest`, `::test_c13_a_named_finish_in_the_building_leaves_the_floor_as_it_is` |
| W1.46: test 1 took storeys from the inventory's entries only, so a storey no entry named was never checked for finishes | cloud baseline 14 Dec: F-002 finishes on the ground floor only, F-007 no floor finish at all (16 firm lines) | inventory (test 1) | T-L3B run-1's inventory with its ceiling on the ground floor only and every first floor entry on `all`: the first floor plan (P002) has rooms, test 1 names `storey ff: no floor finish`, `... wall ...`, `... ceiling ...`; the old rule's storeys hold no ff | `tests/test_tech_golden_l3.py::test_l3b_finishes_on_the_ground_floor_only_are_a_miss_on_the_first`, `tests/test_fillcheck.py::test_a_storey_drawn_with_rooms_needs_each_finish` |
| W1.44: the house ran on an inventory test 1 had failed (8 misses, a whole group among them; about 5 firm lines lost) | F-007 cloud baseline, 14 Dec | house (the gate), inventory (test 1) | T-L3B run-1's frozen inventory with its internal walls (2.7) taken out: test 1 names the group, the run's accept file does not, the house refuses it (exit 4) before any model call; old code went straight to `build` | `tests/test_tech_golden_l3.py::test_l3b_a_key_set_missing_a_group_the_drawings_show_is_refused_before_the_house`, `::test_l3b_replay_house_records_the_accepted_test1_misses`, `tests/test_house8.py::test_a_key_set_with_a_test1_miss_is_refused_before_the_house` |
| W1.45: the route never read spec documents whole (E58), so an inventory built on its scan missed every spec page the scrapbook marked "no" | F-012 cloud baseline, 14 Dec (47 "sheet not read", all spec pages; laptop 0) | scan (route), inventory (test 1) | T-L2 with a two-page spec document the scrapbook marked "no", the digest's answer canned: the old route (no digest) leaves both pages "not read" in test 1; the new route digests them before the inventory, 0 misses; a job with no spec document: no step, no call, `specs.json` byte-equal | `tests/test_tech_golden_l2_specs.py::test_l2_old_route_leaves_the_spec_pages_unread`, `::test_l2_route_reads_spec_documents_whole_before_the_key_set`, `::test_l2_route_without_spec_documents_is_unchanged` |
| P138: a quantity read off a sheet with no scale and no figure was kept | tech golden first; the rule's evidence: 0 of about 5,000 v13 quantities | house | T-L2, the garden room sketch | `tests/test_tech_golden_l2.py::test_l2_house_refuses_a_number_off_a_sheet_with_no_scale` |
| P142: an inventory put entries on general nodes though every type is printed | T-L3 first pair, run 2 | inventory | T-L3, the stored p142 run | `tests/test_tech_golden_l3.py::test_l3_p142_a_key_set_on_general_nodes_takes_the_printed_types` |
| P141: a mark column headed "Door Ref" missed, every door its own type | F-012 (29 doors in 29 types, true 18) | inventory | T-L2 pertype case | `tests/test_tech_golden_l2_rules.py::test_l2_pertype_one_entry_per_door_type_named_by_its_mark` |
| E90 finishrows: an outside schedule row became a floor finish on `site` | F-011, split run (E90) | inventory | T-L2 finish rules | `tests/test_tech_golden_l2_rules.py::test_l2_finish_rules_leave_an_outside_row_on_site` |
| E80 named: a stud partition and extract fans named on a line demoted to usual items | F-007, v15 (E80) | inventory | T-L2 named rules | `tests/test_tech_golden_l2_rules.py::test_l2_named_a_usual_item_is_one_nothing_names`, `::test_l2_check_refuses_a_usual_item_a_line_names` |
| E80 legend: legend rows on the wrong node (strip light, TV outlet, air vent) | F-007, F-011 (E80) | inventory | T-L2 legendnr, downlight only (the outlet case is a unit test) | `tests/test_tech_golden_l2_rules.py::test_l2_legendnr_a_legend_row_counts_symbols_on_an_nr_node` |
| Rule 4: assumed lines passed as confirmed | F-008 d2 (47 of 91 unflagged), F-012 "(a1)" | draft | T-L1-07 | `tests/test_tech_golden_l1.py::test_l1_07_rule_4_guess_flagged_in_the_draft_and_scored` |
| E78/E79: an unspecified node group scored right, the wrong-job control rose to 14% | F-011 vs F-007 control (E79) | judge | T-L1-06 | `tests/test_tech_golden_l1.py::test_l1_06_generic_node_never_proves_a_match` |
| W1.63 A: the one-candidate pair joined different items: our DPC (104.45 m, node `ext_wall.dpc_m`, 2.5, written under 1.1.1) paired to the firm strip foundation (77.45 m, 1.1.1) | F-007 rescore with `--pull` (W1.61), 15 Dec | judge (code mend) | T-L1-11 (old code: 3 pairs, the strip foundation 34.9% off; new: 2 pairs, the strip not found; build-up and floor insulation still pair) | `tests/test_tech_golden_l1.py::test_l1_11_one_candidate_pair_needs_the_item_not_only_code_and_unit`, `tests/test_code_pull.py::test_w163_one_candidate_needs_a_node_of_the_firm_element` |
| W1.65: the one-candidate pair still joined different items when the node sits in the firm element: our DPC (104.45 m, node `fnd.dpc_m`, 1.1.1) paired to the firm strip foundation (77.45 m, 1.1.1) | F-007 v3 run, rescore with `--pull` (W1.63 rule), 15 Dec | judge (code mend) | T-L1-12 (W1.63 code: 3 pairs, the strip foundation 34.9% off; new: 2 pairs, the strip not found; build-up and floor insulation still pair) | `tests/test_tech_golden_l1.py::test_l1_12_one_candidate_pair_needs_the_item_named_not_only_its_element`, `tests/test_code_pull.py::test_w165_one_candidate_needs_its_item_named_in_the_firm_text` |
| W1.66: W1.65 lost a right pair: our floor build-up (32.4 m2, `low_floor.build_up_m2`) against the firm 1.1.3 m2 line (37.0), whose text lists the floor's layers, never "build" | F-002, rescore with `--pull` (W1.65 rule), 15 Dec | judge (code mend) | T-L1-13 (W1.65 code: 0 pairs, 3 not found; new: build-up and timber frame kit pair, the strip not found) | `tests/test_tech_golden_l1.py::test_l1_13_a_composite_node_is_named_by_its_layers` |
| W1.63 B: one drawn consumer unit on two inventory nodes (`power.consumer_unit_nr` 5.8.2, `mains_dist.consumer_unit_nr` 5.8.1): ours 2, firm 1 | F-007 inventory, 15 Dec | inventory (conflicts, check) | a box house's services: one board on the ground floor listed on both nodes; old code: no conflict, both listed, the check passes; new: 5.8.1 kept, 5.8.2 "counted in", the check refuses both listed; another building or storey: two boards | `tests/test_tech_golden_w163.py::test_w163_one_consumer_unit_on_two_nodes_is_one_item_counted_twice`, `::test_w163_two_buildings_or_two_storeys_are_two_consumer_units`, `::test_w163_check_refuses_an_inventory_with_both_listed` |
| W1.69: a rebuild rule added a twin and nothing froze: `rung5` / `legend25` added `power.consumer_unit_nr` beside the listed `mains_dist.consumer_unit_nr`; `rebuild` checked without resolving, exit 2; 21 services key items stayed on the catch-all 5.8.other | F-007 rebuilds on main affa01e, 3 of 4 inventories, 15 Dec | inventory (rebuild) | T-L2 with a legend row Consumer unit on the catch-all and the board listed on 5.8.1; old code: rebuild exit 2; new: frozen, 5.8.2 counted in 5.8.1, the catch-all counted in the item entries (also after `rung5` then `lumps` or `legend25`); the `specs` pass: old code dropped the new twin, new counts it in | `tests/test_tech_golden_w169.py::test_w169_a_rebuild_resolves_the_twin_it_adds_and_freezes`, `::test_w169_the_legend_items_leave_the_catch_all`, `::test_w169_the_specs_pass_counts_a_new_twin_in_not_out` |
| W1.83 K27: a rebuild rule counted the kept twin in itself: the inventory frozen with `power.consumer_unit_nr` counted in the listed `mains_dist.consumer_unit_nr` (W1.69), the kept entry holding the legend row; `lumps` / `legend25` retired the kept entry counted in itself, exit 2 | real inventory, manager brief W1.83 (15 Dec) | inventory (rebuild) | T-L2 with a Consumer unit legend row on the 5.8.1 entry's rows; `rung5` then `lumps` or `legend25` | `tests/test_tech_golden_w183.py::test_w183_a_rule_never_counts_the_kept_twin_in_itself` (2 cases) |
| W1.91 K29: the symbols step picked sheets by the words electric, lighting, power, socket and kept the first 6: "M&E ground floor", "Mechanical services", AV and data plans never counted; more services sheets cut silently; a storey's electrics never counted (data outlets 3 vs 30) | W1.89 house-short survey and W1.90 survey (F-005, F-011, F-012), 15 Dec | scan (symbols pick) | invented scrapbook: ground, first floor plans, "M&E ground floor", "Electrical first floor", "Mechanical services", AV GA, M + E, data and Wi-Fi, heating and plumbing sheets; a sheet with a services legend in its transcript; 9 services sheets; three storeys with rooms and services sheets for two; controls: plain plans, a wall key, a job with no services sheet | `tests/test_tech_golden_w191.py` (10 cases; the 3 route cases fail on main, the key and storey cases need the new module, the 4 controls pass on both) |
| W1.61: the code pull by sub-code (ADR 0076) pulled other items into a group: radiators 6, thermostats 6, a programmer 1 into the towel rails (17 against 5); flue into boiler; duct terminals into fans; a screen into the shower | F-007 free rescore with `--pull` (15 Dec): within 10% 20 -> 19 of 46, within 25% 29 -> 26 | judge (code mend) | T-L1-10 (old code: 33%, the towel rail item over 50%, control 33%; new: 100%, control 0%); T-L1-09 kept under the family rule (node ids added) | `tests/test_tech_golden_l1.py::test_l1_10_pull_by_item_family_and_one_candidate_and_the_control_stays_down`, `tests/test_code_pull.py` |
| W1.54: our unmatched line of the group's sub-code and unit left out, so the item compared 2 against 8 | F-007, inventory v3 deep dive (15 Dec): 5.8.2 nr, R52 / R53 6 against 2, R49 10 against 1 | judge | T-L1-09 (old code: 50%, the socket item over 50%; `--pull`: 100%) | `tests/test_tech_golden_l1.py::test_l1_09_split_sockets_pulled_by_sub_code_and_the_control_catches_a_rise`, `tests/test_code_pull.py` |
| W1.60 C1c: two legend kinds mapped to one nr node (11 + 1 symbols), the house counted 1 | deep dive of saved runs, 15 Dec (5.8) | house | T-L3S2 box A | `tests/test_tech_golden_l3s2.py::test_l3s2_a_two_legend_kinds_one_node_short_is_found_with_both_numbers`, `::test_l3s2_a_the_fix_turn_carries_the_doubt_and_its_fix_stands`, `::test_l3s2_still_wrong_after_the_fixes_is_a_question_never_a_count[A]`, `tests/test_measurement_services.py::test_a_node_short_of_the_symbols_of_every_legend_kind_mapped_to_it_is_a_finding` |
| W1.60 C3: wet rooms differ between fitting nodes (the GF WC with a pan and a shower and no basin; basins from an FF tag tally) | deep dive of saved runs, 15 Dec (5.1) | house | T-L3S2 box B | `tests/test_tech_golden_l3s2.py::test_l3s2_b_the_gf_wc_with_a_pan_and_a_shower_and_no_basin_is_the_one_finding`, `::test_l3s2_still_wrong_after_the_fixes_is_a_question_never_a_count[B]`, `tests/test_measurement_services.py::test_a_room_with_a_wc_pan_and_no_basin_is_a_finding_naming_the_room` |
| W1.60 C8a: picture key read wrong (8 rows into 3 fills, a 2-line material as 2 rows, a Comments row as a fill; block +11%, stud -23%) | deep dive of saved runs, 15 Dec (2.7) | scan | T-L2 key-4 page | `tests/test_wallpic.py::test_key_rows_join_a_wrapped_row_and_drop_a_comments_cell`, `::test_a_fill_two_key_rows_share_is_flagged_so_the_house_asks` |
| wallpic: dimension ticks read as hatch; a "stud" spanning two walls and a radiator | F-007 P002 (house v14) | scan | T-L2-W | `tests/tech_golden/l2/test_tech_l2_wallpic.py::test_nothing_but_the_drawn_walls_is_read_inside`, `::test_two_stud_walls_with_a_radiator_between_are_two_walls` |

### Golden bugs with no case yet (audit, 14 Dec): the backlog, most likely to come back first

Found by an audit of the parking lot, the experiment log and the rules register: 31 golden bugs, 10 with a tech
golden case (above), 12 with a unit test only, 9 with no test. Each gets its case one at a time (ADR 0066).

| # | Bug | Found on | Stage | Status | Test today |
|---|---|---|---|---|---|
| 1 | P145: wall picture reader pairs trench lines as walls, a divider short, two walls read twice | F-007 P001, FF | scan | open | none |
| 2 | P151: a run folder holds another inventory than the one its house measured | F-008, F-012 rung v13d (E83) | runner | open | unit: the house API refuses the pair, not the runner |
| 3 | P135: `1 item` written where the house holds an area | F-002, F-009, F-008 (E2, E74) | draft | open | none |
| 4 | P120: a house input too big (561k tokens) refused, 0 quantities | F-003 holdout | house | open | none |
| 5 | E83: money right depends on Python's hash seed | 4 priced jobs | judge | not sure | none |
| 6 | House v8 code questions: part areas given as whole (one storey, flat area of a slope, faces dropped) | F-008, F-011, F-012 | house | fixed | unit only (`tests/test_house8.py`) |
| 7 | E53: door kind from the handing column; one mark in two entries | F-008, F-011 | inventory | fixed | unit only (`tests/test_keyset_rules.py`) |
| 8 | E50/E52: one material under two elements; stair soffit as a ceiling | F-008, F-012 | inventory | fixed | unit only (`tests/test_keyset.py`) |
| 9 | E44: nrm1-map repeats codes under insulation | dictionary build | dictionary | fixed | none |
| 10 | P85: the sums check reads "3.00 m plus 200 mm bearing each end" as 3.20 | not sure | draft | open | unit test asserts the misread |
| 11 | E29, E34, E37, E49: storey and count-once misreads, a twin frame counted 3 times | F-008, F-011 | house, judge, scan | fixed | unit only, the exact cases |
| 12 | E40 counts dropped; E56 lamp-socket entry retired; E15 symbol counts with fills; rooms counted 4 times | F-011, F-002 | draft, inventory, scan | fixed or not sure | not sure |


## Beside it: the prompt bench (W1.58)

One model call with one prompt version, alone, on 11 synthetic houses with perfect inputs (W1.62: the entry calls
on a perfect frame, and the scan's symbols call on a services sheet drawn by code as L2 and L3 draw pages):
[prompt-bench.md](prompt-bench.md) (ADR 0080). The tech golden set checks the route end to end; the bench measures
one call's own error, by band, before a prompt goes to a rung.

## How it gates a change

```mermaid
flowchart LR
    ch["one change<br/>(scorer, inventory code,<br/>house, draft prompt)"] --> l12{"L1 + L2<br/>pytest, seconds"}
    l12 -- fail --> fix["fix: a bug, not a tuning"]
    l12 -- pass --> l3{"L3 box house<br/>if the change touches<br/>the route or a prompt"}
    l3 -- fail --> fix
    l3 -- pass --> cheap{"cheap tests on the<br/>real inventories (test 1, 2)"}
    cheap --> rung["rung on the work set<br/>(method.md)"]
    rung --> hold["holdout at milestones"]
```

- L1 and L2 run in every `pytest` and the push gate: a scorer or inventory change that breaks a planted answer cannot
  be pushed.
- L3 runs before every rung whose change touches the route or a prompt. A rung on the work set costs hours; L3 costs
  minutes and catches a broken prompt or a lost group first.
- A failed level is a bug to fix. The known answers are never edited to make a change pass; a planted answer
  changes only with an ADR that says why it was wrong.

## Beside the business golden set

| | Technical golden set | Business golden set |
|---|---|---|
| Question | is our code right? | is our take-off good? |
| Jobs | invented, `T-xxx` | the firm's, `F-0xx` (work, holdout, left out) |
| Where | in git (L3 PDF drawn at test time) | laptop only, outside git (ADR 0034 numbers only) |
| Answers | exact, computed by code | a person's take-off, cleaned to an ideal set |
| Pass | exact (L1, L2), within tolerance (L3) | McNemar: better than the last rung |
| Tuned on? | never: a failure is a bug | work set yes, holdout never |
| Runs | every push (L1, L2); per rung (L3) | per rung (work set); milestones (holdout) |

## To build (in order, each its own item)

1. L1: the 8 cases, the `tech_l1` marker, a runner that loads each case into the real scorer. Plain code. **Built.**
2. L2: the mocked job `T-L2` and the canned answers; `tech_l2` marker. **Built.**
3. L3: `draw.py` (vector PDF, standard library or the extract group's PyMuPDF), the known take-off, a `live`
   `tech_l3` test that runs the route headless on the laptop. **Built.**

Markers in `pyproject.toml`: `techgolden` (L1, L2, L3 replay), `tech_l1`, `tech_l2`, `tech_l3` (default run); the
L3 drawing test also `extract`, the live route also `live`.
