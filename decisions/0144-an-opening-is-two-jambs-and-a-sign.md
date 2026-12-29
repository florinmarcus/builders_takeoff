# 0144. An inside opening is two jambs and one sign that the wall is not whole

Date: 2026-12-29. Status: **proposed** (the manager accepts it with the pull request).
Brief: [W1.328](../requirements/briefs/W1.328.md). Design: [an opening between two jambs](../architecture/design/bim-reader-job.md#between-two-jambs).

## Context

Code offered the AI a place for a door only at a usual swing (50 to 200 degrees) or at a clean break in both faces. A door drawn part open, shut, with a straight leaf, sliding or in a pocket got no place, and with no tag nothing was said (P292, P298, P386).
Placing a door at its tag was tried and stopped (W1.314, W1.315): a tag stands beside a door, not in it.

## Decision

1. One rule for every way a door is drawn: two neighbouring jambs in a held inside wall, a door's width apart, and at least one sign that the wall is not whole between them. A face not drawn, a panel that ends there, a leaf at a jamb, or a filled wall that is empty there: each is evidence, none is a must.
2. Code offers the place by id, the AI says what it is, code measures jamb to jamb.
3. A place found by a swing stays as it was. So does a break, but for one less than half as wide as the opening it lies in: it gives way to the wider opening. Otherwise the rule only adds.
4. Rejected:
   - *a finder for each kind of door:* a list of exceptions that grows with every architect;
   - *two jambs with no sign:* every stud and every wall that meets this one would be a place;
   - *a place at a tag:* above.

## Consequences

- More places for the AI to look at: about a quarter more on five known houses, most of which it calls no door.
- Two jambs with nothing drawn between them are still not offered (the rest of P292).
- A door in a wall we do not hold is still missed (P440). That is now the main cause of a miss.
- Outside walls are left alone. The jamb rule is written so that they may use it.
