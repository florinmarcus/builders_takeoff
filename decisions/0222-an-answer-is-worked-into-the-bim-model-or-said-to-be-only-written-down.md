# 0222. An answer is worked into the BIM model, or the draft says that it is only written down

Date: 2026-12-31. Status: **proposed**, by the manager's brief.
Brief: [W1.474](../requirements/briefs/W1.474.md). Design: [what each answer does](../architecture/design/questions.md#what-each-answer-does). It changes points of [ADR 0142](0142-a-wall-said-to-be-none-is-left-out-and-the-storey-built-again.md) and [ADR 0178](0178-a-printed-height-stands-against-a-drop-seen.md).

```mermaid
flowchart LR
    a["an answer"] --> m["changes the reading,<br/>the BIM model is built again"] --> d["the draft"]
    a --> s["settles its own<br/>question, no other"] --> d
    a --> w["written down:<br/>said on its line"] --> d
```

## Context

In Florin's trial three answers were taken and lost ("they are one space", "all new", "it slopes"), and a yes on a room's size also turned the walls beside it into "By your answer". The draft claimed a person's word it did not have, and lost words it had.

## Decision

1. **An answer settles what its question named.** A yes to a question that a saved reading holds as words, or to a look at the marked plans, leaves the walls it reached in doubt, in words of their own, unless the question is on a short list of those about a wall. So a wording nobody thought of fails on the safe side. In the single run that is a mark on their line, not one of the ten questions.
2. **"They are one space"** takes our line between the two out of the saved reading, and the BIM model is built again, as for a wall that is none.
3. **"It slopes"** gives no ceiling area while nobody has read how steep it is. A flat area in doubt was a guess on the low side that a person had just said is wrong. So also for "no, the ceiling slopes" where a height is printed: **this replaces that part of [ADR 0178](0178-a-printed-height-stands-against-a-drop-seen.md)**, by which that "no" was written down and the lines stayed as they were. The rest of ADR 0178 stands. And for "sloping" in a question written by hand.
4. **An answer the code cannot work in is written down**, its line says so, the number stays in doubt, and the question is no longer open. The draft lists every answer with what became of it. One exception for now: "some of it is there already" marks no line, as which part it is nobody knows; the first sheet says it, and the marks are the second part of W1.478.
5. **Once spaces are one, an answer holds for the whole where every part that was asked has one** (ADR 0142 had it asked again). For "is the ceiling flat?" (`ceiling`) and more names in one space (`open_plan`), every part must have its answer, asked or not; else the whole is asked. A slope said of any part makes the whole slope, with no area.
6. **A doubt on the size of a part goes only where the whole is held against the prints** (its one print, or the sum where every part has one). Else it stays, on the whole and its walls. The same for a wall that is none. Of the walls beside a part, a "no" holds for the whole and stays on those walls even where the size now fits, a "yes" only where every part has one.

## Not taken

- **Two doubts, one on the rooms and one on the walls, from the start** (the architect's proposal): tried on 15 drawn drafts with no answer. One of them got two questions more, and old answers would lose their place. The doubt is split when the yes comes.
- **The flat area for a slope, marked as "at least"**: that is a rule of measuring, and Florin decides those.
- **A window or an outside door taken off or added by an answer**: written down, as before.

## Consequences

- With no answer nothing in a draft changes, cell by cell. The question a person is shown at the third stop has one sentence more, where several places are marked on one floor and an answer changes a room.
- A total of ceilings can go down after an answer. It says which rooms it is without.
- An answer about a room or a ceiling costs one more run of the list.
