# 0156. Florin looks at the failing cases before a missed mark stops a piece

Date: 2026-12-29. Status: **accepted** (Florin, 29 Dec 2026: "every time you get to a point when you rule out because the measurement is not good enough, give that to me as a human label").
Design: [the loop, evaluate](../architecture/design/loop.md#florin-looks-first).

## Context

A piece that missed its mark was stopped at once. But the count we score against is an AI's, which no person had checked, and it is wrong here and there: on 29 Dec a printed room area turned out to
take in the stair. A piece could be stopped for an error that was not its own.

## Decision

1. Before a piece is stopped on a missed mark, its failing cases go to Florin as pictures, one at a time, worst first, at most ten.
2. Florin says whether it is truly an error, and whose. Ours: back to the code, or stop. The count's, or the measuring rule's: that is put right, and both sides are counted again against the same mark. The mark's: the miss stands, and a better mark goes into the next brief.
3. The mark and the decision rule never move for the piece in hand.
4. Never a holdout job or a blind set.

## Consequences

- A stop waits for a person. Other pieces go on meanwhile.
- Florin's answers become checked labels.
- A piece accepted in spite of a missed mark (W1.331) has its open cases shown too, afterwards.
