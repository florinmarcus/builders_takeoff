# 0276. A wall our code cannot finish costs that wall, and not its floor

Date: 2027-01-02. Status: **accepted** (the architect, 1 Jan 2027, 18:13 and 21:28 UTC, on #570; asked for by the manager the same day). Item W1.558.

## Context

Two unseen jobs lost whole floors because one wall of them tripped our code: a wall of no length, a strip cut along the side of another. Each was mended by itself, and the next kind will come. A floor lost costs more than a question too many.

## Decision

- Where a fault of ours ends step 04, the whole step is done again from its files without some of the walls, by halves, till the fewest are found that it can do without.
- At most 12 tries; then the floor is lost, with its first fault.
- Only before the AI has labelled the floor's gaps and spaces, in each of its two looks. After that the same walls are left out in every later build of that look, and a new fault costs the floor (the manager and the architect, 2 Jan 2027).
- Those are told as walls not held, each at its place; the floor stands on the others.
- Not where a stop was by plan, or a floor was too heavy; nor where no room is left, or the outside ring stays open without a wall that was left out.

How it is done: [reader-left-out.md](../architecture/design/reader-left-out.md).

## Weighed, and not taken

- **A guard round each step for each wall**: a wall half changed could stay, and each new step would need its own.
- **To take the AI's labels along to the gaps and spaces of a floor without a wall**: built, and cut. A stair or a void could count as floor with no word said.
- **To say which wall is guilty**: left out may be a neighbour.

## Price

A floor that trips is built some ten times over. A fault is less loud: it costs a wall and a line in the log, so somebody has to read that log.
