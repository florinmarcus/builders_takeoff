# 0132. About three big doubts a floor are asked, by money; the rest are marks

Date: 2026-12-28. Status: **accepted** by Florin on 28 Dec 2026. Asked: "Shall the list ask the big doubts first, about 3 a floor, and show the small ones only as marks?"
Florin: "big on money impact? Yes".
Brief: [W4.15](../requirements/briefs/W4.15.md). Design: [biggest money first](../architecture/design/questions.md#biggest-money-first). Not built: W1.298.

```mermaid
flowchart LR
    d[("all open doubts")] --> m["put in order by money,<br/>not by m2 or lines"]
    m -- "the biggest,<br/>about three a floor" --> ask["asked"]
    m -- "the rest" --> mark["a mark on its line"]
    mark -. "the person opens it" .-> ask
```

## Context

[ADR 0124](0124-biggest-money-first.md) put the biggest money first, and said small things are not asked. It did not say how many are, or what becomes of the rest.

## Decision

1. The order and the cut go by money: not by m2, not by how many lines a doubt touches.
2. About three doubts a floor are asked. The rest are shown as marks on their lines, and the person can open them.
3. "I don't know" stays a choice on every question.

## Consequences

- Changes [ADR 0122](0122-no-limit-on-the-number-of-questions.md), point 1, in part: how many are **put** to a person now has a cut. How many a job has is still counted, and none is hidden.
- A mark settles nothing: a number not read stays missing (principle 4).
- We hold no prices, so "money" is the rough big, medium and small of the questions page.
