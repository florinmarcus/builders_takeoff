# W1.206 outside-wall prototype (scratch, not product)

Kept here so the work survives the session (W1.206 wrap-up, 22 Dec). Not imported by product code. CI runs only the plain-code modules: `heights.py` and `openings.py` through `tests/test_proto_w1206_heights.py`, `storeys.py` through `tests/test_proto_w1206_storeys.py`; the other scripts are not run.
Paths inside the scripts point at the session scratchpad; adjust `S` before running elsewhere. Inputs not in git: the job cards (`cards.json`, S3 `takeoff/bt-cloud/job-cards/`; `prog.py` reads `{S}/w194/cards.json`), the plan, grid and section pages per job (firm drawings, S3 `takeoff/drawings/`), the calibrated keys (see "Answer keys" below), and the F-009 hand outline (30 sides, 105.5 m) at S3 `takeoff/bt-cloud/outlines/F-009.json`, which `measure.py` reads from `{S}/w184/in/F-009_outline.json`. `grid.json` (the F-009 grid spec that `measure.py` loads on import, no firm text) is committed here; copy it to `{S}/w187/grid.json` or point `measure.py` at this folder. No firm text, no
raw AI answers in git: results, traces and scores are in S3 `takeoff/bt-cloud/proto-w1.206/` (W1.206 runs, `scores.json`, `bim_add*.json`; the W1.193 100-run baseline under `w193-noise/`).

## What it does

```mermaid
flowchart LR
    card["job card<br/>(S3 takeoff/bt-cloud/job-cards/cards.json)"] --> s1["stage 1, AI (claude -p, Read only)<br/>building, wall types + thickness,<br/>storey heights from a section"]
    plan["plan.pdf + plan_grid.png<br/>(crop covers the whole building)"] --> s1
    s1 --> s2["stage 2, AI<br/>trace the outside face<br/>as grid points"]
    s2 --> m["code: proto3.measure<br/>outer face from vector lines;<br/>refuse a wall measured under 50%"]
    m --> bim["BIM model add API<br/>(bim/bimmodel, pre-W1.207): GF walls,<br/>close_storey"]
    bim --> q["quantities read from the model<br/>centre line, outer girth"]
    q --> score["score.py: bands against<br/>the calibrated take-off<br/>(expected-v6 then; calibrated/ now)"]
```

| File | Role |
|---|---|
| `prog.py` | Headless runs: stage 1 and 2 per job, job card first, `--tools Read`, trace per call (`pdf_read` from the tool log) |
| `prompt_stage1_v5.txt`, `prompt_stage2.txt` | The prompts as run (stage 1 v5: card + heights) |
| `proto3.py` | Code measure: outer face, thickness, length; a wall under half the AI length is not measured |
| `bim_add.py` | Walls into the BIM model (`bim/bimmodel` as at b3f281a, before W1.207), questions for assumed walls and judged thickness; reads quantities back |
| `score.py` | Bands per calibrated line; gross area = outline x main-stack heights; diagnostic: gross less the key's window area |
| `proto.py` | The W1.188 measure, imported by `recrop.py` and `evaluate.py` (`proto3.py` is its copy with the 50% rule) |
| `pdflog.py`, `recrop.py`, `cropcheck.py` | PDF-read check per call; crop that covers the whole building; crop check |
| `evaluate.py` | F-009 scoring against the hand outline (30 sides, 105.5 m); imports `proto.py` and `measure.py` |
| `measure.py` | The earlier W1.187 measure and side matching (`key_sides`, `matches`), imported by `evaluate.py`; loads `grid.json` on import |
| `grid.json` | F-009's grid spec (clip, pixels per metre, dpi, scale 1:100, rotation): no firm text |

## Answer keys (a separate step, not in these scripts)

`score.py` reads plain files `{S}/w206/key-<job>.json`. They were exported by hand, once, before scoring: each job's
calibrated take-off loaded through `evals.expected_set.require` (which refuses an unapproved, changed or stale key)
and its result written to `key-<job>.json`. The scripts here do not call `require`, so the loader's check does not
run when scoring. This run read S3 `takeoff/bt-cloud/expected-v6/` (checked against `drawn-set-v2/`; F-013's
approved key was there too). Since 22 Dec the approved calibrated take-offs, all 10 work jobs including F-013, live
at `takeoff/bt-cloud/calibrated/` with the same quantities (the pointer `expected-CURRENT.md` says so); see the
[data map](../../architecture/design/data-map.md). A rerun repeats the export from `calibrated/` first.

## State at wrap-up (22 Dec)

- Jobs: F-007, F-008, F-009, F-012, F-013 (outside walls in the firm's scope, calibrated take-off v6). Out: F-005, F-011
  (no v6 yet), F-002 (extension only), B-002, B-004 (not the firm's outside walls), holdout.
- 2 runs per job, 20 AI calls, 0 failures, every call read the PDF. F-009 sides found 30/30 both runs.
- Last table (13 lines, same in both runs): 4 within 10%, 2 within 25%, 4 within 50%, 3 over 50%.
  Through the BIM model: F-007 centre line 49.43 m (key 49.4); F-012 80.33 m (key 80.207); F-012 outer girth 81.74 m
  (cavity tray key 83.0). Area lines were blocked then: the BIM model's add API had no wall height (W1.207 adds it).
- BIM model adds: F-007, F-012, F-013 close; F-009 refuses 3 porch nibs (judged 0.5 m thickness too thick for
  0.56 m nibs); F-008 open at one unmeasured spot near x 3, y -27.5 (kept as a question, not tuned).
- Three open causes: (1) height: one main-stack height on the whole outline, wings are lower; (2) openings not
  measured; (3) convention: which leaf (F-013 block = both leaves), cavity barriers include opening perimeters.

## Step 2: storeys and a height per wall (run 22 Dec: see "Second run")

One change against the first runs: the wall area comes from the BIM model, each wall with its own height.

```mermaid
flowchart LR
    s1["stage 1 v6, AI<br/>parts of the building (main, wing, ...)<br/>each with its storey heights"] --> s2["stage 2 v2, AI<br/>the trace; each wall names its part"]
    s2 --> m["code: proto3.measure<br/>(unchanged)"]
    m --> o["bim_add2.outline<br/>walls in line joined<br/>only within one part"]
    o --> h["heights.to_model<br/>add_storey (main stack), add_wall<br/>with the wall's own height"]
    h --> q["bim/bimmodel/quantities<br/>face_areas per wall, centre line,<br/>outer girth"]
    q --> sc["score2.py: bands, with the<br/>one-height figure beside each area"]
```

| File | Role |
|---|---|
| `prompt_stage1_v6.txt`, `prompt_stage2_v2.txt` | New prompt versions: parts with heights; a part id on every wall |
| `prog2.py` | `prog.py` run with the two new prompt files and their shape checks |
| `heights.py` | Plain code, no files: storeys and per-wall heights into the BIM model; areas read back. Tested on a made-up building in `tests/test_proto_w1206_heights.py` |
| `bim_add2.py` | A run's saved walls, measured by `proto3`, through `heights.to_model`; writes `bim_add2.json` |
| `score2.py` | The 13-line table; area lines show the old one-height figure beside the new one; writes `scores2.json` |
| `rebuild_inputs.py` | W1.209: the first runs' inputs made again under a scratch root, each grid picture checked against the first run's hash |

Rules in `heights.py`: the BIM model's storeys are the main part's (most storeys); every traced wall is on the ground
storey with its own height (the sum of its part's storey heights) and `spans` "storeys" when its part has more than
one; a judged height is assumed with a question; a wall with no part has a missing height and no area (counted in
`walls_without_area`, never guessed); a top storey the BIM model refuses as a storey (under 2.0 m to the eaves) is
added with a missing height and a question, and the walls keep their own height.

Rerun (needs `aws` logged in, `uv sync --group bim`, the `claude` CLI). `R` is a scratch root laid out as the first
runs' (`prog.py` reads it): `R/w193/inputs/<job>/plan.pdf`, `plan_grid.png`, `grid.json`, `R/w193/inputs/<job>_grid.json`,
`R/w206/inputs/<job>/section.pdf`, `R/w194/cards.json`, `R/w186/pages/<job>.pdf`, `R/w206/key-<job>.json`. The first session's `recrop.py` cannot make these (it is a record: it hard-codes that session's scratchpad and
reads a `w190a` folder no step here creates).
Checked 22 Dec (W1.209): S3 `takeoff/bt-cloud/proto-w1.206/` holds results only (`run/runs/<job>-S1|S2`,
`run/trace.jsonl`, `scores.json`, `bim_add*.json`), none of the inputs. `rebuild_inputs.py` (W1.209) makes them again
from the drawings; its docstring lists what to fetch first. Run on the 5 jobs it gave grid pictures with the same
hash as the first run's, and the first run's saved traces measured on them gave the first run's lengths to the
centimetre. `plan.pdf` is the plan page alone, not the first run's bytes (how the first session wrote it is not
recorded). `pillow` is needed for the grid pictures and is not in the `bim` group: add `--with pillow`.

```
export W1206_S=$R W206_OUT=$R/w206/run2
uv run --group bim python proto/w1206/prog2.py 4 F-007 F-008 F-009 F-012 F-013     # 2 runs a job, 20 AI calls
uv run --group bim python proto/w1206/bim_add2.py F-007 F-008 F-009 F-012 F-013   # writes $W206_OUT/bim_add2.json
uv run --group bim python proto/w1206/score2.py                                    # writes $W206_OUT/scores2.json
```

Not done in this step: F-009's piers (option `W206_PIER_T=1` in `bim_add2.py` gives a pier the thickness code measured
from its own faces; off by default, not yet tried on the job; taking a nib out of the loop is not built). F-008's
unmeasured spot needs no code: the wall stays assumed with a question, the storey stays open (no centre line), and its
measured walls still give areas. Openings, the leaf rule and blocks measured apart come after, one at a time.

