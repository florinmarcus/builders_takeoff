# 0241. Every run keeps itself, and is refused where it cannot

Date: 2026-12-31. Status: **proposed**; accepted when its pull request is merged. Brief: [W1.494](../requirements/briefs/W1.494.md).
Design: [every run keeps itself](../architecture/design/data-map.md#every-run-keeps-itself-w1494).

**Amends point 6 of [ADR 0231](0231-half-of-each-new-batch-is-shut.md)**, who says yes to what in S3, for this one thing.

## Context

Florin, 31 Dec 2026: "we're keeping every single run in S3". Runs were kept by hand, when somebody thought of it; 413 stood on one machine alone. Point 6 of ADR 0231 wants the architect's yes for each new folder, so no code could write one.

## Decision

1. Florin's words are a **standing yes for one thing**: code may write a new folder for each run under `takeoff/bt-cloud/runs/<house>/`, with no yes each time (the architect's ruling, 31 Dec 2026).
2. Its limits: our own test runs only; up to 10 MB a folder, more goes to the architect; each file is written with `If-None-Match`, so S3 itself refuses to write over one. Deleting, moving, overwriting and every other place stay as they were.
3. The folder is taken **before** the run. No storage, no run: hours of reading are not begun where they would be lost.
4. Each start of the run command is a folder. A run stops at questions and is started again, and a later start may take an earlier answer away; so the start is what is kept.
5. The code lives in `evals/`, round the run command. The product knows nothing of it, as a firm's own runs stay with the firm.

## Not chosen

- **Saving inside `bim/run/`**: it would ship to a firm.
- **One folder a run, added to at each start**: a file that changed, such as the clock, would have to be written over.
- **One packed file a run**: nobody could read one answer without taking down all, and those kept by hand are plain files.
- **A list kept as a file**: it would be written over at each run. The list is made from the names in the storage when asked for.

## Consequences

- The run command itself (`proto/w1451/run.py`) still keeps nothing. Who runs a real house starts it through `evals.keep`.
- The command knows the shut houses and refuses to run one: a blind house is spent by one look.
- `evals/keep.py` is large for a command that goes round another. It stays in `evals/` and grows no further: what a run needs beyond this goes to the manager first (the architect, 31 Dec 2026).
- A login has to be there at the start and at the end. Lost at the end: the run stands on the machine, says so, and is sent by a second command.
