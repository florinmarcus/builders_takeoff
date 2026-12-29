# 0161. A level is a ceiling's only where words say so

Date: 2026-12-29. Status: **proposed** by the developer of W1.351; the manager accepts it with the merge.
Brief: [W1.351](../requirements/briefs/W1.351.md). Design: [heights](../architecture/design/heights.md#a-ceilings-level). Adds to [0147](0147-ceiling-heights-are-picked-by-id-in-two-blind-looks.md), changes nothing in it.

```mermaid
flowchart LR
    a["a level less a level,<br/>picked as a room's height"] --> w{"words say the upper one<br/>is a ceiling, a soffit or<br/>an underside?"}
    w -- yes --> s["sure"]
    w -- "no word" --> q["assumed, and asked"]
    w -- "another thing" --> r["refused"]
```

## Context

A level less a level passed as a ceiling height unless a word denied it. On one known house 312 pairs passed with an upstand's top or a toe on top (P572). A list of words that deny is never complete.

## Decision

1. **The word has to be there.** A level whose words name no ceiling, soffit or underside of the floor or roof above gives an assumed height and a question that names both levels. Any word beside the ceiling's that we do not know ("roof upstand") does the same.
2. **The same with layers taken off:** the upper level is sure only where words say it is a floor, a slab or a roof they hang from.
3. **Only for a level.** A dimension or a text goes on as it was: many sections print bare dimensions from floor to ceiling ([0147](0147-ceiling-heights-are-picked-by-id-in-two-blind-looks.md), "Not chosen").
4. **Two sheets that print two levels for one storey's floor**, over 25 mm apart, make a question, and no level is handed on for it.

## Consequences

A right height from bare levels ("+2.400") is asked about too. No saved look on the five known houses used one.
