# Technical golden set: synthetic jobs with known answers (design, W1.34)

> Where am I: [map](../README.md) → [method](method.md) → **this page**.

Status: **L1, L2 and L3 built** (13 Dec 2026, W1.34): `tests/test_tech_golden_l1.py`, `tests/test_tech_golden_l2.py`,
data under `tests/tech_golden/`; L3: `tests/tech_golden/l3/`, `tests/test_tech_golden_l3.py`. Each level is built and reviewed on its own.

The business golden set (the firm's jobs, on the laptop) tells us whether we are **good**. It cannot tell us whether
our code is **right**: its answers are a person's take-off, with habits, double counts and work not on the
drawings. This set is the opposite. Small jobs we invent, where every answer is known exactly, so a wrong number
can only be a bug.

```mermaid
flowchart LR
    subgraph git["in git: synthetic, no firm data"]
        l1["L1 judge and score<br/>invented lines, known %<br/>plain code, seconds"]
        l2["L2 key set and house logic<br/>mocked transcripts<br/>plain code, seconds"]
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
| L2 | the key set and house code: schedule rows, legend, finishes per storey, questions instead of guesses | mocked transcripts, canned model answers | `pytest -m tech_l2`, in every pytest run and the push gate | about 8 s | entries, counts and questions exactly as planted |
| L3 | the whole route end to end: scan, key set, house, draft, judge | a tiny PDF drawn by code into a temp folder | `pytest -m "live and tech_l3"`, opt-in, on the laptop | minutes | every quantity within its tolerance, no line missing, no guess unflagged |

Nothing of a firm's is in this set: the line text is our own generic words, the jobs are numbered `T-xxx` (never
`F-0xx`), and the L3 PDF is never committed (the gate blocks `.pdf`): code draws it each run. Both levels together:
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
| T-L1-08 | p 0.0391 | McNemar: 10 firm lines, two drafts a side; B wins 8, loses 1; one line flips between A's own drafts | a wrong exact p (2 x 10 / 512), a flip counted as a change, noise not from A's two drafts | `qty_compare.compare` by cluster and by line, `evals.compare` (judge v2), ledger rows |

## L2: key set and house logic on mocked transcripts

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
| door schedule of 7 doors in 3 types over 2 pages (`D06` on the continuation page, `1D07` with a storey prefix); the canned key set lumps the cupboard doors with the room doors | `rung5` splits them: `int_door.room_none` 3 (`1D07` on ff by its prefix), `room_fd30` 2, `cupboard_or_store_none` 2, each with its marks |
| a services legend of 5 items; the canned key set lists 4 and leaves the fifth on the catch-all `5.8.other` | test 1 names it ("held only by catch-all"); after `rung5` a `power.fused_spur_nr` entry with a locator question, and test 1 has no miss |
| a room finish schedule of 4 rows over 2 storeys | floor, wall and ceiling finish entries on each storey; without the ceiling entry test 1 names both storeys |
| a garden room sketch with no scale and no figures | the house answers a question for the entry it sources, no quantity; a number read off it must be refused (xfail, P138) |
| a repeat view of the ground floor (furniture layout) | its role is check (stair, partitions), never a source |
| a canned key set that cites a label only found in a page's notes | `check_keyset` fails it, by name, and freeze refuses it |
| test 2 on 12 invented firm lines | v1 named 9, exact 7, same unit 6; after the rules exact 9, same unit 8; one unit gap (windows in nr); the floor tiles and emulsion are named on the finish schedule (P140) |

### L2 rule cases (`tests/test_tech_golden_l2_rules.py`)

One case per key set rebuild rule, through `keyset.rebuild` (the change log path), on T-L2 with one planted edit.

| Rule | Planted | Expected (asserted) |
|---|---|---|
| `pertype` | the door schedule's marks headed "Door Ref" | 4 door entries by size and rating, marks 1D07 and D01, codes per type (P141) |
| `named` | two usual items frozen; a notes line then names the manifold | the manifold listed on that page, type to confirm, type and locator questions; the fire seal stays usual |
| check (E80) | a usual item a notes line already names | the build fails it by name; never frozen |
| `legendnr` | the downlight legend row on an item node (strip lighting) | moved to `lighting.downlight_nr`; the item entry retired into it |
| `finishrows` | a setting-out datum row on the finish schedule, on the catch-all | `rows_not_ours` with its reason; the catch-all a question |
| `also` | none (the canned key set) | brick and partitions also in m, windows and clay tiles also in nr; doors and WC none |

Not yet a case: the drawn flag (drawings-only headline, ADR 0060): its code (`evals/drawn.py`) is not merged.

### Bugs L2 found (strict xfail, parking lot)

| Id | Where | What |
|---|---|---|
| P138 (fixed) | `extract/house8.py` | a quantity read off a sheet with no scale and no figure was kept (only figures of 3 or more digits are grounded, and ungrounded figures sit in `_meta`). Now `house8.blind_problems`: a measured quantity whose every source is such a sheet fails the call (one retry); 0 of about 5,000 real v13 quantities hit it (rules register) |
| P139 | `extract/keyset_rules.py` `cite_views` | a sheet checks an entry when the node's words are on it, type values included ("room", "none"): the garden room sketch checks the room doors; "Timber stair" checks the timber floor |
| P141 (fixed) | `extract/keyset_rules.py` `MARK_COL` | rule `pertype` missed a mark column headed "Door Ref" (also "Door No.", "Window Reference" on real jobs), so the marks became type cells and every door its own type, named by its row id. Found by the new pertype case; F-012 real schedules: 29 doors in 29 types, true 18 |
| P140 (fixed) | `evals/drawing_tags.py` `sheet_words` | test 2 showed a finish schedule's groups but never read its words, so a finish named only there was "not named". Now each key set schedule's pages count for the groups its kind shows |

L1 found no scorer bug.

## L3: a box house drawn by code, through the full route

One small house, `T-L3`, drawn as a vector PDF by a script at test time: plan, four elevations, one section, a
door and window schedule, all at 1:100 with a scale bar and printed dimensions.

```mermaid
flowchart LR
    gen["tests/tech_golden/l3/draw.py<br/>writes T-L3.pdf to a temp folder"] --> scan["1 scan"] --> ks["2 key set"] --> house["3 house"] --> draft["4 draft"] --> judge["5 judge vs<br/>the known take-off"]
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
schedule) and computes `KNOWN` from the same numbers. `python -m tests.tech_golden.l3.run OUT --runs 2` runs each
run's whole route in its own folder: `extract.pages --render`, `extract.transcribe` (opus), `extract.keyset`,
`extract.house8`, `extract.draft` (v13), then compares in plain code: every node the house measures an item on must
hold the known value within 5% (m, m2) or exactly (nr), node by node, since a layered element carries the area on
every layer. `--rejudge` scores saved runs again. Tests: `tests/test_tech_golden_l3.py` (marker `tech_l3` and
`extract`; the route test also `live`). The roof is drawn over the walls to their outside face, no parapet: the
pilot drawing said "behind a 150 mm upstand", the house read a parapet and gave the inside area, so the drawing was
made to say what the known answer means.

