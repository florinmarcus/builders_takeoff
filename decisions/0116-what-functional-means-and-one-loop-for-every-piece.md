# 0116. What "functional" means, and one loop for every piece

Date: 2026-12-26. Status: **accepted** as the manager's decision (Florin, 26 Dec: "you decide how we go further, but try to
be systematic"). Florin can change any point. Where things stand: [work plan, the grid](../requirements/workplan.md#the-grid-every-piece-on-every-practice-job).
Brief: none, a manager's record.

```mermaid
flowchart LR
    c["1. count first: a blind count<br/>of every practice job, frozen"] --> b["2. build on one job"]
    b --> r["3. run on all practice jobs<br/>it applies to, code unchanged"]
    r --> w["4. count the causes<br/>of every miss"]
    w --> q{"mark met?"}
    q -- "no" --> f["5. fix the biggest cause,<br/>a failing small case first"] --> r
    q -- "yes, or 2 rounds<br/>without a gain" --> n["6. fill in the grid,<br/>next piece"]
```

## Context

Pieces were built one at a time, each on the jobs that suited it: outside walls on 5 jobs, partitions and rooms on one
easy floor plan. Nobody could see what works where, and fixes were tuned on the plan they were scored on.

## Decision

1. **Functional** means, for the second firm first: one whole job, drawings in, list out (partitions by type, inside doors,
   floor, wall and ceiling areas by room); 8 in 10 lines within 10% of our calibrated take-off, every line not measured
   listed as a question; on both of its practice jobs, then on one job never seen; nobody traces a wall or prepares a
   drawing by hand. No firm sees a list before that.
2. **One loop for every piece**, the picture above. The count is frozen before the code runs. One change at a time. A
   piece is not "working" on the job it was built on; it works when step 3 says so.
3. **A result is given per job**, first run and after fixes apart, with what was not run and why.
4. **Order of pieces:** rooms, then inside doors, then finishes from rooms, then less tracing by the AI. The first firm's
   jobs run beside the second firm's wherever a piece applies.
5. **The holdout stays shut** until the four points of 1 hold on the practice jobs.

## Consequences

- Slower first results, and fewer surprises later.
- "8 in 10" has no run behind it: B-004 has no everyday score yet (P252), so that must be built before point 1 can be
  checked on both jobs.
