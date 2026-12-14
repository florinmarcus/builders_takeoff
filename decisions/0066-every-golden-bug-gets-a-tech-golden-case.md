# 0066. Every bug a golden-set run finds is reproduced in the technical golden set

Date: 2026-12-14. Status: **accepted** (Florin, 14 Dec: "Every time we find a bug in the full integrated run of
Golden Set, we would reproduce the bug in the technical golden set. Do a deep dive in, reproduce the bug, and make
sure it's not coming back."). Builds on the [technical golden set](../architecture/design/tech-golden.md) and the
deep dive after every rung ([the method](../architecture/design/method.md)).

## Context

A rung on the work set costs hours and model money, and runs on the laptop with the firm's files. A bug found there
(rung 6: four houses refused for a "lost group" that was answered all with questions) was fixed in code, but nothing
small would have failed if it came back. The box house (T-L3) could not see it: one storey, no external works. The
fix landed with T-L3B, a synthetic house that holds the same shape of failure, and its replay now runs in every
`pytest`.

## Decision

```mermaid
flowchart LR
    rung["rung on the golden set<br/>(firm jobs, hours)"] --> dd["deep dive:<br/>a bug, by stage"]
    dd --> repro["reproduce it in the tech golden set<br/>(L1, L2, L3 or a new T- case),<br/>no firm data"]
    repro --> red{"fails on the<br/>code before the fix?"}
    red -- no --> repro
    red -- yes --> fix["fix the code"] --> green["the case passes; it runs<br/>in every pytest and push"]
    green --> reg[("tech-golden.md:<br/>golden bug register")]
```

1. **Every bug** a golden-set run finds (a code or code-checkable failure with a wrong output: a dropped group, a
   wrong total, a refused draft, a double count, a wrong tag) gets a technical golden case before or with its fix.
   A plain unit test beside it is welcome, but does not replace it.
2. **The case reproduces the bug:** it fails on the code before the fix (or, for a model-layer failure, holds the
   recorded answer that showed it), and passes after. Planted answers come from the synthetic drawing, never from
   the firm's job.
3. **The smallest level that shows it:** L1 (scorer), L2 (key set and house logic on canned answers), L3 (a drawing
   through the whole route, recorded then replayed). A new `T-` job when no existing one has the shape (T-L3B for the
   lost group).
4. **No firm data** in the case: the bug's shape is copied, never the firm's drawings, words or quantities
   (AGENTS.md rule 1).
5. **The register:** each bug gets a row in tech-golden.md's golden bug register (bug id, job and rung where found,
   stage, the case, the test). The deep dive of a rung is not done until its bugs have rows.
6. Quality gaps that are not bugs (the model reads less well than a person) stay in the rung's deep dive and the
   parking lot; they do not need a case.

## Options considered

1. **Fix in code, test with a unit test only.** Rejected: unit tests check one function; the golden bugs so far came
   from stages meeting (key set, house, draft) on a whole drawing.
2. **Re-run the golden set to check a fix.** Rejected as the only guard: hours, model money, the laptop, and the
   model's noise hide whether the fix held.
3. **This decision.**

## Consequences

Each golden bug costs a synthetic case: minutes of live model time for an L3 record, then seconds in every pytest.
The tech golden set grows with the bugs it has seen. A rung's deep dive lists its bugs and their cases.
