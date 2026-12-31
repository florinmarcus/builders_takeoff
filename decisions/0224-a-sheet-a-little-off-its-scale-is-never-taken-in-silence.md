# 0224. A sheet a little off its printed scale is never taken in silence

Date: 2026-12-31. Status: **proposed** (Florin set the rule on #420. Point 2 is the manager's and the architect's, 31 Dec 2026, and takes back a road that Florin had said yes to that day; Florin was told the same day. The limits are the architect's and the developer's).
Brief: [W1.480](../requirements/briefs/W1.480.md). Design: [the rule](../architecture/design/bim-reader-job.md#page-scale).
Changes one limit of [ADR 0150](0150-a-drawings-own-lines-prove-its-scale.md) and adds to it; [ADR 0157](0157-a-persons-answer-on-the-scale-wins-over-a-weak-witness.md) stands.

## Context

In the second blind test two of eight new houses stopped on their scale. Two of the three stops were our misreading: a bar measured between the middles of its numbers, and round furniture taken for doors.
The third sheet says 1:100 and is 1:98.69. Two scales within 1.5% counted as one, so once the false doubts are gone such a sheet could go through 2.6% wrong in m2, with nobody told.
Florin: a run that stops is better than one that goes on, presumes, and gives wrong numbers with confidence.

## Decision

1. Two scales are one within 1%. What the lines say is kept as measured, never rounded to a usual scale further off than that.
2. A scale the sheet does not print is never used unasked, however many of the drawing's lengths and bars agree on it. The run stops and asks, and the question offers both: the measured one, and the printed one near it.
3. Another drawing may stop a floor, never give it its scale. A floor with nothing of its own to measure is asked about where anything else on its page is off, though the rest fit the printed scale.
4. A bar is measured on its drawn marks. Where they are not found, the middles of its numbers may stop the run, never prove a scale (the architect, 31 Dec 2026, #420).
5. A round corner is no door leaf. But where nothing proves the scale, a sheet that asked because of one still asks, and says that nothing proves it (the manager and the architect, 31 Dec 2026).
6. The question gives both scales and what says so. One word answers it: the measured scale. To stay with the printed one against the drawing's own lengths takes `scale_sure` as well.

### Tried, and taken out

**Many lengths that agree are used, and it is said.** Florin said yes to it on 31 Dec 2026: "where many lengths agree, take that scale and say so". It was built: eight lengths or more of four sizes, some each way, within 5% of the printed scale. The fresh reader of PR 439, its push review and the developer then found one
way after another by which a floor got a scale that was not its own:

| What was drawn | What went wrong | What was tried |
|---|---|---|
| lengths short by their arrow heads | 59 of 126 scales taken were over 1% wrong | a line fitted through the lengths has to say the same |
| a floor at 1:100 beside drawings at 1:97 | the floor was measured at 1:97, "checked" | other drawings may only stop a floor |
| a detail with many lengths at 1:97 in the floor's box | 180 of 300 such sheets took the detail's scale | a scale bar on its marks has to say the same |
| the same and a loose bar at 1:97, the floor's own lengths just outside its box | they were not heard, and 1:97 was taken | lengths within 30 mm of the box may stop it |
| one of those lengths between arrow heads, a gate's swing across it | measured short, so not heard | the measure between the heads first |
| one with most of it past the box's edge | not heard | heard within 30 mm; further out still not |

A detail and a loose bar both at 1:97 would have been taken to the end. None of 47 known floors took the road, and it had cost four rounds of review. So the manager and the architect took it out whole, on 31 Dec 2026, and Florin was told. The way back is P1229.

**Also not taken:** working at the printed scale with a note in the draft; leaving round furniture out everywhere: of 1,200 sheets drawn by chance, 9 at a wrong scale would have lost their only stop.

## Consequences

- One stop fewer: round furniture raises no doubt on a scale that lengths or a bar prove. No new road to a scale: every one that is used is printed on the sheet, or given by a person, or a usual one where none is printed.
- Every sheet that its own lengths or a bar show to be off asks one question, and one word answers it. On the known houses: 47 floors with a saved run, their scale found again by a session that can read them, 31 Dec 2026, at 3fcb05c joined with `main`, before the road was taken out: only P-020 moves, rightly, to 1:100; P-022 asks and names about 1:98.7; no new question.
  17 houses replayed: no quantity moves. Known houses only.
- More sheets may be asked about: none of those 47, and nobody knows how many on new houses.
- A sheet that is off, with no bar on its marks and fewer than three lengths that agree, still goes through at its printed scale, "not checked", unless a size, a door or a round corner speaks against it.
- Fewer scales are "checked": a bar with no marks found is not a proof any more.
