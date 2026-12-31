# The saved branches: what each holds

For Florin, before anything is dropped, and for whoever brings a piece in. All names start with `claude/saved-`. Judged on 30 Dec 2026 against `main` at e42bc364, **by reading only: no test was run on
them**. "Covered" means that the same functions, tests or decision stand in the place named. Nothing here is deleted without Florin's word. A row goes once its piece is on `main` or Florin has dropped it.

## To bring in, in this order

| | Branch | What it brings | State |
|---|---|---|---|
| 2 | w1.424-step2 (with PR 288), w1.437-window-heights | a ceiling cut by its lines, a height for each piece; window and door heights off an elevation | in work, one PR; nothing on the list uses them yet |
| 3 | w1.404-stair-and-void | a landing or hall the AI calls a stair is floor again: 5 to 7% of the floor on five known houses, by the branch's own page | next, W1.462 |
| 4 | w1.446-schedule-sheets | code finds the door and window schedules | unfinished, one known fault |
| 5 | w1.447-outside-doors | one set of outside doors | four files clash with `main` (31 Dec) |
| 6 | w1.421-floors-over, w1.353-storeys-laid | an attic, and any upper floor, laid over the floor below | unfinished |
| 7 | w1.440-wall-heights, then w1.390-heights-chain (W1.378, W1.382, W1.390) | the area of outside walls to where the wall stops; heights assumed or typed reach the inside wall areas | the hardest to join, with 8 and 9: they change the same files |
| 8 | w1.435-outside-openings | the table of openings: outside wall area less its openings, on top of 7. Its height rule is replaced by 7 | scored: no better and no worse than w1.406 |
| 9 | w1.444-one | an outside wall with roof space behind it is a line of its own | no clash with `main` |
| 10 | w1.398-shut-ring | the ring of outside walls closed where walls touch, asked | waits for Florin's yes; one test missing |
| 11 | w1.393-joined, then w1.420-hole-by-stairs, w1.419-roof-lights | one staircase across the floors; the hole beside it; roof lights off the ceiling | clashes; the last two share one finder of boxes |
| 12 | bim-w1.287-folder, with the stricter page reader of bim-w1.291 | the front door: finds the sheets of a job | clashes; two faults open |
| 13 | w1.333-floor-layers | what floors are made of, off the printed words | unfinished |

Beside the order, small or free of the reader's code: **w1.385-measure-history** (every measurement saved, with trend pages; Florin ordered it, no number changes), **bim-w1.304** (fewer questions a floor), **w1.402-door-in-front**,
the last piece of **w1.413-wall-chain** (a curved wall stops at an opening), and `regions-w1.420` (speed, not a saved branch).

## Only parts are worth keeping

| Branch | The part |
|---|---|
| bim-w1.298 | questions put in order by money, without its cut (P340) |
| proto-w1.226b | two checks: an elevation's opening paired with its place on the plan; a height checked against printed numbers |
| w1.368-second-try | one rule and its tests: an old answer on a tag that stands at two places |
| w1.412-sloping-ceiling | hand-worked ceiling cases and the measuring of a sloped piece, for the step after w1.424-step2 |
| w1.420-box-finder | nothing beyond w1.420-hole-by-stairs, which holds the same finder and more |

## Not sure: a look at real readings is needed

| Branch | Why |
|---|---|
| bim-w1.252 | takes one of our own lines out of a room by a rule no other branch has; the joined rooms may mend the same rooms |
| w1.369 | an outside door traced as a thin wall is held as a wall; it closed one ring and rests on two floors |

## Covered, or nothing new in it

| Branch | Covered by |
|---|---|
| bim-w1.276, w1.350-scale-answer | `main` |
| bim-w1.282 | bim-w1.287-folder |
| bim-w1.302 | bim-w1.304 |
| w1.431-joined | `main` (W1.452, 30 Dec) |
| w1.358-named-spaces | `main` says what a total leaves out (W1.461, 30 Dec); its other rule, that a space with a printed name is a room, is the other way to do W1.462 |
| w1.336-void-rooms | `main` (W1.452) |
| w1.363-outside-area, w1.406-openings-off | w1.435-outside-openings |
| w1.438-outside-doors | w1.447-outside-doors |
| bim-w1.254-finder | w1.254-door-finder, the same code; `main` holds the later finder |
| w1.368-first-try | w1.368-second-try |
| w1.387-p740-first, -old | w1.387-p740-merged |
| w1.388-first-build, w1.388-on-main | each other |
| w1.389-first-build, -on-main, -questions-page | `main` (W1.389) |
| w1.414-older-main, -roof-space, -whole-history | w1.444-one |
| w1.420-fast-spaces | `regions-w1.420` |
| w1.428-staircase-count | w1.393-joined |
| w1.355-draft | `main` (W1.355) |
| bim-w1.237, bim-w1.262, docs-w1.261, manager-dec30, pages-w1.348, w1.353-second-brief, w1.355-on-main, w1.424-parking-rows, w1.442-table | no new code; pages or rows only, still to be read once for anything not on `main` |

The rows from bim-w1.254-finder down were sorted by comparing lines of code only: a look is still owed before any of them is dropped.

## The branches without "saved-" in their name

Also not on `main`, looked at on 30 Dec by their file lists and commit words only: **a first guess, nobody has judged them**. Names start with `claude/`.

| Branch | Last change | What it seems to hold | First guess |
|---|---|---|---|
| bim-w1.343 (PR 288) | 30 Dec | the ceiling cut, step 1 | comes in with row 2 above (W1.437) |
| gates-w1.459 (PR 293) | 30 Dec | at most four measuring pieces open | open: Florin merges it |
| regions-w1.420 | 30 Dec | closed spaces found fast | bring in: speed only |
| pages-w1.439 | 30 Dec | ADR 0209: what counts as missing or wrong in a score | bring in, after a look: a page and a decision |
| bim-w1.349 (PR 271), bim-w1.336 | 30 and 29 Dec | where one room stops and the next starts | covered by `main` (W1.452); no file of theirs is missing there |
| bim-w1.340 (PR 272) | 29 Dec | the stair's opening off the floor above | covered by `main` (W1.452); only its decision record is not there, under that number |
| bim-w1.314 | 29 Dec | a door laid at its tag where no door is drawn, always asked (ADR 0138) | not judged; may be in the later door work |
| bim-w1.183 (PR 121) | 19 Dec | the first reader with a given outline (ADR 0103) | not judged; the reader's core, from before the rooms reading |
| bim-reader | 16 Dec | door and window keys on clean sheets; a check on a real sheet | not judged; first reader |
| proto-w1.220 | 22 Dec | the outside-wall prototype: walls, heights and openings of whole houses | not judged; the base of the outside walls' first numbers |
| proto-w1.206c, -w1.209, -w1.210, -w1.213, -w1.215, -w1.217 | 22 Dec | earlier steps of the same prototype | each sits inside proto-w1.220 |
| gates-w4.1-branch-cleanup | 26 Dec | a brief: how to delete a branch safely | not judged; one page |
| mit-licence | 7 Dec | the MIT licence | covered: `main` is under MIT |
| docs-w1.221 | 22 Dec | a review record only | nothing in it |
