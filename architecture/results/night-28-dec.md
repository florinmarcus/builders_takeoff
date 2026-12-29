# Results: doubts, the floor check, heights, printed areas, windows by tag, and roofs (W1.306, night of 28 to 29 Dec 2026)

**Nobody has to read this page.** It keeps what was found, as measured that night; no rule lives only here. One piece on this page is in the product code on `main`: the stairs rule, W1.305. Nothing else is. No mark was moved
after a run. The night's earlier results: [fresh-measure.md](fresh-measure.md) and [outside-and-openings.md](outside-and-openings.md). What is open: the [parking lot](../../requirements/parking-lot.md).

**Known** jobs are F-005 to F-012, six houses: the reader was built and tuned on them. **Unseen** jobs are public drawings nobody had opened, named j1, r1 and so on; each set is now
spent. "a / b" is a first and a second reading. The truth is an AI's in every part; no person has checked it.

```mermaid
flowchart LR
    d["doubts and questions"] --> d1["by money, W1.298:<br/>STOPPED"]
    d --> d2["needless doubts, W1.302:<br/>STOPPED"] --> d3["the same without step C,<br/>W1.304: waits for a new review"]
    d --> d4["the stairs rule,<br/>W1.305: BUILT,<br/>on main"]
    d --> d5["the floor check:<br/>cause found"] --> d6["wall limit, W1.299:<br/>waits for Florin"]
    h["heights for the inside walls"] --> h1["leave out rooms with<br/>no height: NO GO"]
    h --> h2["read them off the sheets, twice:<br/>1 of 4 marks missed"]
    p["printed room areas"] --> p1["NO GO, no code:<br/>19 of 20 lines are one building"]
    w["windows and outside doors"] --> w1["count by schedule tag,<br/>two sets of new jobs:<br/>STOPPED twice, closed"]
    r["roofs"] --> r1["by hand: GO"] --> r2["closed outlines:<br/>STOPPED"] --> r3["simple way, known:<br/>STOPPED"] --> r4["simple way, unseen:<br/>STOPPED, closed"]
    n["naming drawings"] --> n1["2 of 4 marks missed;<br/>2 wait for Florin"]
```

## Questions by money (W1.298): stopped

Six known houses, 17 floors. Each doubt got a size in money points; those at or over 0.5% of the job, or with no size, were asked, the rest shown as marks.

| Mark, fixed before the run | Result |
|---|---|
| (a) at most 4 places asked a floor | **16.3: missed** (277 places); by question 5.1 |
| (b) at most 60 of the 191 m2 of wrong floor area not asked about | 43.6: holds |
| (c) the whole-job questions of F-007 among the first five | first, fourth, fifth: holds |
| (d) no line changed, no doubt lost or asked twice | holds |

- **Few questions and catching the error pull against each other.** At 1% of the job it is 7.1 places a floor and 111 m2 not asked about; at 2%, 4.2 and 172.
- 70 of the 277 places have no size. Without them it is still 12.2 a floor.
- **Learned:** a cut is not the cure; there are too many doubts. The order by money, with no cut, was not tried by itself.

## Needless doubts (R14, W1.302, W1.304)

**On paper first (R14).** Each kind of doubt was judged on what it can change, before any count. Expected on the six known houses: places asked, with the cut above, from 16.3 to 11.3 a
floor; room floor area marked sure from 41% to 47%; no new silent error. Not enough for the mark of 4, but right by itself.

**Built (W1.302), in three steps.** 17 floors, both readings; the note on scale is put aside. "Places" here are all places to answer, with no cut.

| | Places a floor | Room floor area sure | Storey totals sure |
|---|---|---|---|
| before | 73.5 | 41% | 0% |
| A: what we lost, with no place on the plan, is named and not asked | 69.1 | 41% | 0% |
| B: a doubt leaves the numbers it cannot change, and is said once | 66.6 | 46% | 0% |
| C: rooms sure together are sure in the total | 66.6 | 46% | 0% |

