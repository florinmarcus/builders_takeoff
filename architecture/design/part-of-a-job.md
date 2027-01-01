# Only a part of the job is theirs (W1.543)

**What this page is for:** how a person says that only some floors or rooms are their work, and what the draft then holds. The dry lining firm often prices a part ([ADR 0260](../../decisions/0260-the-list-is-made-twice-for-a-part-of-a-job.md)). **Designed; of it only the sum for a wall is built** (`scope.beside`).

> Where am I: [architecture](../ARCHITECTURE.md) → [the route](bim.md) → [the single run](run.md) → **this page**. Kinds of work are ruled out [at the first stop](run.md#what-each-gate-shows-and-takes) already.

## What a person says, and what follows

```mermaid
flowchart TD
    q["the first stop: is the whole<br/>job yours, or only a part?"] --> w{"which?"}
    w -- "whole, or<br/>not answered" --> all["as ever: nothing<br/>more is asked"]
    w -- "these floors<br/>are not" --> f["not read; 'not your work'<br/>on the first sheet"]
    w -- "some rooms<br/>are not" --> r["the second stop, a floor at<br/>a time: which, by number?"]
    r --> m[("one BIM model of<br/>the whole floor")]
    m --> a["the list, for<br/>their rooms"] --> d["the draft"]
    m --> b["the same list,<br/>for the rest"] --> s["its sheet<br/>'Not your work'"]
```

- **Asked once.** The second stop speaks of rooms only after a yes at the first, and then each room on the picture has its number, as "room 3". An answer names a room by its place.
- **The list is made twice** from one BIM model, by the same code, for their rooms and for the rest. Neither is found by taking one from the other, so that they add up to the whole proves both. A doubt stands where its lines stand; one of the rest is not asked.

| What | Is theirs |
|---|---|
| floor, ceiling and walls of a room | where the room is theirs |
| an inside wall, its metres and m2 | for the stretch where one of their rooms stands on either side. Counted on 22 floors of 10 known houses, such walls of a floor together: the metres beside other rooms only are 9 to 45% for one room, 4 to 32% for two side by side |
| a door, and the floor in its doorway | where one of their rooms is on one of its two sides, so always in such a stretch |
| a stretch or a door with no room held on either side | it stays in, and the line says how much |
| the lengths of the outside walls | not parted: of the whole floor, and the line says so |

- **No wall of the BIM model is cut**: only its metres are told in two.
- **A floor that is not theirs** is not read and asks no AI. It is never called "not measured", and a total of the house says "of your part". The ceiling under it is in doubt, as [under any floor that was not read](run.md#where-the-pieces-do-not-fit-by-themselves).

## Code map

| File | What |
|---|---|
| `bim/joblist/scope.py` | which elements of a floor are of the part, and how much of a wall |
