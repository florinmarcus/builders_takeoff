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
- **Two questions need not have been asked**: the lift (P341) and the wide door (P342). Two of his answers came after the manager had said what the standard or the schedule says.
