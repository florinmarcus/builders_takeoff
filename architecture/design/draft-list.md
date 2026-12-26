# Draft list: the first take-off list from the BIM model (W1.226)

**What this page is for:** how one BIM model of outside walls and openings becomes a list an estimator can read, and
what the list must say about itself. **Status: prototype.** The code is scratch (`proto/w1206/draftlist.py`), run on
one work job; the product step "quantities to draft take-off" is not built. Rows by NRM rules are not built either.

> Where am I: [architecture](../ARCHITECTURE.md) → [take-off](takeoff.md) → [review file](review-file.md) → **this
> page**. Quantities come from: [bim model](bim-model.md).

This shows where each part of the list comes from: numbers only from the BIM model, words and questions beside them.

```mermaid
flowchart LR
    read["prototype reader<br/>(the AI points and reads,<br/>code measures what it can)"] --> val{"BIM model validator"}
    val -->|accepted| bim[("BIM model")]
    val -->|refused, with a reason| left["found, not held"]
    bim -->|"bim/bimmodel/quantities.py"| num["every quantity"]
    left -->|"named with their area<br/>under the line"| words["words and questions"]
    read -->|"who measured what"| words
    num --> doc["review file<br/>checked by takeoff/review.py"]
    words --> doc
    doc --> xlsx["workbook: list,<br/>questions, not covered"]
```

## Rules

1. **Every quantity comes from the BIM model alone.** The net wall area takes off only the openings the BIM model
   holds. Openings found but not held are named with their total area under the line they would change, and in a
   question. This is question 3 of [the whole-job design](bim-reader-job.md#questions-for-florin), as recommended.
2. **Every line says who measured it.** For walls: how many, and how many metres, code measured on the plan's drawn
   lines, and how many rest on the AI's points. For heights and thickness: printed and checked by code, printed and
   read by the AI only, or judged by the AI. For openings: found by the AI; size checked against a printed schedule.
3. **A number that rests on the AI's reading is `assumed`, with a question.** So a net wall area is assumed as long
   as its height, its openings' places or its thickness is.
4. **One face, named.** Each net area is one face of the whole wall, outside and inside on separate lines. The leaves,
   the insulation and the ties are not measured apart, and the list says so.
5. **The list says it is a rough draft made with the prototype reader**, in the job title, in the notes of both
   sections and at the top of every sheet but the questions.
6. **What is missing is listed:** walls refused or with no height, openings with no size or on no measured wall,
   schedule marks never found on a drawing, dormer windows, a floor that does not close.

## Data

| Input | What | Kept in git |
|---|---|---|
| the BIM model | walls, openings, storeys, questions | no |
| facts (`replay9.facts`) | per wall: storey, part, whether the AI's points stand; per opening: mark, size basis, held or why not; heights and how read | no |
| `cfg` (JSON) | drawing list, which plan a storey was measured on, the schedule's marks and sizes, extra questions, what is not covered | no: it holds drawing numbers and titles |
| **Output:** review file v0 and a workbook of three sheets | [review file](review-file.md) | no |

Lines, in the section order of the [review file](review-file.md): wall length per storey, main walls and other parts
apart; net area per storey for each face; length round the openings; windows and outside doors by size, `nr`; their
total opening area. NRM 1 codes on the lines: 2.5.1 outside walls, 2.6.1 windows, 2.6.2 outside doors. The how-text
gives the gross area beside the net one, since NRM 1 2.5.1 counts outside wall area in its own way.

## First run (F-013, 2 runs)

| | Run 1 | Run 2 |
|---|---|---|
| wall face measured by code / resting on the AI's points | 146.3 m / 1.0 m (99% / 1%) | 146.4 m / 0.9 m |
| heights checked by code / read or judged by the AI | 0 / 4 | 0 / 5 |
| openings found / held in the BIM model | 58 / 55 | 58 / 55 |
| sizes printed on the schedule / places in the wall measured by code | 58 / 0 | 58 / 0 |

Scored once, after the list was frozen (sha256), against the calibrated take-off. The mapping was written first. The
earlier prototype pages already compared this job with the same calibrated lines, so this is not a blind test.

| Line | From the list | Run 1 | Run 2 |
|---|---|---|---|
| X49 | outside face, net | +1.1% | +0.3% |
| TR78.out | outside face, net | +3.4% | +2.7% |
| TR81 | outside face, net | -4.1% | -4.8% |
| TR60.out | outside and inside face, net (one face alone: -48%) | +1.7% | +1.0% |
| X42 | length round the openings | +3.1% | +4.7% |
| TR85 (not a headline line) | window cills, from the how-text | -2.2% | -3.4% |
| TR88 (not a headline line) | window opening area | -11.1% | -12.2% |
| X39 | outside doors, nr | 5 against 1 | 6 against 1 |

8 lines: 6 within 10%, 1 within 25%, 1 over 50%, the same bands in both runs. **Read it with care:** four of the six
rest on one number, the wall area. TR88 counts dormer and gable windows that this list names but does not measure. X39
counts only the entrance door; the list counts patio doors as outside doors too.

## Tests

`tests/test_proto_w1206_draftlist.py`, on a made-up building: each number equals the BIM model's own; an opening not
held takes nothing off and is named; code-measured and AI walls are told apart; every assumed line has a question; what
was refused is a question; the workbook holds the same lines.
