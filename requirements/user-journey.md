# The user journey: from a folder of PDFs to a draft the estimator trusts

**What this page is for:** what the person sees and does, step by step. Asked for by Florin, 30 Dec 2026; written by the product owner. It says what we want, not what is built: the last column says that. How the
steps work inside: [the single run](../architecture/design/run.md), [discovery](../architecture/design/discovery.md), [questions](../architecture/design/questions.md).

```mermaid
flowchart TD
    up["1. Upload the PDFs"] --> scan["2. We scan them"] --> big["3. We say what the job is"]
    big --> scope{"4. Whole job,<br/>or which part is yours?"}
    scope --> m["5. We measure,<br/>into the BIM model"]
    m --> un{"unsure, or<br/>likely wrong?"}
    un -- "yes: stop and ask,<br/>there and then" --> ans["6. The estimator answers"] --> m
    un -- "no" --> more{"more to<br/>measure?"}
    more -- yes --> m
    more -- no --> d["7. The draft,<br/>open doubts marked"] --> est(["the estimator<br/>checks it"])
```

## The idea

**The hard part is not the measuring. It is knowing where we are unsure or likely wrong, and bringing a person in there** (Florin). We will never be right on our own every time. If every place where we could go
wrong is found and shown, the product is solid.

## The steps

| | Step | The person | We | Today |
|---|---|---|---|---|
| 1 | Upload | puts the job's PDFs in | keep them in the firm's storage | by hand |
| 2 | Scan | waits | read what each sheet is: floor, elevation, section, schedule; what is missing | on a saved branch |
| 3 | The job in a few words | reads it, corrects it | say what it is: a new build, an extension, a high-end refurbishment; how many floors; what we found, what we can and cannot measure | not built |
| 4 | The scope | says: the whole job, or a subcontractor's part, and which | start from the firm's last answer, and measure only that part | asked by hand in the single run (PR 291) |
| 5 | Measuring | does other work; sees how far it is | build the BIM model piece by piece; every quantity comes from it | pieces, being joined |
| 6 | Questions as they arise | answers on a picture, one at a time, or "I don't know" | stop what stands on the doubt, ask, go on from there; go on with what does not | three fixed stops in PR 291 |
| 7 | The draft | checks it, opens any mark | give the list, with what is measured, assumed, asked and not measured | built, for what the list holds |

## The rules

1. **Ask when the doubt arises, not all at the end.** A wrong scale found at the end spoils everything after it. Asking only at the end and running alone would be nicer; it is too much risk for work this complex.
2. **Only the person's time is scarce.** Five hours of running is fine if the person is needed for about 20 minutes of it. They can then have two or three jobs going at once. Both figures are Florin's examples, not measured.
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

- **How many questions.** Ten a job at most is accepted ([ADR 0212](../decisions/0212-one-run-with-human-gates-before-more-reading-rules.md)); asking as doubts arise may need another limit: minutes a job, such as 20, in place of a count.
- **What the person sees**: a screen, or a chat with Claude, as today.
- **Steps from Florin's first talk with the manager** are to be checked against this page.