## Second run (W1.209, 22 Dec): what a height per part did

5 jobs (F-007, F-008, F-009, F-012, F-013), 2 runs each, 20 AI calls, 0 failures, every call read the PDF. Same pages,
crops, section sheets and calibrated take-offs as the first run. 17 lines, 13 scored, 4 not measured (below DPC, an
inner-leaf part). Counted per run (26 scores): within 10% 8 before, 6 now; within 25% 4, 8; within 50% 8, 6; over
50% 6, 6. The stop rule fired: F-012's wall area went from within 50% to over 50%. Nothing was tuned.

| Job | Line | Before | Now | Why |
|---|---|---|---|---|
| F-007 | wall area | within 10% | within 50% | 2 walls refused (faces not parallel), 3 walls of a part with no height read |
| F-008 | wall area | over 50% | within 50% | parts lower than the main block now have their own height |
| F-009 | 2 wall areas | within 50% | within 25% (one run within 10% on one line) | lower parts; but 13 and 16 of 30 walls refused |
| F-012 | wall area | within 50% | over 50% | 10 of 16 walls refused; 3 more with no height |
| F-012 | 3 lengths | 2 within 10%, 1 over 50% | 2 within 25%, 1 over 50% | the new trace is shorter (71.6 m and 67.1 m; 76.2 m before) |
| F-013 | 4 wall areas | 2 within 25%, 1 within 50%, 1 over 50% | 1 within 10%, 1 within 10% and 25%, 1 within 50%, 1 over 50% | 10 of 26 walls have no height (their part was not named) |

Three causes, none of them a reading of a height:

1. **A one-storey part taller than the main block's ground storey is refused** (`wall-taller`: F-009, F-012).
   `heights.py` puts every wall on the ground storey, and the BIM model's storeys are the main part's. A wing 3.07 m
   high against a 2.69 m ground storey is refused, so its area is lost.
2. **A wall with no height has no area** (F-007, F-012, F-013): the AI named a part and gave it no heights (the
   section does not cut it), or gave the wall no part. These are questions; before, the one height covered them.
3. **The trace changed.** The stage 2 prompt now also asks for each wall's part, and the traces differ from the first
   run's: noise between the 2 runs is up to 7.4% (1.9% before), F-007 gained a wall, F-012 lost length, and some
   walls come out with faces not parallel (refused). So this run changed two things, not one.

## Replay (W1.209 step 2, 22 Dec): the height per part alone

The second run changed two things. This replay changes one: the walls are the first run's saved traces (checked: they
measure the first run's length to the centimetre), the parts and their storey heights are the second run's stage 1
answers, and one small AI call per job-run says only which part each fixed wall belongs to.

```mermaid
flowchart LR
    w["first run's walls<br/>(fixed, numbered)"] --> a["wallpart.py, AI<br/>wall n: part<br/>(one split point allowed on a wall)"]
    p["second run's stage 1<br/>parts + storey heights"] --> a
    a --> r["replay3.py<br/>same outline code; a split wall<br/>becomes two on the same line"]
    r --> m["heights.to_part_models<br/>one BIM model per part,<br/>its own storeys"]
    m --> s["sum over parts;<br/>13 lines, three columns<br/>scores3.json"]
```

| File | Role |
|---|---|
| `prompt_wallpart_v1.txt`, `wallpart.py` | The wall-to-part call: the plan with the fixed walls drawn and numbered; the answer is (wall number, part), with at most one split point on a wall that runs along two parts. It cannot move a wall |
| `heights.py`, `to_part_models` | One BIM model per part, each with its own storeys, through the normal add API. A wall with no part or no height read takes the first run's one height as ASSUMED with a question (`fallback_walls`, `fallback_area`) |
| `replay3.py` | Fixed walls + parts + links into the part models; scores the 13 lines beside the first and second runs |

Why one model per part: a part's own storeys make its walls fit (no `wall-taller` refusal for a one-storey part taller
than the main block's ground storey). The price: a part's outside walls are not a loop, so no part model closes and
the BIM model gives no centre line or outer girth; `axis_sum` is a plain sum of wall axes. The length lines are the
first run's, unchanged, because the walls are.

Found on the way: a traced wall can run along two parts (a straight wall along a wing and on along the main block).
One part per wall is not enough, so the call may give one split point; code puts it on the fixed wall (F-007 1,
F-008 1, F-012 2 splits a run).

Result, 5 jobs, 2 runs each, 10 AI calls, 0 failures, every call read the PDF; 13 scored lines, 26 scores:

| Band | First run | Second run | Replay |
|---|---|---|---|
| within 10% | 8 | 6 | 12 |
| within 25% | 4 | 8 | 6 |
| within 50% | 8 | 6 | 2 |
| over 50% | 6 | 6 | 6 |

Noise between the 2 runs: at most 1.8% (F-008 area). Every wall area is ASSUMED (judged heights or thickness, or the
stand-in height): F-007 3 walls 31 m2, F-008 12 and 4 walls 114 and 129 m2, F-012 3 walls 111 and 100 m2, F-013 10
walls 57 m2 take the stand-in height; F-009 none. Refused walls: F-009 3 pier nibs (as in the first run), F-008 6 and
3 (crossing at the unmeasured spot, faces not parallel).

What is left outside 10% is not all height, and height is not closed. Of the lines still outside 10%:

- **Still height, in part**: a part with no height on these two sheets took the stand-in height. It touches F-012's
  wall area (3 walls, 111 and 100 of 370 m2), F-008's (114 and 129 of 931 and 947 m2) and F-013's three area lines
  outside 10% (10 walls, 57 of 393 and 398 m2). How much of each miss that is was not measured: the true heights
  of those parts were not read.
- **Openings** (not measured yet): F-009 render, F-013 render, F-012 wall area in part.
- **Which leaf or face a line counts**: F-013 blockwork and cavity insulation; F-012 cavity barrier (a length).
- **F-008's walls** (two blocks on one plan): the walls with a read height alone are already over; cause not split.

Rerun: `wallpart.py` then `replay3.py`; their docstrings give the environment. `--with pillow` for the overlay.

## Openings (W1.210, 22 Dec): one change against the replay

Walls, parts and heights are the replay's, reused from its saved files. The one new reading: windows and outside
doors. **The BIM model has no add for windows or doors yet, so the openings are taken off beside the BIM model**, on
the per-wall face areas read from it (`to_part_models` now returns `wall_faces`). Nothing here is product code.

