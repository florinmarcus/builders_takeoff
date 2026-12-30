# The single run: from a job's drawings to a draft, stopping only where a person decides (W1.451)

**What this page is for:** the one command that joins the pieces, and its three human gates. **Designed, not built.** Why: [ADR 0212](../../decisions/0212-one-run-with-human-gates-before-more-reading-rules.md).

> Where am I: [architecture](../ARCHITECTURE.md) → [the route](bim.md) → **this page**. The first gate's scope: [discovery](discovery.md). The questions: [questions](questions.md). The end: [the draft](draft.md).

```mermaid
flowchart LR
    pdf[("the job's PDFs")] --> g1{"GATE 1<br/>right sheets?<br/>which work is yours?"}
    g1 --> sc["code proves the scale,<br/>finds walls and rooms"] --> g2{"GATE 2, a floor at a time<br/>right scale?<br/>right outline?"}
    g2 --> bim[("BIM model,<br/>quantities")] --> g3{"GATE 3<br/>the biggest doubts,<br/>ten a job at most"}
    g3 --> out["draft take-off,<br/>the rest marked on it"] --> est(["the estimator<br/>checks it"])
    g1 & g2 & g3 -.-> clock[("minutes a person<br/>spent, by gate")]
```

## What each gate shows and takes

| Gate | A person sees | A person answers | With no answer |
|---|---|---|---|
| 1. Sheets and scope | the sheets, each with its floor; the kinds of work | yes, or the right sheet for a floor; which work is theirs | the run waits |
| 2. Scale and outline | one picture a floor: the outline over the plan, and one printed size beside what we measure for it | yes; another scale; "outline wrong", with the place | that floor is not measured, and the draft says so |
| 3. Biggest doubts | one doubt at a time, on a picture, the most money first; big and medium ones only, never a small one to fill up the ten | one of its choices, or "I don't know" | it stays a mark on its line |

The estimator's check of the draft is not a gate of the run: the draft is the end of it, always a draft.

## The rules

1. **Stop and go on.** The run writes a gate's question to a file and stops. The answer is a file too. Started again, it goes on from there and repeats nothing: no AI call and no question twice.
2. **A changed answer reruns what stands on it, and only that.**
3. **A person's scale is a number with a basis**: "given by a person", with the gate ([principle 4](../ARCHITECTURE.md#principles)). An outline is never drawn by the AI. A person who says it is wrong names the place. In the first version nothing mends it: that floor is not measured, and the draft says why and where.
4. **Never silent.** A floor that fails, a kind of work ruled out and one we do not cover each stand in the draft with the reason.
5. **The clock** counts from a question shown to its answer, by gate and floor, and apart from it the time a person spends on set-up by hand. Whoever shows the question (today the Claude session) writes both times, `shown` and `answered`, in the
   answer file; the time a question file was written is never used. A break is written as a pause and taken off. A time that is missing is "not timed", counted and shown as such, never taken as zero. No name of a person is kept.
6. **No firm is named in the code**, and the run knows no single job: what is true of one job stands in its own files, outside git.

## The first version

- Covers floors, ceilings, inside walls and inside doors ([ADR 0212](../../decisions/0212-one-run-with-human-gates-before-more-reading-rules.md)). Windows, outside walls, roofs, stairs and heights: "not measured".
- Sheet, plan box and scale may be given by hand at gate 1, in one file; the time counts as a person's. The [front door](discovery.md#what-exists-and-how-it-is-tested) that finds them is on a saved branch and comes later.
- The gates are files and pictures, shown to the person by a Claude session. There is no screen yet.
- It runs the rooms reading of today (`proto/w1232/`), one reading a floor, as it is. It changes nothing in what is found.

## Tests

On houses drawn by code, the AI's answers saved: the whole run from a PDF to the draft; a stop at each gate and going on; a changed answer; a refused floor named in the draft; the ten doubts cut by money.