- **Marks:** no quantity changes; 0 m2 of new silent error; a lost room still holds its storey's total; fewer places on every house; at most 60 lines added. All held.
- **W1.302 stopped at two "fix first" in a row.** Step C changed nothing on these houses and let a total turn sure against the second reading.
- **W1.304 is A and B alone, and gives the same numbers.** Its review asked for one missing test. The test is written, on a local commit; **it waits for a new review, and is not merged.**
- **Cannot show:** a new job. No storey total turned sure.

## The stairs rule (R20, W1.305): built, on main

- **What was found, on paper.** Where a storey has no stair held, the old rule doubted every corridor, or every room: it was the only doubt left on 358 m2 of F-011 and F-012 once the needless ones are off.
- **Built (W1.305):** the doubt goes on the rooms whose label or printed words say stair; else on the corridors, halls and landings; else on the storey's totals alone. A riser, a lift or a void no longer
  passes for the stair. **PR #227, merged 29 Dec.** Now: [the design](../design/quantities.md#what-each-line-is), "A stair we did not find", and `_printed` in `bim/joblist/held.py`.
- Six known houses, 17 floors, both readings, no new job; the scale note is put aside.

| Mark, fixed before the work | Result, by the PR |
|---|---|
| (a) every quantity unchanged | holds |
| (b) 0 m2 of new silent error | 0: holds. 22 room areas turned sure: 20 within 5% of the fresh measure, 2 (one room) have no measure and were looked at |
| (c) room floor area sure from 41% to at least 47% | 49%: holds. Storey totals stay at 0% |
| (d) places to answer the same or fewer on every house | 73.5 to 71.5 a floor: holds |
| (e) a drawn case first for each branch; at most 15 lines added | 12 lines: holds |

- **Cannot show:** a stair in a living room with no word for it. That room's own line stays too big, and silent.

## Why the floor check runs on so few floors (R21)

The check: rooms and walls together must fill the space inside the outside walls. No mark was set for a pass; this was a search for causes, on the 17 floors of the six known houses.

**It runs on 3 of 17 floors:** two pass (F-007 first, F-012 ground), one fails (F-005 first). So 15 storeys have a total nothing bears out; one of them holds no room at all.

| Cause, by size | Floors | Room area held there, m2 |
|---|---|---|
| The list refuses walls the reader holds | all six of F-005 and F-009 | 1,120 |
| The outside walls are misread | F-008 ground and first, F-011 ground | 860 |
| Walls touch, but their middle lines do not meet within 10 mm (P356) | F-007 ground, F-011 first, F-012 first | 370 |

