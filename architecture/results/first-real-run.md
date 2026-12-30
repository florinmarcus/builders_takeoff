# Results: the first real run, PDFs to draft (30 Dec 2026)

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
