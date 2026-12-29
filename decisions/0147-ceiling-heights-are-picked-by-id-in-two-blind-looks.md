# 0147. Ceiling heights are picked by id, in two blind looks

Date: 2026-12-29. Status: **proposed** by the developer of W1.332; the manager accepts it with the merge.
Brief: [W1.332](../requirements/briefs/W1.332.md). Design: [heights](../architecture/design/heights.md).

```mermaid
flowchart LR
    code["code lists every printed<br/>number that may be a height"] --> ai["the AI, twice, blind:<br/>which id is whose height"]
    ai --> same{"the same?"}
    same -- yes --> sum["code reads the number,<br/>does the sum"]
    same -- no --> ask["a question"]
```

## Context

Wall areas and wall finishes, about 14% of a job's money, wait for ceiling heights. A session read them by hand on known houses
([ADR 0131](0131-heights-read-by-eye-on-any-house.md)): the AI wrote the numbers, a known exception to [principle 3](../architecture/ARCHITECTURE.md#principles).

## Decision

1. **Code lists, the AI points, code does the sum.** The AI answers with ids and closed words. It never writes a number. For heights the exception to principle 3 is no longer needed.
2. **No list of ways to write a height.** Any number of 1.8 to 6.0 m on a section or a ceiling plan is offered; the AI says which one it is. A new firm's wording needs no code.
3. **Two blind looks a storey.** They agree within 10 mm, or it is a question. Two sheets that differ by more than 25 mm: a question, never a choice made in silence.
4. **A sloping or stepped ceiling gets no number**, only the word.
5. **A sum is sure only from a number of that room, or of its storey.** From another room's number it is assumed, with a question that names both. Two looks of one AI are not two independent readers: on one house
   both took another room's height and missed the lower floor. Code says where a number stands, by the room names on the sheet.
6. **Questions go by cause, not by room**: at most three a house.
7. **Handed on in the shape the list takes for heights.** Ceilings and levels go beside it, not in it: ADR 0131 allows those on one house only.

## Not chosen

- **The AI reads the number.** Quicker to build, but a misread digit looks like a right one, and nobody can trace it.
- **Code alone picks, by words such as "FFL to FCL".** Some sections print bare dimensions, and one wording is one firm's habit.
- **Measuring the section where no number is printed.** Allowed by principle 4 if said; not built here (P470).

## Consequences

- Two sessions a storey is the cost.
- A height the sheets print only as a picture is not found: a question.
- The list still prints "read by eye" before these sources (P471).
