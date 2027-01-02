# Our jobs, and how right we are on each kind (W1.542)

**Purpose:** one page that says how many jobs we have, how many of them we may use, how many drawings they hold, and how right the tool was on each
kind of job. Ids, kinds, counts and shares: no name, no address, no drawing.

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](../design/evals.md#which-jobs-may-we-tune-on) → **this page**. Kept by the product owner, on the day of every
> new score. Which job is shut is ruled by `SHUT` in `evals/keep.py`, not here.

## The big picture, 2 Jan 2027

**Net** says which way we lean: plus is too much. **Gross** is all that is off, too much and too little added up. Look at gross: a net near 0 can be two faults that cancel.
**With no word** is the part of the gross that the draft did not warn of.

**Floor area of the rooms**

| Set | Did it run? | Where it ran: net, gross | With no word | All, what did not run counted as missed: net, gross | Since then |
|---|---|---|---|---|---|
| **Blind test 1**, 29 Dec 2026, eight new houses | 4 of 8 houses | -4%, 10% | not known | -42%, 46% | all eight run; they are in the row of known houses |
| **Blind test 2**, 31 Dec 2026, eight new houses | 6 of 8 houses | +2.5%, 3.1% | 0.1% | -13.6%, 18.3% | all eight run, 1 Jan 2027; of the two that had failed P-020 is at gross 9% and 11%, P-022 at 23% to 34% |
| **Blind set 3**, 1 Jan 2027, five harder jobs: refurbishment, flats, fit-out, extension; reading 1 | 5 of 14 floors, 9% of the m2 | -9%, 47% | **7%** | -92%, 95% | the floors that fell are not read again yet |
| The same, reading 2, not the same five floors | 5 of 14 floors, 28% of the m2 | 0%, 31% | **6%** | -72%, 81% | the same |
| B-002, refurbishment of the second firm, partly known; reading 1, reading 2 | 6 of 6 floors, twice | -4%, 9%; -10%, 17% | 1%; 2% | the same | both readings played again on version 5b797fbe, 1 Jan 2027: the same. Read afresh on 2 Jan, next row |
| **B-002 read afresh**, 2 Jan 2027, version 48fc199d; the tool alone; reading 1, reading 2 | all three plans, twice | -1%, 6%; -2%, 10% | 2%; 0% | the same | |
| The same, with an AI's answers off the drawings | all three plans, twice | +2%, 3%; +3%, 6% | 2%; 0% | the same | |
| **F-007 read afresh**, 2 Jan 2027, version 48fc199d; the tool alone; reading 1, reading 2. Known: the reader was built on it | 2 of 2 floors, twice | +6%, 6%; +6%, 6% | 0%; 0% | the same | |
| The same, with an AI's answers to the questions as they stand | **1 of 4 floors over both readings**: "outline wrong" drops the floor, and the question does not say so | not told apart | 0%; 0% | -45%, 50%; -100%, 100% | being mended (W1.593); by somebody who knew what the answer does: +6%, 6%, twice |
| **Known houses, before and after the rule of refusal** (#597), 21, one reading each, 2 Jan 2027 | after it three bad floors and one good one are refused: 7% of the true floor is in no number | before +1.4%, 5.3%; after +2.6%, 4.4% | 0.2%; 0.1% | not worked out | |
| Known new houses, public, 14 | all | +2.0%, 3.5% | 0.1% | the same | version 5b81f681, 31 Dec 2026 |
| Known new houses, first firm, 5 | all | +3.1%, 3.7% | not told there | the same | an older version, 31 Dec 2026 |

**With no word in blind set 3:** most of it is one cause on P-046. The cause is told when part 1 of ticket 339 is done.

**Walls and doors, where it ran:** net, gross; then with no word, where it is told. Neither blind test 1 nor 2 was scored for them.

| Set | Outside walls, m | Inside walls, m | Inside doors, number |
|---|---|---|---|
| Blind set 3, reading 1 | +9%, 83%; **37%** | +4%, 8%; 2% | +2 and 2 wrong, of 61; 2 |
| Blind set 3, reading 2 | +2%, 61%; **22%** | +4%, 8%; 3% | +1 and 1 wrong, of 55; 1 |
| B-002, 1 Jan, reading 1 | +1%, 11%; 2% | +23%, 27%; 9%; without what lies past the edge of the job +7%, 11% | +9 and 9 wrong, of 41; 9. 8 lie past the edge |
| B-002, 1 Jan, reading 2 | +1%, 11%; 2% | +21%, 26%; 6%; without what lies past the edge of the job +5%, 10% | +8 and 8 wrong, of 41; 8. All lie past the edge |
| B-002, 2 Jan, version 48fc199d, reading 1 | net not told, 11% | net not told, 21%; without what lies past the edge of the job 5% | 8 wrong, of 43 |
| B-002, 2 Jan, version 48fc199d, reading 2 | net not told, 11% | net not told, 20%; without what lies past the edge of the job 5% | 9 wrong, of 43 |
| F-007, 2 Jan, version 48fc199d, the tool alone, reading 1 | -1%, gross not told | net not told, 5% | 1 wrong, of 25 |
| F-007, 2 Jan, version 48fc199d, the tool alone, reading 2 | -2%, gross not told | net not told, 2% | 1 wrong, of 25 |
| Known new houses, first firm | +2.1%, 4.2%; 0.6% | -2.4%, 3.1%, 27 Dec 2026, the five new houses and F-008, flats with a workshop | not scored by net and gross |

**Nothing is right yet where walls are asked in m2:** on B-002 the walls of the rooms, 394.7 m2 where a sheet prints a height, are at gross 45% and 39%, with heights given by an AI. The cause is being looked for (2 Jan 2027). New inside walls, told apart by the person's answers: 31.2 m, gross 2% and 18%. We count no windows.

**What it says:** on new houses we got better from test to test. On altered buildings and flats most floors do not run yet, mostly by faults of our own program. In blind set 3 inside walls hold best; on B-002 the outside walls do, as the draft lists inside walls past the edge of the job. Blind set 3 is a harder
kind of job than tests 1 and 2, so the three rows are no one line of progress. In it, inside walls are without P-049 and the mezzanine of P-046, doors without P-049: not measured.

```mermaid
flowchart LR
    all["62 jobs"] --> may["39 we may open"]
    all --> shut["16 locked<br/>for a test"]
    all --> none["7 never used"]
    may --> run["25 run, and can<br/>be played again"]
    may --> wait["14 not in that set"]
```

Counted on 2 Jan 2027. B-001 and B-003 are in use since that day, by Florin's word ([ADR 0279](../../decisions/0279-b-001-and-b-003-are-measured-and-run-now-then-open.md)); each opens to everybody when its first score is sealed. Nine more, P-050 to P-058, are stored and locked, and stand in no count here until they are handed over.

## How many jobs

| From | All | May be opened | Locked for a test | Never used |
|---|---|---|---|---|
| First firm, whole buildings (F) | 11 | 8 | 3 | 0 |
| Second firm, dry lining (B) | 4 | 4 | 0 | 0 |
| Public, first batch (P-001 to P-029) | 27 | 17 | 3 | 7 |
| Public, second batch (P-030 to P-049) | 20 | 10 | 10 | 0 |
| **All** | **62** | **39** | **16** | **7** |

- Nothing is stored under P-016 and P-018. The seven never used are P-002, P-004 to P-008 and P-013: stored, and nobody here knows why they were left.
- **Two blind tests so far**, eight new houses each: [the first](blind-test.md), [the second](blind-test-2.md). A house is blind once; then it is known.
- **The 25 that can be played again:** P-003, P-009 to P-012, P-014, P-015, P-017, P-019 to P-026; F-005, F-007, F-009, F-011, F-012; P-030, P-036, P-039, P-040.
- **Measured and waiting for its first run:** P-034. Tried on 1 Jan 2027, not yet in the set that can be played again: P-031, P-032, P-046, P-049, B-002, and P-038, which did not run.

## By kind of job

| Kind | May be opened | Locked | Run, and can be played again |
|---|---|---|---|
| New house | 22: F-005, F-007, F-009, F-011, F-012, P-001, and the 16 P houses up to P-026 in the list above | 3: P-027 to P-029 | 21 |
| Refurbishment or conversion | 6: P-031, P-032, P-036, P-040, B-001, B-002 | 4 | 2 |
| Extension | 4: P-030, P-034, P-038, and F-002, whose outside walls are an extension's | 2 | 1 |
| Fit-out | 3: P-039, P-049, B-003 | 2 | 1 |
| Flats | 3: F-008 (with a workshop), P-046, B-004 (with offices) | 2 | 0 |
| Kind not on our pages | 1: F-013 | 3: F-003, F-006, F-010 | 0 |
| **All** | **39** | **16** | **25** |

B-002 is a refurbishment and a fit-out, and stands once. Whoever stored the first P batch left no list of kinds; our own pages call them new houses.

## How many drawings

Pages and files are not the same thing, so they are never added up.

| From | What was counted | Count |
|---|---|---|
| F, the eight we may open | drawing pages, copies left out ([survey](../design/drawing-survey.md)) | 436: F-002 5, F-005 219, F-007 7, F-008 38, F-009 8, F-011 82, F-012 14, F-013 63 |
| F, the three locked | not counted, locked | not known |
| B, all four | drawing pages, older revisions too ([split](../design/second-firm-split.md)) | 2,305: B-001 19, B-002 12, B-003 334, B-004 1,940 |
| P, first batch | PDF files, forms and statements too | 318: 220 may be opened, 28 locked, 70 never used |
| P, second batch | PDF files, forms and statements too | 220: 151 may be opened, 69 locked |

Beside the PDFs: CAD drawings (DWG) for B-003 (18) and B-004 (279), and a BIM model for B-004. We know of none for any other job.

## How right we are, by kind

Floor area of the rooms, against our own measure. **Net** says which way we lean: plus is too much. **Gross** is all that is off, too much and too little added up. **With no word** is the
part of it that the draft did not warn of.

| Kind | Jobs scored | Net | Gross | With no word | Which run |
|---|---|---|---|---|---|
| New house, known to us, public (P) | 14 of 16 | +2.0% | 3.5% | 1.64 m2 of 2,446 | 31 Dec 2026, version 5b81f681, first reading |
| New house, known to us, first firm (F) | 5: F-005, F-007, F-009, F-011, F-012 | +3.1% | 3.7% | not told there | from saved readings, 31 Dec 2026, [an older version](blind-test-2.md); not scored on today's |
| New house, never seen before, all 8 | 8 | -13.6% | 18.3% | 1.7 m2 of 1,468 | the second blind test, 31 Dec 2026, the worse of two readings; the two houses that did not run count as missed |
| The same, where it ran | 6 | +2.5% | 3.1% | 1.7 m2 of 1,237.7 | the same |
| Refurbishment | P-036 | +3.7% | 6.1% | 0 | 1 Jan 2027, version 26eacdf9 |
| Refurbishment | P-040 | +2.8% | 2.9% | 0 | the same |
| Extension | P-030 | -31.4% | 42.7% | 0 | the same; its lost room came back later that day |
| Fit-out | P-039 | -6.5% | 12.2% | 2.25 m2 | the same |
| Refurbishment, never seen before | P-031, one floor of two | -82% | 88% | 0 | 1 Jan 2027, version 3bf17167, two readings, first and second; here only the first ran |
| A flat in a block, never seen before | P-032 | -5%, -4% | 9%, 9% | 0, 0 | the same |
| Flats, never seen before | P-046 | -3%, -4% | 53%, 56% | 1%, 1% | the same; the job's own rooms. In the big picture it stands on another base, the whole floor |
| Fit-out, never seen before | P-049, one floor of six | 0% | 26% | 5% | the same; only the second reading ran |
| Extension, never seen before | P-038 | not run | not run | | the same: its lettering is drawn as lines |
| Refurbishment of the second firm, parts of it known | B-002 | -4%, -10% | 9%, 17% | 1%, 2% | the same. What the draft lists past the edge of the job counts as wrong, as somebody would price it |
| The same, read afresh, the tool alone | B-002 | -1%, -2% | 6%, 10% | 2%, 0% | 2 Jan 2027, version 48fc199d, two readings |

**A blind set is told in two parts, always together** (Florin, 1 Jan 2027, on ticket 482): did it run, and how right is it where it ran. The verdict of the second test does not change by it: "not decided", on
all eight houses. Part 2 alone is no proof, as it leaves out the houses that failed.

| Blind set | 1. Did it run? | 2. How right where it ran |
|---|---|---|
| Second blind test | 6 of 8 houses. P-020 and P-022 did not, no scale was taken: 230.3 m2 of 1,468.0 | net +2.5%, gross 3.1%; all eight, the two counted as missed: net -13.6%, gross 18.3% |
| The four of 1 Jan 2027 (P-030, P-036, P-039, P-040) | 4 of 4, no floor stopped | their four rows above |
| The five unseen of 1 Jan 2027 (P-031, P-032, P-038, P-046, P-049) | **5 of 14 floors in each reading: 9% and 28% of the m2.** Most fell by faults of our own program | their rows above; by job on ticket 482, in shares |

**The 21 known new houses are 16 public ones and five of the first firm. Two of the 16, P-020 and P-022, are not in the row of 14, and it looks better without them.** Both readings, version 5b81f681:

| House | Net | Gross | With no word |
|---|---|---|---|
| P-020, one floor | +5.2%, +9.4% | 9.2%, 11.4% | 0, 0 |
| P-022 | **-52.0%**, -11.2% | **63.9%**, 23.8% | **53.05 m2**, 0 |
| P-022, read three times anew after its mend, version 3bf17167 | -21%, -7%, -6% | 34%, 23%, 24% | 1.1 m2 each |

It ran each time on both floors (ticket 560).

| Other than rooms | Net | Gross | With no word | Jobs |
|---|---|---|---|---|
| Outside walls, metres | +2.1% | 4.2% | 4.6 m of 712 | F-005, F-007, F-009, F-011, F-012, first reading, 1 Jan 2027. Worked out from 22.1 m too many and 7.5 m missing |
| Inside walls, metres | -2.4% | 3.1% | not known | F-005, F-007, F-008, F-009, F-011, F-012, two floors each, first reading, 27 Dec 2026, **not scored since**. Added up floor by floor, so what cancels out inside a floor is hidden. [The table](inside.md#result-of-the-walls) |
| Inside walls, metres, jobs never seen before | P-031 0%; P-032 +1%, 0%; P-046 +5%, +5% | P-031 3%; P-032 9%, 7%; P-046 8%, 9% | P-031 0%; P-032 6%, 3%; P-046 2%, 2% | 1 Jan 2027, version 3bf17167, the floors that ran |
| Inside walls, metres, B-002 | +23%, +21% | 27%, 26% | 9%, 6% | the same; without what lies past the edge of the job: net +7%, +5%, gross 11%, 10%, with no word 6%, 3% |
| Outside walls, metres, jobs never seen before | P-031 +46%; P-032 +191%, +198%; P-046 -8%, -6%; P-049 -2% | P-031 66%; P-032 219%, 199%; P-046 70%, 71%; P-049 43% | P-031 0; P-032 0, 3%; P-046 48%, 48%; P-049 8% | the same. P-046 is its ground floor |
| Outside walls, metres, B-002 | +1%, +1% | 11%, 11% | 2%, 2% | the same |
| Length round the house | not scored by net and gross yet | | | |
| Doors | not scored by missed and made up yet on today's version; [December](inside.md#result-of-the-second-fresh-run) | | | |
| Ceilings | not scored | | | |
| Old walls, metres | -0.5% | 1.8% | not known | P-030, P-036, P-039 basement, P-040 first floor: 414.0 m, 1 Jan 2027, the version of PR 551 |
| New walls, metres | +1.9% | 6.9% | not known | the same: 107.7 m |

**Old walls and new** (the scorer's count, house by house, is on ticket 372, 1 Jan 2027): the two rows hold only the metres that the tool dared to call, and the same wrong metres stand in both, so never add
them. Apart from both, 92.9 m are "not clear", and the draft says so; 23.1 m of them are new wall. So all new wall is 130.7 m: 107.7 called and 23.1 not clear, rounded. The costly way round, new wall called
old, is 2.7 m of those 130.7. On three floors the old plan does not fit, and nothing is called there. These four jobs are the ones it was built on.

**Measured by us and not scored yet:** P-034, kept for Florin.

**How to read it**
- Our own measure was made by an AI. Its way was held against a designer's BIM model on one easy floor and was good there; that of the eight first P houses was not checked.
- The refurbishments, the extension and the fit-out were chosen, not drawn by lot. One or two jobs say little about the next.
- On every altered building the draft counts all floor and ceiling as work; for about three quarters of it the sheets do not say whether it is (ticket 372). No row above shows it.
- A lean is told to a builder only from five jobs of a kind on (ticket 539).
