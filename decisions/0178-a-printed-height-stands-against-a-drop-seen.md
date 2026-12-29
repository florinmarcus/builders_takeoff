# 0178. A printed room height stands against a drop or slope seen, assumed and asked

Date: 2026-12-29. Status: **proposed** (the manager's ruling, Florin to be told). Brief: [W1.366](../requirements/briefs/W1.366.md). Design:
[wall areas](../architecture/design/quantities.md#wall-areas), [handed on](../architecture/design/heights.md#5-handed-on).

```mermaid
flowchart LR
    r["the look at the rooms:<br/>sloping or stepped"] --> s{"does an answer or a<br/>section say so too?"}
    s -- yes --> slope["it slopes: no lining"]
    s -- no --> h{"both blind looks of the heights<br/>step: one printed height<br/>for this very room?"}
    h -- "no: a sum, one look,<br/>none, or it slopes there" --> slope
    h -- yes --> take["the height stands, the ceiling flat:<br/>both assumed, one question<br/>that says both signs"]
```

## Context

Two steps look at a ceiling. The look at the rooms sees the plan, where a bulkhead over tall units or a curtain pocket is drawn like a step. The heights step reads the printed heights. On five known houses they clash on 6 spaces. In 5
the rooms look said "sloping or stepped", and a blind judge found the printed height right for the main ceiling. Each of those rooms had no wall lining.

## Decision

1. Where both blind looks of the heights step pick one printed number, no sum, for a room that the look at the rooms calls not flat, the height stands. Height and flat ceiling are `assumed`.
2. One question a room says both: the height printed, and the drop or slope seen. The inside walls beside it that go by that height carry it too.
3. Where the heights step says sloping or stepped, or has no sure height, the word stands as before. So does an answer, or a section that draws the slope.
4. A space that an answer made of two (ADR 0142) goes by its parts: flat only where each has that one printed height. A drop joined to a slope, or to another height, is held as seen.
5. No list of bulkheads or pockets is kept.

## Consequences

- A room with a real slope and only its low height printed, which both looks take for the whole room, gets too little wall and ceiling. The question says so.
- The sides of the bulkhead itself are in no area.
- Seen on known houses before the rule was written, so no proof for new ones.
