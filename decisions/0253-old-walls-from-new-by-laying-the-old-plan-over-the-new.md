# 0253. Old walls from new: first a try, by laying the old plan over the new one

Date: 2027-01-01. Status: **proposed**; accepted when its pull request is merged. Brief: [W1.521](../requirements/briefs/W1.521.md). Design: [old or new, a try](../architecture/design/evals.md#old-or-new-a-try-w1521).

## Context

On the four practice jobs that alter a house, 812 of 868 m2 of floor stands already and is counted as work. All 11 floors have an old plan at the same scale.

## Decision (the architect, 1 Jan 2027, on ticket 372)

1. Code lays the old plan over the new one and judges each held wall by its two faces, along its length. The AI is not asked.
2. It is tried by a script outside the product first, on those 11 floors, against a measure sealed before. The marks stand before the work: it fits on 9 of 11 floors within 50 mm; 90% of the metres it calls "stands" or "new" are right; 25% at most stay "not clear".
3. One mark missed: nothing is built on it, and colour and words are looked at first.
4. What does not fit, or fits badly, is "not clear" with its metres, never a guess.

## Not chosen

- **Colour or hatching first**: on one of two real jobs the key itself is wrong. It may be a second witness later.
- **The word "existing" on a sheet**: it hits titles, notes and the house next door, and never yet a wall we measure.
- **Asking the AI which wall is old**: code can see it, and a wrong word would move money in silence.

## Consequences

- A job with no old plan gets nothing from it.
- The four jobs are practice jobs, chosen and not drawn by lot: a good result proves nothing for a new one.
