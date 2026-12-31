# 0218. A space a person walks into is a room, whatever its label

Date: 2026-12-30. Status: **proposed**; the manager accepts it after the tester's score. The rule is the manager's of W1.404, brought to `main` by W1.462.
Design: [a room read as a stair or a void](../architecture/design/quantities.md#walked-into).

## Context

The AI gives each space one label. A landing with a stair in it may be labelled "stair", and then all its floor and ceiling leave the list. The draft says so since W1.461, and does not count it.

## Decision

1. The label is kept, and code decides. A space labelled a stair, a void or a lift is a room when a known room's name is printed in it; or, but for a lift, when no name is printed, no other word is printed there and no crossed box is saved, a door swings on it and over 1 m2 of it lies beside the drawn stair.
2. It is assumed and asked about, always.
3. The drawn stair is what the stairs step found, and it comes off the floor by the rule every room has ([ADR 0169](0169-a-stair-comes-off-the-floor-it-is-drawn-on-assumed-and-asked.md)). No second finder runs.
4. Where the drawn stair is not known, the door says nothing and the space stays out, named.

## Not chosen

- W1.404's way, a second search for the flight while the rooms are found: `main` has the stairs step now, and two finders can disagree.
- Counting every space with a door: a cupboard door on a riser, or a stairwell shut by a door, would count as floor.

- A list of the words that mean no floor: review after review found one more. A word we do not know now brings nothing back.

## Consequences

- A hall with "UP" printed in it and no name stays out, named as left out: under, on the safe side of a floor made up.
- A landing whose stair we are not sure of is counted whole: over, and asked, where it was under before.
- 1 m2 is our own judgement, from what a person can stand on.
