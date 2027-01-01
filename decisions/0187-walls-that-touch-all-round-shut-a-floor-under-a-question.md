# 0187. Walls that touch all round shut a floor, under a question

Date: 2026-12-30. Status: **accepted** by Florin: "yes, build the outside wall fix", and on 1 Jan 2027, 00:34 UTC, "Both" (this and ticket 498).
First written for W1.398, built by [W1.505](../requirements/briefs/W1.505.md). Design: [a ring by the walls' bodies](../architecture/design/bim-model-inside.md#a-ring-by-bodies).
Replaces one point of [ADR 0146](0146-the-ring-is-cut-another-way-the-check-stays.md): that the check `walls-close` stays as it is. The rest of 0146 stands.

## Context

The BIM model shut a floor only where the middle lines of its outside walls end on one point at every corner. On five known houses 7 of 14 floors were shut. Most others are shut on the sheet: a wall gets thicker, steps, or stops at the side of the next. Their length round the outside was not measured.

## Decision

1. The check stays first, as it is. What it accepts is measured as before.
2. Where it refuses, the walls' bodies are looked at. If they touch all round and nothing stands out of the ring, the floor is shut, its lengths `assumed`, on one question a storey.
3. The outer length is taken along the outer faces.
4. An inside wall may stand in a corner where two outside walls stop at it, and may show by 30 mm at most. It never stands in for an outside wall that is missing.
5. A second shut space of 1 m2 or more is held as outside, and asked about.
6. Where two readings of a floor are over 1% apart round the outside, one question names both lengths and where they part: a later step (ticket 476). A size printed on the sheet may one day be a second sign for a question; it is never the number.
7. The question marks each place where only the bodies join two walls. "Yes, they meet there" settles those places; "no" leaves the floor open.

## Consequences

- A ring may be shut and wrong. It always has a question.
- A floor open for a true gap stays open. So does one with a garden wall, a screen or posts called outside walls.
- The rooms and walls of such a floor are now checked against the space inside it. No room and no floor area is measured another way.