```mermaid
flowchart LR
    r["replay (fixed):<br/>walls, parts, heights,<br/>one BIM model per part"] --> f["wall_faces<br/>per wall: length, height,<br/>face area from the BIM model"]
    e["elevation sheets<br/>PDF + 1 m grid pictures"] --> a["openfind.py, AI<br/>each opening: wall number,<br/>box on the elevation, printed size"]
    r --> a
    a --> s["openings.size (code)<br/>printed and found in the text,<br/>else drawn lines, else ASSUMED"]
    s --> c["openings.check (code)<br/>in a wall, narrower, between foot<br/>and head, no overlap; else refused"]
    f --> c
    c --> n["openings.net<br/>face area less its openings"]
    n --> sc["replay4.py: 13 lines,<br/>replay beside now<br/>scores4.json"]
```

| File | Role |
|---|---|
| `prompt_openings_v1.txt`, `openfind.py` | The one AI call per job-run: every window and outside door on the elevations, the fixed wall it sits in, its box on the elevation grid, the ground floor level in that view, a printed size where one is printed. It cannot move a wall |
| `openings.py` | Plain code, tested on made-up input in `tests/test_proto_w1206_heights.py`: `size`, `check`, `net` |
| `replay4.py` | The replay's walls and areas, the openings sized, checked and taken off; scores the 13 lines beside the replay |

How a size is found, in this order: (1) a printed size the AI points at **and code finds in that sheet's own text**
(a schedule, or the plan sheet when the schedule is on it): PRINTED; (2) the outermost drawn lines around the AI's
box on the elevation, at the sheet's scale: SCALED; not tried when the box is much narrower than the read width (a
splayed bay face seen at an angle); (3) the AI's read size: ASSUMED, a question, counted. What the checks stand in
for: the BIM model validator's later checks on a window or door add. Their tolerances (0.3 m slack on the wall's ends,
foot and head; an overlap is more than 0.3 m both ways) are loose because the position along the wall is the AI's
judgement, not a measure.

Which lines are net (decided from the rule, before scoring): all 9 outside-wall area lines. The item list gives
these items the face `ext_wall`, and `method/qty-map.v5.json` says outside-wall areas are net of window and door
openings, each facing apart. The item list itself (`method/dictionary.v2.json`) has no net-or-gross field per item.
The 4 length lines do not change.

Result, 5 jobs, 2 runs each, 10 AI calls (F-007's two were run again: see below), every call read the PDFs; 13 scored
lines, 26 scores:

| Band | Replay | With openings |
|---|---|---|
| within 10% | 12 | 8 |
| within 25% | 6 | 10 |
| within 50% | 2 | 4 |
| over 50% | 6 | 4 |

| Job | Found | Accepted | Printed | Scaled | Assumed | Refused, why | Taken off, m2 |
|---|---|---|---|---|---|---|---|
| F-007 | 25 | 24, 25 | 18, 19 | 0 | 6 | 1, 0: no fixed wall (a first-floor wall set back above the garage) | 46.1, 48.6 |
| F-008 | 70 | 57, 58 | 15, 16 | 30 | 12 | 13, 12: 9 in walls the BIM model refused, 3 past the wall's end, 1 below the foot | 170.3, 175.0 |
| F-009 | 40 | 34 | 0 | 0 | 34 | 6: 4 no fixed wall, 2 in a refused wall | 132.5, 130.6 |
| F-012 | 33 | 25 | 25 | 0 | 0 | 8: no fixed wall (first-floor walls set back above one-storey parts) | 86.9 |
| F-013 | 58 | 54 | 54 | 0 | 0 | 4: 2 no fixed wall, 1 past the wall's end, 1 above the wall head | 67.5 |

Noise between the 2 runs: at most 2.2% (F-009 net area). Both runs of every job found the same number of openings.

The separate check, every opening found with a size (also one with no fixed wall, or refused), our window area
against the calibrated take-off's window area line: F-009 within 10% (68.42 and 67.37 against 65.22 m2), F-013 within
10% (51.95 against 57.28 m2), F-012 over 50% (49.4 against 99.16 m2). On F-012 our windows and outside doors together
are 105.87 m2, within 10% of that line: the large sliding sets are doors on the schedule we read, so the line seems
to hold them. F-007 and F-008 have no window or outside-door area line. No job has an outside-door area line.

What it shows. The openings were found and mostly sized from print, and where there is a window area to check
against, ours agrees on 2 of 3 jobs. But 6 area scores left the 10% band, because the wall area before openings
was already short in places and the openings had been hiding it:

- **Upper walls that stand on no traced ground-floor wall are not in the BIM model** (a first floor set back above a
  garage, a bay or a one-storey part). 15 openings in 4 jobs had no fixed wall to sit in; the walls they sit in are
  missing from the area too. This is the trace's limit (one storey's outline), not a reading error.
- **F-009**: every size is the AI's reading by eye (the elevations are pictures, nothing printed), and half the area
  taken off is doors (garage doors with arched heads, glazed screens).
- **F-008**: still over; 9 openings sit in walls the BIM model refused, so neither wall nor opening counts.
- Unchanged: the leaf or face a line counts (F-013 blockwork and insulation), F-012's cavity barrier length.

Two things that went wrong on the way, kept here so they are not repeated:

1. F-007's first two calls failed the answer shape twice: the AI named the plan sheet as the place of the printed
   sizes (the schedule is on it), and the shape check allowed only elevation and schedule ids. The check now allows
   `plan`; the two calls were run again with the same prompt.
2. F-013's elevation sheets say 1:100 but this PDF is drawn at 1:50, and the grid pictures were made at 1:100. The AI
   said so in its answer, and code confirmed it (box height over printed height: 1.99 on all four sheets, 1.0 on every
   other job). The AI's points are places on the page, so code re-reads them at the true scale (`W1210_TRUE`); no
   new AI call. `scale_check` in `scores4.json` shows the ratio per sheet. A sheet's printed scale is not proof.

Rerun: `openfind.py`, then `replay4.py`; their docstrings give the environment. The sheet list per job is a JSON
file outside git (firm file names stay there).

## Walls per storey (W1.213, 22 Dec): one change against the openings step

