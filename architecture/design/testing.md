# Testing the drawing reader: flavours, the full circle, the ratchet

> Where am I: [architecture](../ARCHITECTURE.md) (development time) → **this page**. The rule:
> [ADR 0100](../../decisions/0100-no-fix-without-a-failing-flavour.md). What the reader does at runtime:
> [bim-reader.md](bim-reader.md).

**The rule: no fix without a failing flavour.** A miss on a real plan is fixed only after it is reproduced by the same
room or floor (the box, the L, the Duplex) drawn in the style that broke it, failing in code mode. Never a
job-specific test.

## The loop

```mermaid
flowchart LR
    run["real run<br/>(perfect vector pages)"] --> miss["a miss, traced<br/>to its step"]
    miss --> cause["the drawing habit<br/>behind it"]
    cause --> red["a flavour of the same<br/>room or floor: red"]
    red --> fix["fix in a finder,<br/>StyleProfile data<br/>or tolerances.json"]
    fix --> green["every flavour green<br/>(code mode)"]
    green --> ai["AI mode on the flavours:<br/>two runs"]
    ai --> ratchet["real run, two runs:<br/>the two gates"]
    ratchet -- "worse" --> miss
    ratchet -- "none worse" --> update["--update"] --> run
```

<a id="which-check"></a>
## Which check for which change

Two different things. A **guard** says whether only what should move did move. The **five steps** say whether the output is
better ([the eval standard](evals-standard.md)). A guard that passes is never a verdict.

| The change is in | Guard | Then: is it better? |
|---|---|---|
| finders, habits, core, tolerances (`bim/reader/`, not `job/`), the drawing expert's prompts | every flavour green (`uv run pytest -q -m bim`: CI and the push gate do not run it, P314), then `python tools/real_run.py --check RUN_A RUN_B` (the two gates, below) | the five steps: the rooms and doors reading uses the same finders and habits |
| `bim/reader/job/`, `proto/w1232/` and its prompts | small drawn cases. `real_run.py` does not run this code | the five steps |
| a check or tolerance of the BIM model (`bim/bimmodel/`) | its pass and must-refuse tests | the five steps, when it can change what is held |
| walls, by any of these | as its row | the five steps, with two things at step 4: `python -m evals.reader_compare` on rooms and doors, since a wall moves both; and `python proto/w1268/score.py RUN_DIR COUNT.json` on every known floor, before and after, two readings a side |
| documents, gates, a scorer | the tests | none: say so in one line |

**How often the whole suite runs at home:** once, after the last change and before the PR opens. After a join of `main` only the test files that both sides touched, and `-m bim` only where the join brings in something of `bim/reader/`: CI runs the whole again on every push. The joining commit says `Docs: no change, because what main brings in has its own docs.`

<a id="the-replay"></a>
**The replay comes before the merge** of any change that can move a room, a wall, a door or a doubt: any code in `bim/`, and in the parts of `proto/` that the run uses, that can reach the list. Most often that is `bim/reader/job/`, `bim/reader/floor/`, `bim/bimmodel/`, `bim/joblist/` and `proto/w1232/`; a finder, a habit, the core, a tolerance or the run itself can do it too. It is the guard on real houses: `main` against the branch, on the known houses, on the AI's saved answers ([how, and what it does not see](evals.md#replay-which-rooms-moved-w1486-step-1a-of-438)).

```mermaid
flowchart LR
    pr["a PR whose code can<br/>reach the list"] --> rep["the replay, one run,<br/>on its last head"] --> l["the PR lists<br/>every move"] --> m{"meant?"}
    m -- "no" --> stop["no merge"]
    m -- "yes" --> five{"better?<br/>the five steps say"}
    five -- "a loss" --> who["the product owner accepts it,<br/>by room, in writing,<br/>or no merge"]
```

