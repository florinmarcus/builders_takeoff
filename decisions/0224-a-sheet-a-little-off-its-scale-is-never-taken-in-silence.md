# 0224. A sheet a little off its printed scale is never taken in silence

Date: 2026-12-31. Status: **proposed** (Florin set the rule on #420 and said yes to point 2 on 31 Dec 2026; the limits are the architect's and the developer's).
Brief: [W1.480](../requirements/briefs/W1.480.md). Design: [the rule](../architecture/design/bim-reader-job.md#page-scale).
Changes one limit of [ADR 0150](0150-a-drawings-own-lines-prove-its-scale.md) and adds to it; [ADR 0157](0157-a-persons-answer-on-the-scale-wins-over-a-weak-witness.md) stands.

## Context

In the second blind test two of eight new houses stopped on their scale. Two of the three stops were our misreading: a bar measured between the middles of its numbers, and round furniture taken for doors.
The third sheet says 1:100 and is 1:98.69. Two scales within 1.5% counted as one, so once the false doubts are gone such a sheet could go through 2.6% wrong in m2, with nobody told.
Florin: a run that stops is better than one that goes on, presumes, and gives wrong numbers with confidence.

## Decision

1. Two scales are one within 1%. What the lines say is kept as measured, never rounded to a usual scale further off than that.
2. Where many of a drawing's own printed lengths agree on one scale near the printed one, and a scale bar on its marks says the same, the run measures at that scale and says so: at stop 2 and in the draft. Where the bar is missing, or fewer agree but three or more, or where a bar on its marks says so, it stops and asks.
3. Another drawing may stop a floor, never give it its scale. A floor with nothing of its own to measure is asked about where anything else on its page is off, though the rest fit the printed scale.
4. A bar is measured on its drawn marks. Where they are not found, the middles of its numbers may stop the run, never prove a scale (the architect, 31 Dec 2026, #420).
5. A round corner is no door leaf. But where nothing proves the scale, a sheet that asked because of one still asks, and says that nothing proves it (the manager and the architect, 31 Dec 2026).
6. The question gives both scales and what says so. One word answers it.

Not taken: many lengths with no bar. A detail with many lengths in the box of a floor gave that floor a wrong scale (the fresh reader, 31 Dec 2026). Measuring a bare floor at the scale that the other drawings on its page prove. It was built so first; a fresh reader showed a floor truly at 1:100 taken at 1:97 and called "checked", as the drawing beside it was off (the
architect took the rule back, 31 Dec 2026). Working at the printed scale with a note in the draft; asking even where 19 lengths agree (the first rule of the day, changed on Florin's yes); leaving round furniture out everywhere: of 1,200 sheets drawn by chance, 9 at a wrong scale would have lost
their only stop.

## Consequences

- One thing is looser than before: a scale nobody printed is used unasked. It takes a bar on its marks and eight of the drawing's own lengths, nothing in the drawing against them, that also agree on how much longer the longer ones are, as arrow heads alone can make them agree on a wrong scale.
- Most sheets that are off will still ask, as few have both. On the known houses none does: 47 floors with a saved run, their scale found again by a session that can read them, 31 Dec 2026, at 3d475273: no floor's scale moved, no new question, and none took this road (with the bar asked for, to be
  run again before the merge). Known houses only.
- More sheets may be asked about: none of those 47, and nobody knows how many on new houses.
- A sheet that is off, with no bar on its marks and fewer than three lengths that agree, still goes through at its printed scale, "not checked", unless a size, a door or a round corner speaks against it.
- Fewer scales are "checked": a bar with no marks found is not a proof any more.
