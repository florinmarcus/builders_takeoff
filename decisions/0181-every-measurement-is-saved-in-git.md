# 0181. Every measurement is saved in one table in git, and the trend is made from it

Date: 2026-12-29. Status: **accepted** (Florin, 29 Dec 2026: he asked whether we keep a history of our measurements so that trends can be compared, and then that saving it after each measurement be part of the process, documented in git).
Design: [save it](../architecture/design/evals-standard.md#save-it), [the history](../architecture/design/evals.md#history). How an amount is scored: [ADR 0153](0153-score-amounts-net-and-gross.md); against what: [ADR 0160](0160-our-own-measure-is-the-reference-not-the-print.md).

## Context

Each result stood on a page of its own, counted in its own way. The older ledger, `evals/scores.csv`, scores a draft against the firm's lines; nothing kept what the drawing reader itself measures. So nobody could say whether it gets better.

## Decision

1. After every measurement its rows go into `evals/history.csv`, by a script, and the trend page is written again from it. Better, worse, not proven, or stopped: all are saved. A result that is not in the table is not reported.
2. The table is append only. A row that was wrong stays; a new row names it and stands for it, and the pages show the new one (the manager, the same day). A test holds it against `main`.
3. Only what was measured in the same way against the same true amounts stands on one trend. Other AI readings, or another scorer, are marked.
4. Public houses stand in git by group only ("new", "tuned"), in %: no house, no floor, no sum of two groups (the manager, 30 Dec 2026). Shares by house beside sums over the same houses can be solved for the true amounts: we tried it, and it worked. Their doors and windows stand in steps of 5%, as in whole % one number alone fits. Their own rows go in one private file outside git, whose hash the table holds, and private pages show every house. Known houses keep their m2 and their floors.
5. Public houses that we tuned something on later leave "new" and stand apart at every version, also the earlier ones, so that a line never moves because its houses changed.
6. By floor and by type (Florin, the same day: one total is too high a level). Each job has its own page, floor by type (public ones: outside git); then each type across the jobs; the groups come last. A floor is shown in the reading that is worse for the whole house.
7. A type we have no measuring of says "not measured"; one we have, for a version nobody scored, "not scored". A public house's count of doors goes nowhere, nor a count of silent mistakes beside its share.
8. What the list left empty is scored both ways, counted as wrong and left out, on two trends. The reader's rooms and the list's floor lines are two types.

## Consequences

- The scorer must send whole versions, both readings of every house. The table refuses less.
- Nobody sees in git which public house moved: the private pages say it. Who adds a version with public houses needs the private file.
- The first blind test was counted another way and is not on the trend.
- No code checks that a measurement was saved at all: the manager looks, before a merge (P841).
