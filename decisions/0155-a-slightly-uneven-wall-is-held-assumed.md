# 0155. A slightly uneven wall is held at its average thickness, as assumed

Date: 2026-12-29. Status: **accepted** (Florin, 29 Dec 2026, passed on by the manager).
Brief: [W1.346](../requirements/briefs/W1.346.md). Design: [a slightly uneven wall](../architecture/design/bim-model.md#a-slightly-uneven-wall).

The question put to Florin, word for word: "Can we keep slightly uneven walls at their average thickness, marked as assumed?" The answer: yes.
The message that carried it gave the rule with its numbers: "I'd like us to keep the wall if the difference is small: up to 10% of its thickness, and never more than 25 mm. On a 100 mm wall that's 10 mm; on a
300 mm wall it's 25 mm. We'd use the average thickness, mark it as assumed and ask about it. Anything more uneven is still refused." (Passed on by the manager.)

**Where the numbers come from:** the 10% and the 25 mm were the manager's proposal, a guess with no measured basis, made after F-005 was seen. Florin said yes to the rule with them in it. Another limit is a new
decision.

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
- So is a wall one of whose faces was taken from the wrong line: seen once, 64 mm too thick (P590). Check 6 used to refuse some of those.