Before, only the ground floor plan was traced and each wall was stretched to its part's full height. Now each
storey that has a floor plan brings its own traced walls. Held fixed and not read again: the ground-floor walls
(the first run's traces), the parts and their storey heights (W1.209), the openings (W1.210). Stand-in heights stay
as they were: that is the next change.

```mermaid
flowchart LR
    g["ground floor (fixed):<br/>first run's walls, parts"] --> m
    u["upper floor plans<br/>upper_inputs.py: page + grid picture"] --> t["uppertrace.py, AI<br/>stage 2 v3: this floor's outside face;<br/>wall-to-part only where 2+ parts reach it"]
    t --> o["replay3.outline_of<br/>measured by proto3, as the ground floor"]
    o --> r["storeys.register<br/>the upper plan moved onto<br/>the ground floor's frame"]
    r --> m["storeys.to_storey_model<br/>ONE BIM model: a stack of storeys<br/>per part, a wall on its own storey"]
    m --> h["storeys.hang<br/>saved openings on the storey<br/>their height says"]
    h --> c["openings.check, net<br/>(beside the BIM model, as W1.210)"]
    c --> s["replay5.py: 13 lines,<br/>W1.210 beside now; scores5.json"]
```

| File | Role |
|---|---|
| `upper_inputs.py` | An upper floor plan as its own plan key `<job>.<storey>`: the page alone and its grid picture, drawn by `proto3` at the sheet's scale. Which sheet holds which floor is a JSON file outside git |
| `prompt_stage2_v3.txt`, `uppertrace.py` | The one new reading: the ground floor's stage 2 prompt, naming the floor. Where more than one part reaches the storey, `prompt_wallpart_v1.txt` (unchanged) names each wall's part; else code does |
| `storeys.py` | Plain code, tested on a made-up building in `tests/test_proto_w1206_storeys.py`: `to_storey_model`, `register`, `stands_on`, `hang`, `group_net` |
| `replay3.py` (`outline_of`, `fixed`), `replay4.py` (`read_openings`) | Split out so the same code measures a ground and an upper trace and sizes the openings; their own results do not change |
| `replay5.py` | The glue and the score table |

Rules in `storeys.py`:

- **One BIM model** (`bim/bimmodel` with storeys per part, W1.211). Each part has its own stack of storeys; a wall
  sits on its own part's storey and takes that storey's height; the ground floor closes across the parts. Checked
  on every run: with the ground floor alone, every wall stretched as before, this one model gives the W1.209
  replay's area to the centimetre (`same_as_replay`), so using it is not a second change in the numbers.
- **A storey with no traced plan is carried by the walls below it** (the old stretch, kept only there). A storey
  read under 1.0 m to the eaves (a roof storey) has no outside wall and is not traced.
- **An upper wall whose part is not named** takes the main part's height for that storey, ASSUMED with a question.
- **A wall the AI traced but code cannot measure** keeps its traced line, ASSUMED with a question (`ai_point`):
  counted, never dropped. That was already so for areas; the scored length lines are still the first run's.
- **`register`**: an upper plan is on its own page, so its walls are shifted onto the ground floor's frame by the
  shift that lays most upper wall length on ground-floor wall lines. `stands_on` then says how much of each upper
  wall stands on a ground-floor wall; the rest is a set-back stretch.
- **`hang`**: an opening the AI gave a fixed ground-floor wall goes, by its height above the ground floor, to the
  wall of its storey that stands over that wall. An opening the AI could give no fixed wall (it sits in a set-back
  wall) cannot be put on one wall by plain code: it is taken off its storey's set-back stretches as a group, a
  marked guess with a question, counted apart. Placing it on its own wall needs a new openings reading.

Result, 5 jobs (F-007, F-008, F-009, F-012, F-013), 2 runs each, 18 AI calls (12 traces, 6 wall-to-part), 0
failures, every call read the PDF; 13 scored lines, 26 scores, net or gross per line as W1.210:

| Band | W1.210 | Walls per storey |
|---|---|---|
| within 10% | 8 | 12 |
| within 25% | 10 | 6 |
| within 50% | 4 | 3 |
| over 50% | 4 | 5 |

| Job | Storeys traced | Upper walls, m | Upper area, m2 | Of it set back, m | Gross before, now | Openings hung on upper walls | as a group | Refused walls |
|---|---|---|---|---|---|---|---|---|
| F-007 | ground, first | 48.2 | 112 | 3.6 | 254, 262 | 11 | 1, 0 | 0 |
| F-008 | ground, first, second | 190, 217 | 615, 705 | 5.3, 8.3 | 931 and 947, 996 and 1103 | 31, 34 | 0 | 8, 4 |
| F-009 | ground, first | 78.0 | 234, 242 | 17.3 | 533 and 540, 585 and 594 | 16 | 4 | 3 |
| F-012 | ground, first | 64.5 | 174 | 30.1 | 370, 462 and 456 | 8 | 8 | 0 |
| F-013 | ground, first | 71.8 | 183, 189 | 6.7 | 393 and 398, 409 and 415 | 23 | 2 | 0 |

Two kinds of wall, kept apart. **A wall code could not measure is not dropped**: 4 and 10 of F-008's first-floor
traced walls and 1 and 2 of its second-floor ones stay as the AI's line, ASSUMED with a question. **A wall the BIM
model refused is left out of the areas and the scores**, and is counted with its length (`refused`, `refused_m` per
storey in `scores5.json`). Upper-storey walls refused: F-008 run 1, 2 second-floor walls, 21.6 m (`no-crossing`);
F-008 run 2, 1 first-floor wall, 8.1 m (`no-crossing`); none on the other four jobs. Ground-floor walls refused, as
in the earlier steps: F-008 6 and 3 walls (13.1 and 9.2 m), F-009 3 walls (13.3 m).
The ground floor closes in one BIM model on F-007, F-012
and F-013 (centre line 49.43, 80.33 and 74.45 m from the model). F-008 is refused at the close (`floor-levels`: its
two blocks' ground floors are 850 mm apart) and F-009 by its three pier nibs, as before.

What it shows:

- **The missing upper walls are found.** F-012's first floor measures 64.5 m, 30.1 m of it standing on no
  ground-floor wall; all 33 of its openings now have a wall or a set-back stretch (25 before).
- **Noise between the 2 runs is up on F-008: 10% on the net area** (1.5% before); at most 2.4% on the other four.
  On F-008 the BIM model refused 2 second-floor walls of one run (`no-crossing`, 21.6 m), and code measured 17 of 21
  first-floor walls in one run and 11 in the other from nearly the same points.
- **The side check** (other measures of the same walls, not scored) says the scores still hide errors:
  F-012 gross 462 and 456 against 410, because 3 ground-floor walls still take the stand-in height (111 and 100 m2,
  about 40 to 48 too much); F-013 gross 409 and 415 against 437, storey heights judged low and the bays' stand-in
  now counted with the first-floor wall above them; F-008 gross 996 and 1103 against 930 to 975.
- Not in any storey: gable walls above the eaves. Unchanged: the lines that compare unlike things.

Rerun (needs `aws` logged in, `uv sync --group bim`, `--with pillow`, the `claude` CLI): `upper_inputs.py`, then
`uppertrace.py`, then `replay5.py`; their docstrings give the environment.

## Heights from every elevation and section (W1.215, 22 Dec): one change against walls per storey

Before, a part's storey heights were the W1.209 reading, made with the ground floor plan and one section in view; a
part with no height took the building's one height as a stand-in. Now the heights are read again with every
elevation and every section of the job in view, and code checks the printed numbers. Held fixed and not read again:
the traced walls of every storey (W1.213), the wall-to-part links, the openings and their placing (W1.210, W1.213).

```mermaid
flowchart LR
    sh["every elevation and section sheet<br/>heightfind.py: page, its text,<br/>larger pictures"] --> ai["heightfind.py, AI<br/>prompt_heights_v1: each fixed part,<br/>each storey: height + the printed<br/>numbers it used"]
    ai --> c{"levels.confirm<br/>numbers in the sheet's text,<br/>and they give the height?"}
    c -->|yes| p["PRINTED<br/>height from the printed numbers"]
    c -->|no, or nothing printed| a["ASSUMED<br/>the AI's reading, a question"]
    c -->|no sheet shows it| m["MISSING<br/>no stand-in: walls not measured,<br/>listed with their length"]
    p --> r["replay6.py: replay5.run with these parts,<br/>stand_in off; 13 lines, W1.213 beside now;<br/>scores6.json"]
    a --> r
    m --> r
```

| File | Role |
|---|---|
| `prompt_heights_v1.txt`, `heightfind.py` | The one new reading. The parts are given by id, name and place only (no earlier height or storey count). Each sheet goes in as its PDF page and as larger pictures, so small level text can be read |
| `levels.py` | Plain code, tested on made-up input in `tests/test_proto_w1206_levels.py`: `confirm` (one height), `parts_for_model` (the saved parts with the new heights), `tally` |
| `storeys.py` (`to_storey_model(..., stand_in=False)`) | No height is borrowed: a wall whose part or storey has no height is MISSING, has no area and is listed in `not_measured` |
| `replay5.py` (`run(..., parts, stand_in)`), `replay6.py` | The same downstream code with the new parts; the heights table, the scores and the side check |

Rules in `levels.py`:

- **PRINTED** needs both: every number the AI pointed at stands in that sheet's own text as a whole number (a
  thousands comma and a sign are ignored), and the numbers give the AI's height within 5 mm (dimensions add up; of
  two levels the upper less the lower). The height is then the printed numbers'.
- **ASSUMED**, with the reason kept: nothing is printed and the AI scaled it; or the height is printed but the sheet
  has no text for code to look in (a scan, or lettering drawn as outlines); or a number is not in the text; or the
  numbers do not give the height.
- **MISSING**: no sheet shows the height. Never a stand-in. A storey above a missing storey of the same part is not
  used, since its foot is not known. Where such a storey has a traced plan, its walls have no area and are listed
  (`not_measured`). Where it has none, the wall below keeps its own area, gets a question, and the wall above it
  is listed with its length (`above_not_measured`): never left out without a word.
