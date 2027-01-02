# The inside face of the outside walls (W1.586)

**Purpose:** how much of the walls to finish a dry lining firm may have to line, on lines of its own, so that no board is bought twice.

> Where am I: [architecture](../ARCHITECTURE.md) → [quantities](quantities.md) → **this page**. Code: `bim/joblist/linings.py`; what it is called and its section: [draft.md](draft.md#which-section). Tests: `tests/test_linings.py`.

"Walls of the room, area to finish" holds both faces of every inside wall, whose boards the standard counts with that wall (NRM 2, 20), and the inside of the outside walls. So the second part has lines of its own, room by room, with a total a floor and one of the house.

```mermaid
flowchart LR
    side["each side of a room,<br/>by its height, less the doors<br/>that come off it"] --> on{"what does it<br/>lie on?"}
    on -- "an outside wall" --> own["inside face of the outside walls:<br/>a line of its own"]
    on -- "an inside wall, a pier" --> rest["said in no line of its own"]
    own --> all["walls of the room:<br/>as before, to the last digit"]
    rest --> all
```

- **Part of a sum, never a second one**: `lines.room_walls` ([wall areas](quantities.md)) adds up the sides once and keeps how much lies on outside walls. The line of the walls to finish says how many of its m2 that is, and the new line says not to add the two. What is not their work, or not of this home, has its linings on its own sheet.
- **Named for what was measured.** Whether it is boarded, plastered wet or left, no sheet that we read says: that is its one doubt of its own (`boarded`). The others are those of that room's walls to finish (`PART_OF`), the windows left in above all.
- The inside face of a wall shared with a neighbour is in it, and that of an outside wall that stands already: in a job that is not all new, "some of it may be there already" stays on it.
- An inside wall is never in it. The line says that an old or solid one that gets boards is to be added.
- It goes with "Inside walls" at the first stop, not with "Wall finishes": who rules out finishes may still board, and keeps it.
- No height, no line. The house's total names each floor that is not in it, and why.
