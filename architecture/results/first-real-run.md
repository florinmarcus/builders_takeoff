# Results: the first real run, PDFs to draft (30 Dec 2026)

**Florin: read this after your trial on P-011, not before. It names that house's faults.**

Two houses from public planning drawings, both known to us: P-012 and P-011. The single run (W1.451) at 18ac04b, before it was on `main`. One session ran it and **answered the gates itself, so no minute here is a person's**. No score:
nothing was compared with a measure.

**Both went from the PDFs to a draft. No crash, and no AI step refused.** The machine took 3 to 4 minutes for two floors side by side, and 1 to 1.5 minutes for the third gate.

| | What was found, worst first | Where | What we do |
|---|---|---|---|
| 1 | **Floor lost with nobody asked**: on P-011 a whole stair hall and a whole landing are on no floor or ceiling line. By a guess, not measured, about 10% of the house. The AI had labelled each space "stair", and no word is printed in it | `bim/joblist/held.py`, `bim/run/money.py` | W1.461 |
| 2 | **A right scale shown as wrong**: the picture took a head-height note and a step number for printed sizes. A wrong scale is refused unless the person says "sure" | `proto/w1451/pictures.py` | W1.460 |
| 3 | "Is the ceiling flat?" is asked with the plan alone; the section shows the slope | gate 3 | words in W1.460; the section shown: P1136 |
| 4 | The ten questions are poorly spent: 3 of 10 change no number, and one room is asked about twice in other words | gate 3 | P1137 |
| 5 | A wrong room edge is hard to see at gate 2: every room is one green, with no name on it | gate 2 | P1138 |
| 6 | Long file names print over each other at gate 1, and a plan is too small to read a box off | gate 1 | W1.460, if it is cheap |

Tried too: a floor left out at gate 2; the draft says so. Not tried: an outline called wrong, a whole floor read again at another scale, `--no-answer`, `--read-again`.

## The second run, with the stairs step (30 Dec, `8286a86e`)

The same two houses, fresh and side by side, on `main` with W1.452, W1.460, W1.461, W1.463 and W1.465 in. A session answered the gates again. **No score: nothing was compared with a measure.** The AI was asked afresh and the code had changed too, so no move
below can be laid on one of the two.

Both reached a draft, with no crash, no step refused and no floor lost, in about 10 minutes for the two. The machine took 6.2 and 6.5 minutes a house, the stairs step 29 to 41 seconds a floor of it, with 2 AI answers a floor.

| Floor, m2 net | First run | Second run | Why |
|---|---|---|---|
| P-012 ground | 52.24 | 50.34 | 1.90 of the stair came off the hall |
| P-012 loft | 42.74 | 42.74 | the stair's outline crossed itself: nothing off, and asked |
| P-011 ground | 133.15 | 144.69 | the stair hall, lost silently before, is counted; 1.82 of the stair came off |
| P-011 first | 97.93 | 97.82 | the stair stands in a space that is not counted |

| | What was found, worst first | What we do |
|---|---|---|
| 1 | P-011 first floor: landing, stair and void are one space of 24.36 m2, named "not counted" and on no line. By eye, a rough guess, 12 m2 of it is landing. No answer can put it back | W1.470 |
| 2 | Two of the ten questions on each house ask of one place twice in other words, and the draft printed a yes and a no on one line | W1.471 |
| 3 | The first three of the ten change no number, whatever the answer | W1.471 |
| 4 | No stair question came among the ten: a stair moves little. They stand in the draft only | seen, left so |
| 5 | A stair says 1.82 m2 on its line and 1.83 in its question; "we took it for a stair" of a space that prints "Void"; "Read me first" lists every unused page first | W1.472 |
| 6 | A storage front with folding leaves is an inside door of 2768 mm; two inside doors are 471 and 668 mm wide; a bedroom is cut in two where no wall is drawn | P1195, P1196 |

Not tried: an outline called wrong, another scale, `--no-answer`, `--read-again`.
