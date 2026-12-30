# 0185. The straight edge of a hatch is a wall's face where no line is drawn

Date: 2026-12-30. Status: **proposed** (the manager set the rule; Florin has not been asked).
Brief: [W1.394](../requirements/briefs/W1.394.md). Design: [walls with a hatch and no line behind it](../architecture/design/bim-reader-job.md#walls-with-a-hatch-and-no-line-behind-it).

## Context

A traced wall was held only when a line, or an arc, is drawn along each of its faces. In a roof the far side of a wall is often not drawn: the insulation's hatch just stops. On F-012's second floor two such walls were refused, and
the landing beside them was held as no room.

## Decision

A face with no line along it, where the strokes of a hatch all end on one straight line, is measured on that line. A traced lining with such a hatch on one side is that wall, from lining to hatch edge. The thickness is assumed, with one
question for the wall. A room on the side with the drawn line is as sure as any other.

Not taken:
- the AI's own rough face where no line is drawn: the AI would then give a position (principle 3);
- a usual thickness for such a wall: a number nobody drew (principle 4);
- a hatch's edge also where a line is drawn there: the line is the face, and those walls are measured already.

## Consequences

- Only a hatch that starts at the wall's own line, and stops at one depth with no line there, counts: a floor, a roof slope, a bath and a brick wall do not.
- Seen on one house of the saved readings. The least number of strokes is a guess, and says so in the rules register.
- A lining with nothing at all behind it stays not measured (P920).
