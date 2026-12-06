# P120: a house for big jobs

Plan drafted 2026-12-06, after P121 step 7a; Florin's yes given step by step (see the log). One step at a time; each ends in a fact and a
decision. Parking lot row: [P120](parking-lot.md).

```mermaid
flowchart TD
    f["Facts first (done):<br/>input size per job,<br/>why the house says 'partial'"] --> s1["1 Each house call gets only<br/>the sheet kinds it needs<br/>(code, no model)"]
    s1 --> g1{"F-003 every call<br/>under 371k tokens?"}
    g1 -- no --> s4["4 Route by trade and kind:<br/>4 calls (parked: --split,<br/>code kept, not the default)"]
    s4 --> s3["3 4 calls on the work set:<br/>a little worse, mostly noise<br/>(ADR 0036)"]
    s3 --> t["5 Trim every job's facts,<br/>3 calls, one logic for all jobs<br/>(default)"]
    t --> s2["2 F-003's house, trimmed,<br/>one pass: built (fit test)"]
    t --> tw["Trim on 3 work jobs:<br/>no harm, inside the noise"]
    s2 --> done["Holdout scored at milestone"]
    f -.-> p121["Missing printed dimensions:<br/>not P120; vectors (P121) or ruler (P118)"]
    classDef done fill:#d4edda,stroke:#2e7d32
    classDef parked fill:#eeeeee,stroke:#888888
    class f,s1,g1,s3,t,s2,tw done
    class s4 parked
```

Green: done. Each step's result is in the log below.

## Where we stand

| | What we know | Source |
|---|---|---|
| Fact | Every house call gets every sheet's facts. Input, latest revisions only: F-003 491k tokens (561k with specs and symbols), refused at once; F-010 303k (holdout, not yet built with house v4); F-005 317k and F-011 236k built; the other work jobs 2k to 112k | `extract/house.py` `build`, sizes counted 2026-12-06 |
| Fact | On F-003 the bulk is plans 194k and details 157k; schedules 53k, elevations 34k, sections 28k | same |
| Fact | The house's "partial" notes are mostly about missing printed dimensions, not input size: F-008 facades "not dimensioned" (112k input), F-009 rooms without two printed dimensions (5k input), F-011 rooms left as a balance to the printed area | house v4 notes |
| Fact | Sheet kinds per call are not enough for F-003: envelope 551k, interiors 505k, services and external 340k; with no detail sheets anywhere still 394k for the envelope. The largest input that worked is F-005's 371k (all sheets with specs and symbols). Dropping details would also take the wall build-ups away from the envelope call | step 1 |
| Fact | Routed by trade and kind, 4 calls: F-003 289k to 308k a call (was 562k), F-010 144k to 228k (was 303k), F-005 184k to 251k (was 371k); every work job smaller | step 4 |
| Fact | Work set, 1 call (notes-v4) against 4 calls (p120-route): firm lines lost 99, won 74, pooled p 0.068; F-002, F-011, F-012 significantly worse. Element sums within 25% of the firm: 12% both (`evals.totals`, no model) | step 3 |
| Fact | One pass with plain-code trims of the sheet facts (no tile positions, no empty fields, no revision tables, notes and specs printed on many sheets kept once): F-003 577k to 419k tokens, still over 371k; F-010 311k to 225k; work jobs 16% to 34% smaller. Two more trims (repeated tags as counts, shorter dimension records) would bring F-003 near 375k. Tokens estimated as chars / 3.9 | trim step 1 |
| Against | A call no longer sees sheets it saw before (the shell call no lighting plans, the services call no details); a title that matches the wrong trade sends a sheet to the wrong calls. Step 3 tells if this harms | step 4 |

## Steps

