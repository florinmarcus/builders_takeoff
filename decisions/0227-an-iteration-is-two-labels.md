# 0227. An iteration is two labels, and the board holds the dates

Date: 2026-12-31. Status: **proposed**; accepted when its pull request is merged.
Design: [epics, the board](../requirements/epics.md#the-board). Builds on [0221](0221-the-board-follows-the-labels.md).

```mermaid
flowchart LR
    m["milestones:<br/>the road, in order"] --> i["this iteration,<br/>next iteration:<br/>two labels"] --> b["the board's view<br/>of the current iteration"]
```

## Context

Florin asked on 31 Dec 2026 which tickets we do in the next days. The milestones say the order of months, `order` the order inside one; neither says "now". The board has iterations with dates, and sessions reach the board only through labels.

## Decision

1. Two labels, `this iteration` and `next iteration`, set by the product owner.
2. The board's own iteration field gives the dates. The script reads them and never changes them.
3. What is not closed moves on by itself when an iteration ends. What is closed stays in the iteration it was done in.

## Not chosen

- One label for each iteration, with its number: labels pile up, and every open ticket is labelled again each time.
- Milestones as iterations: they hold a goal and its test, not a date.

## Consequences

- When the board runs out of iterations, the run says so, and somebody adds them on the board.
- With no change of a ticket on the first day of an iteration, the cards move on at the next change.
