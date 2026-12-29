# 0152. The AI says by id which text names a room, and a print too large for its space is not the room's

Date: 2026-12-29. Status: **proposed**, by the manager's brief.
Brief: [W1.337](../requirements/briefs/W1.337.md). Design: [room names, areas and sizes](../architecture/design/bim-reader-job.md#room-names).

```mermaid
flowchart LR
    t["every text on the plan<br/>that is words, with an id"] --> ai["the AI: room, home or storey,<br/>no room name, cannot tell"] --> c["code: joins lines,<br/>ties the areas"]
    c --> r{"can the print be<br/>this space's?"} -- "no" --> q["measured, assumed,<br/>a question"]
```

## Context

Code knew a room's name by a list of words. A short form, a slip of spelling or a word not on the list stayed a question nobody answered (P284). A longer list fits the
sheets we know and no other. And a name was sure when an area stood with it, so the label of a whole home, printed inside one of its rooms, became that room's name and area.

## Decision

1. Code gives every line of words on the plan an id. Shape alone leaves one out: a tag, a level, a measure, a load, a scale, more than six words.
2. A new step, before the first build and once a reading, asks the AI what each names, on the plain drawing. It gives no number and mends no word.
3. The word list says yes to nothing any more. What it reads and the AI denies is a question.
4. A text the AI cannot tell is the name, with a question, of a space that prints no other.
5. A print over twice its space, or one that fits the whole floor and not its space, is not that space's area. Twice, because then more than half of it lies somewhere else: a reason, not a
   number fitted to a sheet. The space stands as measured, assumed, with a question.
6. A print larger than its space by over 5%, up to twice, stays the floor's number, but assumed. Before, it came out as a printed number with no doubt on it.
7. The label of a home or a storey names no room. Its area is checked against the floor's sum.

## Not decided here

The brief's third part, a wall refused because its faces are 11 mm out of even: that check is ADR 0094's D17, so its change is Florin's (P370).

## Consequences

- One more AI call a reading. A reading made before has no answer file, and code reads its names as it did.
- A word glued to its number ("WC1") has the shape of a tag and is not asked about (P520).
