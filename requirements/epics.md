# Epics: the work that is left

**Proposed, 30 Dec 2026. Waits for Florin's yes; until then the order in the [work plan](workplan.md#next) stands.** Written by the product owner session from the views of the manager, the architect and one
outside review. After a yes the manager moves the order into the work plan, gives each new ticket its `W` number and writes its brief. A ticket named `E2.1` here has no `W` number yet.

```mermaid
flowchart LR
    e1["E1 the single run<br/>works on a real house"] --> e3["E3 one honest<br/>score"]
    e2["E2 rooms and stairs<br/>in, scale safe"] --> e3 --> e4{"E4 proof:<br/>does it save an<br/>estimator time?"}
    e4 -- "yes" --> e5["E5 more of the job,<br/>biggest money first"] --> e8["E8 a pilot firm"]
    e4 -- "yes" --> e6["E6 second measurement"] --> e8
    e4 -- "yes" --> e7["E7 prototype to product,<br/>nothing by hand"] --> e8
    e4 -- "no" --> r["a person marks,<br/>code measures"]
```

E9, keeping the lists clean, runs beside all of them.

## Before the proof

| Ticket | What | Done when | State |
|---|---|---|---|
| **E1** | **The single run works on a real house** | | |
| W1.451 | The run with three human gates (PR 291) | merged; its ADR 0213 renumbered, as `main` has another 0213 | built, open |
| E1.1 | Rehearsal: one known public house with known faults, Florin at the gates. The faults are written down first; Florin knows there are some, not which | minutes by gate and for set-up; what broke; which faults were caught. No score quoted | needs Florin's yes |
| E1.2 | Mend what broke the run, and only that | the same house runs from PDFs to draft | after E1.1 |
| E1.3 | Two readings of each floor in the run (Florin wants them back) | both read; where they differ, a doubt | not started |
| **E2** | **Rooms, stairs and doors in one version; the scale is safe** | | |
| W1.452 | Rooms and stairs from `claude/saved-w1.431-joined` | merged by the marks the manager has fixed; PR 271 closed, PR 272 checked | started |
| E2.1 | The new stairs step joined to the run's list of steps | a stair taken off the floor shows in the run's draft | after W1.451 and W1.452 |
| E2.2 | A scale that cannot be proved stops or asks. The blind test lost four of eight houses, mostly to the scale; W1.335, W1.350, W1.360 and W1.374 mended parts | those houses run again: 0 floors measured at a wrong scale with no question | check first what is left |
| E2.3 | Inside doors, stacking floors: only what stops a silent wrong number | the faults named, each with a drawn case | look first |
| **E3** | **One honest score** | | |
| W1.457 | The known houses on that one version, against the sealed measures we have; net and gross, house by house | on a results page with the code version. The scores of 30 Dec, today on no page, written there too | after E2 |
| P531, P630 | A tool prints net and gross, against our own measure and not the print | the table comes from the tool | open |
| **E4** | **Proof** | | |
| E4.1 | Find an estimator, about half a day | a name and a date | Florin |
| E4.2 | Ask how long this part of a job takes them today; rooms and inside doors are [about 13% of a job at best](../architecture/results/money.md) | hours by kind of work, no names, no prices | with E4.1 |
| W1.453 | Four houses nobody has opened; marks fixed before | scored net and gross; a house that stops counts as missed | after E1 to E3 |
| W1.454 | The timed test: our draft checked, against measuring by hand | the rule in [the work plan](workplan.md#next): half the time or less on three of four, no more unflagged error | after W1.453, E4.1 |

## After the proof, if it is a yes

| Ticket | What | State |
|---|---|---|
| **E5** | **More of the job, biggest money first** (shares are [rough](../architecture/results/money.md)) | |
| E5.1 | Wall heights, so inside wall areas and finishes: 14% (`saved-w1.440`, with `w1.390`) | needs work |
| E5.2 | Roof: 12%; roof lights and sloping ceilings (PR 288, `w1.424-step2`, `w1.412`, `w1.419`) | needs work |
| E5.3 | Floor build-ups: 9% (`w1.333`) | unfinished |
| E5.4 | Windows and outside doors: 8% (`w1.435`, `w1.437`, `w1.446`, `w1.447`) | needs work, the largest topic |
| E5.5 | Outside walls: 7% (`w1.444-one`, `w1.398`) | near ready |
| E5.6 | One staircase across the floors (`w1.393-joined`, W1.352) | needs work |
| P219, P271 | Drawings that are pictures, or whose letters are lines | not started |
| P370 to P372, P374 | Old houses being altered | parked by Florin |
| **E6** | **The second measurement** (Florin: it stays in the product) | |
| W1.456 | One way of working, one shape of result, the comparing | not started |
| E6.1 | A scoring measure the product never sees. Once the product uses a blind AI measure, scoring by the same kind is no longer independent ([ADR 0160](../decisions/0160-our-own-measure-is-the-reference-not-the-print.md)) | to design, before W1.456 is scored |
| **E7** | **Prototype to product, nothing by hand** | |
| W1.458 | `proto/w1232/`, `proto/w1272/` into `bim/`, no number changed | not started |
| P244 | The front door finds the sheets and the scope (`w1.287-folder`, `w1.291`) | needs work |
| P730 | Code offers each drawing's box, so nobody draws it | not started |
| E7.1 | The screen: progress, then the house in 3D (Florin); built apart from the run | no brief |
| **E8** | **A pilot firm** | |
| E8.1 | The score that is good enough to ship | Florin decides |
| E8.2 | The holdout, opened once | after E8.1 |
| E8.3 | How a firm starts the run and gets its draft, in its own environment | no design |
| E8.4 | The storage lock's AWS steps ([ADR 0104](../decisions/0104-firm-take-offs-read-only-by-the-answer-key-builder.md)) | untested; Florin with the manager |
| E8.5 | One live tender with each firm | after the others |

## Beside it: E9, clean lists

| Ticket | What | State |
|---|---|---|
| W1.459 | At most four measuring pieces open at once | in the manager's hands; Florin merges |
| E9.1 | 65 saved branches: 9 hold no new code and 14 are copies, by lines of code only. Florin sees the list before anything is deleted | not started |
| E9.2 | Parking lot: 273 open rows, 75 on 22 Dec. Each row to an epic, or dropped | not started |
| E9.3 | Work plan rows that still say "started" though their pull request is merged: W1.351, W1.354 to W1.356, W1.360, W1.362, W1.364, W1.366 | not started |
| PR 121 | Old change to the reader's core: take it or close it | Florin looks first |

## Where the views differ, for Florin

| | Today ([ADR 0213](../decisions/0213-a-measurement-is-done-by-five-rules-and-measured-two-ways.md)) | Proposed here | Who says what |
|---|---|---|---|
| The single run | after the measurements | first | architect and outside review: first. Manager: before the test |
| Rehearsal | none | now, one house | all agree |
| Second measurement | before the test | after it | architect and outside review: after. Manager: a first form before; Florin decides |
| Wall heights | before the test | first after it | architect and outside review: after. Manager: before |
| Finding the sheets | not named | after it; a person gives them, on the clock | architect and outside review: after. Manager: before |

The five rules stay the definition of done. What changes: a measurement need not be done before an estimator tries the draft.
