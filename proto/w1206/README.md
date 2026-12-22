# W1.206 outside-wall prototype (scratch, not product)

Kept here so the work survives the session (W1.206 wrap-up, 22 Dec). Not imported by product code. CI runs only `heights.py`, through `tests/test_proto_w1206_heights.py`; the other scripts are not run.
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

## Step 2: storeys and a height per wall (code ready 22 Dec, not yet run on the jobs)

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

Rules in `heights.py`: the BIM model's storeys are the main part's (most storeys); every traced wall is on the ground
storey with its own height (the sum of its part's storey heights) and `spans` "storeys" when its part has more than
one; a judged height is assumed with a question; a wall with no part has a missing height and no area (counted in
`walls_without_area`, never guessed); a top storey the BIM model refuses as a storey (under 2.0 m to the eaves) is
added with a missing height and a question, and the walls keep their own height.

Rerun (needs `aws` logged in, `uv sync --group bim`, the `claude` CLI). `R` is a scratch root laid out as the first
runs' (`prog.py` reads it): `R/w193/inputs/<job>/plan.pdf`, `plan_grid.png`, `grid.json`, `R/w193/inputs/<job>_grid.json`,
`R/w206/inputs/<job>/section.pdf`, `R/w194/cards.json`, `R/w186/pages/<job>.pdf`, `R/w206/key-<job>.json`. Fetch what
the first run saved under S3 `takeoff/bt-cloud/proto-w1.206/` and the cards from `takeoff/bt-cloud/job-cards/`.
An input not saved there cannot be rebuilt with these scripts as they stand, and the rerun is blocked on it:
`recrop.py` is a record of the first session (it ignores `W1206_S`, hard-codes that session's scratchpad and reads a
`w190a` folder that no step here creates), and `proto3.py render` writes its grid to `R/w188`, not `R/w193/inputs`.
Checked 22 Dec (W1.209): S3 `takeoff/bt-cloud/proto-w1.206/` holds results only (`run/runs/<job>-S1|S2`,
`run/trace.jsonl`, `scores.json`, `bim_add*.json`), none of the inputs. So the inputs are rebuilt by hand from
`takeoff/drawings/<job>/` before a rerun; that is the first step of W1.209 ([brief](../../requirements/briefs/W1.209.md)).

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

## Next step (as written at the first wrap-up)


W1.207 (storeys, wall heights, a judged thickness is ASSUMED) is merged (PR #146), so the rerun can start now.
`bim_add.py` ran against the BIM model as it was before W1.207 (origin/main at b3f281a): it adds walls on "GF"
without a storey. The current BIM model refuses a wall on a storey that has not been added, so the rerun first calls
`add_storey` (`StoreyIn`: name, floor level and floor-to-floor height, each a `Value` with its basis and source) for
every storey, then adds the walls with their storey count and height (wings lower). 2 runs, same table plus the
change per line. F-009 piers: code measures the pier's own thickness from its two drawn faces; only if it cannot, the
nib stays out of the loop with a question. Then openings, then the leaf rule, each on its own.
