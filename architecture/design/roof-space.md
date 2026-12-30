# What is behind an outside wall: open air, or the roof space (W1.408)

**Status: designed, not built. The manager reads this page before any code.** The question it takes over is built: [walls to the roof space](quantities.md#roof-space) (W1.400).

**Purpose:** on a floor that may stand inside the roof, say of each stretch of outside wall what is on its other side, so that the list counts as outside wall only what meets open air.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [the list](quantities.md) → **this page**. Why: [ADR 0191](../../decisions/0191-what-is-behind-an-outside-wall-is-a-step-of-its-own.md).

## Two facts, not one

"Outside" says two things of a wall today. They come apart under a roof:

| Fact | Who needs it | Where it is held |
|---|---|---|
| the wall **shuts the floor** | the ring, the floor check, where windows are looked for, laying a floor on the one below | `Wall.external`, as today. **Nothing here changes it** |
| what is **behind** it | the outside wall lengths; inside or outside door | new: a `Backing`, a stretch of a wall |

## The flow

```mermaid
flowchart TD
    held["a saved reading of a floor:<br/>its outside walls and rooms"] --> sign{"may it stand inside the roof?<br/>(the two signs of W1.400)"}
    sign -- no --> none["the step does not run:<br/>nothing changes"]
    sign -- yes --> cut["code: each outside wall in stretches,<br/>one for each room beside it: B1, B2 ..."]
    cut --> a["look 1, by id:<br/>open air, roof space, cannot tell"]
    cut --> b["look 2, a fresh session,<br/>sees nothing of look 1"]
    a --> same{"both say the same,<br/>and no sign speaks<br/>against it?"}
    b --> same
    same -- yes --> hold["BIM model validator:<br/>the stretch is held, by eye"]
    same -- "no, or cannot tell" --> ask["held as not said, with its question.<br/>It STAYS in the outside length"]
    hold --> list["the list"]
    ask --> list
```

Principle 3: code finds the stretches and measures them, the AI labels by id. It gives no place and no number. No prompt that exists is changed, no wall is read again, and a floor with no sign costs nothing.

## The stretches

- A wall is cut where the room beside it changes, from the sides of the rooms held. So a wall that is a bedroom's end and then a loft's is two stretches. A length beside no room held is a stretch of its own.
- Under 0.3 m: joined to the next one of the same wall, as a corner's return is.
- **One stretch that is part open air and part roof space**, such as a long wall with a dormer in its middle drawn as one wall: "cannot tell", and asked. No label for "both": nobody would know how much.

## What the AI is shown, and asked

The plan in tiles, as [the openings' step](bim-reader-job.md#outside-openings) makes them: once clean, once with each stretch marked and named. Its words, `behind.v1.md`:

| Label | What it means there |
|---|---|
| `open air` | weather on the other side, or the next building: a gable end, the front or a cheek of a dormer, a wall set back over a lower roof. Its other side is a finished outside face |
| `roof space` | the slope of the roof comes down behind it: a low wall at the eaves, or a tall one with a loft behind it |
| `cannot tell` | the plan does not show it, or it is part one and part the other |

Tiles drawn right behind a wall say little: they are drawn behind a low wall at the eaves and beside a dormer too. The prompt says so. A look at a section is not in this step (P1031).

## What code checks

| The looks say | Sign against it | Then |
|---|---|---|
| roof space | a window is held or was found in the stretch (a loft has none; a roof light stands in no wall) | asked |
| roof space | the floor below is laid under this one with enough corners, and the stretch stands over an outside wall of it, 0.3 m or less off | asked |
| open air | the same laying, the stretch is 1 m or longer, over 0.5 m in from the wall below with a room under its outer side, and no window is in it | asked |
| either | the floor cannot be laid on the one below (`places.shift_down` gives none) | those two checks do not run, **and the line says so** |

Thickness, the number of lines across and dashed lines are **not** used: on the 13 floors counted each one also speaks against real outside walls.

## In the BIM model

`Backing`: wall, from, to (metres along it), `open air | roof space | not said`, basis, question, source. Added through the validator, last, after the storey is closed. It refuses:

| Rule | Refused |
|---|---|
| `behind-on-outside` | a stretch of a wall that does not shut its floor |
| `behind-in-wall` | one that runs past its wall's ends, or over another stretch |
| `behind-window` | `roof space` where a window is held |
| `behind-not-said` | `not said` with no question |

A wall with no `Backing` is as today. So every saved BIM model stays valid, and every list without this step stays as it is.

## On the list

| Line | Now | With this step |
|---|---|---|
| Outside wall, along the middle; round the outside | the whole ring | the same less the stretches to roof space. **Those not said stay in it, in doubt** |
| **Wall to roof space, lined one side** | none | new: length. Its area only where a height of that wall was read: the rooms' height is not its height |
| Outside door | any door in an outside wall | one in a stretch to roof space is an inside door |
| Rooms, skirting, room walls, windows | | not changed |

The one question a floor (W1.400) is asked only where this step did not run. Where it ran, each stretch not said is a place of that question.

## Marks and evaluation

Fixed here, before the code. This step alone is run, on saved readings, so the walls are the same before and after.

- **Who has the problem:** 5 of the 13 known floors that stand above another: F-005, F-009, F-011, F-012 (floor 2) and P-012 (floor 1); 227 m of outside wall, about 167 m low and about 14 m to a loft or beside a stair, by one look by eye.
- **Beside what:** a list by eye of what is behind each stretch, made by a session that built none of this and sees no answer of the step. It is no truth; where it says "cannot tell", the metres are left out and told.
- a) 0 numbers move on the floors where the step does not run, and 0 but the outside lengths, the new line and the doors where it does.
- b) **Never silent:** no more than 2% of the metres on the 5 floors held as sure and wrong, both ways added up, and on no floor over 1 m of **real outside wall** taken off.
- c) At least 80% of the metres to roof space are held as that. The rest is asked, and counted.
- d) P-012 is the trap: it has real outside walls on most of its sides. All of them stay.
- **Decision rule:** b) or d) missed: it is not used, and the question of W1.400 stays. Only c) missed: used, for what it is sure of.
- **Known:** all five. **Fresh:** none here; two attics nobody has looked at before it goes to a firm (P1030).

## Tests to write first

Drawn cases, invented sizes: a wall with a room and then a loft beside it; a dormer (front, two cheeks) in a long low wall; a gable end; a floor set back over a wider one; a low wall with a window; two looks that differ; a floor that cannot be laid; a loft door; a ring that does not close; a reading with no such file: the list is byte for byte the same.

## What is not settled

1. **The ring's length round the outside** with stretches taken off is no ring any more. I propose the sum of the outer faces left, and that the line says so.
2. **Two looks or one?** Two cost one more call for each attic. One look would move a big number that nothing checks. I propose two.
3. **A stair wall with a loft behind it** (two seen) is `roof space` here: same wall, same lining.

## Code map (planned)

| File | What |
|---|---|
| `proto/w1408/behind.py`, `prompts/behind.v1.md` | the stretches, the two looks, `behind.json` a floor |
| `bim/bimmodel/elements.py`, `rules.py`, `bimmodel.py` | `Backing`, its four rules, `add_backing` |
| `bim/joblist/behind.py` | from the file into the BIM model, with the checks |
| `bim/joblist/lines.py`, `held.py` | the lines above |
