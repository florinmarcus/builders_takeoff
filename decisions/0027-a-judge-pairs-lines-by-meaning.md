# 0027. A judge pairs lines by meaning, beside the word matcher

Date: 2026-12-03. Status: **proposed** (Claude, overnight; for Florin to accept or reject). Builds on ADR 0017.

## Context

`evals/match.py` pairs our lines with the firm's only when units agree and enough words overlap. On the first
golden-set run (7 work jobs) it gave the loop 3.8% coverage and the plain prompt 11.2%. A hand check of 30 random
firm lines on one job found 14 of them in the plain take-off, worded differently; the matcher found 3. The design
always planned "leftovers for the judge later".

## Decision

```mermaid
flowchart LR
    firm[("firm lines")] --> w["match.py<br/>words, unit"] --> ws["word coverage<br/>(kept, unchanged)"]
    firm --> j["judge.py<br/>claude -p, no tools<br/>F1.. / O1.. tags"]
    ours[("our lines")] --> w & j
    j --> js["same: strict<br/>same or within: generous"]
```

1. A judge call says, per firm line, which of our lines is the same piece of work, a wider item that includes it,
   or none. Descriptions only: no quantities, no drawings.
2. The word score stays as it is. Judged coverage is reported beside it as a range.
3. The prompt is versioned; its sha256 goes into the output. Lines leave the laptop as tags, not firm refs.
4. Never tune on the holdout: the judge runs on work-set run folders only, as the runner does.

## Consequences

- Coverage numbers become believable enough to steer by; they cost about $0.30 a job and contestant.
- The judge is a model and can be wrong. Checked against one hand sample per contestant (agreement 23 to 24 of 30).
  More hand checks before it becomes the headline (P107).
- "Within" rewards lumped lines. Read "same" for detail, "same or within" for scope.