- A level below the datum keeps its minus sign in the arithmetic; the sign is dropped only to look the digits up.
- A weak spot: a small number such as a level of 0 is found in almost any text, so the check is only as strong as
  its longest number.

Result, 5 jobs (F-007, F-008, F-009, F-012, F-013), 2 runs each, 10 AI calls, 0 failures and no re-ask; 13 scored
lines, 26 scores, scored exactly as W1.213. (A first set of 10 calls was thrown away: the prompt's worked example
held numbers printed on one job's own drawings, found by the review before the push. The example is now made up,
all 10 calls were made again, and the numbers below are from those. The heights came out the same within 20 mm.)

| Band | W1.213 | Heights from all sheets |
|---|---|---|
| within 10% | 12 | 12 |
| within 25% | 6 | 6 |
| within 50% | 3 | 3 |
| over 50% | 5 | 5 |

The totals are the same, but the lines behind them moved (run 1, run 2; the 4 length lines did not move):

| Job | Line | W1.213 | Now |
|---|---|---|---|
| F-007 | X8+X9 | -16%, -16% | -22%, -22% |
| F-008 | X8+X9+X10 | +44%, +59% | +45%, +56% |
| F-009 | X11 | -14%, -12% | -18%, -18% |
| F-009 | X15 | -9%, -6% | -13%, -13% |
| F-012 | X16 | +11%, +9% | -4%, -4% |
| F-013 | X40 | -71%, -70% | -69%, -69% |
| F-013 | X49 | -6%, -4% | -1%, -1% |
| F-013 | X43 | -43%, -42% | -40%, -40% |
| F-013 | TR81 | -11%, -9% | -6%, -6% |

Heights read, per run (a storey of a part is one height): 61 in all over the 10 runs; 40 PRINTED, 20 ASSUMED (16
scaled by the AI because nothing is printed, 4 printed but on a sheet with no text for code to check), 1 MISSING (a
part of one F-009 run that holds no wall). Stand-in walls: 28 and 20 before (312 and 317 m2), none now. Walls not
measured for want of a height: none, 0 m; wall above a known storey not measured: none, 0 m.

| Job | Heights PRINTED | ASSUMED | What changed |
|---|---|---|---|
| F-007 | 5 of 5 | 0 | The garage part had no height and took the house's; its own printed wall head is lower. Gross 262 to 246 |
| F-008 | 8 of 12 | 4 (top storeys: no parapet level is printed) | The fourth part (12 and 4 stand-in walls) has printed levels; the main part's top storey was judged about 1.2 m too low. Gross 996 and 1103 to 989 and 1088 |
| F-009 | 3 of 4 | 1 (a wing with nothing printed) | The first storey was judged 250 to 350 mm too high against the printed dimension. Gross 585 and 594 to 563 and 563 |
| F-012 | 4 of 5 | 1 (the wing no height is printed on) | The 3 stand-in walls now take their own part's scaled height. Gross 462 and 456 to 414 and 413 |
| F-013 | 0 of 4 | 4 (2 printed levels on sheets with no text, 2 bays scaled) | Both storey heights were judged about 300 mm low. Gross 409 and 415 to 428 and 428 |

Side check, not scored (other measures of the same walls):

| Job | Other gross | Ours before | Ours now | Other net | Ours before | Ours now |
|---|---|---|---|---|---|---|
| F-012 | 410.3 | 462, 456 | 414, 413 | 304 to 317 | 356, 350 | 308, 307 |
| F-013 | 437.4 | 409, 415 | 428, 428 | 362.1 | 334, 340 | 352, 352 |
| F-008 | 930 to 1,066 | 996, 1103 | 989, 1088 | 723 to 857 | 844, 933 | 850, 918 |

What it shows:

- **On F-012 and F-013 our gross is now within 3% of the other measure** (+0.8% and -2.3%). On F-008 run 1 is
  inside the other measures' range, which is itself wide; run 2 is above it (gross 1,088 against a top of 1,066,
  about 2% over; net 918 against a top of 857, about 7% over).
- **F-007 and F-009 moved away from their calibrated lines** although their heights are now printed ones. Their
  area lines are under review on the calibration side; nothing was tuned here.
- **Noise between the 2 runs**: F-008 net 8.1% (10% before), the others at most 0.9%. The heights are the same in
  both F-008 runs; the noise is W1.213's traces (2 second-floor walls refused in one run only, 17 against 11
  first-floor walls measured by code).
