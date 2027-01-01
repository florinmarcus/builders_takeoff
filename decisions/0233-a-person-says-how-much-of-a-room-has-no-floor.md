# 0233. A person says how much of a room has no floor

Date: 2026-12-31. Status: **accepted** (built and merged; the shape is the architect's, on ticket 378).
Brief: [W1.498](../requirements/briefs/W1.498.md). Design: [no floor there](../architecture/design/questions.md#no-floor-there). It widens [ADR 0217](0217-a-person-says-how-much-of-a-space-is-floor.md) to rooms that have a floor.

## Context

In the blind test a stair or a hole counted as floor was the most common mistake: 10 of 16 houses, 44 m2. The tool asked, and "yes, some of it is stair" changed no number.

## Decision

1. One way for the stair, the lift and the void: the person gives the m2 that have **no floor**; the BIM model holds how much **is** floor, through the validator, said by the estimator.
2. The m2 are beside what is off already, so nothing comes off twice. Only where we hold the whole floor as a hole are they all of it, as the answer is about that hole.
3. Nobody says where it lies. So nothing else is worked out from it: the skirting, the walls and the ceilings stay in doubt.
4. A question about several rooms takes the m2 of each, by room, in one answer. A room left out keeps its doubt. In the blind test 9 of the 19 stairs left in a floor were asked about at such a place.
5. Too large a number, or one number for several rooms, is refused at once in a plain sentence, and the question stays open. With no number the answer is written down, and the floor stays in doubt. So is a number where another answer made us take more off that floor since.

## Not taken

- **An outline for the hole**, guessed from the m2: it would move skirting and the ceiling below on a guess.
- **Sharing one number over several rooms** by their size: a guess, on the largest stairs.
- **Adding two numbers given for one room**: the stair and the void beside it may be the same m2, said twice.

## Consequences

- The floor of such a room is a person's word, no longer what is drawn less what is found.
- A room whose floor is said to be none has no floor line, and "Not measured" names it.