**First result (13 Dec, two runs, same drawing):** both 7 of 7 known items right, every step exit 0, no house
problem, no ungrounded figure, no quantity assumed. About 10 minutes each (in parallel).

| Item | Known | Run 1 (node: value) | Run 2 |
|---|---|---|---|
| foundation, centre line | 34.8 m | strip 34.8 | general 34.8 |
| external wall, net | 73.98 m2 | brick 76.86 (outer face), cavity insulation 73.96, block 72.06 (inner face) | general 76.86 |
| windows | 5.76 m2, 4 nr | pvcu 5.76; 4 rows | pvcu 5.76; 4 rows |
| doors | 2 nr | external 2 | external 2 |
| floor | 69.56 m2 | slab, DPM, insulation, screed 69.56 each | build-up 69.56 |
| roof | 80 m2 | single ply 80, insulation 80 | unspecified 80 |

**What it shows: the key set varies on the same drawing.** Run 1 listed 18 entries, each layer on its typed node.
Run 2 listed 9, five on generic nodes (`general`, `unspecified`, type to confirm) though every type is printed (the
pilot run did the same). The quantities are right either way; the headline judge scores a generic node as not right
(E49), so the same house can score very differently. A key set fix, measured on L3 first: re-run L3 twice after it.

What L3 proves that L1 and L2 cannot: the real prompts and the real model read a real drawing. It is the only level
that costs a model run, so it runs once per rung candidate, not on every push.

## How it gates a change

```mermaid
flowchart LR
    ch["one change<br/>(scorer, key set code,<br/>house, draft prompt)"] --> l12{"L1 + L2<br/>pytest, seconds"}
    l12 -- fail --> fix["fix: a bug, not a tuning"]
    l12 -- pass --> l3{"L3 box house<br/>if the change touches<br/>the route or a prompt"}
    l3 -- fail --> fix
    l3 -- pass --> cheap{"cheap tests on the<br/>real key sets (test 1, 2)"}
    cheap --> rung["rung on the work set<br/>(method.md)"]
    rung --> hold["holdout at milestones"]
```

- L1 and L2 run in every `pytest` and the push gate: a scorer or key set change that breaks a planted answer cannot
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

Markers in `pyproject.toml`: `techgolden` (L1 and L2), `tech_l1`, `tech_l2` (default run), `tech_l3` (with
`extract`, laptop; the route test also `live`).
