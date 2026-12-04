# 0018. Take-off loop: drafter, plain-code checks, independent reviewer, up to 3 rounds

Date: 2026-12-03. Status: **accepted** 2026-12-03 by Florin: "make it 3 rounds. So let's say 3 rounds. Okay, start
doing the loop then." Builds on ADR 0004 (two steps) and ADR 0017 (evals on Florin's laptop). Step 2 (review with
the estimator) is unchanged.

## Context

Step 1 was one pass: the drafter writes `review.v1.json` and must pass the plain-code check. Nothing checks what
code can't see, such as a missed item, a misread dimension or an opening the drawings disagree on. Florin wants a
loop with an independent reviewer, as in our build loop.

## Decision

```mermaid
flowchart TB
    d["Drafter (Claude, draft-takeoff skill)<br/>writes the draft"] --> c{"Plain code:<br/>review check +<br/>source check by retrieval"}
    c -- problems --> d
    c -- ok --> r{"Reviewer (separate headless Claude)<br/>gets drawings + draft only<br/>verdict: ship or fix first"}
    r -- "fix first, round < 3" --> f["Drafter fixes, from the findings"] --> c
    r -- ship --> v1["review.v1.json + loop log"]
    r -- "fix first, round 3" --> q["unresolved findings become<br/>open questions in v1"] --> v1
```

1. **Deterministic first.** The plain-code review check and the source check (open the cited page, find the cited
   figure) run before any reviewer, every round.
2. **Independent reviewer.** A fresh headless Claude with its own rubric. It gets the drawings and the draft, not
   the drafter's reasoning. It returns JSON: verdict `ship` or `fix_first`, plus findings (line ref or section,
   what is wrong, the evidence: drawing and page).
3. **At most 3 rounds.** After round 3, every unresolved finding becomes an open question in v1 for the
   estimator. It never ships quietly and it never loops forever.
4. **Logged.** Each round records its findings, what changed (was, now, why), the model used and the time. The log
   is saved beside v1.
5. **Rules hold:** no prices; never invent a quantity (a reviewer finding is not a source: the fix must cite a
   drawing, or become a question).
6. **Where it runs:** on the laptop with Claude Code headless, on the firm's or Florin's plan. No model on our server
   (rule 5). It is packaged into the plugin later (reviewer agent plus a Stop hook).
7. **Measured.** The evals score one pass against the full loop, so we know the reviewer earns its cost.

## Consequences

- W2.7 (take-off builder) builds the loop. W1.16 (tester) runs it in the evals.
- Reviewer prompts are versioned files (`*.vN.md`), like skills.
- Built 2026-12-03 (W2.7): `takeoff/loop.py`, rubric `takeoff/prompts/reviewer.v1.md`, fix prompt
  `takeoff/prompts/fixer.v1.md`; design [takeoff-loop.md](../architecture/design/takeoff-loop.md). Within this decision:
  check problems skip the reviewer that round; source-check misses go to the drafter but do not block ship; the
  budget is shared by weight across the calls to come. Not yet run on real drawings (parking lot P65).
