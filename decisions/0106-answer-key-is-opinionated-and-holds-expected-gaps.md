# 0106. The answer key is opinionated and holds the expected gaps

Date: 2026-12-21. Status: **proposed** (Florin accepts). Brief W1.199. Design: [evals](../architecture/design/evals.md).
Builds on ADR 0105 and AGENTS.md rule 4 (a missing dimension is a question, not a guess).

```mermaid
flowchart LR
    key[("answer key v4")] --> q["(a) quantities<br/>bands, as now"]
    key --> g["(b) gaps<br/>hits, false confidence, noise"]
    run[("a draft take-off<br/>+ its questions")] --> q & g
```

## Context

Drawings are often incomplete: one unit of several detailed, no finishes schedule, a build-up not printed. A key
that only lists quantities rewards a run that guesses quietly. Florin (21 Dec): the key states answers firmly where
the drawings support them, and names the points an estimator must be asked.

## Decision

1. The key states an answer wherever the drawings support it. Every line has a confidence and its evidence (ADR 0105).
2. The key holds the job's **expected gaps**: each has an id, the question to the estimator, why it is open
   (evidence: pages and how), the lines it affects, and the default if it stays unanswered.
3. An experienced-estimator default ("same as the detailed unit") is allowed: marked `default`, never high
   confidence, and always named by its gap. Never presented as measured.
4. Scoring has two parts: (a) quantities, as now; (b) gaps: **hits** (expected gaps the run raised), **false
   confidence** (a line the key marks as a gap, stated as certain: the worst outcome), **noise** (questions the key
   does not hold). Proposal for noise: free up to the number of expected gaps; past that, each extra question costs
   as much as a missed gap, because a busy estimator rubber-stamps a long list. Keep gaps few and pointed.
5. Gap scoring as code is a later item: the drawing route does not yet write questions. The schema, the checks and
   the must-refuse tests (a gap with no question or no evidence; a default with no gap) land now.
6. **Gaps are frozen per job before any tool run** (Florin, 21 Dec): their hash and date are recorded
   (`python -m evals.answer_key freeze`); at most 8 per job; a later change needs a dated change record with its
   reason, stating the run results were not seen, chained hash to hash. A key whose gaps changed without one is
   refused.
