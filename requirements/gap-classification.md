# Gap classification and questions (draft alpha)

Status: draft. Written 7 Dec 2026 from the labels in the overnight investigation (see [overnight-results.md](overnight-results.md)). Not a coverage target. The aim is to sort each uncovered line into a true gap or a false one, and to ask the business user the right question for the true ones.

## Why

A take-off is a draft that an estimator checks. Some gaps only the business user can answer. Before we change the drafting, we need to know which gaps are real, which come from our misreading of the drawings or data, and which are scope or format differences. Otherwise we tune on the wrong thing.

## Classes

Each uncovered firm line gets one class. The class decides what happens next.

| Class | Meaning | Next step |
|---|---|---|
| **Our mistake** | The drawing shows it and our draft missed it. | Fix the drafting rule. Confirm on the sheet first. |
| **Count check** | The item is drawn or specified; we have not measured the quantity. | Measure at the stated scale. Record the sheet, the dimension and the method. |
| **Needs expert answer** | Whether it is in scope, or a provisional sum or allowance, is a decision, not a drawing fact. | Ask the business user one question (see format below). |
| **Quantity differs** | Both sides have the item; the quantity disagrees. | Check the basis (area, length, count) before deciding who is right. |
| **Format** | Same item, different grouping (e.g. firm lump vs our split, or a heading row). | Scoring or matching issue, not drafting. Fix the matcher only after the rule is agreed. |
| **Off-drawing** | Comes from a concept document, spec sentence or supplier quote, not the drawing set. | Scope question to the business user. |

Labels in use today: needs count check, needs expert answer, our mistake candidate, quantity differs: check, format: firm lump vs our split, format: heading row.

## Rules for calling a gap "real"

1. A gap is **real** only when the item is on a drawing or in the specification and our draft has no matching line. Cite the sheet or spec section.
2. A gap is **ours** when the drawing shows it and our draft missed it. Confirm on the sheet at a readable scale before saying so.
3. A gap is **not a drawing gap** when the only source is a concept document, a supplier quote, or an allowance. Do not draft it from those alone; ask.
4. Never invent a quantity to close a gap. If the scale or a dimension is missing, the line is a question (house rule 4).

## Question format for the business user

One question per line. Each question carries:

- the firm's line wording (in the firm's own storage; not in git),
- where it sits on the drawings (sheet, elevation, room or detail),
- what we found (present, absent, or unclear),
- the single answer we need: in scope or not, which quantity basis, or which part of the job.

Example shape (not firm text): "Item X is shown on the kitchen elevation but not in the draft. Is it in this job's scope? Yes or no." Keep to one decision per question.

## Current counts (from labels.csv, 233 lines, 8 work jobs)

- Needs expert answer: 85 (mostly scope or allowance decisions; 6 F-005 sheet checks moved to count checks on 7 Dec)
- Needs count check: 91 (drawn or specified; quantity not yet measured)
- Format: firm lump vs our split: 43
- Quantity differs: check: 10
- Our mistake candidate: 2
- Format: heading row: 2

Confirmed or candidate misses so far: F-002 R65 (WC and en-suite on plans, no sanitary line in our draft), F-012 R118 (driveway block paving area, no matching surface in our draft).

## Question groups, ranked (draft, 7 Dec)

One question per decision, not per line. Ranked by the "needs expert answer" lines each one settles (85 lines in total, after the 6 F-005 sheet checks moved out). Counts are from `labels.csv`, by line, and approximate where a family spans two groups.

| # | Question to the user (one decision) | Lines | Jobs |
|---|---|---|---|
| 1 | Are provisional sums, prime cost sums and the percentage allowances on them (e.g. the 9% contractor allowance) in this take-off, or priced separately? | ~30 | F-011, F-012, F-013, F-009, F-002 |
| 2 | Are systems that are not drawn (MVHR, fire detection, air conditioning, security, AV, EV charger, consumer unit) in scope? | ~10 | F-009, F-002, F-011 |
| 3 | Are cornices, ceiling areas and decorative mouldings in scope, when the drawings show no cornice or ceiling sheet? | ~8 | F-009, F-002 |
| 4 | Are these repeated lines duplicates or separate items (same wording on two lines)? | ~4 | F-009, F-011 |
| 5 | Which finish option applies (client-supplied tiles, or which of two driveway or side options)? | ~6 | F-002, F-012 |
| 6 | Are the access panels, joinery fixings and wardrobe or IPS items in scope? | ~7 | F-008, F-009, F-011 |
| 7 | Are the plinths, sleeper walls and steps outside the building (not drawn on the sheets we have) in scope? | ~5 | F-002, F-005 |
| 8 | Is the pipework or cladding alteration in scope, where the plan shows the room but not the pipework? | ~3 | F-002 |
| 9 | Are the preliminaries (attending labour, warranty) in this take-off? | ~3 | F-009, F-002 |
| 10 | Which allowance applies to the air-tightness, connection and fittings items? | ~5 | F-005, F-011 |

Note on the ranking: items 1 and 2 settle most of the 91 lines, so they go first. The first five questions cover most of the list. Items 6 to 10 are for the second batch.

Some "needs expert answer" lines are really sheet checks (our draft is missing a detail the drawings may show). Those are count checks, not questions, and they should go to us, not the user. The F-005 detail items (reveals, soffits, curved walls, false walls, niches) are an example.

**Answer caution:** a "not in scope" answer removes the line from the denominator, which raises the score without any drafting change. That is a measurement choice to record, not an improvement to claim.

## Open

- Agree the classes above with the user. Then re-label a sample to check the rules hold.
- Decide with the user which "needs expert answer" questions go first.
- Measure the count checks, starting with the lines that have a drawing source.
