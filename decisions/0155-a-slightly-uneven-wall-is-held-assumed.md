# 0155. A slightly uneven wall is held at its average thickness, as assumed

Date: 2026-12-29. Status: **accepted** (Florin, 29 Dec 2026, passed on by the manager).
Brief: [W1.346](../requirements/briefs/W1.346.md). Design: [a slightly uneven wall](../architecture/design/bim-model.md#a-slightly-uneven-wall).

The question put to Florin, word for word: "Can we keep slightly uneven walls at their average thickness, marked as assumed?" The answer: yes.
**The question names no numbers.** The limits below, 10% and 25 mm, are a guess set by the manager in the brief, before the code and after F-005 was seen. Another limit is a new decision.

## Context

Check 6 refused every wall whose thickness at its two ends differs by more than 5 mm. On F-005 first floor walls in two places, uneven by a few millimetres more, were refused, and one door in them was
lost with them. The first number was a guess, set before any drawing was read. P370 had parked the change: the rule is Florin's.

## Decision

1. 5 mm or less: held, as before.
2. More, up to 10% of the average thickness and never over 25 mm: held at the average, basis `assumed`, with a question.
3. More than that: refused, as before. The angle's 0.5 degrees does not move.
4. The validator decides and raises the question itself, one a storey, naming the walls. The caller cannot ask for it or skip it.
5. The faces stay as measured. Straightened faces would look even when a saved wall is offered to another BIM model, and the doubt would be gone without a word.

## Consequences

- Changes [ADR 0094](0094-route-builds-a-bim-model.md), D17, in part: its check 6 (steady thickness). All else of D17 stands.
- What rests on such a wall is assumed too, so a room that was sure may become a question.
- A wall that really tapers a little is held too. The question is what says so.
