# 0238. The printed scale is used where it nearly fits

Date: 2026-12-31. Status: **proposed** (Florin's ruling of 31 Dec 2026; the shape and the 2% are the architect's).
Brief: [W1.502](../requirements/briefs/W1.502.md). Design: [the rule](../architecture/design/bim-reader-job.md#page-scale).
Changes points 1, 2 and 6 of [ADR 0224](0224-a-sheet-a-little-off-its-scale-is-never-taken-in-silence.md). The rest of it stands.

## Context

A sheet says 1:100 and its written sizes fit 1:98.7. Since ADR 0224 the run stopped and asked which it is. No builder can answer that, and nobody draws at 1:98.7. Florin: "It's of course 1 to 100, man. Why, this is unrealistic."

## Decision

1. What is measured up to 2% off the printed scale: that scale is used, nothing is asked, and the draft's first page says how far off it is, in lengths and in areas. It is not called "checked".
2. From 2% to 10% off, the sheet was probably printed or saved at another size. The run asks for a better copy, or whether to go on with the printed scale; that scale, given once, is enough. Further off, half or twice: as before.
3. No odd scale is offered. A person who gives one is heard. No scale that is not printed is ever used unasked: that part of ADR 0224 stands.
4. What is a little off never counts for more than what fits exactly.

ADR 0224 had "the printed scale with a note in the draft" among what was not taken. Florin's ruling is the reason that it is taken now.

## Consequences

- Fewer questions. Areas may be up to about 4% wrong, and the draft says so: by what the printed scale makes of the measured one, squared, rounded up.
- **Fewer stops as well, on sheets drawn to provoke faults.** Of those that asked before, now used at over 2% off the scale they were drawn at: 0 of 1,200 mixed ones; 25 of 800 with arrow heads and misread numbers, up to 6.4% off; 28 of 700 with other drawings on the page, 10 of them far off, such as a floor at 1:200 or 1:50 that proves nothing itself, beside sizes at 1:98.7. Every one of the 53 says how far off
  the sizes are, and none is called "checked". None of the 47 known floors is like that: those measured on drawn marks or lengths lie within 0.11% of the printed scale, but P-022's two at 1.3%.
  They asked by luck: beside sizes that fit 1:100 exactly the same floors went through before, and do now. The shares say nothing of real sheets.
- **Two errors can cancel.** The sheet at 6.4% is truly 1:94, its dimension lines stop 0.8 mm short at each end, and some of its 13 sizes are misread, so what we measure is 1:98.3: the draft says "about 1.7%" where 6.4% is true. That is too low, hence "by what we could measure". A sheet that is cleanly 6.4% off asks (P1301).
- Round furniture is silent where the drawing's own lengths or bar lie within 2%, as it is where they fit. The first run on the real P-022 found this: its ground floor still asked, for six round corners.
- The 2% is a guess, written down before the known floors were counted. The count does not move it.

## Not taken

- Only the drawing's own lengths take the printed scale within 2%, and any other witness still asks: fewer wrong ones on those sheets, but questions that no builder can answer.
- A line where the sizes stand beside the drawing and may be another one's (P1300): on four known floors those sizes are the only ones, and they fit to a hundredth of a per cent, so they are the floor's own and the line would have been wrong.
