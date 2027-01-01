# 0266. The pause on reading rules is over: the next ones are picked from the table of misses

Date: 2027-01-01. Status: **accepted** (Florin, 1 Jan 2027, in the architect's session, asked when the reading work goes on: "You don't have to wait for me. You know better than me what to look for moving forward."). Ends [ADR 0264](0264-no-new-reading-rule-until-the-unseen-houses-are-scored.md). Item W1.568.

## Context

[ADR 0264](0264-no-new-reading-rule-until-the-unseen-houses-are-scored.md) held every new or changed reading rule back until the unseen houses were scored and the table of all misses was told to Florin. The table stands (ticket 482). The unseen houses are read on a pinned commit, so nothing that reaches `main` can touch their first score.

## Decision

| What | Now |
|---|---|
| A floor that stops by our own fault | mended and merged, after its own marks and the play of the known houses |
| A new or changed reading rule | allowed again, **one at a time, picked from the table by money**, first what was seen on more than one job |
| Seen on one job alone, and warned of | a known limit (ticket 468), until a second job shows it |
| A house run again after a mend | a second figure, beside the first score, never in its place |

The architect picks the order, the product owner agrees it on the tickets, and Florin is told and can change it. Marks before the work, a count before a brief, net and gross by house, and the shut houses stay as they were.

## Price

Without a new word from Florin for each rule, a poor pick is seen later. The count that goes before each brief, and the order on the tickets, are there to show it early.
