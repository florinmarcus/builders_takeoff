# 0263. A blind set is told in two parts: did it run, and how right it is where it ran

Date: 2027-01-01. Status: **accepted** (Florin, 1 Jan 2027, in the architect's session, on the second blind test: "we had 6 houses that did very well and 2 failed execution. So those 2 that failed execution, they obviously need a fix. You need to judge against the 6th one that ran."). Builds on [ADR 0262](0262-scores-are-net-and-gross-alone.md). Item W1.555.

## Context

One number held two things: how far off our areas are, and the houses on which the tool gave nothing. The second blind test read "gross 18.3%". Six of its eight houses were 3.1% off; two had failed, as no scale was taken.

## Decision

A set of houses that the tool had never read is told in two parts, **always together**:

1. **Did it run?** Floors and houses read, of all. Each that failed by name, with its m2 and why. A failure goes on a ticket.
2. **How right is it where it ran?** Net, gross and the silent part, by house and together, on the floors that gave a draft.

- It goes by floor: where one floor of a house fails, its other floors are scored.
- "Ran" means that the tool gave a draft for the floor. A floor that was read badly has run, and its error stays in part 2, however large.
- Where a person at a stop rightly says that an outline is wrong, the floor has no draft: it stands under part 1, with that reason.

## Not changed

- **Comparing two versions of the code:** a floor that stops counts there as all missed ([better or worse](../architecture/design/evals-standard.md#better-or-worse)). Else a change that makes hard floors stop would look better.
- Old results stay as they were written.

## Price

Part 2 alone looks good when the hard floors fail. So part 2 is never told without part 1.
