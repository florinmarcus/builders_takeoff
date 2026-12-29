# 0145. A roof is flat slopes, their sides picked by line id

Date: 2026-12-29. Status: **accepted** by the manager, 29 Dec 2026 (W1.330, W1.341).
Brief: [W1.330](../requirements/briefs/W1.330.md). Design: [roofs in the BIM model](../architecture/design/bim-model-roof.md), [the reader](../architecture/design/bim-reader-job.md#roofs).

## Context

Two ways by code stopped ([28 Dec](../architecture/results/night-28-dec.md)). Closed outlines failed on tile courses and hidden timbers. The AI picking the outside line and the flats by id failed
on two roofs, for a side in many pieces and a side with no id. That second way gave one area and one pitch: no ridge, hip or valley.

## Decision

1. The BIM model holds a roof as slopes and flats that cover its outline, each side with a kind. True area and true lengths are worked out, never offered.
2. Which way a slope falls comes from its level sides. So the kinds, the pitches and the shape check each other: two slopes must rise the same along a hip or valley.
3. The reader joins drawn pieces into one line with one id before the AI looks. The AI picks sides by id; a corner is where two whole lines cross.
4. A pitch is printed, else measured on a section or an elevation, else worked out over a hip or a valley, else a question.
5. A roof that does not close is held with a question, and every total says so.
6. The AI's picks are never sure by themselves. All that rests on them is `assumed`, with one question a roof, until a person says yes or picks the sides.

Rejected: outlines closed by code alone; one outline and one pitch for the whole roof, which gives no lengths; a direction of fall said by the AI, which nothing could check.

## Consequences

- The reading missed two of its four marks on known houses ([the numbers](../architecture/results/roofs.md)). Hence decision 6. One of the misses, a roof drawn short with no question, is not found by code: only the person who is asked can see it.
- The question and the picture of the picks are there; a way for the person to answer is not (P457).
- One reading picks each slope's sides, more work for the AI than the outside line alone.
- A picture page and an altered house are not read. A curved roof is not measured as curved: given as a flat, it is held with its area on plan and no question of its own, so its area is short (P456).
- The job list and the draft can take slope area and lengths from `roof_totals`; that is another piece.
