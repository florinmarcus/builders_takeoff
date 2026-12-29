# Results: the first rough lists and the first wall tables

**Nobody has to read this page.** It keeps what was found on 26 Dec 2026, moved word for word from the handover of that day. No rule
lives only here. What is open is in the [parking lot](../../requirements/parking-lot.md).

```mermaid
flowchart LR
    drw["PDF drawings"] --> pr["prototype or one plan"] --> bim[("BIM model")] --> list["2 rough lists"]
    drw --> wt["wall tables, by hand,<br/>printed numbers only"] -. "second opinion" .-> bim
```

## The first two rough lists (W1.226, W1.228)

2. **First rough lists**, every quantity read from the BIM model:
   - B-002, new partitions by type, one plan (W1.228): 17 of 17 runs held, length by type within 3% of an AI count. An
     easy plan (each type in its own colour); a height for 3 of 17 runs only.
   - F-013, outside walls, windows, outside doors (W1.226, prototype): 6 of 8 lines within 10%, but 4 of the 6 rest on
     one wall area, and it was not a blind test. All areas assumed: no height checked by code.

Where they are (the change of the prototype is not on GitHub: it is over the review's size limit):

- The first two rough lists with their raw readings (26 Dec, Florin's yes): `takeoff/bt-cloud/proto-w1.226/` (F-013; the
  prototype's code is there too, `code/`, a git bundle to put on `main` at 64b4a7d) and `takeoff/bt-cloud/proto-w1.228/` (B-002).

## How far the BIM model got us (counted 26 Dec on the calibrated take-offs)

All 1,211 lines of the 10 work jobs, grouped by element. A count of lines, not of money.

| Part of the job | Lines | In the BIM model today |
|---|---|---|
| Outside walls, windows, outside doors | 170 | partly |
| Inside walls | 45 | started: partitions by type, one plan read |
| Rooms: floor, wall and ceiling finishes, inside doors | 323 | designed only ([inside the building](../design/bim-model-inside.md)) |
| Floors, foundations, frame, stairs | 157 | no |
| Roofs | 124 | no |
| Fittings and services | 264 | no |
| Drainage, demolition, alterations, outside works | 128 | no |

**The calibrated take-offs are not all our own measure:** 664 of the 1,211 lines still carry the firm's number (what the
line is was checked, the quantity was not measured again); 547 are ours, 431 of them by 2 or more methods. For outside
walls, windows and outside doors: 50 of 170 are the firm's. A miss on such a line may be the firm's slip.

## Wall tables of the outside (W1.231)

4. **Wall tables, blind, by hand, from printed numbers only** (W1.231; Florin's idea of an expected BIM model, cut down by
   the red team: lengths are a real second opinion, heights and opening sizes are the same printed numbers, and a clash is
   a question, not our miss). About 3 minutes a job. Compared on totals only: the prototype saved no upper walls one by one.
   - F-007: no new miss. First floor 48.1 m, ours 48.2; net area 197 and 201 m2, ours 197.
   - F-012: ground 81.6 m. The prototype's **length scores were taken from 76.2 m**, which leaves out one wall code could
     not measure; the BIM model holds 81.7 m. Read from the BIM model, two lines go from -6.7% and -8.2% to +0.2% and -1.5%.
     First floor 64.1 m, ours 64.5. Net area 305 m2, ours 308. Its wall height is 2.702 (to the plate) or 2.337
     (to the soffit): 23 m2 of difference, which one we measure is not settled.
   - Rules from it: every length is read from the BIM model, like every area (principle 2); every run saves its walls one by one.
   - Not done: jobs that print few dimensions (F-008, F-009), where our areas are furthest out.

## The small house with a person's answers (W1.292, 28 Dec 2026)

F-007, two storeys, 23 questions. Florin answered 12 of them in chat, one place at a time, with a picture each; 11 were not asked (worth little, or answers the tool can only
write down). The list was then made again with `proto/w1272/house.py`. **One house, and the reader was built with it in view: no score, and nothing about a new job.**

| Whole house | No answers | With his answers | Calibrated | Before | After |
|---|---|---|---|---|---|
| ceilings, m2 | 193.7 | 209.8 | 231.6 | -16% | -9% |
| skirting, m | 198.2 | 210.8 | 145.8 | +36% | +45% |
| room floors, m2 (calibrated: floor finishes added up, so not the same thing) | 192.5 | 208.6 | 175.7 | +10% | +19% |

- **One answer moved nearly all of it**: the garage counts with the house (16.1 m2 of floor and ceiling, 12.6 m of skirting). It brought the ceilings within 10%, and took
  skirting and floors further off.
- Skirting, worked the other way: none in wet rooms 170.9 m (+17%); none in the garage either 158.3 m (+9%). "Every room" was his answer, given because skirting is little money.
- Lines that no longer wait for anything: 9 of 92 before, 45 after. The last two answers of the twelve changed no number.
- Two answers are written down only: the lift's hole (1.3 m2) and the stair in the hall. 13 questions are still open; three are big (finishes, wall types, is it all new).
- **Two questions need not have been asked**: the lift (P341, settled by W1.313) and the wide door (P342). Two of his answers came after the manager had said what the standard or the schedule says.

## Whole houses beside our calibrated take-offs (W1.294, 28 Dec 2026)

The reader as it stood at `22505b7` read the three top floors nobody had read; then each house got its list (`proto/w1272/house.py`): readings only, no answers from a person, nothing by eye.
A fresh AI session, shown no figure of ours, chose which calibrated line each of ours stands beside, and that was frozen first (`proto/w1294/match.py`).
**Quantities stay out of git; here are counts and shares.** Four items a storey, where the calibrated take-off has the line: room floors, ceilings, skirting, inside doors. No wall areas.

```mermaid
flowchart LR
    pdf["the top floor's sheet"] --> rd["reader, frozen:<br/>2 readings"] --> list["the list of<br/>the whole house"]
    low["lower floors:<br/>readings already made"] --> list
    cal["calibrated take-off"] --> match["a fresh session says<br/>which line goes with which;<br/>frozen by hash"]
    list --> cmp["bands"]
    match --> cmp
```

| House | Lines compared | Within 10% | 10 to 25% | 25 to 50% | Over 50% | Cannot be compared |
|---|---|---|---|---|---|---|
| F-005 (3 storeys) | 11 | 1 | 9 | 1 | 0 | 0 |
| F-007 (2, the reader was built on it) | 3 | 1 | 1 | 1 | 0 | 1: the take-off has no line that counts inside doors |
| F-011 (3) | 12 | 3 | 3 | 3 | 3 | 0 |
| F-012 (3) | 4 | 4 | 0 | 0 | 0 | 0 |

A house has more lines where the calibrated one is split by storey, so the counts of two houses do not weigh the same. On F-005 the whole-house skirting holds the ground floor's in it.

**The eight lines more than 25% off, one cause each, looked at on the marked plans:**

| Line | Off | Cause | Whose |
|---|---|---|---|
| F-011 skirting: ground, first, second | +110%, +117%, +48% | Measured another way. Theirs leaves out every wall behind fitted cupboards and worktops, the wet rooms and the garage; ours goes round every room. In rooms with none of these the two agree, but for the doors we miss | the rule |
| F-011 ceilings, second | -71% | Their line says "roof", and is over twice the floor's whole footprint: no slope makes that. It holds more than this storey, or is wrong | the firm's number |
| F-007 skirting | +44% | Measured another way: theirs is timber skirting only, with no room list (W1.292 above: +9% without wet rooms and garage) | the rule |
| F-005 skirting, ground | -40% | Three big rooms have no skirting line, because the width of a wide glazed door in their walls was not read. Said on the list as not measured | ours |
| F-011 doors, first | -33% | The four sliding doors that run into the wall are not found (P298); one door through a double wall is counted twice (P348) | ours |
| F-011 doors, second | -33% | Two doors into the roof space are held, but called outside doors: they stand in the storey's outer wall (P348) | ours |

**The decision rule, as written before:** 5 of the 8 are off because the calibrated line is measured another way or holds something else, so those lines go to Florin: which skirting do we count?
But 6 of the 8 are one house, F-011, and 5 of 8 is a small majority. The rule leaves out the 13 lines at 10 to 25%, 9 of them on F-005, and those have a cause of ours:

**The list refuses walls the reader holds (P347).** The reader offers every traced wall as "existing", which may be up to 1,000 mm thick. The list offers the same walls with no status, which stops at 600 mm
(and at 100 mm the other way for an outside wall). So a wall of 635 or 660 mm is refused, and every room that touches it goes with it, whole: on F-005 the hall, a WC, the garage, a bedroom with its bathroom, and another bathroom.
The list does ask there ("something that may be a room": is there one?), but nothing says the reader had measured it. Tried in a scratch copy with one limit, 50 to 1,000 mm, **after** the numbers were seen, so it is a lead and no result:

| Within 10% | As the list is | Same readings, one limit |
|---|---|---|
| F-005 | 1 of 11 | 6 of 11 |
| F-009 (below) | 1 of 4 | 4 of 5 |
| F-007, F-011, F-012 | 1 of 3, 3 of 12, 4 of 4 | no line changes |

**A line within 10% is not always right.** On F-012 two mistakes cancel twice: skirting (ours has the wet rooms, theirs does not; three rooms of ours have no line) and doors (a kitchen cupboard door too many, a sliding door too few).
On F-011's first floor ours has the porch roof as a room (P346) and misses the landing, while theirs takes off the floor under wardrobes.

### The top floors against the blind counts

| Floor | Rooms found, reading 1 and 2 | Of them sure | Doors found | Doors sure | Wrong with no flag |
|---|---|---|---|---|---|
| F-012 second | 2, 2 of 3 | 2, 1 | 0, 0 of 2 | 0, 0 | 0 |
| F-011 second | 2, 2 of 5 | 1, 1 | 4, 4 of 6 | 0, 0 | 0 |
| F-005 second | 6, 6 of 6 | 3, 3 | 1, 2 of 5 | 0, 0 | 0 |

- **The mark holds**: no wrong area and no wrong door without a flag. All sure rooms were looked at on the sheets too.
- No door is sure: no printed width was held for any of the 13, though all three schedules print them. In place, 11 of 13 stand where they should; "found" also asks for the right kind of hole or leaf.
- Rooms not held: one landing cut by a stair, two bedrooms read as one where the wall between them meets a splayed one, a plant space drawn as a crawl space.
- These floors are fresh, but each has a sister floor below already read, by the same hand.

### How it was done
- All six readings were made at the first try. The frozen worktree was clean at `22505b7` before and after. The lower floors are the readings of W1.242, W1.249 and W1.264, built again by plain code: every room answer came out byte for byte.
- Frozen matches (SHA-256, first 16): F-005 `642acc98c026c241`, F-007 `a6831ec21f3b82cc`, F-011 `3711e90fc225535e`, F-012 `149bf1dd8d8cc7e6`. F-011's answer was refused at first, for ids cut short. The check was mended to take
  an id cut at its first dot when one line alone begins so, and the same saved answer was read again: before any list was compared, and nobody was asked twice.
- F-007's floors stand further off here than in the section above (+23%, there +10%): the garage counts, and nothing was taken off by eye.
- Not done: wall areas (heights are read by eye on F-007 only); F-012's first floor was read without its door schedule.

### F-008 and F-009, reported apart
Time was left, so their top floors were read too, with their width lists and settings frozen first. F-008 is a block of flats with a workshop, F-009 a house at 1:100 with no door schedule.

| Job | Lines compared | Within 10% | 10 to 25% | 25 to 50% | Over 50% | Cannot be compared |
|---|---|---|---|---|---|---|
| F-008 (3 storeys) | 4 | 1 | 1 | 2 | 0 | 0 |
| F-009 (3) | 4 | 1 | 1 | 2 | 0 | 1: ours holds no room in the attic, for the cause below |

| Line | Off | Cause | Whose |
|---|---|---|---|
| F-009 floors and ceilings | -43%, -32% | Refused walls (P347): the attic's outside walls are 700 mm thick, so all three rooms are lost, and the hall and a bathroom below. With one limit: -21% and -5%. The rest of the floors' gap: their line looks like a gross area, walls and all | ours |
| F-008 floors | +27% | Measured another way: no floor finish of theirs covers the workshop, which is two thirds of the gap. The rest is ours: a whole flat's printed area taken for one room, twice (P286), and a balcony and outside steps taken for rooms (P346). All asked about | the rule |
| F-008 skirting | +29% | Measured another way: ours has bathrooms and the workshop, four fifths of the gap; theirs is timber skirting, with no room list | the rule |

F-008's ceilings are within 10%, but the flat areas counted twice are in there too.

| Floor | Rooms found, reading 1 and 2 | Of them sure | Doors found | Doors sure | Printed width within 10% | Wrong with no flag |
|---|---|---|---|---|---|---|
| F-008 second | 30, 29 of 31 | 17, 17 | 34, 34 of 40 | 0, 0 | 37, 37 of 40 | 0 |
| F-009 attic | 3, 3 of 3 | 3, 3 | 0, 0 of 2 | 0, 0 | no schedule | 0 |

- The mark holds here too, with one thing the scorer cannot see: the attic's playroom is sure, and its area holds the open stair, about 9% too much with no question. Just under the mark.
- F-009's two doors are both held between the right rooms; the scorer finds neither, as the blind marks stand 0.3 to 0.4 m off at 1:100. The score stays as the scorer gives it.
- Frozen matches: F-008 `ae5d8b62cdf1d4fc`, F-009 `0f66c2c8c01719f9`.
- **All six jobs, lines more than 25% off: 12.** Measured another way, or their line holds something else: 7. Ours: 5, two of them the refused walls.