- **The PR lists every move** and says of each whether it was meant. One that was not stops the merge. "Not comparable" is told by house, and never counted as the same.
- **A move that was meant is not yet better.** Right or wrong comes from the measures: the five steps. A loss goes in only once the product owner has accepted it, by room, in writing, never by the word of the one who merges ([who says yes](evals.md#replay-which-rooms-moved-w1486-step-1a-of-438)).
- **Not for** a new prompt, other pictures or another version of the AI: those need fresh readings, two a side, compared by [the gross of each house](evals-standard.md#the-two-measures). Nor for code that cannot reach the list: the PR says so in one line.
- **Who runs it**: the scorer or the runner session, once a PR, on its last head; about 50 minutes for 16 houses.

**A change to walls gets no verdict from a tool** (P308): `proto/w1268/score.py` gives lengths for a floor, not items passed or not. Report
found, missed and extra lengths and whether the outside ring closes, for each floor and job, with every floor that got worse.
Rooms and doors each get their own verdict; for the walls themselves say "not proven", and the manager decides.

## Flavours

A flavour is a switch on the drawing generator (`bim/firm_sheet.py` for the Duplex, `vectors()` in the tests for the
box and the L) that draws one thing real plans draw: today `floor_pattern`, `site_line`, `cavity_leaves`,
`second_plan` and `frame_lines`, plus the three wall styles (hatch, fill, two-line). Flavours combine. The tiny sheets stay as unit tests (`tests/test_reader_causes.py`).

<a id="made-up-values"></a>
**Values are invented, never copied from a sheet:** names, notes, tags, numbers, areas and sizes in every drawn case, comment and example. Common words such as Kitchen may stay.

## The full circle, two modes

```mermaid
flowchart LR
    ref[("reference BIM model<br/>(the Duplex)")] --> pdf["flavoured PDF"] --> cand["candidates<br/>(finders, resolver)"]
    cand --> lab{"who labels"}
    lab -- "code mode, by hand" --> fake["fake expert:<br/>the reference's truth"]
    lab -- "AI mode, in the session" --> ai["drawing expert +<br/>drawing checker"]
    fake --> meas["measure, BIM model validator"]
    ai --> meas
    meas --> score["frozen score against<br/>the reference, wall by wall"]
```

| Mode | Where | Gate |
|---|---|---|
| code | `tests/test_duplex_circle.py`, by hand: `uv run pytest -q -m bim` | the same walls as the plain drawing, all within 10%, closed; no new non-wall candidates. A known miss is an expected fail that names its reason |
| AI | `tools/duplex_ai_run.py`, after each step | per flavour: real walls kept, noise thrown out, wrong labels, false missed-here, paired within 10%, closed; `evals/duplex_ai_baseline.json` |

## The two gates

```mermaid
flowchart LR
    run2["two runs, the same code"] --> code{"code gate, exact:<br/>page kind, candidates<br/>before and after the resolver"}
    run2 --> aig{"AI gate, noise band:<br/>accepted, closed,<br/>missed-here"}
    code -- "changed" --> upd["only --update,<br/>with the AI gate passing"]
    aig -- "both new runs worse than<br/>the worse base run" --> fail["FAIL"]
```

`tools/real_run.py --check RUN_A RUN_B` against `evals/real_baseline.json`; the same band for the Duplex in AI mode.
The detail of each number: [bim-reader.md, the loop](bim-reader.md#the-loop-that-stops-us-going-in-circles-w1173-w1175).

## Page kinds

Until OCR and a picture finder, only **perfect vector** pages are run and counted: pictures cover at most 2% of the
page, a text layer (3 words or more), 20 drawn paths or more. **Picture**: pictures over half the page, or under 20
paths. **Mixed**: the rest. Others are listed as "left out: kind" and count neither way (`page_kind` in
`tools/real_run.py`). It goes by share and is this run's own; what the rooms route stops on is [another rule](bim-reader.md#not-supported).

## Gates that enforce the layers

The drawing reader varies only inside its stages (finders, habits); the core is closed (W1.178). Fixes for one drawing
landed in the shared resolver before and changed other plans, so plain-code gates now stop it, in the push gate and
in CI (`layer_problems` in `tools/gates.py`). The layer lists live in one file, `tools/layers.json`, read by the gate
and named here. A path that does not exist yet passes.

```mermaid
flowchart TB
    habits["bim/reader/habits/<br/>one habit never imports another"] --> finders["bim/reader/finders/<br/>never imports habits"]
    habits --> core
    finders --> core["bim/reader/core/ (closed)<br/>imports no finders, habits,<br/>expert or labels"]
    core -. "a change needs" .-> rules["a line 'Core change: reason'<br/>+ a test building Band by hand<br/>(no drawing, no PDF)<br/>+ not with habits in one commit<br/>+ Florin merges the PR"]
```

| Gate | Refuses |
|---|---|
| imports (AST, every file at head) | `bim/reader/core/` importing `bim.reader.finders`, `bim.reader.habits`, `bim.reader.expert` or `bim.reader.labels` (also relative, inside functions, or by `importlib.import_module`); `bim/reader/finders/` importing habits; one habit importing another; a file that does not parse |
| core change | a commit changing `bim/reader/core/` without a line `Core change: <reason>`; a range changing core with no added or changed test under `tests/` that calls `Band(...)` and imports no PDF or sheet code nor names a drawing file |
| one or the other | a commit changing both `bim/reader/core/` and `bim/reader/habits/` |
| merge | the manager's merge of a PR touching `bim/reader/core/` or `tools/layers.json`: Florin merges it, as for `.github/` and gate files |

A merge of `main` is judged only on what it changes itself, so core brought from `main` is not judged twice.

## The isolation gates

This shows how a habit change is kept to the drawings that show the habit (design:
[bim-reader.md, layers](bim-reader.md#layers-the-core-apart-from-drawing-habits-w1177)).

```mermaid
flowchart LR
    h["a change under<br/>bim/reader/habits/H.py"] --> loo{"leave-one-out, sheets without flavour H:<br/>tiny bench on every push,<br/>Duplex bench by hand (-m bim)"}
    loo -- "H.detect is None and<br/>hashes with H = without H" --> ok1["pass"]
    h --> rr{"real_run.py --check:<br/>per job, habits detected<br/>and stage hashes"}
    rr -- "a job moved where<br/>H is not detected" --> fail["FAIL; --update refuses"]
    rr -- "only jobs with H moved" --> ai["the AI gate, two runs"]
```

| Gate | Where | Rule |
|---|---|---|
| leave-one-out | `tests/test_habit_isolation.py`: the tiny bench on every push; the Duplex bench by hand, `uv run pytest -q -m bim` | for each habit H and every bench sheet without H's flavour (tiny: vector sheets drawn by code, every style; the Duplex: every style, both media, every flavour set): `H.detect` is None, and the stage hashes with H registered equal those with H removed. The registry's ids are flavours of `bim/firm_sheet.py` |
| real plans | `tools/real_run.py --check` / `--update` | the baseline holds per job the habits detected and three stage hashes: candidates (the finders' output), bands, externals; numbers and hashes only. A change under `habits/H.py` since the baseline's commit that moves a job where H was not detected (before or now) fails `--check`, and `--update` refuses it. Fails closed: a job with baseline hashes and none (or fewer) now, as when it stops early, has every stage moved |
| core growth | review | a core fix comes with a failing test on hand-made `Band` objects (`tests/test_core_bands.py`); a commit touches the core or habits, never both; a core commit says `Core change: <reason>` (gates PR #119) |

Flavours: `frame_lines` (W1.177) draws each window's frame as two lines at the wall weight, from the outer face to
`FRAME_M` (0.1 m) inside it, across the opening (the F-009 habit).
The tiny sheet's frame is 0.07 m in a 0.3 m wall.

## Anchors: one redesign at a time

This shows the two rules: a redesign starts from one failing test (its anchor) and ends with that test green, or
with "not fixed" said plainly; a new problem met halfway becomes a failing flavour on the open list, never a second
redesign.

```mermaid
flowchart LR
    red["anchor named first:<br/>a failing flavour"] --> work["the redesign,<br/>steps that move nothing"]
    work --> end1{"anchor green?"}
    end1 -- "yes" --> done["done"]
    end1 -- "no" --> say["say: anchor not fixed"]
    work -. "a new problem" .-> open[("open failing<br/>flavours")]
```

1. **No redesign without its anchor named first**: the failing test that started it. At the end that test is green,
   or we say it is not fixed.
2. **No second redesign until the first anchor is green.** A new problem met halfway becomes a new failing flavour
   on the list below, not a new redesign.

### Open failing flavours

Closed: `frame_lines`, the anchor of the layers redesign (W1.177), green with the habit `window_frame`.

| Flavour | Red where | Note |
|---|---|---|
| `cavity_leaves` | the full circle on vectors | read leaf by leaf (F-005, F-011) |
| `second_plan` | the full circle, both media | both plans merge into one band (F-007) |
| `site_line` | the full circle, hatch style on vectors | the kerb pushes the ring out (F-008) |
| pattern edge | the noise test with `floor_pattern` | the dashes at the pattern's corners have 7 look-alikes, under 8 |
