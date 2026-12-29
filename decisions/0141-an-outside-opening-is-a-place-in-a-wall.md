# 0141. A window or an outside door is a place in a wall, not a tag or a schedule row

Date: 2026-12-29. Status: **accepted** (the manager, 29 Dec 2026, with the merge of W1.339). Proposed by the developer of W1.318, points 4, 6 and 7 by W1.325.
Briefs: [W1.318](../requirements/briefs/W1.318.md), [W1.325](../requirements/briefs/W1.325.md). Design: [windows and outside doors](../architecture/design/bim-reader-job.md#outside-openings).

## Context

Three earlier tries counted windows and outside doors by their tags or by the rows of the schedule ([numbers](../architecture/results/night-28-dec.md)). An opening with no row, or with no
tag, fell out and nobody was told. One tag read as two, or printed on two floors, was counted twice. The finding was that the schedule is not the count: the plan is.

## Decision

1. An opening is one place in a held outside wall on one storey's plan: a stretch from jamb to jamb. It is counted once, by where it is.
2. Code finds every stretch, the solid ones too, and every printed code of letters and a number. The AI says by id what each is, from closed lists. Code puts them together.
3. The two lists must explain each other. A place with no tag, a tag with no place, two tags at one place: each a question.
4. The schedule gives the size only, by the words beside it. It is sure only when we know every one of those words. One side alone under a word we do not know ("Sill height") is never taken. Two sizes that may both be the hole are none.
5. An opening whose wall is not held is listed and asked about. It is not put in another wall.
6. A strip too thin to be a place is a pier when each part beside it has a tag of its own; else the parts are one opening, and asked about unless a sure printed width fits.
7. A schedule row on none of the plans read is asked about by name, once for the job.

Rejected: counting tags, with or without a schedule row (tried, stopped). The AI pointing at schedule cells (tried, [stopped](../architecture/results/outside-and-openings.md)). A list of tag letters: every firm has its own. A list of the headings that are not the opening's size (sill, head): the next sheet has another.

## Consequences

- A job with no tags and no schedule still gives a count, with drawn widths.
- The count is only as good as the outside walls held. An opening with no tag in a wall not held is not seen.
- One AI call a floor.
