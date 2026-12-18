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

## Flavours

A flavour is a switch on the drawing generator (`bim/firm_sheet.py` for the Duplex, `vectors()` in the tests for the
box and the L) that draws one thing real plans draw: today `floor_pattern`, `site_line`, `cavity_leaves` and `second_plan`, plus the three wall
styles (hatch, fill, two-line). Flavours combine. The tiny sheets stay as unit tests (`tests/test_reader_causes.py`).

## The full circle, two modes

```mermaid
flowchart LR
    ref[("reference BIM model<br/>(the Duplex)")] --> pdf["flavoured PDF"] --> cand["candidates<br/>(finders, resolver)"]
    cand --> lab{"who labels"}
    lab -- "code mode, every push" --> fake["fake expert:<br/>the reference's truth"]
    lab -- "AI mode, in the session" --> ai["drawing expert +<br/>drawing checker"]
    fake --> meas["measure, BIM model validator"]
    ai --> meas
    meas --> score["frozen score against<br/>the reference, wall by wall"]
```

| Mode | Where | Gate |
|---|---|---|
| code | `tests/test_duplex_circle.py`, every push | the same walls as the plain drawing, all within 10%, closed; no new non-wall candidates. A known miss is an expected fail that names its reason |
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
`tools/real_run.py`).
