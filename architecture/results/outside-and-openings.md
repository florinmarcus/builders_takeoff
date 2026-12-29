# Results: windows, outside walls, wall areas, and naming drawings (W1.301, 28 Dec 2026; W1.331, 29 Dec 2026)

**Nobody has to read this page.** It keeps what was found, as measured that day; no rule lives only here. No product code came of the W1.301 tries: most were stopped by
their own marks, set before the run, and no mark was moved. The last section, W1.331, did bring product code; the manager accepted it with one mark missed in the second reading. What is open is in the [parking lot](../../requirements/parking-lot.md). The first half: [fresh-measure.md](fresh-measure.md).

"a / b" is our first and second reading or run. The six houses F-005 to F-012 are known: the reader was built and tuned on them.

```mermaid
flowchart LR
    go["held its marks"] --> w["window sizes,<br/>read twice by eye"]
    weak["held, but weak"] --> o["outside walls by hand"]
    stop["stopped by its marks"] --> p["the AI points at<br/>schedule cells, twice"]
    stop --> n["the AI names drawings:<br/>2 of 4 marks missed, 2 open"]
    stop --> a["wall areas on five<br/>more houses"]
    stop --> l["one wall limit,<br/>twice"]
```

## Windows and outside doors: what the sheets print

- **Two blind readings agree on 5 of 6 houses** (mark: 4): 256 openings; all 210 with both sizes printed agree within 20 mm. F-009 prints no size: a miss, by a rule fixed before the
  second reading.
- **Today's door schedule code, run as it is, reads 0 of 159 windows,** and the right size of 11 of the 210, 2 of them sure. None is wrong without a flag. The five houses that
  print sizes have five layouts.
- **The place is the easy part:** given the tag, 164 of 168 openings are found on the plans of ten floors.
- **Cannot show:** that the sizes are true. Both readers are the same AI.

## The AI points at schedule cells by id, code reads the numbers

Marks: at least 90% right; 0 wrong without a flag; at most 15% right but flagged. Both runs were stopped.

| | Known schedules, four houses | Seven sheets nobody had seen |
|---|---|---|
| Openings with a printed size | 189 | 140 |
| Right | **85%: missed** | **82% / 84%: missed** |
| Wrong without a flag | 0 | **23 / 23: missed** |
| Right but flagged | **46%: missed** | 0 |

- **First run: the pointing held, the checking code did not.** The ids led to the right size for 189 of 189. The code cut tags short, missed a range of tags, and took two schedules on one
  page for a clash. On two more schedules counted by eye (F-013, B-004) the AI listed all 192 rows.
- **Second run, with less code, on unseen sheets:** 22 of the 23 are doors of one sheet that prints two sizes for each door. The AI took the other one and said nothing. Which of the two is
  the opening in the wall is not settled, so the 22 may be the better pick; the score stands. The last is one door whose drawing and card differ.
  Five of the seven sheets were all right, 76 of 76. Code misread no digit.
- **Nobody tried again on the same sheets.** What is missing is a design for an opening with several printed sizes (P349, W1.300), not a patch.
- **Cannot show:** that a schedule is found, since the pages were given; or that every size without a flag is safe, since only 74 of the first 189 had none.

## The AI names drawings, on 30 fresh public pages

30 marked boxes on public planning pages, 8 of them scans; the picks were sealed before any answer. **A person has not answered yet**, so two marks are open.

| Mark | Result |
|---|---|
| A. no wrong kind or floor left unasked; D. no wrong scale left unasked | both open: they need the person's 30 answers |
| B. at most 6 asked about | **missed: 8**, of 15 plans |
| C. at most 1 box missed, cut or shared | **missed: 4**; this is the box finder's work, not the AI's (P352) |

- The plans' floors were also made wrong on purpose, 28 times: none got past the checks. By the protocol there is one round of mends, on new pages, after the answers.
- **Cannot show:** that the names are right. The counts in this part are from the night's log; the sealed file was not opened to check them. 30 boxes with 0 wrong would still allow 10% wrong.