| # | Step | Done when | Decides | State |
|---|---|---|---|---|
| 1 | Each house call (envelope, interiors, services and external) gets only its sheet kinds; code counts each call's input on all 16 jobs | sizes per call per job | step 2 now, or step 4 first | done: not enough, step 4 first |
| 2 | Build F-003's house (one model run) | quantities, checks and questions like a work job | the holdout can be scored | done with step 5: trimmed, one pass, 3 calls accepted; 246 quantities, 0 problems. Not drafted or scored (holdout) |
| 3 | Same selection on the 8 work jobs; `evals.compare` before and after (ADR 0033) | no job significantly worse | keep the selection | done: 'worse' by ADR 0033 (F-002, F-011, F-012), but the noise run (no change) lost 74 and won 64 with F-002 'worse' against itself, so mostly noise (ADR 0036). Florin: one logic for all jobs, not a split only big jobs use; replaced by step 5 |
| 4 | Step 1 is not enough, so (Florin chose the lighter way, 2026-12-06): route each sheet by trade (title: services, structure, site, architecture) and kind; the envelope call split in two (shell; structure and ground), words kept: 4 parallel calls. The full layered flow (skeleton, shell, inside per floor, services, outside, chained with summaries) only if this fails | every F-003 call under 371k | step 2 and 3 | done, then parked: F-003 calls 289k to 308k; code kept behind `--split`, not the default |
| 5 | Trim every job's sheet facts in code (no tile positions, no empty fields, no revision tables, notes and specs repeated across sheets kept once); 3 calls with every sheet, as house v4 | F-003 accepted in one pass; work jobs not worse | the default house | done. The test changed: F-003 passed by a fit test (the model accepted it), not by the 371k rule; it is estimated at 419k, over 371k, so 371k was not the limit. Florin chose the fit test (2026-12-06: "see if it fits the model"); F-005, F-008, F-011 lost 37, won 40 (inside the noise). Default in `extract/house.py` |

## Rules that hold throughout

- One change at a time (AGENTS.md, measuring and scoring 5). Never tune on the holdout; F-003 is built to be scored
  at a milestone, not to tune on.
- Missing printed dimensions are not fixed here: a vector (P121) or a ruled measure (P118), else a question.

## Log

| Date | Step | Result |
|---|---|---|
| 2026-12-06 | facts | Input sizes counted for all built jobs and the holdout (code, no model). F-003 491k tokens of sheet facts; partial notes traced to missing printed dimensions, not to size. Scope narrowed: step 1 first, the layered flow only if step 1 is not enough. |
| 2026-12-06 | 1 | Input per call counted (code, no model) for three splits of sheet kinds on 11 jobs. F-003: envelope 551k, interiors 505k, services and external 340k; with no detail sheets anywhere the envelope is still 394k, above the largest that worked (F-005, 371k). The F-003 limit lies between 371k and 561k, not known. Decision by the gate: step 4, the layered flow; design first. The earlier 363k in this file was F-005 without specs and symbols; 371k is with them. |
| 2026-12-06 | 4 | Florin chose the lighter way. `extract/house.py`: FOCUS split (shell; structure and ground; words kept from the old envelope focus), ROUTE by kind and trade (`trade_of`: services, structure, site words in the title; else architecture); a sheet with no scrapbook entry or an unknown kind goes to every call; symbols to the services call only; each call's sheets and size kept in `_meta.calls`. Sizes: F-003 289k to 308k a call, all under 371k. Steps 2 and 3 next. |
| 2026-12-06 | 3 | Work set judged (judge v2, ledger label "P120 4 routed house calls 2026-12-06"). `evals.compare` against notes-v4: lost 99, won 74, p 0.068; F-002 (2 sheets, same input to all 4 calls), F-011 and F-012 significantly worse. Verdict by ADR 0033: worse, not kept for jobs that fit one call. `evals.totals`: no change. Proposed to Florin: 4 calls only when one call is over 371k (F-003), work set unchanged. |
| 2026-12-06 | trim 1 | Florin: one logic for all jobs, not a split path only the holdout uses (8 work jobs are too few to split). New way: trim every job's input so F-003 fits one pass. Counted (code, no model): F-003 577k to 419k, not under 371k; F-010 to 225k. The 4-call split is parked, code kept, unused by default. |
| 2026-12-06 | 5, 2 | Trimmed house built: F-003 accepted in one pass (246 quantities, 0 problems; holdout, not scored); F-005, F-008, F-011 drafted and judged: lost 37, won 40, no job worse. Noise run, notes-v4 redrafted with no change: lost 74, won 64, F-002 'worse' against itself; so step 3's verdict was mostly noise (ADR 0036). Trim is the default; the 4-call split is parked behind `--split`. |
