# 0189. A floor that may stand inside the roof is asked about, once, and no number moves

Date: 2026-12-30. Status: **proposed** (the manager said yes to it as a first step; Florin has not been asked).
Brief: [W1.400](../requirements/briefs/W1.400.md). Design: [walls to the roof space](../architecture/design/quantities.md#roof-space).

## Context

The rooms under a sloping roof often stop at a wall with the roof space behind it. The reading calls such a wall "outside", and the list counts it as outside wall. Counted on 13 known floors that stand above another, 5 of them attics:
of 227 m of outside wall held on the attics about 167 m is such a wall, by one look by eye. No sign on the wall itself parts it from a real outside wall: real ones stand in from the wall below too, some low ones are thicker than the
walls below, and some real ones are drawn as two plain lines.

## Decision

1. The floor is asked about, not the wall. Two signs: a ceiling on it seen or said to slope or step; or the floor is over 1 m smaller than the one below, both along its longest outside wall and across it. Either is enough.
2. One question a floor. No number moves. "No" settles it; "yes" leaves the outside wall lengths of that floor in doubt.
3. Which wall it is, and moving the number, is a step of its own (W1.408): it needs somebody to look at each wall.

## Consequences

- **The second sign and its 1 m were picked after seeing the 13 floors. That is a fit, not a proof.** On them: 5 of 5 attics, and 1 floor of 8 asked for nothing. It wants floors nobody has looked at.
- A floor set back both ways under a flat roof is asked about for nothing. One question is the cost.
- The length is still too long until W1.408. It is no longer silent.
