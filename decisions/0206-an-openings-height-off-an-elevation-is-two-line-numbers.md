# 0206. An opening's height off an elevation is two line numbers

Date: 2026-12-30. Status: **proposed** (the manager's yes for step 1; the list uses it only after Florin's yes on heights by eye). Brief: [W1.437](../requirements/briefs/W1.437.md).
Design: [heights off an elevation](../architecture/design/heights-off-elevations.md).

## Context

Some houses print no size for a window or an outside door, so their outside walls have no net area. W1.422 let code find the boxes on an elevation and pair them by width: it could not tell which box is the hole. A trial on one house (W1.436) turned it round:
code numbers the lines beside one opening, two blind looks name the head and the foot, code measures. 31 of 34 heights were within 25 mm; the other three were doors measured to the step or the ground, as the brief had asked.

## Decision

1. The look answers with **numbers of lines**, never with a size or a place (principle 3).
2. Two looks that do not see each other. What they do not agree on within 25 mm is asked.
3. A door is measured from **the floor line**, never from a step or the ground. No floor line: the door is asked.
4. **One check for carrying a level:** a floor line may be carried from a section to an elevation when two distances, the ground line to the eaves and one more, agree within 25 mm on both. This is no freedom to mix levels of two drawings.
   With only one distance drawn on both, nothing is carried.
5. A height so read is `assumed`, with a question, also when all checks pass. It never takes the place of a printed size.

## Not chosen

- **Code finds the box alone.** Tried in W1.422; a sill, a lintel or a band is drawn as wide as the hole.
- **The look gives metres.** It cannot, and nothing could check it.
- **One look.** Two looks of one AI share their mistakes, but a slip shows.

## Consequences

- Two looks alike can still be wrong alike: a band taken for the hole. Code has one sign against it, and says how often it spoke.
- A house with no floor line and no section gives its windows only.
