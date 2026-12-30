# Heights off an elevation, by numbered lines (W1.437)

**Purpose:** the height of a window or an outside door that no sheet prints a size for. **Built: step 1**, the strips, the measuring and the checks, on drawn cases. Nothing calls it.

> Where am I: [architecture](../ARCHITECTURE.md) → [the reader of a job, step 6](bim-reader-job.md#6-openings) → **this page**. Why so: [ADR 0206](../../decisions/0206-an-openings-height-off-an-elevation-is-two-line-numbers.md).

```mermaid
flowchart LR
    need["openings held,<br/>no printed height"] --> place["code: their jambs<br/>laid on the elevation"]
    side["which side it shows,<br/>and the shift: by hand"] --> place
    place --> strip["code: a strip from ground to roof,<br/>without words, its level lines numbered"]
    strip --> l1["look 1"] & l2["look 2"]
    l1 & l2 -- "line numbers" --> check{"code: the checks<br/>below"}
    sec["a section's floor line,<br/>carried with a check"] --> check
    check -- "all hold" --> h["a height: assumed,<br/>with its question"]
    check -- "one fails" --> q["asked, no height"]
```

## Runtime flow

1. **The place.** `Side` holds the way the wall faces. Left and right follow from it, as seen from outside, so a mirror is never guessed. Each opening's jambs on the plan give a left and a right place on the drawing. A wall at an angle comes out narrower, as it is drawn.
2. **The strips** (`strips`). Openings that stand over each other with both jambs within 0.12 m share one strip, from the ground up; another opening has its own.
3. **The lines** (`level_lines`). The drawing is taken as a picture, a drawing in lines too, with the printed words left out. A level line is a row where the middle of the strip changes from dark to light or back. They are numbered from the top.
4. **The looks.** Each names, for each opening whose two sides stand at the ticks, from the bottom up: its head and its foot as line numbers, whether it is a door, whether a part is hidden, whether it is arched.
5. **The checks** (`settle`). A height comes out only when all hold.

<a id="ring"></a>
## The sign of the hole

A frame's two sides run the whole way from its head to its foot. A sill or a lintel does not end where they end. So code looks for one upright on each side that runs from the named head to the named foot (`ring`). One gap of up to 0.35 m is let through, for a tag printed over the frame.
Several may stand there: a moulding, a dormer's cheek. The frame is a pair whose width is within 0.2 m of the plan's opening; of several, the one nearest its place. No such pair: the opening is asked. So it is where two frames overlap side by side and have another head or foot, by more than 25 mm. An outline inside another is one opening: a frame and the band round it.

**What it cannot see:** a band round the hole closes with uprights of its own, and so does a lintel drawn just as wide as the frame.

<a id="floor-line"></a>
## Where a door's foot is

The wall in the list starts at the floor line, so a door's height does too. The line is one printed or picked on that elevation, or carried from a section (`carried`): the ground line to the eaves, and one more distance, agree within 25 mm on both
drawings. With no floor line a door is asked, and so is an opening on the lowest storey whose foot is less than 0.3 m over the ground. An opening whose foot lies under the floor line is measured from the floor line.

## What can go wrong in silence

Each row has a test in `tests/test_bim_opening_heights.py`, but the wall that no elevation shows: whoever calls this must list it.

| What | What catches it | Then |
|---|---|---|
| the wrong side of the house, or the shift one window off | a strip in which neither look finds an opening, and the frames found, two at least, would fit the plan's openings in another place too (`_only_here`); an arch with no frame seen does not count | the whole side is asked; where they fit here only, just the one not found |
| a mirror | left and right come from the way the wall faces | cannot be given |
| a neighbour stands in the strip | the frame's sides within 0.2 m of the ticks | asked |
| one frame taken for two openings | a frame is used once | both asked |
| two storeys in one column | as many openings as the plans have there, from the bottom up; between its own floor and the next, where these are known | asked |
| a foot or a head behind a roof or a wall | the look says so; the ring does not close | asked |
| a door measured to a step or the ground | [the floor line](#floor-line) | from the floor, or asked |
| a door the plan's symbol calls a window, its foot behind a coping or a rail | a look that says door makes it one: its foot must stand by the floor line | asked |
| an arched head | the look says so | given to the crown, as arched, with a question of its own |
| a sill or a lintel taken for the hole | [the ring](#ring), where it is not as wide as the frame | asked |
| a band taken for the hole by both looks | **nothing** | told as the main risk |
| a wall no elevation shows | it has no strip | listed by name |
| an opening behind another wing | a wall of its storey over 0.5 m nearer, from the plan (`covered`) | no strip, listed by name |
| a room with a floor level of its own: a garage, a sunk room | whoever calls gives its floor line (`own`); **left out, code cannot tell**: within 0.3 m the height is wrong by the difference | its own floor line |
| a wall at an angle | the ticks stand as near as it is drawn | given |
| an old elevation | the numbers of openings differ | asked |
| a printed size there too | `beside`: over 25 mm apart | the printed one stays, and a question |

## Rules and tolerances

| Rule | Limit | Why |
|---|---|---|
| two looks agree | 25 mm at head and at foot | the mark itself |
| a frame stands at its ticks | 0.2 m a side | on one house the frame seen is up to 0.1 m narrower a side than the plan's jambs, and up to 90 mm off its place |
| the frame among several uprights | its width within 0.2 m of the plan's | the same 0.1 m a side; on two houses 7 frames had a moulding or a cheek outside them |
| one strip for two openings | 0.12 m a side | windows over each other are not drawn quite alike |
| a level carried | two distances, 25 mm each | [ADR 0206](../../decisions/0206-an-openings-height-off-an-elevation-is-two-line-numbers.md) |
| a door's foot by the floor line | not over 0.1 m above it, nor 0.3 m under it | further off it is another line, or another floor |
| a height that can be | 0.3 to 4.5 m | outside it: asked |

<a id="which-side"></a>
## Which side it shows, and the shift, by code

```mermaid
flowchart LR
    pic["the elevation,<br/>as a picture"] --> fr["frames: two uprights with<br/>one head and one foot,<br/>0.3 m high or more"]
    plan["each side of the house:<br/>its openings, by storey"] --> slide["each side slid along<br/>the drawing, and its mirror"]
    fr --> slide --> fit{"places where<br/>it fits"}
    fit -- "one side, one place" --> ok["the side and its shift"]
    fit -- "none, two, or a mirror" --> ask["asked: the whole drawing"]
```

- **A side fits in a place** (`where`) when three of its openings at least, and two in three of them, have a frame there: as wide within 0.2 m, both sides within 0.2 m of the plan's jambs. The storeys' frames stand over each other in the plan's order.
- **The shift** is the middle of what the matched frames say. Places less than 0.4 m apart are one.
- **A side with fewer than three openings** is never found this way, and a front that is its own mirror image is asked.
- **Where it stands: built (`opening_side.py`), used by nothing, and not good enough.** On the 12 elevations of three known houses, the side known by hand, the true side and place is among the fits on 11 and the only fit on 2. The 12th shows two openings. So nearly every drawing would be asked.
- **Why:** a drawing gives 26 to 4,700 frames, since panes, bricks and panels count too, and a side of 3 to 7 openings fits some of them by chance. A near-even front fits its mirror as well.

<a id="given-by-hand"></a>
## What was given by hand in the proof, and what code can give today

The step may not rest on a number given by hand: what code cannot find is asked.

| Input | Can code give it today? | From where | Until then |
|---|---|---|---|
| the scale | **yes** | [step 2](bim-reader-job.md), the scale check | - |
| an opening's jambs, width, storey | **yes** | the outside openings held; the width often comes from the printed schedule | - |
| door or window | **yes** | the tag or the symbol, and either look's word | - |
| an opening behind another wing | **yes** | `covered`, from the walls held | - |
| the drawing's box on its sheet | **mostly** | `extent.py`; seen: it took a neighbour in on two sheets | such a drawing is asked |
| the printed words, to leave out | **on a sheet with text; not** inside a pasted picture | the sheet's text items | a picture that shows a size is not looked at |
| a storey's floor line on the elevation | **where the level is printed there**: F-011, not F-005 or F-009 | the level finders give the line; which one is the floor's, two looks by id | doors asked |
| the same, carried from a section | **the check, yes** (`carried`); **not** which lines are ground, eaves and ridge | those three lines on both drawings: to be named by id | doors asked |
| a floor level of its own, for a garage or a sunk room | **no**: the heights step holds one level a storey | - | that room's doors asked, once code knows of the room |
| the ground line | **no** | the lowest long line; a sloping ground has no single one | openings low on the wall asked |
| which side of the house the elevation shows | **no** | step 2 below | the whole drawing asked |
| the shift along the wall | **no** | from the frames, once the side is known: `_only_here` already tells whether they fit one place only | the whole drawing asked |
| how two storeys' plans lie over each other | **yes, not joined up here yet** | `shift_down` in `bim/joblist/places.py`, from the corners of the outside walls | on F-005 the two floors lie up to 0.5 m apart, most likely because each has its own place on its own sheet; where it finds none, asked |

So the step cannot run without a person yet: the side and the shift come first.

## Next steps, designed, not built

- **The sheet's printed name of an elevation** as a second witness on the side: it helps, it never decides alone.
- **The list**, after Florin's yes on heights by eye.

## Code map

| Where | What |
|---|---|
| `bim/reader/job/opening_lines.py` | level lines and the ring, from pixels |
| `bim/reader/job/opening_side.py` | which side it shows and the shift; used by nothing yet |
| `bim/reader/job/opening_heights.py` | places, strips, the checks, the carried level; plain numbers |
| `tests/test_bim_opening_heights.py` | the drawn cases |
