# 0262. Scores are net and gross, and nothing else

Date: 2027-01-01. Status: **accepted** (Florin, 1 Jan 2027, in the architect's session: "I want to make sure we're using gross and net from this point onwards, nothing else. 95% within the 10% I don't think helps."). Supersedes [ADR 0074](0074-scores-are-bands.md) and [ADR 0083](0083-target-100-within-10.md), and the McNemar part of [ADR 0118](0118-a-reader-change-is-compared-by-job.md). Builds on [ADR 0153](0153-score-amounts-net-and-gross.md). Item W1.549.

## Context

Two rules stood side by side: amounts net and gross, and the share of items within 10%. In reports the share came first, and it misled: two groups of houses looked 91% and 81% right, yet both were about 3.5% off in m2 (ticket 463). A small cupboard weighed as much as a living room.

## Decision

The first point is Florin's. The rest is how the architect and the manager read it (ticket 539).

1. Every amount and every count is told **net and gross**, by house, then together; each kind of quantity apart. What was wrong with no word is told as **the silent part of the gross**.
2. No share within 5, 10, 25 or 50% any more: not as headline, target or mark. So "100% within 10%" is no target. How much gross is good enough, and how much of it silent, is for Florin to say (ticket 358). Until then a brief sets its own mark, before the work.
3. **Is a change better?** The gross of each house, old beside new. Saved answers played back: every move is our code's, and no test for luck is needed. Fresh readings: two a side, and a difference counts only where it is larger than the two readings of one side differ. McNemar goes, as it needs a line between right and wrong. When better, worse and not proven apply: [the standard](../architecture/design/evals-standard.md#better-or-worse).

## Not changed

- Old results stay as they were written. No scorer's code is thrown out; `evals.reader_compare`, `evals.compare` and the ledger still print shares and McNemar (P1461), and until they are changed those lines are no verdict.
- A limit inside the program, such as a printed area checked within 5%, is a rule and no score. The same for a limit by which we judge our own ruler.
- Names, printed sizes and materials are right or wrong, and are scored apart.
