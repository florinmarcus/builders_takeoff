# The saved branches: what each holds

For Florin, before anything is dropped, and for whoever brings a piece in. All names start with `claude/saved-`. Judged on 30 Dec 2026 against `main` at e42bc364, **by reading only: no test was run on
them**. "Covered" means that the same functions, tests or decision stand in the place named. Nothing here is deleted without Florin's word. A row goes once its piece is on `main` or Florin has dropped it.

## To bring in, in this order

| | Branch | What it brings | State |
|---|---|---|---|
| 1 | w1.431-joined | rooms, wall ends, curved walls, a stair taken off the floor it is drawn on | in work, W1.452 |
| 2 | w1.424-step2 (with PR 288), w1.437-window-heights | a ceiling cut by its lines, a height for each piece; window and door heights off an elevation | in work, one PR; nothing on the list uses them yet |
| 3 | w1.404-stair-and-void **or** w1.358-named-spaces | a landing or hall the AI calls a stair is floor again: 5 to 7% of the floor on five known houses, by the branch's own page. Two rules for one fault: one is taken. From 358 also the line that says how many m2 are set aside | that it is said: W1.461, in work. That it is counted: W1.462, by the rule of 404, after the tester's score |
| 4 | w1.446-schedule-sheets | code finds the door and window schedules | unfinished, one known fault |
| 5 | w1.447-outside-doors | one set of outside doors | no clash with `main` |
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
| w1.336-void-rooms | w1.431-joined |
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
