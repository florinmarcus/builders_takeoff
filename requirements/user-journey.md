# The user journey: from a folder of PDFs to a draft the estimator trusts

**What this page is for:** what the person sees and does, step by step. Asked for by Florin, 30 Dec 2026; written by the product owner. It says what we want, not what is built: the last column says that. How the
steps work inside: [the single run](../architecture/design/run.md), [discovery](../architecture/design/discovery.md), [questions](../architecture/design/questions.md).

```mermaid
flowchart TD
    up["1. Upload the PDFs"] --> big{"2. The big picture:<br/>is that right, and is<br/>all of it your work?"}
    big --> sh["3. The sheets of each<br/>floor, shown"] --> m["4. We measure,<br/>into the BIM model"]
    m --> un{"unsure, or<br/>likely wrong?"}
    un -- "yes: stop and ask,<br/>there and then" --> ans["5 and 6. Scale, outline,<br/>big questions: the<br/>estimator answers"] --> m
    un -- "no" --> more{"more to<br/>measure?"}
    more -- yes --> m
    more -- no --> d["7. The draft,<br/>open doubts marked"] --> est(["8. the estimator<br/>checks it"])
```

## The idea

**The hard part is not the measuring. It is knowing where we are unsure or likely wrong, and bringing a person in there** (Florin). We will never be right on our own every time. If every place where we could go
wrong is found and shown, the product is solid.

## The steps

Walked by Florin with the manager on 30 Dec 2026 up to step 6, then with the product owner the same day. Steps 7 and 8 are not walked yet.

| | Step | The person | We | Do we stop? | Today |
|---|---|---|---|---|---|
| 1 | Upload | opens the plugin, puts the PDFs in, says "make me a take-off" | keep them in the firm's storage | no | by hand |
| 2 | The big picture | reads it, corrects it; says whether the whole job is theirs or a subcontractor's part, and which | say what it is (a new house, an extension, a refurbishment), read off the papers: missing it was the biggest annoyance of the first trial ([#340](https://github.com/florinmarcus/builders_takeoff/issues/340)); how many floors, which drawings were found and which are missing, what we can measure | **yes, once** | not built |
| 3 | The sheets of each floor | sees them, can correct one | show which drawing is which floor | only when unsure | on a saved branch |
| 4 | Measuring | does other work; looks at the progress bars, each saying what is being built; later a 3D house that fills in | build the BIM model piece by piece; the screen never touches the run | no | pieces, being joined; no screen |
| 5 | Scale and outline | looks at the floors in doubt | show every floor; ask where our size and the printed one differ, none is printed, the outline has a gap, or a floor does not fit the one below | only for those floors | PR 291 stops on every floor |
| 6 | Questions as they arise | answers on a picture, one at a time, or "I don't know" | stop what stands on the doubt, ask, go on with what does not | when a doubt is big | PR 291 asks up to ten, after the measuring |
| 7 | The draft | opens the workbook and any mark on it | say what is measured, assumed, asked and not measured | no | built, for what the list holds |
| 8 | The check | checks it, and prices it themselves | give no price | no | not walked yet |

While we test, step 5 stops on every floor, to count what the person catches that we missed.

## The rules

1. **Ask when the doubt arises, not all at the end.** A wrong scale found at the end spoils everything after it. Asking only at the end and running alone would be nicer; it is too much risk for work this complex.
2. **Only the person's time is scarce.** Hours of running are fine if the person is needed for a small part of them. They can then have two or three jobs going at once. **There is no limit in minutes**: the 20 once named was a loose reference (Florin, 31 Dec 2026), and a big house takes more. What counts is the person's whole time, answers, check and corrections, against measuring the same house by hand. The first trial: 84 minutes on the clock with talk and pauses, one known house of about 255 m2 ([#353](https://github.com/florinmarcus/builders_takeoff/issues/353)).
3. **So a question must reach a person who is on another job**: it says which job, shows the place on the drawing, and waits. Nothing is lost while it waits.
4. **Few questions, the biggest money first.** A flood of questions is a failure too. What is not asked is a mark on its line, never hidden.
5. **Never the same thing twice.** One cause in several places is one question.
6. **A wrong number with no doubt on it is the worst fault we have.** It counts for more than ten questions too many.

## How we know it works

| We measure | Why |
|---|---|
| **of all the amount we got wrong, how much had a question or a mark on it** | the key number of the product |
| the amount wrong with no word of it, net and gross | rule 6 |
| of the questions asked, how many changed something | too many needless ones and people stop reading |
| minutes a person spends on a job, from question shown to answered | rule 2; the single run's clock |

**A warning from our own trial** ([night of 28 Dec](../architecture/results/night-28-dec.md)): when 1,181 places in doubt on six known houses were cut to 50 questions, those held only 57% of the known error, and two doubts were lost.
Few questions and catching the errors pull against each other. This is the hardest work in the product.

## Open, for Florin

- **How many questions.** Ten a job at most is accepted ([ADR 0212](../decisions/0212-one-run-with-human-gates-before-more-reading-rules.md)); the limit grows with the size of the house (agreed 31 Dec 2026); by how much is open.
- **What the person sees**: a screen, or a chat with Claude, as today.
- **Steps 7 and 8**: what the person does with the draft, step by step.
