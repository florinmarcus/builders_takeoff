# 0143. The AI names the lines of a stair, and code measures it

Date: 2026-12-29. Status: **proposed**, by the manager's brief. Brief: [W1.326](../requirements/briefs/W1.326.md).
Design: [stairs and their openings](../architecture/design/bim-reader-job.md#stairs).

```mermaid
flowchart LR
    c["code: a place,<br/>its lines with ids"] --> a[/"the AI: a word<br/>for each id, twice"/] --> k["code: checks the words<br/>against the steps, measures"] --> h["the hole offered,<br/>or a question"]
```

## Context

W1.320 found stairs by code alone: 20 of 23 flights, but only 12 of 18 outlines within 10%. The misses were lines taken for the wrong thing: a wall as the last tread, a dashed tread left out, a rail as the side. More rules of the same kind would fit those floors and no others.

## Decision

1. At a place where lines repeat like steps, the AI gives every line one word of a closed set, by id. It gives no size, place or count (principle 3).
2. Two blind looks at each place. They differ: the outline is a question, also where one of them is tidy.
3. That it is a stair and that its outline is right are two words. The first needs a sign on the sheet, not only the AI's word; the second needs no doubt in either look.
4. Only a sure outline over a stair on the storey below is offered as a hole, through `add_hole`. All else is a question with its place (principles 1 and 4).

## Consequences

- Two more AI sessions for each place on a floor.
- What was a wrong hole held as sure is now a question.
- Two looks by the same AI may make the same mistake; the steps are the check that does not depend on it.
- The known floors were used to mend it. Marks on houses not used so far come before a reading calls it (P430).