- **One BIM model closes** on F-007, F-012 and F-013, as before. F-008 is refused at the close (`floor-levels`, its
  parts' ground floors are at different levels) and F-009 by its three pier nibs.
- **Parts the reading named that are not in the saved parts** (saved links kept, nothing added): chimney stacks
  above the eaves (F-007, F-009), open porches and a pergola with no outside wall.
- Still not in any storey: gable walls above the eaves, and wall above the top floor level up to the wall plate
  where the AI stopped at a printed ceiling or eaves dimension. The AI's own doubts are kept per run (`unsure`).

Rerun (needs `aws` logged in, `uv sync --group bim`, `--with pillow`, the `claude` CLI): `heightfind.py`, then
`replay6.py`; their docstrings give the environment.

## Openings through the BIM model (W1.217, 22 Dec): one change against the heights step

Until here the openings were taken off the wall areas beside the BIM model, by scratch code with its own checks
(`openings.check`, `openings.net`). The BIM model now holds windows and doors (W1.216), so:

```mermaid
flowchart LR
    saved["saved readings (W1.215):<br/>walls of every storey, parts,<br/>heights, openings"] --> hang["storeys.hang<br/>each opening onto its<br/>storey's wall (plain code)"]
    hang --> add["modelopen.add<br/>BimModel.add_opening<br/>before the floor closes"]
    add -->|accepted| bim[("BIM model")]
    add -->|refused, with rule and reason| list["listed, nothing taken off"]
    bim --> q["quantities.py:<br/>gross, deducted, net per wall,<br/>length round the openings"]
    hang -.->|no wall named in the reading| group["group deduction on set-back walls<br/>(marked guess, counted apart)"]
```

- `modelopen.py` (plain code): one opening into the BIM model, and the areas read back. Width and height keep their
  basis (printed and found by code: dimensioned; measured on drawn lines: scaled; the AI's: assumed, with a
  question). The offset along the wall and the sill are worked out by code from the AI's box on the elevation, so
  both are assumed, with a question. So every net area is assumed.
- `replay7.py`: the run. The scratch check still runs beside it, only to show what moved. `replay5.run` takes a
  `hook` and `storeys.to_storey_model` a `before_close`, because a closed storey takes no more elements.
- Scored area: the sum of each wall's net area on its outer face (face a), as the earlier steps summed outer faces.
  The BIM model's own total is on each wall's mean face and is printed beside it (it does not hold which face is the
  outside one, parking lot P249).
- The saved reading holds no head shape, so an arched head goes in as a plain rectangle. All sizes on the one job
  with arched garage doors (F-009) are the AI's and assumed already.
- Nothing read again, no AI call. `replay6.py` run again after the refactor gives W1.215's numbers on all 10 runs.

Result, 5 jobs, 2 runs each, 13 lines, 26 scores, scored as W1.215:

| Band | W1.215 | Now |
|---|---|---|
| within 10% | 12 | 14 |
| within 25% | 6 | 4 |
| within 50% | 3 | 3 |
| over 50% | 5 | 5 |

**The two scores that moved into 10% are not progress.** Gross did not change on any run. Net went up because the
BIM model refuses openings the scratch check had let through, and a refused opening takes nothing off. The whole
move is that, to 0.1 m2 on every run:

| Job | Net before | Net now | Openings the scratch check took and the BIM model refuses |
|---|---|---|---|
| F-007 | 197.5, 199.3 | 223.1, 225.1 | 9 and 9 (25.5 and 25.8 m2) |
| F-008 | 850.2, 918.7 | 854.3, 922.9 | 1 and 1 (4.1 m2) |
| F-009 | 421.2, 423.2 | 439.6, 441.3 | 2 and 2 (18.4 and 18.2 m2) |
| F-012 | 308.0, 307.2 | 321.5, 318.7 | 2 and 1 (13.4 and 11.5 m2) |
| F-013 | 352.3, 352.4 | 359.6, 357.0 | 3 and 3 (7.3 and 4.5 m2) |

The area lines (run 1, run 2; the 4 length lines did not move):

| Job | Line | W1.215 | Now |
|---|---|---|---|
| F-007 | X8+X9 | -22%, -22% | -12%, -12% |
| F-008 | X8+X9+X10 | +45%, +56% | +45%, +57% |
| F-009 | X11 | -18%, -18% | -14%, -14% |
| F-009 | X15 | -13%, -13% | -9%, -9% (within 10%) |
| F-012 | X16 | -4%, -4% | 0%, -1% |
| F-013 | X40 | -69%, -69% | -69%, -69% |
| F-013 | X49 | -1%, -1% | +1%, +1% |
| F-013 | X43 | -40%, -40% | -39%, -39% |
| F-013 | TR81 | -6%, -6% | -4%, -5% |

Openings per job (run 1, run 2):

| Job | Found | Offered to the BIM model | Accepted | Size assumed | Refused by the BIM model | No wall named: group | Not placed |
|---|---|---|---|---|---|---|---|
| F-007 | 25 | 24, 25 | 15, 15 | 1 | 9, 10 | 1, 0 | 0 |
| F-008 | 70 | 68 | 48, 56 | 10, 12 | 20, 12 | 0 | 2 |
| F-009 | 40 | 36 | 32 | 32 | 4 | 4 | 0 |
| F-012 | 33 | 25 | 23, 24 | 0 | 2, 1 | 8 | 0 |
| F-013 | 58 | 56 | 52 | 0 | 4 | 2 | 0 |

Why the BIM model refused (run 1; run 2 is alike unless given):

| Cause | Rule | F-007 | F-008 | F-009 | F-012 | F-013 |
|---|---|---|---|---|---|---|
| Fits the wall's outer face, but not its axis | `opening-in-wall` | 4 (4.2 m2) | 1 (4.1) | 0 | 1 (11.5) | 2 (3.9) |
| Foot up to 0.15 m below the wall's foot | `opening-in-height` | 4 (19.5) | 0 | 2 (18.4) | 0 | 0 |
| Past the wall's end by 0.3 m or less | `opening-in-wall` | 1 (1.8) | 0 | 0 | 1 (1.9), run 1 only | 1 (3.3) |
| Past the wall by more than 0.3 m, or above its head | both | 0; 1 in run 2 | 7; 2 in run 2 | 0 | 0 | 1 |
| Its wall is not in the BIM model | `wall-unknown` (said by the prototype) | 0 | 12; 9 in run 2 | 2 | 0 | 0 |

The first three rows are real openings. The last two the scratch check refused as well.

Findings for the BIM model (not worked round here):

1. **`opening-in-wall` measures against the wall's axis, and the axis is shorter than the outer face at an outside
   corner** (it ends at the middle of the wall it meets). A window that fills a bay face, or a wide door close to a
   corner, lies within the outer face it is drawn on and is refused. 8 openings a run, 21 to 24 m2. A made-up case is in
   `tests/test_proto_w1206_modelopen.py`: a 2.9 m door in a wall whose outer face is 3.0 m and whose axis is 2.7 m.
2. **A wall's foot is its storey's floor, so an opening whose foot is below the floor is refused.** Garage doors
   and outside doors stand at ground level, 30 to 150 mm below the floor level. 6 openings on two jobs, 38 m2. The
   BIM model holds no wall face below the floor level.
3. **The fit is 10 mm; a place worked out from the AI's box is good to a few centimetres.** 2 to 3 openings a run are
   refused for running 20 to 230 mm past the wall's end. The BIM model is right to refuse a judged place that does
   not fit; the reading has to give a better place (the plan shows where each opening sits in its wall).
4. **No outer-face total** (already parked, P249). The BIM model's own net total, each wall on its mean face, is
   6 to 18 m2 (1.0 to 2.6%) below the outer-face sum scored here.
5. **An opening with no wall cannot be held.** 14 to 15 openings a run (F-012 8, F-009 4, F-013 2, F-007 1 in run 1) are
   in the reading with no fixed wall. They stay a group deduction on their storey's set-back walls, a marked guess:
   2.2, 9.5, 19.0 and 6.7 m2. They are in no BIM model quantity, so they are missing from the length round the
   openings too.

How the group openings of W1.213 are handled now: unchanged in area (the same 2.2 / 0, 9.5 / 9.3, 19.0 and 6.7 m2),
taken from what the BIM model leaves on the set-back walls, and counted apart from the BIM model's own deduction.

Side check, not scored (other measures of the same walls):

| Job | Other gross | Ours | Other net | Ours before | Ours now |
|---|---|---|---|---|---|
| F-012 | 410.3 | 414, 413 | 304 to 317 | 308, 307 | 321, 319 |
| F-013 | 437.4 | 428, 428 | 362.1 | 352, 352 | 360, 357 |
| F-008 | 930 to 1,066 | 989, 1088 | 723 to 857 | 850, 919 | 854, 923 |

F-012's net is now a little above the other measure's range, because two real openings (13.4 m2) are refused.

A new measure, a side check only: the length round the openings of F-012's ground floor, from the BIM model, is
116.8 m and 122.8 m (15 and 16 openings). The calibrated line TR10.B1.gf holds 137.22 m for it. The two openings the
BIM model refused in run 1 (findings 1 and 3) are 14.40 m and 6.02 m round: with them it would be 137.22 m.

Noise between the 2 runs: F-008 net 7.7% (W1.213's traces, as before); the other four at most 0.9%. One BIM model
closes on F-007, F-012 and F-013, as before.

### The same run against the calibrated take-offs as changed on 22 Dec (a second table, apart)

The table above is like for like with W1.215: the calibrated files that step used. During this step the calibrated
take-offs of F-008 and F-013 changed (W1.214). `score7b.py` scores the same run again, against a fresh copy loaded
through `evals.expected_set.require`. Nothing of ours changes. F-008's three facing lines hold new numbers (588.0
becomes 845.19 together). F-013's block line and insulation line were each split; the outside-wall line takes the
old line's place (TR60.out 692.868 for X40, TR78.out 347.392 for X43). F-007, F-009 and F-012 are unchanged.

| Band | Saved calibrated files | Fresh calibrated files |
|---|---|---|
| within 10% | 14 | 18 |
| within 25% | 4 | 4 |
| within 50% | 3 | 2 |
| over 50% | 5 | 2 |

| Job | Line | Saved | Fresh |
|---|---|---|---|
| F-008 | X8+X9+X10 | +45%, +57% | +1%, +9% |
| F-013 | block: X40, now TR60.out | -69%, -69% | -48%, -48% |
| F-013 | insulation: X43, now TR78.out | -39%, -39% | +4%, +3% |

- F-013's block line counts both leaves; ours is one face, reported as it is, not doubled. So it sits at about half.
- The 2 scores left over 50% are F-012's TR10.B1.gf, a line that is mostly length round openings, scored against our
  wall length (unchanged here).
- W1.215's own nets against the fresh files, for the same three lines: F-008 +1% and +9%; F-013 block -49%;
  insulation +1%. So the change of calibrated files moves these lines, not this step.

Rerun (plain code, no AI call; needs the saved folders of the earlier steps): `replay7.py`, then `score7b.py`; their docstrings
give the environment.

## Openings placed from the floor plans (W1.220, 22 Dec): one change against openings through the BIM model

W1.217 took each opening's place in its wall from the AI's box on the elevation. 14 to 15 openings a run named no
wall at all and stayed a group deduction outside the BIM model. Here the place comes from the floor plan:

```mermaid
flowchart LR
    plan["floor plan of each storey,<br/>fixed walls numbered"] --> ai["planfind.py: the AI marks each<br/>window and outside door:<br/>wall number, two jamb points"]
    ai --> code["planopen.py (plain code):<br/>which wall the points lie on,<br/>middle and width along it"]
    saved["saved sizes and sills<br/>(W1.210: schedule, elevation)"] --> match["planopen.match:<br/>by printed mark, else by<br/>wall and place"]
    code --> match --> add["modelopen.add<br/>BimModel.add_opening<br/>before the floor closes"]
    match -.->|left over, either side| list["listed, not dropped,<br/>not guessed"]
    add -->|accepted| bim[("BIM model")]
    add -->|refused, with rule and reason| nh["found, not held"]
```

- `prompt_planopen_v1.txt`, `planfind.py`: the one new reading, one AI call per storey with a traced plan and per
  run (22 calls: 0 failures, 0 re-asks, every call read the PDF, 15 to 40 seconds each). The AI gives no width, no
  height and no area.
- `planopen.py` (plain code): `wall_of` puts the two jamb points on a wall (the named one when they lie on it, else
  the one wall of that storey they lie on); `place` gives the middle and the width along the wall; `match` pairs
  each plan opening with its saved size and sill: a mark printed once on each side; else the same wall, by mark in
  order, then by place; else the same mark on the same storey; last, one of a kind by storey and width (marked
  "size alone"). `width_for`: a printed width stays; where it differs from a width code measured on the plan by
  more than 0.10 m a question is asked and both are kept.
- A place counts as **measured by code** only when a drawn line crosses the whole wall (outer face to inner face)
  within 0.15 m of each jamb point. Else the place is the AI's two points: assumed, with a question. The sill is
  still worked out from the elevation: assumed.
- `replay8.py`: the run and the scores. `modelopen.add` takes the plan's place (three optional keys); without them
  it behaves as in W1.217, and `replay7.py` still gives W1.217's numbers.
- Held fixed: walls of every storey, parts, heights, the saved sizes, the BIM model as on main. `bim/bimmodel` is
  not edited.

### Two nets, and which one is scored

An opening the BIM model refuses is still a hole in the real wall. So from this step on:

- **net (a)**: from the BIM model alone, accepted openings only (each wall's net on its outer face);
- **net (b)**: (a) less the read area of every opening that was found but is not held (refused by the BIM model
  validator, or found on the elevations and matched to no plan opening). That part is assumed. Openings whose own
  wall is not in the BIM model are counted apart and not taken off: their wall is not in the gross either.

**Net (b) is scored.** W1.217's saved run is scored again the same way, so before and after are like for like.
W1.217's own table scored its net with the refused openings left in the wall; that column is shown too.

Scored against a fresh copy of the calibrated take-offs, loaded through `evals.expected_set.require` (F-008's
facing lines 845.19 together; F-013's block line is TR60.out 692.868, both leaves, and its insulation line
TR78.out 347.392). One face is not doubled for the block line.

### Result: the scores do not move; what the BIM model holds does

5 jobs, 2 runs each, 13 lines, 26 scores:

| Band | W1.217, net (b) | Now, net (b) | W1.217 as it was scored then | Now, net (a) |
|---|---|---|---|---|
| within 10% | 16 | 16 | 18 | 18 |
| within 25% | 6 | 6 | 4 | 4 |
| within 50% | 2 | 2 | 2 | 2 |
| over 50% | 2 | 2 | 2 | 2 |

Net (b) takes every found opening off, held or not, so by its making it hardly depends on where an opening is
placed. The two scores that W1.217 had gained (F-009 X15 inside 10%) came from refused openings left in the wall;
with net (b) they go back to where W1.215 had them.

The area lines, net (b) (run 1, run 2; the 4 length lines are unchanged):

| Job | Line | Calibrated | W1.217 | Now |
|---|---|---|---|---|
| F-007 | X8+X9 | 254.24 | -22.3%, -22.5% | -22.3%, -22.5% |
| F-008 | X8+X9+X10 | 845.19 | -2.4%, +7.8% | -4.4%, +5.2% |
| F-009 | X11 | 513.0 | -17.9%, -17.5% | -17.9%, -17.5% |
| F-009 | X15 | 484.11 | -13.0%, -12.6% | -13.0%, -12.6% |
| F-012 | X16 | 321.485 | -4.2%, -4.4% | -4.2%, -4.4% |
| F-013 | block, TR60.out (both leaves; ours is one face) | 692.868 | -49.3%, -49.3% | -49.3%, -49.3% |
| F-013 | X49 | 355.387 | -1.2%, -1.1% | -1.1%, -1.1% |
| F-013 | insulation, TR78.out | 347.392 | +1.1%, +1.2% | +1.1%, +1.2% |
| F-013 | TR81 | 374.4 | -6.2%, -6.1% | -6.2%, -6.1% |

Length lines, as before: F-007 TR10 +0.1%; F-012 TR29.B1.gf -6.7%, X17 -8.2%, TR10.B1.gf -58.6% (the 2 scores
over 50%).

What changed is how much of the deduction the BIM model itself holds (run 1, run 2):

| Job | Found on elevations | Found on plans | Held before | Held now | Found, not held: before, m2 | Now, m2 | No wall named: before | Now |
|---|---|---|---|---|---|---|---|---|
| F-007 | 25 | 25 | 15, 15 | 19, 17 | 27.7, 28.0 | 23.2, 24.9 | 1, 0 | 0 |
| F-008 | 70 | 73 | 48, 56 | 59, 59 | 29.8, 12.0 | 12.0, 27.7 | 0 | 0 |
| F-009 | 40 | 40 | 32, 32 | 32, 32 | 27.9, 27.4 | 27.9, 27.4 | 4 | 4 |
| F-012 | 33 | 33 | 23, 24 | 30, 31 | 32.4, 30.5 | 25.5, 23.6 | 8 | 0 |
| F-013 | 58 | 57 | 52, 52 | 54, 53 | 15.1, 12.3 | 8.4, 9.0 | 2 | 0 |

Nets (run 1, run 2):

| Job | Gross | Net (a) before | Net (a) now | Net (b) before | Net (b) now | Counted apart now (own wall not in the BIM model) |
|---|---|---|---|---|---|---|
| F-007 | 245.8, 245.7 | 225.2, 225.1 | 220.7, 222.1 | 197.5, 197.2 | 197.5, 197.2 | 0 |
| F-008 | 989.2, 1088.1 | 854.3, 922.9 | 819.8, 916.5 | 824.6, 911.0 | 807.8, 888.9 | 8 (28.5 m2), 3 (9.6 m2) |
| F-009 | 563.1, 563.1 | 449.0, 450.6 | 449.0, 450.6 | 421.2, 423.2 | 421.2, 423.2 | 2 (4.5 m2), 2 (4.4 m2) |
| F-012 | 413.9, 413.1 | 340.4, 337.7 | 333.5, 330.8 | 308.0, 307.2 | 308.0, 307.2 | 0 |
| F-013 | 427.5, 427.7 | 366.3, 363.7 | 359.7, 360.4 | 351.3, 351.4 | 351.3, 351.5 | 0 |

F-008's net (b) moved because the plans put 8 to 12 openings on another wall than the elevation reading had named,
and more of them now sit in walls the BIM model holds.

### The matching and the places

| Job | Plan openings on a wall | Matched to a saved size, and how | Wall changed against the elevation reading | Saved, on no plan opening | Plan, no saved size |
|---|---|---|---|---|---|
| F-007 | 25 of 25 | 25: 19 by mark, 6 by wall and mark | 1 | 0 | 0 |
| F-008 | 72 of 73 | 68: 67 by mark, 1 by size alone | 12, 8 | 2 | 4 |
| F-009 | 40 of 40 | 36: all by wall and place (no marks printed) | 0 | 4 | 4 |
| F-012 | 33 of 33 | 33: all by mark | 8 | 0 | 0 |
| F-013 | 57 of 57 | 57: all by mark | 2 | 1 | 0 |

- **F-012's 8 and F-013's 2 openings with no wall are now each on their own wall**, by their printed marks. The
  group deduction is gone on four jobs.
- **F-009's 4 are still on no wall.** Its drawings print no marks, and the four found on the elevations and the
  four left on the first-floor plan do not pair by size alone: the wide door is 3.75 to 3.80 m on the elevation
  and 3.64 to 3.68 m on the plan, 0.11 to 0.12 m apart against a 0.10 m tolerance (not widened); the three
  high-cill windows are alike, so none is one of a kind. Those three have no height on the elevation (0.1 m2
  each as read). All are listed on both sides and their read area (9.5 m2) is in net (b).
- F-013: the one saved opening left is the gable window of the attic; no attic plan is traced.
- F-008: one plan opening lies on no traced wall; 4 plan openings have no saved size (three windows of one mark
  on three floors, one door), so they have no height and no area: listed, nothing taken off for them.

**Places measured by code: 7 of 219 (run 1).** F-007 0 of 25, F-008 2 of 68, F-009 3 of 36, F-012 2 of 33, F-013 0
of 57. These plans do not draw a line across the whole wall at the edge of the hole (hatching, sill ends and frame
lines instead; two plans are part picture). So nearly every place is still the AI's two points: assumed, with a
question. How good those points are, where a width is printed (plan width from the points against the printed
width):

| Job | Printed widths | Within 50 mm | Median apart | Worst |
|---|---|---|---|---|
| F-007 | 19 | 19 | 3 mm | 7 mm |
| F-012 | 33 | 33 | 2 mm | 40 mm |
| F-013 | 57 | 52, 56 | 10 mm | 434 mm |
| F-008 | 18 | 6, 10 | 62, 49 mm | 900 mm |

Widths in the BIM model: F-007 19 printed and 6 the AI's; F-008 18 printed, 38 measured on the elevation, 12 the
AI's; F-009 33 the AI's and 3 measured on the plan; F-012 and F-013 all printed. A printed width and a plan width
measured by code differ by more than 0.10 m twice a run (F-008: 0.91 m printed, 1.81 m on the plan), each a
question.

### Why the BIM model still refuses (run 1, run 2)

One row a job, so no number can be read under the wrong job. Each cell is run 1, run 2.

| Job | Fits the outer face (within 55 mm), not the axis | Foot up to 0.15 m below the wall's foot | Foot 1.5 m below the foot | Head 0.2 to 0.8 m above the wall's head | 0.21 m past the outer face | Own wall not in the BIM model (apart) |
|---|---|---|---|---|---|---|
| F-007 | 2, 4 | 4, 4 | 0 | 0 | 0 | 0 |
| F-008 | 0 | 0 | 1, 0 | 0, 6 | 0 | 8, 3 |
| F-009 | 0 | 2, 2 | 0 | 0 | 0 | 2, 2 |
| F-012 | 2, 2 | 0 | 0 | 0 | 1, 0 | 0 |
| F-013 | 3, 4 | 0 | 0 | 0 | 0 | 0 |

The first and the fifth column are rule `opening-in-wall`, the second to fourth `opening-in-height`, the last
`wall-unknown`. Check against the tables above: F-009 has 40 found, 32 held, 4 on no plan opening, 2 below the
foot and 2 apart; F-012 has 33 found and 30, 31 held, so 3, 2 refused.

Findings for the BIM model and for the reading (nothing worked round):

1. **The axis against the outer face is now the main refusal** (W1.217's finding 1, sharper): 7 to 10 openings a
   run. The two widest are F-012's sliding doors, 16 and 25 mm past the end of their wall's axis and inside its
   outer face: 23.6 m2 not held. One of them was accepted in W1.217 by luck of the elevation's box.
2. **A foot below the floor** (W1.217's finding 2): 6 openings, 37.9 m2, unchanged. The plan does not help: the
   sill comes from the elevation.
3. **F-008's sills do not fit its storeys.** Its parts' ground floors stand at different levels, and the saved
   sill is measured from one ground line. On an upper storey the opening then stands 0.2 to 0.8 m too high
   (run 2), or 1.5 m too low on the lower ground floor (run 1). The sill has to be read against the floor of the
   opening's own storey. This is the reading's, not the BIM model's.
4. **A place measured on the plan needs more than a jamb line.** 7 of 219. To measure a place by code the gap in
   the wall's own lines (its hatching or its two face lines) has to be found, or the printed dimension chain
   along the wall read.
5. **An opening found on an elevation only, or on a plan only, cannot be held**: 7 and 8 across the five jobs.

### Side checks, not scored

| Job | Other gross | Ours | Other net | Ours, net (a) | Ours, net (b) |
|---|---|---|---|---|---|
| F-007 | | 245.8, 245.7 | 190 to 206 | 220.7, 222.1 | 197.5, 197.2 |
| F-008 | 930 to 1,066 | 989, 1088 | 723 to 857 | 820, 917 | 808, 889 |
| F-009 | | 563.1, 563.1 | 463 to 480 | 449.0, 450.6 | 421.2, 423.2 |
| F-012 | 410.3 | 414, 413 | 304 to 317 | 333.5, 330.8 | 308.0, 307.2 |
| F-013 | 437.4 | 428, 428 | 362.1 | 359.7, 360.4 | 351.3, 351.5 |

- F-009's net (b) is 9 to 12% under the other measure: walls not traced (as found before), not openings.
- The length round the openings of F-012's ground floor, from the BIM model: 102.0 m and 108.0 m (14 and 15
  openings held), against 137.22 m in the calibrated line. It was 116.8 m and 122.8 m in W1.217. All 17 are found
  and matched; the three not held in run 1 are 14.85, 14.40 and 6.02 m round, which makes 137.2 m. So the length
  is right when the openings are held, and finding 1 is what stands between.
- Opening counts: F-012 ground floor 17 found on the plan, 17 on the schedule. F-013 57 on the two plans and 58 on
  the elevations, 58 on the schedule (the 58th is the attic gable window). F-009 40 and 40. F-007 25 on the plans
  and 25 on the elevations, against 21 on the schedule (15 windows, 6 outside doors); the bays' faces look entered
  one a face, not checked.
- Noise between the 2 runs, net (b): F-008 9.6% (W1.213's traces, as before); the other four at most 0.5%.
- One BIM model closes on F-007, F-012 and F-013, as before.

### One thing changed after a trial, before the full run

The first jamb-line rule took any drawn line across part of the wall near a jamb point. A trial on one job
(F-012) gave 4 "measured" widths that were 100 to 185 mm from their own printed widths: the rule had taken sill
ends. The rule was tightened to lines that cross the whole wall, before the five jobs were run and scored. The
check was against widths printed on the drawings, not against a calibrated number.

Rerun: `planfind.py` (the AI calls), then `replay8.py` (plain code); their docstrings give the environment. The
fresh calibrated files are written first by a few lines that call `evals.expected_set.require` per job.

## The first draft list (W1.226, 26 Dec): one job, read again, as a list for an estimator

`replay9.py` puts the saved readings of one job into the BIM model (the steps of `replay8.py`, no scoring) and
`draftlist.py` writes the list. Rules, first run and score: [draft list](../../architecture/design/draft-list.md).

- F-013 was read again from its drawings: parts, first floor walls, openings, heights, opening places, 2 runs. The
  ground floor walls are the first run's saved answers, as in W1.220. No prompt was changed.
- One code change: `openfind.py` takes its picture resolution from `W1210_PX_M` (default as before). These elevations
  were set up at their true 1:50, and the fixed number would have halved the picture.
- An older planning-stage section was left out of the heights reading: the later building regulations sheets replace it.
- Net (a) is used here, from the BIM model alone. W1.220 scored net (b).
- `replay3.py` to `replay8.py` open the score file of the step before on import. `replay9.py` writes empty ones, and
  stops if a real one is there.

## Next step (as written at the first wrap-up)


W1.207 (storeys, wall heights, a judged thickness is ASSUMED) is merged (PR #146), so the rerun can start now.
`bim_add.py` ran against the BIM model as it was before W1.207 (origin/main at b3f281a): it adds walls on "GF"
without a storey. The current BIM model refuses a wall on a storey that has not been added, so the rerun first calls
`add_storey` (`StoreyIn`: name, floor level and floor-to-floor height, each a `Value` with its basis and source) for
every storey, then adds the walls with their storey count and height (wings lower). 2 runs, same table plus the
change per line. F-009 piers: code measures the pier's own thickness from its two drawn faces; only if it cannot, the
nib stays out of the loop with a question. Then openings, then the leaf rule, each on its own.
