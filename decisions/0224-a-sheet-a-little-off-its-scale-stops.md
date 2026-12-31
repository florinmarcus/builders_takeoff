# 0224. A sheet a little off its printed scale stops and asks

Date: 2026-12-31. Status: **proposed** (Florin set the rule on #420; the limits are the developer's).
Brief: [W1.480](../requirements/briefs/W1.480.md). Design: [the rule](../architecture/design/bim-reader-job.md#page-scale).
Changes one limit of [ADR 0150](0150-a-drawings-own-lines-prove-its-scale.md) and adds to it; [ADR 0157](0157-a-persons-answer-on-the-scale-wins-over-a-weak-witness.md) stands.

## Context

In the second blind test two of eight new houses stopped on their scale. Two of the three stops were our misreading: a bar measured between the middles of its numbers, and round furniture taken for doors.
The third sheet says 1:100 and is 1:98.69. Two scales within 1.5% counted as one, so once the false doubts are gone such a sheet could go through 2.6% wrong in m2, with nobody told.
Florin: a run that stops is better than one that goes on, presumes, and gives wrong numbers with confidence.

## Decision

1. Two scales are one within 1%. What the lines say is kept as measured, never rounded to a usual scale further off than that.
2. A page is off all over. A floor with nothing of its own to measure is held to what the rest of its sheet says, and asks if that is off.
3. A bar is measured on its drawn marks. Where they are not found, the middles of its numbers may stop the run, never prove a scale (the architect, 31 Dec 2026, #420).
4. A round corner is no door leaf. But where nothing proves the scale, a sheet that asked because of one still asks, and says that nothing proves it (the manager and the architect, 31 Dec 2026).
5. The question gives both scales and what says so. One answer ends it.

Not taken: a note in the draft in place of the stop (Florin's rule); working at the measured scale unasked, though the lines prove it; leaving round furniture out everywhere: of 1,200 sheets drawn by chance, 9 at a wrong scale would have lost
their only stop.

## Consequences

- No limit is looser. More sheets may be asked about: known houses must show how many, and could not be run on the day this was written.
- A sheet that is off, with no dimension and no bar on it, still goes through, "not checked", unless a size, a door or a round corner speaks against it.
- Fewer scales are "checked": a bar with no marks found is not a proof any more.
