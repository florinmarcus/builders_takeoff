# 0264. No new reading rule until the unseen houses are scored

Date: 2027-01-01. Status: **accepted** (Florin, 1 Jan 2027, in the architect's session: "yes, pause new reading rules until the unseen houses are scored"). Narrows [ADR 0212](0212-one-run-with-human-gates-before-more-reading-rules.md), whose way in "to stop a silent wrong number" is shut until then. Item W1.555.

## Context

The drawing reader grows by one more patch for each drawing style, and nobody has counted what a style costs. Rules were frozen on 30 December, but one to stop a silent wrong number could still come in, and much did.

## Decision

| Until the score is told | |
|---|---|
| A new or changed rule or set number that alters what the reader finds | no |
| A silent wrong number is found | no new rule: the tool says that it is not sure there, or did not read it, and the fault goes on the list of known faults (ticket 468) |
| The run stops with an error | mended, with no new way of reading. One seen on an unseen house goes in only after the score |
| Code moved with the same output, byte for byte | yes |
| The list, the questions, the draft, the scoring | yes |

With the score comes one line for each miss: the house, how much, warned or small or silent, and what it would take: nothing, a word in our data, a set number, or new code. Nobody mends anything before that table is whole. What comes in next is chosen from it by money.

**It ends** when the score and that table are told to Florin.

## Price

A fault that we know how to mend stays for some days, with a warning on it.
