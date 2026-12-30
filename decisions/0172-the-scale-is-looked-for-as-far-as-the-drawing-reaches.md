# 0172. The scale is looked for as far as the drawing reaches

Date: 2026-12-29. Status: **proposed** (the manager set the scope; Florin has not been asked).
Brief: [W1.374](../requirements/briefs/W1.374.md). Design: [the drawing's own extent](../architecture/design/bim-reader-job.md#drawings-extent).
Adds to [ADR 0150](0150-a-drawings-own-lines-prove-its-scale.md) and [ADR 0165](0165-two-lengths-pick-among-the-printed-scales.md); both stand.

## Context

A person draws a box round each plan. Drawn tight on the walls, it leaves out the dimensions that prove the scale, and the reading stops; drawn inside a drawing, it hid the height that spoke against a wrong
scale. Fixed margins round the box (15 and 30 mm) helped some sheets and not others.

## Decision

1. Where the box proves no scale, code finds the drawing's own extent by the white space round its ink, and proves the scale there. The person's box says which drawing is meant.
2. Only the scale step uses it. Everything else is read in the person's box.
3. A box or an extent that holds drawings of two scales is a question.
4. No library is added for it: numpy, already there, is enough.

Not taken: widening the box chain by chain (it left titles and loose parts out, and did not settle the sheet that was stuck); the AI picking among code's boxes (later, P730: nobody has measured its picks).

## Consequences

- Known drawings only: no wrong scale on 255 drawings and 1,120 moved boxes, none right before is lost. New houses must test it.
- A box drawn round two drawings of two scales now stops, even where one scale had more lengths behind it.
- Up to about 2 s more on the densest known sheet; nothing where the box proves its scale.
