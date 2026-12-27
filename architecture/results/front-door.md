# Results: the front door

**Nobody has to read this page.** It keeps what the runs found. The rules are on the
[design page](../design/bim-reader-job.md#front-door); what is open is in the [parking lot](../../requirements/parking-lot.md).

## A folder of PDFs in, a plan of every floor out (W1.274, 27 Dec 2026)

Ten practice jobs, 7 to 2,306 pages each. 20 floors of nine of them have settings made by hand; the hand's sheet is one fair choice, not the truth, so
each sheet that differs was looked at by eye. F-013 has no hand settings.

**The finding: the front door reads the folder, but a person still has to choose or confirm the plan of most floors.** In the first run 36 of the 43
floors it put forward carried a question on which plan to use; after mending 29 of 36.

**First run: the only fresh numbers** (nine jobs never seen while building, 18 known floors):

| | Floors of 18 |
|---|---|
| the hand's sheet | 8 (F-002, F-009, F-011, F-012, two each); both of F-009 at a wrong scale, 1:104 and 1:106 for 1:100, and asked about |
| another fair plan of the same floor | 4 (F-005 first, F-008 both, B-002 ground) |
| a wrong plan | 6: an engineer's plan with no rooms (F-005 ground; B-004 basement, ground, fifth), half a floor (B-004 first, fourth); all asked about |
| no plan | 0 |

**The mark "0 wrong plans taken with no question" was not met.** On F-008 the general plans of the first and second floors were lost in
silence (a note of a revision was read as a title) and another sheet was called the only one. By eye that sheet is a fair plan of the same
floor; nobody was told there was a choice. F-007, seen while building, met its own mark: both floors, sheet, box and scale, no hand edit.

**After mending: known jobs, not proof for a new one.** Ten jobs, 20 floors. The six small jobs were run anew; F-005, F-011, F-013 and B-004 with the
AI's saved names.

| | Floors of 20 |
|---|---|
| the hand's sheet, at the right scale | 14 |
| another sheet | 6, all asked about |
| no plan | 0 |

| Floor on another sheet | By eye |
|---|---|
| F-005 ground | fair: the designer's plan of the whole floor, 1:100 for 1:50 |
| F-005 first | fair: the same |
| F-008 ground | fair sheet, the setting out plan; but the box cuts off a store at the foot, 10% of the hand's box, and nothing says so (P335) |
| F-008 first | fair: the setting out plan of the whole floor |
| B-004 basement | wrong: a draft of an earlier issue |
| B-004 fifth | wrong: a draft of an earlier issue |

No wrong plan went without a question on the 20 known floors. On B-004 two more "fifth floors" came out: a fire plan of the same floor, asked about, and
a plant screen, asked about because it has no room names and is less than a third of the largest plan.

| Job | Pages | Questions, first run | Questions, mended | Floors put forward, mended | of these, plan asked about | Seconds, first run |
|---|---|---|---|---|---|---|
| F-002 | 7 | 3 | 3 | 3 | 3 | 90 |
| F-005 | 1,130 | 6 | 7 | 3 | 3 | 1,081 |
| F-007 | 7 | 1 | 1 | 2 | 0 | 16 |
| F-008 | 40 | 3 | 1 | 3 | 3 | 71 |
| F-009 | 8 | 2 | 0 | 3 | 0 | 8 |
| F-011 | 657 | 52 | 9 | 4 | 4 | 796 |
| F-012 | 352 | 1 | 2 | 3 | 3 | 148 |
| F-013 | 756 | 5 | 7 | 3, none measured: no scale can be read | 3 | 1,022 |
| B-002 | 17 | 4 | 6 | 3 | 2 | 15 |
| B-004 | 2,306 | 438 | 11 | 9 | 8 | 4,403 |

One question holds every floor with the same doubt. On B-004 one question covers 157 sheets of several drawings, and up to 76 plans of one floor.

**The reader behind it, F-007 only**: 762 s for both floors; 9 questions on the ground floor and 7 on the first, none with a picture (P333); `build.py` 7
times a floor (P330); a bay left out of 2 rooms, one with no question (P303). It was not run on the other jobs.
**What did not change**: with no scale in the settings, `find.py` writes the same 42 files before and after on three floors.
**Not checked by eye**: the floors with no hand settings on F-005, F-008, F-011, F-012 and B-004 (second, third), and the attic of F-013. On F-013 a structure and
drainage layout went ahead for the ground floor, asked about.
