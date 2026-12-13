# Technical golden set: synthetic jobs with known answers (design, W1.34)

> Where am I: [map](../README.md) → [method](method.md) → **this page**.

Status: **design only, no code yet** (coordinator's brief for Florin, 13 Dec 2026). Each level is built and
reviewed on its own, starting with L1.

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
| L1 | the scorer counts right: count once, units, storeys, tolerance, wrong-job control, McNemar | invented firm lines, our lines, and the judge's verdicts given (no model) | `pytest -m tech_l1`, in every pytest run and the push gate | seconds | every case gives its exact planted score |
| L2 | the key set and house code: schedule rows, legend, finishes per storey, questions instead of guesses | mocked transcripts and `specs.json`, canned model answers | `pytest -m tech_l2`, in every pytest run and the push gate | seconds | entries, counts and questions exactly as planted |
| L3 | the whole route end to end: scan, key set, house, draft, judge | a tiny PDF drawn by code into a temp folder | `pytest -m "live and tech_l3"`, opt-in, on the laptop | minutes | every quantity within its tolerance, no line missing, no guess unflagged |

Nothing of a firm's is in this set: the line text is our own generic words, the jobs are numbered `T-xxx` (never
`F-0xx`), and the L3 PDF is never committed (the gate blocks `.pdf`): code draws it each run.

## L1: judge and score, plain code

Each case is a JSON job under `tests/tech_golden/l1/`: firm lines (with NRM code, unit, quantity, storey, area tags),
our lines, and the verdicts a judge would give (as `judge-memo.json`, so no model runs). The scorer must give the
planted score exactly. Each case plants one trap that a scorer bug would fall into.

```mermaid
flowchart LR
    case[("T-L1-xx.json<br/>firm lines, our lines,<br/>given verdicts")] --> sc["the real scorer<br/>judge_flow, count_once,<br/>qty_compare, compare"]
    sc --> got["score"]
    exp[("planted score<br/>and trap")] --> eq{"equal?"}
    got --> eq
    eq -- no --> bug["scorer bug:<br/>the trap names it"]
```

| Case | Planted score | Trap | A scorer bug it catches |
|---|---|---|---|
| T-L1-01 | 100% | tolerance edge: one m2 line 4.9% off (right), its twin 5.1% off in a second case (wrong) | tolerance read as <= vs <, or per line instead of per item total |
| T-L1-02 | 75% | unit mismatch: one firm line in "item" where NRM 1 counts nr, ours in nr with `also` | a unit gap scored as a loss, or `also` ignored |
| T-L1-03 | 50% | storey split: the firm writes ground and first floor apart; we write one line per storey and one "all" line | the "all" line counted again on top of the storeys |
| T-L1-04 | 25% | double count: the firm repeats one wall area for inner and outer leaf | count once not applied, so our one-leaf area looks half |
| T-L1-05 | 0% | wrong job: our draft is job A's, the firm lines are job B's | wrong-job control: any score above 0 here is a loose rule |
| T-L1-06 | 50% | generic node: half our matches sit only on an "unspecified" node | the generic-node rule (E49) not applied |
| T-L1-07 | 75% | rule 4 guess: one right quantity rests on an assumption with no flag | an unflagged assumed line counted as right; the draft's key check must refuse it |
| T-L1-08 | p known | McNemar: two drafts a side with planted won 8, lost 1 | `evals.compare` gives the exact two-sided p (0.039) and the right per-job noise |

## L2: key set and house logic on mocked transcripts

One invented job, `T-L2`, as the scan would leave it: transcripts per page, `specs.json`, and the model's answers
saved as files (the key set call, the house call), so the code runs with no model.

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

| Planted | Expected |
|---|---|
| door schedule of 7 doors in 3 types (one on a continuation page, one tag with a storey prefix) | 3 entries with expected counts 3, 2, 2; the prefixed tag on the right storey |
| a services legend of 5 items, the canned key set lists 4 | test 1 names the 5th as a miss |
| a finish schedule of 4 rows over 2 storeys | floor, wall and ceiling finish entries on each storey |
| one plan sheet with no scale and no figures | the house raises a question for every entry it sources; no quantity |
| a repeat view of the same plan | the sheet's role is "check", not "not ours" |
| a canned key set that cites a label only found in its notes | `check_keyset` fails it |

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

1. L1: the 8 cases, the `tech_l1` marker, a runner that loads each case into the real scorer. Plain code.
2. L2: the mocked job `T-L2` and the canned answers; `tech_l2` marker.
3. L3: `draw.py` (vector PDF, standard library or the extract group's PyMuPDF), the known take-off, a `live`
   `tech_l3` test that runs the route headless on the laptop.

Markers to add to `pyproject.toml` when built: `tech_l1`, `tech_l2` (default run), `tech_l3` (opt-in with `live`).