- The top floors of F-008, F-011 and F-012 (433 m2) are not in the table: their cause was not looked for. The causes of the last two rows were judged on the plans; the night's log holds them.
- **The first cause is the wall limit of [W1.299](outside-and-openings.md#one-wall-limit-a-wall-whose-status-nobody-has-said-may-be-up-to-1000-mm-thick-p347), stopped twice by its own marks. It waits for Florin.**
  On the four ground and first floors of F-005 and F-009 the refused walls cost 146 m2 of rooms, a void not counted. All of them agree with the fresh measure.
- **Cannot show:** that a pass means the rooms are right. Two rooms read as one still fill the space.

## Heights for the inside walls (R22, R23, R24)

A wall gets an area only when the rooms beside it have one height. Why so many wait: [the earlier page](outside-and-openings.md#inside-wall-areas-on-five-more-houses-from-heights-read-by-eye).

**Leaving out rooms with no height (R22, on paper): no go.** Mark: at least 60% of the 251 m of wall freed, on four known houses. **Result: 0 m.** Risers and stairs are left out already. What blocks is
halls, landings and garages that nobody gave a height. Leaving those out too would be right on 49% of the length that can be checked; on F-008 78 m would be wrong.

**Reading them off the sheets, twice (R23).** A second reader, blind, read the ceiling heights of the six known houses. Mark: agree within 25 mm on 90% of the rooms both found. **Result: 42 of 42.** It found 31
rooms more. Both readers are the same AI on the same sheets, so this is no proof. A second look kept 27 of the 31; the four landings were not kept. 24 of the 27 are worked out from other sizes, not printed.

**The lists run again with the 69 heights (R24),** code unchanged, six known houses:

| | Before, first / second reading | After |
|---|---|---|
| Inside wall with an area, m | 773 / 741 | 1,010 / 995 |
| The same, m2 | 1,993 / 1,913 | 2,598 / 2,563 |
| Waits for a height, m | 478 / 512 | 241 / 258 |

| Mark, fixed before the run | Result |
|---|---|
| (a) only wall areas, and what hangs on them, change | holds |
| (b) no height kept without sheet and page, none agreed by one reading only | holds, **with two weak spots**: the reader had seen an older height table; and one corridor of F-008 was missing from the blind sheet, and kept on two older readings |
| (c) at least half of the metres that waited get an area | **49.6%: missed** (second reading 49.6%) |
| (d) comparable lines: none leaves the 10%, at least as many within it | 1 of 4 before and after: holds |

- **The earlier mark is still missed:** 5 of 10 ground and first floors are within 10% of the fresh wall area; the mark was 8. Before it was 2 / 3.
- **What still waits, 241 m, and why:** a room beside the wall has no height, 153 m; two rooms of different heights, 41; a sloping ceiling, 27; no listed room on either side, 20.
- **Cannot show:** a new job. Every wall area is still a question.

**The wall above the ceiling.** On some houses the wall goes on past the ceiling. Measured to its top, the areas are larger. First reading; how far it goes on is read off the sections by eye:

| House | How far past the ceiling | To the ceiling, m2 | To the wall's top, m2 |
|---|---|---|---|
| F-005 | ground about 355 to 415 mm, else 0 to 30 | 229 | 237, +3% |
| F-007 | 15 mm | 188 | 189, +1% |
| F-008 | about 310 mm | 1,108 | 1,245, +12% |
| F-009 | the section cannot say | 488 | not known |
| F-011 | ground 325 mm, else about 13 | 303 | 321, +6% |
| F-012 | block walls about 235 mm, stud 18 | 282 | 301, +7% |

Five houses together: 183 m2 more, 137 of it on F-008. Which of the two a wall line means is a basis, and Florin's to say (P351).

## Printed room areas against ours (R25): no go, no code

On 319 m2 of the known houses (the night's log) a printed room area disagrees with ours. Mark: a rule that frees half of it and hides 0 m2 of wrong area. **Result: 73 m2 freed, 0 hidden: no go.** The best rule
was "the print includes the cupboard". No steady basis, such as plaster against block, explains the rest.

- **Found on the way:** where a side of a room is in doubt and an area is printed, the list uses the printed one, with a question and both areas on the line. That is by design:
  [the list](../design/quantities.md#what-each-line-is), `_area_less` in `bim/bimmodel/quantities.py`.
- **On F-008 the print is too much:** about 46 m2 on the ground and first floors. The biggest part, 29 m2, is a studio on the first floor given its whole flat's area. The second floor has the same studio
  again, and no fresh measure. Every such line is asked about; none is silent.
- 19 of the 20 lines are one building, by the night's log. **So no code:** a rule made for one building is an exception, not a rule. It waits for a second building (P357).

## Windows and outside doors, counted by schedule tag (W1.300, R16b, R19b): stopped twice, closed

The [design on paper](../../requirements/workplan.md#area-4-how-we-work) (W1.300): the AI says by id which words of the schedule are tags; code counts those tags on each storey's plan. On the five
known houses with a schedule the counting alone got about 205 of 211 openings and stopped at its own marks: one print was read as two tags on F-012. One rule went in, that a printed word
belongs to one tag only. Then the new jobs, counted by another reader first. Two runs each, both the same.

| Mark | First set: j1 to j3 of four new jobs, 69 openings | Second set: four other new jobs, 123 openings |
|---|---|---|
| 95% on the right storey; killed under 85% | **61, 88%: missed** | **95, 77%: killed** |
| kind right on 98% of those counted | 61 of 61 | **91 of 95, 96%: missed**; the other four say "cannot tell" |
| none counted twice | **6 twice: missed**, all asked about | **1 twice: missed**, asked about |
| none too many with no question | **1: killed**, an old roof light to be taken out | 0 |
| every gap named | **missed**: two garage doors with no tag | **missed**: 21 openings of one job |

- **First set.** The fourth job is a scan: it said it could not read it, and counted nothing. The other six openings missed are glazed screens with no tag on the plan; all six were named.
- **Between the sets** two general rules were added: is an opening new, kept or taken out; and one tag on two storeys' plans is one opening, asked about.
- **Second set, job by job:** 39 of 39, **25 of 46**, 22 of 29, 9 of 9. The 95 takes in five roof lights the code put on the storey below the roof. By the sealed count's own storey it is 90, 73%.
- **What broke it:** in j2 of the second set 21 openings are on the plan and have no row on the schedule: 16 windows and 5 outside doors, 18 of them with a printed tag. Nothing said so.
- New, kept or taken out: never wrong without a question.
- **Learned: the plan is the count; the schedule gives the sizes.** The way left is to count every printed tag on the plan, listed or not (P353). An opening with no tag needs a finder on the walls.
- **Cannot show:** how often a schedule leaves openings out: that is one job of eight.

Sizes off schedules, and wall areas with outside walls by hand (R12, R13): [the earlier page](outside-and-openings.md#windows-and-outside-doors-what-the-sheets-print).

## Roofs (R15, W1.303, R17, R18b): the simple way stopped twice, closed

**By hand (R15): GO.** Six known houses, each roof measured in two ways from different sheets.

| Mark | Result |
|---|---|
| the two ways within 5% on 4 of 6 houses | 5 of 6; F-011 is 9% apart |
| within 10% of a calibrated line that states its basis, on 3 lines | 6 of 6 lines, on four houses, by the night's log. **Weak:** those lines are ours, from the same sheets |

**The design (W1.303), and its first test: stopped.** A roof as a set of flat pieces, found as closed outlines. Mark: 90% of the area on 5 of 6 known houses. Result: 2 of 6; 3 with a slip in
the truth put right; F-007 0%. Tile courses and hidden timbers are drawn across the pieces.

**The simple way** came from the red team. With one pitch, only the outside line, the flat parts and the pitch change the area: outline less flats, over the cosine of the pitch. With true outlines it
is off by 0 to 5% on five known houses and 9% on F-007. Then the AI picked the lines by id, and code measured:

| | Known: six houses (R17) | Unseen: nine roofs (R18b) |
|---|---|---|
| Slope area within 10%, both readings | 5 of 6, mark 5: holds | **7 of 9, mark 8: missed** |
| Within 5%, both readings | 5 of 6, mark 3: holds | 7 of 9, mark 5: holds |
| Off by over 10% with no flag | **1, mark 0: missed** | 0: holds |
| Questions a roof, beside the pitch | no mark | 1.7, mark 2: holds |

- **R17:** one reading of F-008 called its pitched roofs flat and said nothing. So for R18b a rule went in: a kind or a pitch that no printed words bear out is assumed, and asked about.
- **R18b's misses are r8 and r9, both flagged.** On r8 the long sides are drawn as several short lines nearly in line, and the outline did not close. On r9 one side of the roof has no line id. Joining such
  lines is code's work (P354).
- **The pitch is not printed on the roof plan on 7 of the 9.** It was asked for, and the truth's own pitch put in to score. So R18b tests shapes, not pitches (P355).
- A tenth roof, r2, has its lines as a picture. It is counted apart: no outline closed, all flagged.
- Flat parts carry no mark, and are worse: 76% short on r7, all missing on r8.
- **Closed.** These roofs are spent; another try needs new ones. **Cannot show:** that a job's roof plan is found; the pages and boxes were given.

## The AI names drawings: 2 of 4 marks missed, 2 wait

30 boxes on public pages of 16 applications, 8 of them scans. Asked about on 8 of 15 plans (mark: 6) and 4 boxes missed, cut or shared (mark: 1): **both missed**. The other two, nothing wrong left unasked
in the names or the scales, **wait for Florin's 30 answers**, about 10 minutes. The picks stay sealed, so these counts are from the night's log.
[The marks and what it cannot show](outside-and-openings.md#the-ai-names-drawings-on-30-fresh-public-pages).
