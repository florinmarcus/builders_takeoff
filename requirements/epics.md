# Epics and tickets: the one list of the work that is left

**Every open ticket is here and nowhere else** (Florin, 30 Dec 2026; [ADR 0216](../decisions/0216-one-list-of-tickets-the-product-owner-orders-and-closes.md)). The product owner keeps this page: what is a ticket, in which order, and when it is closed.
**The priority is Florin's:** first everything in one `main` that looks like a product and can grow, all of it round the BIM model; the second measurement right after.

## The life of a ticket

```mermaid
flowchart LR
    p["proposed<br/>anyone"] --> o["ordered<br/>product owner"] --> w["in work<br/>manager: number, brief,<br/>developer"] --> m["merged<br/>manager"] --> d["reported done<br/>manager: proof"] --> v{"product owner<br/>checks it on main"}
    v -- "holds" --> c["closed"]
    v -- "does not: the reason" --> w
```

**Merged is not closed.** The report says: the commit on `main`, each mark of the brief with its number, what was not run, what is left. The product owner closes a ticket only when all of these hold:

1. It is on `main`, and `main` is green.
2. Each mark is proved on `main`, by a result the product owner made or opened there. A report or a score page that was only read is not proof. A missed mark is said, and only Florin or the brief's own rule lets it pass.
3. What a person sees was looked at: the picture, the question or the draft of a real or a drawn house.
4. What is left over has a ticket of its own, or a parking row.

**When: after the merge, in groups** (Florin, 30 Dec). The product owner tests what is on `main` at least once a day, not at every merge: all the merges since the last time together, one run of the tests and of a house, then ticket by ticket. Until a ticket is proved it stays open.

A ticket named `E1.2` has no `W` number yet: the manager gives it one with its brief.

## The order now

