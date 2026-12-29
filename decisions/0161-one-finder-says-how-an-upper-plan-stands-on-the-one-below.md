# 0161. One finder says how an upper plan stands on the one below

Date: 2026-12-29. Status: **proposed**, by the manager's brief. Brief: [W1.353](../requirements/briefs/W1.353.md). Design: [the frame of an upper plan](../architecture/design/bim-reader-job.md#storeys-laid).

```mermaid
flowchart LR
    w["walls on walls"] -- "too few" --> l["lines both<br/>plans draw"]
    w -- "one move leads" --> s["the shift"]
    l -- "one move leads" --> s
    w -- "a tie" --> t["the same<br/>staircase"]
    l -- "a tie" --> t
    t -- "fits one" --> s
    t -- "else" --> q["a question"]
```

## Context

Each storey is drawn in its own place on its own sheet. The list laid two storeys over each other by counting corners of outside walls that agree, and needed four. That works only where the outside walls of both storeys are held; a floor in the roof, or a plan whose walls are not read whole, has too few. Without the move a stair opens no hole on a real house, and one staircase on two plans is counted twice.

## Decision

1. One finder in the BIM model's geometry gives the move, from lengths of wall that lie on each other, not corners. The list calls it; there is no second one.
2. Where the walls give under 60%, the long lines both drawings have are scored the same way. A weaker basis of its own, and the answer names the lines.
3. A staircase on both plans only chooses between close moves. It never makes one.
4. Every move, whoever proposes it, must meet one table of conditions, checked in one place. A row not met is a question; so is a turned plan.

## Consequences

- On 15 pairs of ten known houses, 13 are placed and right, none is wrong, 2 are questions. All ten were known; nothing is proved on a new house.
- The first rules placed 4 of 200 pairs of plans that are not of one house. Two rules were added for that, chosen on the same pairs.
- Ten of the 13 rest on lines, not walls. Better walls would move them to the stronger basis.
- The old corner count is gone from the list. A pair it placed by four corners may now be a question: 2 of the 15, given the same walls as drawn. On those walls the old count was sure and 3.4 m out on one pair, and placed 151 of the 200 pairs that are not of one house.
