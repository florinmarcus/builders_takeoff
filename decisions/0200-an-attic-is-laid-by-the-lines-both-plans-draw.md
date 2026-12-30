# 0200. An attic is laid over the floor below by the lines both plans draw

Date: 2026-12-30. Status: **proposed** (the manager chose it; Florin has not been asked about this page).
Brief: [W1.421](../requirements/briefs/W1.421.md). Design: [a storey laid over the one below](../architecture/design/bim-reader-job.md#a-storey-laid-over-the-one-below-w1421).

## Context

The list lays one storey over the other by the corners of their outside walls. On all four known attics that gives nothing: an attic's own walls share 1 to 4 corners with the floor below. So no stair, lift or void in an attic came off
the ceiling under it, and the question named no plan.

## Decision

The reading compares the lines of both plans. Those drawn alike vote for a move, only inside the house, and only a clear winner with lines well apart lays the storey. Laid by that sign alone, it is assumed and asked about once. With the
corners or a printed word beside it, nothing is asked. Else nothing is laid, and the question names both plans and why.

Not taken:
- **lines outside the house too.** That lays all four attics, and right. But a frame or a grid can stand still while the house moves, and then it is wrong. Two attics are asked instead;
- **printed words alone.** On one known floor nine words of one note agree on a move that is 30 cm off.

## Consequences

- Two of four known attics are laid, right within 5 cm; two are asked.
- It brings no ceiling area on the known houses today: it is a step the attic stairs need once they are read (P1151).
- The first mark, "at least 3 laid", was missed in the look and changed by the manager before any code.