| | Ticket | Why now |
|---|---|---|
| 1 | W1.468, a failed stairs step loses no floor; then W1.470, a person can put back a space not counted | Florin's trial stands on them |
| 2 | E5.1, the trial; then W1.466, Florin's eye on the rooms | it decides what "right" means |
| 3 | W1.462, lost landings and halls counted | 5 to 7% of the floor on five known houses, by the branch's own page |
| 4 | W1.471, no question wasted; W1.437, W1.446, W1.469, W1.447, then the rest of E1; W1.472 when somebody has the file open | one `main` |
| 5 | W1.456, the second measurement | Florin: right after |
| 6 | W1.467, sharper doubts | too many doubts are for nothing ([the table](../architecture/results/fresh-measure.md#doubts-30-dec)); judged by Florin's labels |

```mermaid
flowchart LR
    e1["E1 one main:<br/>every piece round<br/>the BIM model"] --> e2["E2 the second<br/>measurement"] --> e3["E3 the user journey,<br/>asking as it goes"] --> e5["E5 proof with<br/>an estimator"] --> e6["E6 more of<br/>the job"] --> e7["E7 a pilot firm"]
    e2 --> e4["E4 know where<br/>we are wrong"] --> e5
```

E8, clean lists, runs beside all of them. What the person sees and does: [the user journey](user-journey.md).

## E1. One main

**Goal:** one version, on `main`, that takes a house from PDFs to a draft. It need not be complete. It must be able to grow without being built again.
**A piece may come in unfinished** if: its result goes into the BIM model through the validator; it says its doubts; what is not trusted stays off the list, or is marked; its row in
[the table](../architecture/design/measurements.md#where-each-measurement-stands) says what is missing; the tests pass. **It may not** give a wrong number with no doubt on it, or stand beside the BIM model.

In the manager's order. "No clash" is each branch alone against today's `main`, not all of them together, and **nobody has judged yet how well each works**: the manager has read them all, and run none. The evidence, branch by branch: [the saved branches](saved-branches.md).

| Ticket | What | From | State |
|---|---|---|---|
| W1.452 | Rooms and stairs | PRs 271 and 272 hold older versions | merged 30 Dec (PR 297); [score by house](../architecture/results/fresh-measure.md#floor-area-30-dec) read, marks met there (the tester's): gross 10.5% to 4.7%; **not proved by the product owner yet**: closes when a known house has gone through on `main` and its result was opened |
| W1.463 | The stairs step joined to the run | after the two above | merged 30 Dec (PR 300); drawn house checked and right; the product owner still has to read the report of the real houses |
| W1.468 | A floor whose stairs step fails is still listed, in doubt, instead of lost (P1141) | after W1.463 | starting |
| E1.2 | One staircase across the floors | `saved-w1.393-joined` | clashes in 5 places |
| E1.3 | Outside walls, and the roof space behind them | `saved-w1.444-one` | no clash |
| E1.4 | Wall heights | `saved-w1.440-wall-heights` | no clash, unfinished |
| W1.437 | Window heights | `saved-w1.437-window-heights` | PR 301; used by nothing yet |
| W1.447 | Outside doors | `saved-w1.447-outside-doors` | no clash |
| W1.446 | Schedule sheets | `saved-w1.446-schedule-sheets` | in work |
| W1.469 | The run shows the door and window schedules it found, at the first stop | after W1.446 | next |
| W1.424 | A ceiling cut into parts | PR 288, then `saved-w1.424-step2` | PR 301; step 2 missed its mark, two heights wrong and called sure (P1184); used by nothing yet |
| E1.9 | Floors stacked on one another | `saved-w1.421-floors-over`, `saved-w1.353-storeys-laid` | unfinished, 1 clash |
| E1.10 | Finding the sheets, so nobody names them by hand | `saved-bim-w1.287-folder` | needs work, 8 clashes |
| E1.11 | What floors are made of | `saved-w1.333-floor-layers` | needs work, 8 clashes |
| E1.12 | A faster reading | `regions-w1.420` | small, no clash |
| W1.462 | A landing or hall taken for a stair is not lost from floor and ceiling | `saved-w1.404-stair-and-void`, the architect's choice | in work |
| E1.15 | Outside wall area less its openings | `saved-w1.435-outside-openings`, on E1.4, with `w1.390` | the worst clash |
| E1.16 | The ring of outside walls closed where walls touch | `saved-w1.398-shut-ring` | waits for Florin's yes |
| E1.17 | The hole beside a stair; roof lights | `saved-w1.420-hole-by-stairs`, `w1.419` | after E1.2 |
| E1.18 | The history of every measurement, with its trend | `saved-w1.385-measure-history` | no clash with the reader; changes no number |
| E1.19 | Small ones: fewer questions a floor, a door in front of an opening, a curved wall | `w1.304`, `w1.402`, `w1.413` | later |
| E1.14 | One place where a measurement registers its doubts, questions and lines. Today a new one edits five shared files or more, and `held.py` is changed by 7 of 9 saved branches (the architect) | after the joining | not started |
| W1.458 | The prototype folders become product code in `bim/`, no number changed | `proto/w1232/`, `proto/w1272/` | not started |
| W1.457 | Then one score of that one version: the known houses, net and gross, by house, on a results page | all above | not started |

**Done when** no saved branch holds work we want, one command runs a known house from PDFs to a draft, and `main` has one score.

## E2. The second measurement

| Ticket | What | State |
|---|---|---|
| W1.456 | Every job measured again, blind to the tool, as a person with a ruler would; where the two differ, a doubt. It never changes a number | not started; **right after E1**. Written new: the scripts used so far hold values off private drawings |
| E2.1 | A measure for scoring that the product never sees. We score today against a blind AI measure; once the product uses one too, that score is not independent ([ADR 0160](../decisions/0160-our-own-measure-is-the-reference-not-the-print.md)) | to design before W1.456 is scored |
| W1.466 | Florin validates rooms by eye, image by image ([guide](trial-guide.md)): the measuring stick above printed areas, expected take-offs and any AI's measure (Florin, 30 Dec) | 31 Dec, after the trial; then the reference is mended and all is scored again |

## E3. The user journey

| Ticket | What | State |
|---|---|---|
| E3.1 | The job in a few words: new build, extension or refurbishment; floors; what was found and what is missing | not built; needs E1.10 |
| E3.2 | The scope: the whole job, or a subcontractor's part (P244) | asked by hand in PR 291 |
| E3.3 | Stop and ask when a doubt arises, and go on with what does not stand on it (P276) | PR 291 has three fixed stops |
| E3.4 | Two or three jobs at once, each waiting for its own answers | not started |
| E3.5 | The screen: how far each job is, the question on its drawing; later the house in 3D | the run writes a status file; no screen |
| W1.464 | Two readings of each floor in the run (Florin) | not started |

## E4. Know where we are wrong

**The key of the product** (Florin).

| Ticket | What | State |
|---|---|---|
| E4.1 | The key number: of all the amount we got wrong, how much had a question or a mark on it. By house, on every score from now on | parts are counted; not one number |
| E4.2 | A scale that cannot be proved stops and asks. It lost most of the blind test's failed houses | mended in parts; check what is left |
| E4.3 | Which doubts to ask, by money, and which to mark. Our one trial kept 57% of the known error (P340) | tried, stopped |
| W1.467 | **Sharper doubts**, starting from [the table of doubts](../architecture/results/fresh-measure.md#doubts-30-dec) (13 known houses, against our own AI measure): 48% of the listed floor is in doubt, 98% of what is off is caught, and 24% of the floor in doubt is off. A doubt says why, and falls away once something proves the size; it then stays in the draft as a note. Where the sheet itself prints stair or void, the total only says what it leaves out. Two numbers, always together: how much of the wrong floor is caught, which must not fall, and how much right floor is doubted, which must | after W1.466, as the reference is unsure too |
| W1.470 | At the second stop a person says of each space not counted: all floor, none, or how many m2. Their answer goes on the list as theirs. On P-011 a landing, a stair and a void in one space of 24.36 m2 cannot be put back today (the manager's report) | after W1.468 |
| W1.471 | No question spent on what changes no number, or on the same fact twice (was E4.6; takes in P1137). On the drawn house the first three of eight questions change nothing, whatever the answer | ordered |
| W1.472 | Small words: a stair's m2 rounded in two ways, "stair" where the sheet prints Void, the unused pages listed before the useful part | ordered |
| E4.4 | Minutes a person spends on a job | the clock is on `main` |

## E5. Proof

| Ticket | What | State |
|---|---|---|
| E5.1 | One known house, Florin answering ([guide](trial-guide.md)) | planned for the morning of 31 Dec; two real houses went from PDFs to a draft on 30 Dec with no crash, an AI answering |
| E5.2 | An estimator for half a day, and how long this work takes them today | Florin; start looking now |
| W1.453 | Four houses nobody has opened, marks fixed before | after E1 and E2 |
| W1.454 | The timed test: checking our draft against measuring by hand | after W1.453 |

## E6. More of the job, biggest money first

The roof, 12% of a job; floor build-ups, 9% ([rough shares](../architecture/results/money.md)); drawings that are pictures (P219, P271); old houses being altered (P370 to P372, P374).

## E7. A pilot firm

| Ticket | What | State |
|---|---|---|
| E7.1 | The score that is good enough to ship | Florin decides |
| E7.2 | The holdout, opened once | after E7.1 |
| E7.3 | How a firm runs it in its own environment | no design |
| E7.4 | The storage lock ([ADR 0104](../decisions/0104-firm-take-offs-read-only-by-the-answer-key-builder.md)) | untested; Florin with the manager |
| E7.5 | One live tender with each firm | last |

## E8. Clean lists

| Ticket | What | State |
|---|---|---|
| W1.459 | At most four measuring pieces open at once, so this mess cannot come back | PR 293; Florin merges |
| E8.1 | The saved branches left after E1: Florin sees the list, then they go | after E1 |
| E8.2 | The parking lot, 273 open rows (75 on 22 Dec): each to an epic, or dropped | not started |
| E8.3 | Work plan rows that say "started" though merged: W1.351, W1.354 to W1.356, W1.360, W1.362, W1.364, W1.366 | not started |
| E8.4 | Rows left open in the old work plan: W1.11, W1.16, W1.160, W1.270, W1.304, W3.1, W4.8. Each into an epic, or dropped | not started |
| PR 121 | An old change to the reader's core: take it or close it | Florin looks first |

## Closed

One row a ticket, with what was checked.

| Ticket | Closed | What the product owner checked |
|---|---|---|
| W1.451, the single run (PR 291) | 30 Dec | On `main` at 8286a86e: a drawn house of two floors taken from its PDFs to the draft, the pictures of stops 1 and 2, the questions and the draft opened. `tests/test_run.py`, 31 of 31: lines equal to the steps by hand, a changed scale reads its own floor again and no other, a wrong outline gives no number and is named. The last three by the tests, not by hand |
| W1.461, floor seen but not counted (PR 298) | 30 Dec | On `main` at 8286a86e, a drawn floor with a hall labelled stair: grey on the picture, 30.00 m2 in the question, beside each total, and under "Not measured". Left: P1143, P1144; no answer can put it back yet (W1.470) |
| W1.460, the scale picture (PR 295) | 30 Dec | Same `main`: a floor whose only number by a line is a note, 2400 over 1.5 m: the picture says "No printed size checks this scale". A space not counted is grey |
| W1.465, the words of the stops (PR 296) | 30 Dec | Same `main`: the second stop names the space and its 30.00 m2 in the question. Long file names by the tests only |
