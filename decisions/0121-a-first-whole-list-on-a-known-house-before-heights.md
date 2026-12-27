# 0121. A first whole list, on a house we know, before wall heights

Date: 2026-12-27. Status: points 1 to 3 **accepted** by Florin on 27 Dec 2026 (his yes came through the manager).
**Point 4 is not approved**: it is the manager's, a trial for this one list, and waits for Florin.
Brief: [W1.272](../requirements/briefs/W1.272.md). Design: the page of the list, `architecture/design/quantities.md` (W1.279).

## Context

We have never gone from a job's drawings to a list. [ADR 0116](0116-what-functional-means-and-one-loop-for-every-piece.md) sets another order:
piece by piece, each proved on fresh jobs, and heights before any list. The pieces that read walls, rooms and doors exist. Nobody has seen
what they make together, or what is missing between them.

## Decision

1. **Make the first whole list now**, floors, ceilings, skirting, doors and wall lengths, and take heights after it. This is out of
   ADR 0116's order, once; the rest of that ADR stands.
2. **On F-007**, a two-storey house of the first firm, because its drawings are the furthest along: two saved readings of both floors.
3. **Gaps are asked as they arise.** Florin, 27 Dec 2026: "instead of discuss the gaps at the end, we discuss the gaps as soon as they arrive".
   The list does not wait for an answer: it stands on a named guess, and a run with the answer makes it again.
4. **Not approved by Florin; a trial for this one list; waits for Florin.** What is read by eye on another sheet goes in as "read by eye", with its
   sheet, never as measured. It is an exception to [principle 3](../architecture/ARCHITECTURE.md#principles): code did not find or measure it. If the
   answer is no, those facts come out by a rerun without them, and their lines are questions again.

## What it will show, and what it will not

- It shows whether a small firm gets something it can use: which lines there are, where each comes from, what is asked, what is missing.
- It shows where our pieces do not fit together.
- **It does not show how right we are on a new job.** Our reader was built with this house in view. No score comes from it, and none may be quoted.
- It does not price anything, and has no wall areas: those need heights.

## Consequences

- Heights come next, and the same list then gains wall areas.
- The gaps found are parked (P320 to P324); none is tuned on this house.
