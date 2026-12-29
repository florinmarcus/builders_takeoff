# 0151. A line on nothing cuts no room, and a curved wall is held as short straight ones

Date: 2026-12-29. Status: **proposed**, by the manager's brief; point 2 is Florin's rule of 29 Dec.
Briefs: [W1.336](../requirements/briefs/W1.336.md), [W1.349](../requirements/briefs/W1.349.md). Design: [open lines](../architecture/design/bim-reader-job.md#open-lines), [curved walls](../architecture/design/bim-reader-job.md#curved-walls).

```mermaid
flowchart LR
    w["26 rooms with a wrong edge,<br/>seen beside the paper"] --> a["10: a line of ours<br/>where nothing is drawn"] --> r1["the line goes,<br/>the room is asked about"]
    w --> b["9: a curved wall,<br/>traced and not held"] --> r2["held as short<br/>straight walls"]
    w --> c["7: other causes"] --> r3["left"]
```

## Context

A blind test found nearly every room, and one in four with the wrong area. The first causes: a room cut in two, or two run together. On the paper two things explain 19 of the 26 rooms.
Until now only a printed area could take a line of ours away, and most sheets print none. The reader measured walls on straight lines only.

## Decision

1. A line of ours that closes no opening in a wall stands on nothing. With no area printed beside it, it does not part a room from a space where nothing is printed, whatever word the AI gave the gap.
2. A space ends at walls. Where the AI says two sides are open to each other and they share over 2 m of the line, it never parts them, whatever is printed on either side: one space, all names, held against the sum of the areas printed in it. With
   one missing, nothing is compared.
3. A line stays, and is asked about, where a wall was seen that is not held or a door is drawn (the manager's rule, 29 Dec: on one known floor a refused wall stood there and three rooms became one).
4. What is joined so is always held as assumed, with one question, also where the sum agrees. The danger is a wall we missed: then two rooms are one, and marked.
5. A traced wall that no straight line gives is measured on two drawn arcs round one centre, and offered as short straight walls, each within 5 mm of its arc. The BIM model holds straight walls only, and none of
   its checks changes.

6. A space with a void in it, by the word or by a crossed box over 1 m2, is never held as sure: it asks whether there is floor there. Rule 1 made a landing whole round its void, wrong and silent.

## Not chosen

- **An area printed for one side keeps the line** (W1.336's first form). It may be printed for a part of an open room; it does not build a wall.
- **No width at all: no gap without a door parts a room.** It is Florin's rule too, but a sliding door is lost where a reading stops the wall at its opening, and three houses have one in a 0.90 m gap (P612). Until then a line of 2 m or less stays.
- **Ask the AI "one room or two?"** Tried twice before and dropped (W1.251, W1.252).
- **Any text, or any door swing, keeps the line.** The texts are door tags and notes, the swing is the room's own entrance: 7 of the 9 mended rooms would be cut again.
- **A list of names or of houses** that decides what joins: each review of W1.251 found a text missing from such a list. Any text without a place keeps the line.
- **A curved wall in the BIM model.** Every check, length and area would need a second form, for two houses of the work set. The straight pieces are under 0.2% off.

## Consequences

- An open plan floor is one room on the list, with all its names; the areas printed for its parts are used as one sum.
- A nameless lobby open to a named room is now part of that room, and asked about.
- A room cut in three by two nibs is whole again, though nothing is printed for it.
- The number of held walls grows by 5 to 15 for each curved wall; their length and area are right, their count is not a count of walls.
