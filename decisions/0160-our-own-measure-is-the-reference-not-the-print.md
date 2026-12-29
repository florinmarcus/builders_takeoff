# 0160. Our own independent measure is the reference, not the number printed on the drawing

Date: 2026-12-29. Status: **accepted** (Florin, 29 Dec 2026: "if we independently measure ourselves, even with the help of AI, we are far better off than trusting the numbers on drawings").
Design: [what we compare with](../architecture/design/evals-standard.md#what-we-compare-with). How the amount is then scored: [ADR 0153](0153-score-amounts-net-and-gross.md).

## Context

The blind test took a room's printed area as the true one wherever the sheet printed it. On 29 Dec Florin looked at nine room outlines on six houses of the blind test, as pictures.
All nine outlines were right. Six of the nine printed areas were more than 5% off them: rounded, stopped at a head height, or for no reason we can see. A reader that measured
right was marked wrong.

## Decision

1. What we score an amount against, best first: a person's look at the outline on the drawing; then our own fresh measure, made blind by an AI and sealed before the result is seen.
2. A printed area, length or count is a check and a note. Where it is more than 5% from our measure, someone looks; both numbers are kept.
3. What cannot be measured off the lines is still read off the sheet: a name, a height, a level, a material, a size in a schedule.
4. The drawing reader's own number is never the reference for itself.
5. Whole lines of a take-off are still compared with the calibrated take-off ([ADR 0127](0127-a-result-a-person-checked-becomes-the-calibrated-number.md)).

## Consequences

- Results scored against prints until today are counted again, and shown both ways: a better score from a better reference is not a better reader.
- `evals.reader_compare` still asks for a room within 10% of its printed area. It has to change (P630).
- An AI measurer and the drawing reader may miss the same thing. That is why a person's look ranks above both, and why Florin sees the cases that look worse.
- The outlines and pictures stay in the firm's storage. Git holds numbers only.
