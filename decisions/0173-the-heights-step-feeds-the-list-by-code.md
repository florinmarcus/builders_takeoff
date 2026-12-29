# 0173. The heights step feeds the list by code, by name, and a height by hand wins

Date: 2026-12-29. Status: **decided by the manager** in the brief [W1.376](../requirements/briefs/W1.376.md); Florin can change it.
Design: [from the heights step](../architecture/design/quantities.md#from-the-heights-step).

```mermaid
flowchart LR
    step["heights step:<br/>picked by id, twice;<br/>read by code"] --> name{"one storey and one<br/>room by its name?"}
    name -- no --> ask["a question;<br/>used nowhere"]
    name -- yes --> hand{"given by hand too?"}
    hand -- yes --> both["the one by hand,<br/>and both are said"]
    hand -- no --> list["on the list, with sheet,<br/>page and basis"]
```

## Context

A person copied the step's heights into the house's file, and its storey levels were left behind. Copied, they lost their basis and read "read by eye".

## Decision

1. Code puts the step's file on the list: heights, sloping ceilings, storey levels. No person copies.
2. By name only: the house, the storey, the room. No match, or two: a question, and the height stands on no other room.
3. An open space with two names takes a height only when both names have it.
4. A height given by hand wins. Both are said.
5. These numbers are not "read by eye": the AI picked each by its id, twice, and code read it (principle 3). They keep their basis. [ADR 0131](0131-heights-read-by-eye-on-any-house.md) and its trials are about what a person or the AI reads by eye.
6. A line that rests on them is still never clear: the step missed a mark on known houses, and no fresh house has tried it.

## Consequences

- What the step asks, and the heights it only assumes, do not reach the list yet (P750).
- Two looks that call a ceiling sloping do not name the sheet they saw it on, so the line cannot either (P751).