## Inside wall areas on five more houses, from heights read by eye

**Stopped: 2 of 10 ground and first floors within 10% of the fresh measure's wall area, the mark was 8.** The areas are short because walls wait; the lengths are within 10% on all ten.

| House | Inside wall with an area, m | Waits, m |
|---|---|---|
| F-005, three storeys | 83 | 89 |
| F-008, three | 379 | 113 |
| F-009, three | 121 | 118 |
| F-011, three | 112 | 25 |
| F-012, three | 0 | 124: not run with heights, the two readings agree on its top storey only |
| all | 695 | 470 |

- **Why walls wait, on the four houses with areas (345 m):** a room beside them has no height given 251 m; rooms of two different heights 39 m (P351); no listed room beside them 26 m; other 30 m.
- Every area is a question, none is sure. **F-007, tried first:** both storeys get areas; on the ground floor only the two garage walls wait. Three walls round a cupboard under the stair take the wrong height, as a question (P344).
- **Cannot show:** that the areas are right where they are given: on 8 of the 10 floors the missing length hides it.

## Outside walls, by hand: length x printed height, less the openings

**GO by the letter, and weak: 4 of 5 houses are within 10% (mark: net, else gross), but on net alone 3 of 5, one of them in one reading only, and two of the five stand beside the
tester's own second working, not our calibrated line, which says no basis.**

| House | Net, off | Gross, off | Beside |
|---|---|---|---|
| F-005 | +7.7% | +5.9% | the line's own basis |
| F-007 | +1.8% / +0.6% | - | the line's own basis |
| F-008 | **-10.3% / -10.2%** | -8.5% | the line's own basis, net: a miss |
| F-011 | +7.8% / **+12.1%** | +6.1% / +9.4% | second working |
| F-012 | **+13.4%** | +9.6% | second working |

- F-009 is not compared: no opening size is printed, and no height of its wing.
- **Missing:** where the wall stops at the top (plate, parapet, gable), where it starts at the ground (P350), and a closed ring of outside walls (P289).
- **Cannot show:** that code can do it. The heights' ends were picked house by house, by hand.

## One wall limit: a wall whose status nobody has said may be up to 1,000 mm thick (P347)

- **What is built, accepted by Florin (29 Dec), PR #228:** such a wall may be up to 1,000 mm thick and no thinner than a new one (100 mm outside, 50 inside); over 600 mm it is asked about: is it a wall?
  - Gain: lines within 10% go from 1 to 5 of 11 on F-005 and from 1 of 4 to 4 of 5 on F-009. No line of the six houses is worse by a band than without it.
  - Cost: 10 questions, 9 on real walls; F-009's attic still gets 4, the limit was 3.
  - F-005's ground floor area stays 11% short: 14.9 m2 of its hall are not held, and are asked about. With thinner walls let in it was 6% short, by luck: a door's threshold passed for a wall.
  - An old house nobody had seen, now spent: 2 to 14 of 15 rooms on the list, 3 of them right, the other 11 each with a doubt; 18 places asked "is it a wall?", 10 and 8 a floor.
