# 0150. A drawing's own lines prove its scale

Date: 2026-12-29. Status: **proposed** (the manager set the rule; Florin has not been asked).
Brief: [W1.335](../requirements/briefs/W1.335.md). Design: [the rule](../architecture/design/bim-reader-job.md#page-scale).
Changes point 2 of [ADR 0133](0133-a-printed-scale-holds-for-its-paper.md); its other points stand.

## Context

The blind test on eight new houses scored four of them 0 for one cause. The code took one scale for a whole sheet, from its words. Two sheets print several, one prints it another way, and one gave the
location plan's scale to the floor plans, 25 times too big, without a question.

## Decision

1. A scale belongs to a drawing, not to a sheet. Every printed scale gets an id, a place and its paper.
2. Printed words and the settings are voices. The drawing's own lines decide: printed dimensions first, then a scale bar.
3. A scale bar proves only the drawing it stands in or under. One elsewhere, as in the title block, is used but called "by the scale bar only". A drawing that is a pasted picture is asked about.
4. Door leaves and the size of a house only rule a scale out. They never pick one.
5. A proof against every voice, or several scales and no proof: no scale, one question. Somebody picks an id or gives the scale; that is proved too.
6. One printed scale and no proof: it is used, and the first page of the list and of the draft says "not checked".
7. ADR 0133, point 2, said that code never goes on by itself with the scale it worked out for another paper. Now it does where the drawing's dimensions or a scale bar say that same scale.

## Consequences

- A wrong scale no longer passes in silence on any of the 255 known drawings. The price is questions: 3 of 59 floor plans and 30 of 145 sections and elevations are asked about, more than the brief's marks allow.
- Eight elevations that were right are asked about, because a pasted picture that is right looks the same to the code as one that is wrong.
- The fourteen houses are known now. Only fresh ones can say how good this is.
