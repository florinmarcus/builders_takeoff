# 0114. The firm's numbers in our calibrated take-offs are presumed right until something is obviously wrong

Date: 2026-12-26. Status: **accepted** (Florin, 26 Dec, to the manager: "I think we can presume those lines are correct
up until something is obviously wrong"). Points 2 and 3 are the manager's way of working under it.
Design: [evals, changing an approved calibrated take-off](../architecture/design/evals.md). Brief: none, a manager's record.

```mermaid
flowchart LR
    miss["our number and the line<br/>are more than 10% apart"] --> who{"whose number<br/>is the line's?"}
    who -- "ours" --> us["look at our reading"]
    who -- "the firm's" --> both["look at our reading AND<br/>measure the line afresh"] --> rt["a change only through<br/>the red team (ADR 0111)"]
```

## Context

664 of the 1,211 lines of the 10 work jobs carry the firm's number (26 Dec). On 22 Dec the lines that looked wrong
were measured again and the ones that failed were changed. The manager proposed measuring the 50 such lines of outside
walls, windows and outside doors before more work on them. Florin decided not to: it is a known risk, taken.

## Decision

1. A line with the firm's number counts as right, and is scored like any other.
2. When our number is more than 10% from such a line, the line is measured afresh from the drawings before anyone
   changes the drawing reader or the BIM model to match it. It changes only by the route of ADR 0111.
3. A report of misses says how many of them are on lines with the firm's number.

## Consequences

- No time goes into measuring lines nobody has a reason to doubt.
- The risk left: where we and the firm make the same slip, nobody notices.
