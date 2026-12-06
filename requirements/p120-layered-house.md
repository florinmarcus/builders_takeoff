# P120: a house for big jobs

Plan drafted 2026-12-06, after P121 step 7a; waits for Florin's yes. One step at a time; each ends in a fact and a
decision. Parking lot row: [P120](parking-lot.md).

```mermaid
flowchart TD
    f["Facts first (done):<br/>input size per job,<br/>why the house says 'partial'"] --> s1["1 Each house call gets only<br/>the sheet kinds it needs<br/>(code, no model)"]
    s1 --> g1{"F-003 every call<br/>under 371k tokens?"}
    g1 -- yes --> s2["2 Build F-003's house<br/>(model, after Dec 9)"]
    g1 -- no --> s4["4 Layered flow:<br/>skeleton, shell, inside per floor,<br/>services, outside"]
    s4 --> s2
    s2 --> s3["3 Same selection on the work set;<br/>keep only if compare says<br/>no job worse (ADR 0033)"]
    s3 --> done["Holdout scored at milestone<br/>then P119"]
    f -.-> p121["Missing printed dimensions:<br/>not P120; vectors (P121) or ruler (P118)"]
    classDef done fill:#d4edda,stroke:#2e7d32
    class f,s1,g1 done
```

Green: done. Each step's result is in the log below.

## Where we stand

| | What we know | Source |
|---|---|---|
| Fact | Every house call gets every sheet's facts. Input, latest revisions only: F-003 491k tokens (561k with specs and symbols), refused at once; F-010 303k (holdout, not yet built with house v4); F-005 317k and F-011 236k built; the other work jobs 2k to 112k | `extract/house.py` `build`, sizes counted 2026-12-06 |
| Fact | On F-003 the bulk is plans 194k and details 157k; schedules 53k, elevations 34k, sections 28k | same |
| Fact | The house's "partial" notes are mostly about missing printed dimensions, not input size: F-008 facades "not dimensioned" (112k input), F-009 rooms without two printed dimensions (5k input), F-011 rooms left as a balance to the printed area | house v4 notes |
| Fact | Sheet kinds per call are not enough for F-003: envelope 551k, interiors 505k, services and external 340k; with no detail sheets anywhere still 394k for the envelope. The largest input that worked is F-005's 371k (all sheets with specs and symbols). Dropping details would also take the wall build-ups away from the envelope call | step 1 |
| Against | The layered flow (step 4) is a larger change: more calls, a summary passed between steps, and every work job must not get worse | step 4 |

## Steps

| # | Step | Done when | Decides | State |
|---|---|---|---|---|
| 1 | Each house call (envelope, interiors, services and external) gets only its sheet kinds; code counts each call's input on all 16 jobs | sizes per call per job | step 2 now, or step 4 first | done: not enough, step 4 first |
| 2 | Build F-003's house with it (one model run, after the CLI's credit returns Dec 9) | quantities, checks and questions like a work job | the holdout can be scored | |
| 3 | Same selection on the 8 work jobs; `evals.compare` before and after (ADR 0033) | no job significantly worse | keep the selection | |
| 4 | Step 1 is not enough, so: layered flow, outside in. Skeleton (storeys, heights, outlines: plans, sections), shell (outer walls, roof, openings: elevations, plans, window schedule), inside per floor (that floor's plan, door schedule), services per room, ground and outside; each step gets its sheets and a short summary of the earlier ones; code chains them | F-003 house built | | next: design first |

## Rules that hold throughout

- One change at a time (AGENTS.md, measuring and scoring 5). Never tune on the holdout; F-003 is built to be scored
  at a milestone, not to tune on.
- Missing printed dimensions are not fixed here: a vector (P121) or a ruled measure (P118), else a question.

## Log

| Date | Step | Result |
|---|---|---|
| 2026-12-06 | facts | Input sizes counted for all built jobs and the holdout (code, no model). F-003 491k tokens of sheet facts; partial notes traced to missing printed dimensions, not to size. Scope narrowed: step 1 first, the layered flow only if step 1 is not enough. |
| 2026-12-06 | 1 | Input per call counted (code, no model) for three splits of sheet kinds on 11 jobs. F-003: envelope 551k, interiors 505k, services and external 340k; with no detail sheets anywhere the envelope is still 394k, above the largest that worked (F-005, 371k). The F-003 limit lies between 371k and 561k, not known. Decision by the gate: step 4, the layered flow; design first. The earlier 363k in this file was F-005 without specs and symbols; 371k is with them. |
