# 0249. One rule for a wall a little out of true

Date: 2027-01-01. Status: **accepted** (Florin, 1 Jan 2027, 00:34 UTC, in the architect's chat, passed on by the manager).
Brief: [W1.520](../requirements/briefs/W1.520.md). Design: [a slightly uneven wall](../architecture/design/bim-model.md#a-slightly-uneven-wall).

Florin was asked about two things at once: joining outside walls (#330), and the 10% rule (#498), one or both. The answer, word for word: "Both".

```mermaid
flowchart LR
    o["before: 10%, and 25 mm at most,<br/>and 0.5 degrees at most"] --> l["real walls refused by a hair,<br/>their rooms gone"]
    n["now: 10% of the average,<br/>nothing else"] --> h["held, assumed, asked"]
```

## Context

Check 6 refused a real outside wall of P-022, uneven by 25.09 mm where 25 was the most, and five rooms, about 80 m2, were open. On P-030 a piece 0.27 m long, about 4 mm out, was refused for its angle, 0.93 degrees, and 36.0 m2 were gone.
The three numbers did not fit together: 5 mm passed on a long wall, and 4 mm did not on a short one.

## Decision

1. **One number: the thickness at the wall's two ends differs by at most 10% of the average. No cap for thick walls.** The angle is not asked.
2. 5 mm or less is steady, as before. More is held at the average, `assumed`, with the one question a storey, as [ADR 0155](0155-a-slightly-uneven-wall-is-held-assumed.md) says.
3. The thickness keeps its sign: faces that cross are refused. Before, only the angle refused them.

It changes ADR 0155 in part: its 25 mm, and the 0.5 degrees that it left alone. All else there stands.

## Why 10%, and nothing beside it

The count on 247 saved readings of a floor ([#498](https://github.com/florinmarcus/builders_takeoff/issues/498), by the runner, no AI): 25 walls were refused. The one rule lets in only real walls; both lost spaces come back; no floor that was played got worse. What is over 10% stays refused: two true wedges, an inside wall at 10.1 to 10.4%, and thin lines that may be no wall.

## Not chosen

- **The cap alone off**: P-030 stays lost.
- **The cap off, and no angle asked up to 5 mm**: two real bay fronts of P-014, 4.7% out, stay refused, and there are still two rules that do not fit together.

## Consequences

- A wall 1 m thick may be 100 mm out. It is held as assumed and asked, never silent.
- Two lines of two different walls that hardly lean, far apart, pass where the angle stopped them. None was met in the count.
- What rests on such a wall is assumed too, so a room that was sure may become a question.
- The words of a refusal name the thickness where they named the angle, so the AI reads other words of such a wall at its second look.
