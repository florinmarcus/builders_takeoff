# 0199. The hole beside the steps is a hole of its own

Date: 2026-12-30. Status: **proposed**. Brief: [W1.420](../requirements/briefs/W1.420.md). Design: [the hole beside the steps](../architecture/design/stair-holes.md).

## Context

A landing often has an open space beside or between the flights, inside the same rail. ADR 0169 takes the steps off and leaves that space in the floor. By a look at 15 upper floors 6 have one. In all 6 a drawn edge closes it; only 2 print the word void. On one floor a rail closes round a platform lift, and the plan does not say if there is floor.

## Decision

1. Code cuts the room along the drawn rail, walls and stair into closed pieces. The AI says by id what each is, twice, blind. Code measures.
2. A piece that both looks call open comes off as a hole of its own, assumed and asked. The stair stays the hole it is.
3. Anything less sure keeps its floor and is asked about, with its m2.
4. The printed word void never decides alone.
5. Its question is apart from the stair's, and its answer puts back or takes off that one piece.
6. Steps and piece that touch are judged as one opening against the 1 m2 limit.

**Weighed.** Growing the stair's outline to the rail: one hole and one question, but a wrong rail would spoil a right stair, and "no" would not say which part is wrong. Going by the word void: it misses 4 of 6.

## Consequences

- One more step with two looks, only on floors where code finds such a piece.
- At most one more question for each piece. A piece both looks call floor adds none.
- Wrong by both looks, real floor comes off: never silent, and one answer puts it back.
