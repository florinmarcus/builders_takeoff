# What is behind an outside wall: open air, or the roof space (W1.408)

**Status: built (W1.408, W1.414), all its marks met ([result](../results/outside-and-openings.md#result-of-the-roof-space), 30 Dec 2026). Not on a list for a firm before [Florin says yes](#not-approved).** The question it takes over is built: [walls to the roof space](quantities.md#roof-space) (W1.400).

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

**Two looks that agree are no proof.** They are two sessions of one AI, and can be wrong together. So what they agree on is held as `read by eye`, never as measured, and is never clear on the list by itself.

Principle 3: code finds the stretches and measures them, the AI labels by id. It gives no place and no number. No prompt that exists is changed, no wall is read again, and a floor with no sign costs nothing.

## The stretches

- A wall is cut where the room beside it changes, from the sides of the rooms held. So a wall that is a bedroom's end and then a loft's is two stretches. A length beside no room held is a stretch of its own.
- Under 0.3 m: joined to the next one of the same wall, as a corner's return is.
- **One stretch that is part open air and part roof space**, such as a long wall with a dormer in its middle drawn as one wall: "cannot tell", and asked. No label for "both": nobody would know how much.

## What the AI is shown, and asked

The plan in tiles, as [the openings' step](bim-reader-job.md#outside-openings) makes them: once clean, once with each stretch marked and named. The sheet's page is the one HOUSE.json names for that storey. Its words, `behind.v1.md`:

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
| one look only, or none at a part of a wall | | asked |

<a id="where-the-metres-go"></a>
**Where the metres go, every way out.** A stretch we are not sure of stays in the outside wall lengths, in doubt, with its question. None goes silently.

| What happens | Its metres | The question |
|---|---|---|
| the step was not run, or stopped half way (a sheet or a page is not there, an answer refused twice): HOUSE.json names no file | in the outside lengths, as before | the floor's one, `roof_behind` (W1.400) |
| HOUSE.json names a file of looks that is not there | the run stops: no list | none: it says which file |
| the file holds no stretch, or half of one (no place, no words, one look) | in the outside lengths | `wall_behind`, for each: "no look was given to this part" |
| a word we do not know, in one look or both | in the outside lengths | `wall_behind`: "something else than our three words" |
| the two looks differ, one cannot tell, or two saved stretches lie over each other in other words | in the outside lengths | `wall_behind`, with which of these |
| both agree, and a window, the walls below or a room below speaks against it | in the outside lengths | `wall_behind`, with what speaks against it |
| the BIM model refuses what both say | in the outside lengths | `wall_behind`, with the BIM model's words |
| the second reading's wall is longer, or stands elsewhere | what no look covers: in the outside lengths | `wall_behind`: "no look was given to this part" |
| both agree, nothing against it, "open air" | in the outside lengths, read by eye | none; the line is never clear |
| the same, "roof space" | off both lengths, on the line of their own, read by eye | none; the line is never clear |

**How often the floor below helps, counted on the saved readings:** the product lays none of the four F attics on the floor below (1 to 3 corners agree, it needs 4) and says a wrong place on none of them. It lays P-012's floor, by 7 corners. So on the F attics only the window check stands beside the two looks.
On P-012 the check against the walls below caught two looks that were wrong together; on F-009's first floor the room below made 4 needless questions (P1035).

Thickness, the number of lines across and dashed lines are **not** used: on the 13 floors counted each one also speaks against real outside walls.

## In the BIM model

`Backing`: wall, from, to (metres along it), `open air | roof space | not said`, basis, question, source. Added through the validator, last, after the storey is closed (`BimModel.add_backing`). It refuses:

| Rule | Refused |
|---|---|
| `behind-on-outside` | a stretch of a wall that does not shut its floor |
| `behind-in-wall` | one that runs past its wall's ends, or over another stretch |
| `behind-window` | `roof space` where a window is held, and a window where `roof space` is held |
| `behind-not-said` | `not said` with a basis other than `missing`, or a word that was said with the basis `missing` |
| `basis-unanswered` | `not said` with no question held |

A wall with no `Backing` is as today. So every saved BIM model stays valid, and every list without this step stays as it is.

## On the list

| Line | Now | With this step |
|---|---|---|
| Outside wall, along the middle; round the outside | the whole ring | the same less the stretches to roof space. **Those not said stay in it, in doubt** |
| **Wall to the roof space** | none | new: length along the middle. No height of these walls is read yet, so its area stands on the "not measured" page: the rooms' height is not its height |
| Outside door | any door in an outside wall | one in a stretch to roof space is an inside door, with its floor in the doorways |
| Rooms, skirting, room walls, windows | | not changed |

The one question a floor (W1.400) is asked only where this step did not run. Where it ran, each stretch not said is a question of its own, `wall_behind`, placed by the stretch's name in the saved looks: "open air" settles it; "the roof space" is written down and moves no number yet (P1032).
A second reading takes the same looks by place, as it does for windows. A part of a wall that no look covers is asked about too.

**Known limits.** **Two looks that agree are one witness, not two: on all 118 stretches of the marks they said the same word, and once both were wrong (P-012). Only the check against the floor below caught it, and that check runs on none of the four F attics (P1034).** Where every wall of a floor is to the roof space it has no outside wall line, and the "not measured" page says why (W1.444).

<a id="who-reads-the-length"></a>
## Who reads the outside wall's length (W1.444)

Every place in the code that reads it, and what it does with a stretch to the roof space. One test or more a row, in `tests/test_roof_space_readers.py`.

| Who reads it | What it does with the stretch |
|---|---|
| `quantities.centre_line`, `outer_girth`, `outer_wall_areas` | nothing: they are the whole ring's. The outside walls' area is on no list yet; the day it is, the stretch must come off it |
| the list (`lines._walls`) | takes it off both lengths and puts it on the line of its own. The three name every wall |
| "not measured" (`needs.not_measured`) | every wall of a floor to the roof space: "all have the roof space behind them, by eye", not "nothing was found". A ring that does not close keeps its own reason |
| a doubt on a lost outside wall (`doubts.KINDS`) | puts all three lines in doubt: nobody looked behind that wall |
| an answer that says a wall does not count (`answers._looked`) | takes nothing off any of the three: the wall may be on two of them. Written down, and the lines stay in doubt |
| an answer that says a wall is none (`answers.work`) | the floor is found again without it; the looks at the other walls stay |
| how much hangs on a question (`answers._share`) | goes by each line's own metres |
| two readings (`compare.compare`) | a stretch only one of them has: each length is asked about, and the line only the second has is an extra. One answered leaves the others in doubt |
| the draft take-off (`draft.takeoff`, `causes`) | each length once, with the list's number; a question's metres are added up over the three |
| the house's totals | none: walls have no total |

**This changes a floor with no look behind it too.** On a closed floor the length along the middle never lost a wall to an answer, for it is measured round the ring. "Round the outside" did, by the wall's middle length: drawn, 18.4 m went to 13.1 m while the other stayed 17.2 m. Now nothing comes off either.

## Marks and evaluation

Fixed here, before the code. This step alone is run, on saved readings, so the walls are the same before and after.

- **Who has the problem:** 5 of the 13 known floors that stand above another: F-005, F-009, F-011, F-012 (floor 2) and P-012 (floor 1); by one look by eye most of their outside wall is low, and a little of it stands to a loft or beside a stair.
- **Beside what:** on the four F floors, a measured reference that keeps low walls apart from outside walls. It is made blind and held by the tester, who scores b) and c) against it; the builder never sees it. On P-012: a list by eye, made by a session that built none of this and sees no answer of the step.
- a) 0 numbers move on the floors where the step does not run, and 0 but the outside lengths, the new line and the doors where it does.
- b) **Never silent:** no more than 2% of the metres on the 5 floors held as sure and wrong, both ways added up, and on no floor over 1 m of **real outside wall** taken off.
- c) At least 80% of the metres to roof space are held as that. The rest is asked, and counted.
- d) P-012 is the trap: it has real outside walls on most of its sides. All of them stay.
- **Told apart, no mark:** b) for the floors where the laying checks ran, and for those where they did not. That shows whether these checks matter.
- **Decision rule:** b) or d) missed: it is not used, and the question of W1.400 stays. Only c) missed: used, for what it is sure of.
- **Result:** [a) to d) met, both readings](../results/outside-and-openings.md#result-of-the-roof-space): 0.0% sure and wrong, 96% held. By the rule it is used, once Florin has said yes.
- **Known:** all five. **Fresh:** none here; two attics nobody has looked at before it goes to a firm (P1030).

## Tests

`tests/test_roof_space_readers.py` (the table above), `tests/test_bim_behind.py` (the rules and the lengths), `tests/test_joblist_behind.py` (from two looks to the list, every way out, each limit), `tests/test_behind_step.py` (the step, no AI). Drawn cases, invented sizes: a wall with a room and then a loft beside it; a floor set back over a wider one; a wall with a window; two looks that differ; a floor that cannot be laid; a loft door; a ring that does not close; a longer wall in the second reading; a reading with no such file. **Not drawn:** a dormer in a long low wall; only the real floors show what the looks say of one.

<a id="not-approved"></a>
## Not approved yet: the lengths rest on something read by eye

Only heights read by eye are approved for every house ([ADR 0131](../../decisions/0131-heights-read-by-eye-on-any-house.md)); all else is on trial for the F-007 list ([ADR 0121](../../decisions/0121-a-first-whole-list-on-a-known-house-before-heights.md), point 4).
This step moves two lengths on such a reading. So it has run for its marks only, and goes into no firm's list before Florin says yes. With no `behind` in HOUSE.json nothing of it runs.

## Settled by the manager (30 Dec 2026)

- Two looks, not one.
- With stretches taken off, "round the outside" is the sum of the outer faces left, and the line says that it is no closed ring.
- A stair wall with a loft behind it is `roof space`: the same wall, the same lining.

## Code map

| File | What |
|---|---|
| `proto/w1408/behind.py`, `prompts/behind.v1.md` | the pictures and the two looks; `behind.json` a floor, named by HOUSE.json's "behind" |
| `bim/bimmodel/elements.py`, `behind_rules.py`, `bimmodel.py` | `Backing`, its four rules, `add_backing` |
| `bim/bimmodel/quantities.py` | `to_roof_space`: how much of the ring, along the middle and of the outer face |
| `bim/joblist/behind.py` | the stretches; from the file into the BIM model, with the checks |
| `bim/joblist/lines.py`, `held.py`, `places.py` | the lines above; `is_outside`: which doors lead out |
