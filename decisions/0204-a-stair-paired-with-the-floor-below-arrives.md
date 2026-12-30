# 0204. A stair paired with the floor below, and with none above, arrives

Date: 2026-12-30. Status: **proposed**, by the manager's assignment [W1.430](../requirements/briefs/W1.430.md). It follows [ADR 0196](0196-a-stair-that-starts-here-comes-off-up-to-its-break-line.md), point 3, and uses the pairs of [ADR 0182](0182-one-staircase-for-each-floor-climbed.md). Design: [what the floor below tells](../architecture/design/quantities.md#told-by-the-floor-below).

## Context

On a floor between two others a break line may be on a stair that starts there, with floor past it, or on one that arrives, where all is open. One plan alone often does not tell, so it was asked. The two plans of one staircase do tell.

## Decision

1. A stair paired with one on the floor below and with none above arrives: its whole outline comes off, assumed and asked about.
2. Not where the pair is only the one left on each plan; not where a stair of its plan or of the one above is in no pair; not where several fit and one could be another; not where it runs on past its break line and its own numbers or arrow say that it starts here. Then it is asked.
3. A stair whose only doubt is its width is sure where the one it is paired with, one with one, is sure and gives the same width within the 2 cm the pairs already use.
4. Floor laid over its lowest steps is in what comes off. No outline tells, so the question says it.

**Weighed:** the numbers' direction on the one plan: only plans that print numbers have it, and two break lines on one stair hide it.

## Consequences

- It leans on the pairing by width and going, fitted on ten seen houses: a wrong pair takes off floor. The question stands each time.
- Seen on one stair only.
