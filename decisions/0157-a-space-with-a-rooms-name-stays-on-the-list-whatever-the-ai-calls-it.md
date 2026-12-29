# 0157. A space with a room's name printed in it stays on the list, whatever the AI calls it

Date: 2026-12-29. Status: **proposed** (the manager's brief W1.358; Florin has not seen it).
Brief: [W1.358](../requirements/briefs/W1.358.md). Design: [a space the AI says has no floor](../architecture/design/quantities.md#named-open).

## Context

The AI gives each space one word. "Stair", "void", "lift" or "shaft" took the whole space off the floor and ceiling lists. On three of nine known houses that space was the first floor landing, with its name printed:
18.7, 23.9 and 27.6 m2. A question stood in the BIM model, for us and not for the estimator, and the floor total did not say it. In a second reading of the same sheet another word can put the space back.

## Decision

1. The sheet's words decide, not the AI's. A space with a room's name printed for it is on the lists. A name that says only stair, lift, void or shaft is no room's.
2. Its area is the outline less the holes held in it. It is a question, always: the stair or the void may still be in it.
3. A space with no name, or with only such a name, stays off, and the totals say how many and how much.

## Consequences

- The floor of such a landing is now too large by its stair, and says so. Before, it was too small by all of the landing, and its total did not say so. Which is nearer is not known until stairs are measured (P430).
- A cupboard under a stair, or a store the AI calls a stair, is listed too.
- It rests on a short list of words (`held.OPEN`, `STILL`, `NEVER`). A word we do not know counts as a room's name: listed, and asked about.
