# Results: what the drawing reader's pages once held of their own runs

**Nobody has to read this page.** It keeps what was found, as written on the day; no rule lives only here. The design is on
[the reader's pages](../design/bim-reader-job.md#the-pages). These four stood there until W1.545; "below" in the last one means the known limits that are still on its page.

<a id="the-scale"></a>
## The scale of a drawing (W1.335)

Design: [its page](../design/reader-scale.md#page-scale).

**Result, 29 Dec 2026** (the brief allows one mend, and the work stopped after it; the manager then allowed mend 2, for the wrong scale only; Florin decides the merge), 255 drawings of 14 jobs, all known now, so it proves nothing on a new house. Scales measured by fresh sub-agents and sealed before the code ran. "Right": within 1.5%.

| Mark | Needed | First try | After mend 1 | After mend 2 |
|---|---|---|---|---|
| (a) floor plans right | 95% | 54 of 59 | 56 of 59, 94.9% | 56 of 59, 94.9%: **missed** |
| (b) sections and elevations right | 85% | 121 of 145 | 123 of 145, 84.8% | 115 of 145, 79.3%: **missed** |
| (c) a wrong scale used | 0 | 11 | 1 | 0: met |
| (d) the 34 firm floor plans keep their scale | all | | 34 | 34: met |
| (e) at most one question a sheet | all | | all | **missed** on 1 of the 16 sheets that ask: two (P504) |

Every drawing not right is asked about. Mend 2 (pasted pictures; a bar proves only its own drawing) took the last wrong scale away, and asks about 8 elevations of one job that were right by luck: they are pasted
pictures too. How the 213 scales used are known: 104 checked, 63 by the bar only, 46 not checked. What is still asked about: P500, P501, P503.

<a id="the-extent"></a>
## The drawing's own extent (W1.374)

Design: [its page](../design/reader-walls.md#drawings-extent).

**Result, 29 Dec 2026**, drawings all known, so it proves no new house: 255 drawings, 0 wrong and none lost; 1,120 boxes moved 5 to 20 mm (the door check left out), 0 wrong where the code before had 3, none lost, 1 more
right. The four boxes of the blind test that were tried read 1:100; two of them were asked about before. **How it came about:** the first version lost two right plans of the 1,120, and let a neighbour's two lengths in on a drawn case. Both were
mended by rules that stood already and name no house. The one who built it knew the four blind boxes.
**On 29 plans of 13 houses**, looked up and scored by another session: 29 have the right scale (27 before), none is lost; P-010's second floor and P-017's ground floor are the two found. Their rooms were read again, the worse of two readings: over the 13 houses the
floor area is 9.8% off gross and -0.6% net (11.6% and -2.4% before), P-010 15.9% and -10.0% (28.2% and -22.3%), P-017 0.3% and +0.3% (it had stopped). A mend on two known houses, no proof on new ones.

<a id="the-level-finders"></a>
## The level finders (W1.230)

Design: [its page](../design/reader-heights.md#level-finders-as-built-w1230).

**Tested on real drawings** (2 elevations and 1 section a job; the count is an AI's, from the page pictures alone,
frozen before the first run; it is not a person's count):

| Job | Printed levels: found of counted | Vertical dimensions: found of counted | False |
|---|---|---|---|
| F-007 | 12 of 12 | 48 of 49 | 0 |
| F-008 | 13 of 13 | 90 of 90 | 0 |
| F-009 (elevations are pictures with nothing printed) | none printed | 7 of 7 | 0 |
| F-012 | none printed | 39 of 48 | 0 |
| **Readable pages** | **25 of 25** | **184 of 194** | **0** |
| F-013 (lettering drawn as outlines, no text items) | 0 of 13 | 0 of 36 | 0 |

- The first run found 0 of 25 levels and 173 of 194 dimensions, with 3 false. Two rounds of fixes followed, each with a
  failing drawn case first, so **these pages were tuned on**.
- **8 other drawings of F-007, F-008 and F-012, first run after the last fix, nothing changed since:** 29 of 37
  levels (78%), 103 of 110 dimensions (94%), 0 false. Of the 8 misses, 1 is a level mark with a word before "Level"
  and the other 7 are head-room marks (1.0, 1.5, 2.0 m above a floor) that the AI counted as levels.

**Against the prototype's heights:** of the 35 heights the AI read in the two W1.206 runs (17 or 18 a run), code finds
the same number printed, to the millimetre, or as a difference of two printed levels, for 14: F-007 2 of 4, F-008 8
of 12, F-009 0 of 6, F-012 4 of 7, F-013 0 of 6. The AI itself called 14 of the 35 scaled, so 14 of its 21 printed ones
are confirmed. The same number on the job's sheets is not proof it is the right wall's height: that is the pick's job, not
built. A difference can match by chance: seen once (a scaled height equal to a difference across two buildings),
not counted.

<a id="tables-the-reader-was-not-made-for"></a>
## Tables the reader was not made for (W1.256, W1.258, W1.259)

Design: [its page](../design/reader-doors.md#unseen-tables).

**Tables the reader was not made for (W1.256).** Three lists of made-up headings and tables, each read with the door's drawn width and without it. They are drawn cases (`UNSEEN` in the test file).

| List | Tables | A sure size where there should be none, at first | Now |
|---|---|---|---|
| 1, written with the reader's rules | 30 | 0 | 0 |
| 2, written when the reader had stopped changing | 16 | 6 | 1, reaches no door |
| 3, written after that repair | 12 | 1, only where the plan draws no leaf | 0 |

- **What list 2 found.** Five had one cause: a title was not held to the rule for headings, so door types, kitchen units, gates, hatches and doors to be removed read as doors. Now a title has the rule too. The sixth is a row for a range of marks: no single tag on a plan is that mark, so its doors get no size.
- **Outcomes** of the 57 drawn cases, since W1.259: right 6, a question on at least one row 42, no rows 9. Right: a count of hinges or row numbers beside the marks, ironmongery or windows below the doors, a wall's thickness beside the size.
  Questions: a count of leaves beside one width; a lining or a handle beside the size (since W1.258); item numbers and odd thicknesses (since W1.259); two heading rows; a column for each leaf; two leaf widths; an active leaf; frame and leaf in one heading; height before width; two sizes or a count in one cell; other units; a size of no said thing. No rows: revisions, types and ironmongery alone; windows and doors with holes only; marks along the top; two tables side by side; floor, room or drawing numbers for marks.

**Five more lists, four after W1.258's changes and one after W1.259's**, each written with the reader standing still, now with pages, and with the hole checked beside the leaf (`UNSEEN_PAGES`). A hidden leaf is a hole held as sure while the row prints a leaf we did not read.

| List | Tables | Sure and wrong, at first | A leaf hidden, at first | Now |
|---|---|---|---|---|
| 4 | 33 | 5 | 3 | 0 |
| 5 | 30 | 1 | 7 | 0 |
| 6 | 20 | 2 | 4 | 0 |
| 7 | 18 | 2 | 3 | 1 wrong: a gate, below |
| 8, after the rule that every cell is accounted for (W1.259) | 36 | 2 | 4 | 2 wrong, 3 hidden: the limits below |

- **What they found.** Another table overleaf or under a line in the same columns; a bare "ID", which may be a row's number; and a leaf's width in a notes, type, room, fire or mark cell, in other units, or run together with its height.
- **List 8 met no number in a row's own cell that passed.** What it found stands outside the row's cells or is no number: a size in a heading (mended: a heading is a cell too), and the limits below.
