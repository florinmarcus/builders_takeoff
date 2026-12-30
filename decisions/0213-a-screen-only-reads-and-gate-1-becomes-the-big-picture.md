# 0213. A screen only reads, and gate 1 becomes the big picture

Date: 2026-12-30. Status: **proposed**. Florin's points of 30 Dec 2026, as the manager passed them on; the manager adds Florin's own words and accepts it.
Design: [the single run](../architecture/design/run.md).

## Context

Florin wants to see how a run is getting on, and later a 3D house, and the run must not be touched by that. Gate 1 asks a person which page is which floor ([ADR 0212](0212-one-run-with-human-gates-before-more-reading-rules.md)), though the sheets mostly say it themselves.

## Decision

1. **A screen is apart from the run.** The run only adds plain facts to [one status file](../architecture/design/run.md#the-status-file). It never waits for a reader and imports nothing of a screen. Where the file cannot be written, the draft is the same. Built in W1.451; no screen is.
2. **Gate 1 becomes the big picture**: what the job is, what was found, what is missing, what we can measure; then one stop, "is that right, and is all of it your work?". Not built.
3. **Which sheet is which floor is shown, not asked**, but where two sheets fit or none does. A person can correct one at any time. Not built.

Changes in part, once 2 and 3 are built: gate 1 of ADR 0212.

## Consequences

- 2 and 3 need the front door, which is on a saved branch. Until then a person gives the page and the box by hand, and the clock counts it.