- **History, first try, stopped** (50 to 1,000 mm; 1 to 6 of 11 on F-005, F-009 as now): of 11 places newly held 2 are no walls (a door's threshold and a stair, on F-005), and nothing said so. The mark allowed 1 in 10.
- **History, second try, stopped** (the same limits and gain): each such wall is asked about by itself: 11 questions, the 2 false walls among them. But F-009's attic gets 4 new questions, the limit was 3.
- **Checked by a person, 29 Dec.** Florin looked at everything the change added on these two houses, one picture at a time, the plain drawing beside our shape: 10 walls and 10 rooms.

  | | Right | Right place, wrong edge | Wrong |
  |---|---|---|---|
  | F-005, 3 walls | 2 | | 1 |
  | F-005, 5 rooms | 2 | 1: a strip by a door left out, about 5% | 2 |
  | F-009, 7 walls | 6 | 1: one front entrance with fixed glass each side, held as a narrower opening in a wall | |
  | F-009, 5 rooms | 4 | 1: the hall, about 10% short at a curved wall and a doorway | |

  - **So F-005's 5 of 11 is partly luck, and is not to be quoted as a score:** a boxed-in space beside a stair, shaded solid, is held as a wall 673 mm thick; its middle line, carried on, cuts a piece off a bedroom, and the rest of that
    bedroom is one room with its bathroom. The list did ask "is it a wall?" of it. F-009's 4 of 5 stands on this check; its attic is right in all 4 walls and 3 rooms.
  - **Only what was added was looked at,** not what is missing. The percentages are read off the pictures, not measured.
- **Florin took it as it is, with those questions** ([ADR 0135](../../decisions/0135-a-wall-whose-status-is-asked-about-may-be-as-thick-as-an-old-one.md)). **Cannot show:** lines within 10% on a new house; the gain in bands was first seen on these same two.

<a id="result-of-the-ring-shut"></a>
## The ring round the building closes on more floors (W1.331, 29 Dec 2026)

Ten known floors, two readings each. The same saved answers, before and after [the ring shut](../design/bim-reader-job.md#the-ring-shut); no AI call. The length round the outside and the area inside were measured by hand by a fresh reader and
sealed before any of the new code ran on a real floor. **Known houses only: the rules were made by looking at these floors.** The fresh test is still to come.

| Floor | Closed before, 1 / 2 | Closed after, 1 / 2 | Length round the outside, ours beside the sealed, 1 / 2 | Area inside, 1 / 2 |
|---|---|---|---|---|
| F-005 ground | no / no | yes / yes | 0.0% / 0.0% | 0.0% / 0.0% |
| F-005 first | yes / yes | yes / yes | 0.0% / 0.0% | 0.0% / 0.0% |
| F-007 ground | no / no | no / no | open | open |
| F-007 first | yes / yes | yes / yes | -2.8% / -2.8% | -1.1% / -1.1% |
| F-009 ground | no / no | yes / yes | **-4.3% / -4.3%** | -0.5% / -0.5% |
| F-009 first | no / no | yes / yes | -1.3% / -1.3% | -0.3% / -0.3% |
| F-011 ground | no / no | no / no | open | open |
| F-011 first | no / no | no / no | open | open |
| F-012 ground | yes / no | yes / no | 0.0% / open | 0.0% / open |
| F-012 first | no / no | yes / yes | +0.6% / +0.6% | 0.0% / 0.0% |
| **Closed, of 10** | **3 / 2** | **7 / 6** | all within 5% | all within 5% |

- **Mark a), at least 7 of 10 floors: held in the first reading, MISSED in the second (6).** The manager accepts the piece in spite of it: no closed ring is wrong, and every floor that stays open says so.
- **The other marks hold.** b) within 5% where it closes: all 13 readings, no false closing. c) nothing lost without a word, as below. d) the outer face of drawn buildings by hand sums, exact (`tests/test_outer_face.py`).
- **No real outside wall has an area yet:** nobody reads where it stops at the top (P350).
- **What moved.** No room is lost or changes its area. Every place code offers for an inside door stands where it stood.
- **What is short on F-009:** the ring runs straight past the jambs of an outdoor fireplace and an end pier, 3.4 of the 4.5 m missing on the ground floor (P462); projections on the outside are listed, not in the length (P463).
- **Built and taken out: a pocket beside the house.** On F-011's first floor a porch's parapet, seen from above, gives two ways round. A rule that passed by an empty pocket closed that floor in both readings (8 / 7), within 0.1%. It helped
  that one floor, was tuned after seeing it, and had two open faults: out, and parked with what was learnt (P460).
- **Still open.** F-007 ground: 26 mm of nothing at a corner in short pieces (P323). F-011 ground: a wall set back on both faces with no wall at the step (P464). F-012 ground, second reading: a hole of 73 mm at a corner.
- **Not run:** a fresh house; new AI readings; the AI's words for doors (only the places code offers were compared).
