# 0223. The run says what the job is before anything else, and a person confirms it

Date: 2026-12-31. Status: **proposed**. Shape: the architect's comment on [issue 340](https://github.com/florinmarcus/builders_takeoff/issues/340).
Brief: [W1.479](../requirements/briefs/W1.479.md). Design: [what the job is](../architecture/design/run.md#what-the-job-is-w1479). It builds the first part of point 2 of [ADR 0215](0215-a-screen-only-reads-and-gate-1-becomes-the-big-picture.md).

## Context

In Florin's trial the biggest problem was that nobody said what the job was: a new house in place of an old one. The planning papers said so on their first page.

## Decision

- **A question of its own, before the sheets**: the kind of job, the words of the papers with file and page, which pages show the old house, what is not in the draft. Six kinds: a new house on a clear plot, one in place of an old one, one beside a house that stays (added after a real house was none of the first five), an extension, a refurbishment, a mix.
- **The AI says what a numbered line says, from a closed list of facts; code makes the kind from the facts.** The architect's sketch had the AI pick the kind. Facts by line let code see that papers contradict each other, or say only a part, and then nothing is offered.
- **Two blind looks.** Where they differ, and it would change the kind, it is asked.
- **A drawing may raise the question, never answer it.**
- **A new house, with not a word of what stands there now, is asked**: "clear plot" would be a guess.
- **With `--no-answer` the run goes on, and the draft's first sheet says first that nobody confirmed it.** Else the run waits.
- **No word of the papers is kept** (the architect's way, so that rule 6 of AGENTS.md needs no exception): the run keeps the file, the page and the place of a sentence, reads the words off the PDF each time it shows the question, and the draft names paper and page. True of text: the pages of the sheets question are kept as pictures, as before.
- **A yes is to the kind of job.** The pages of the old house are named by their titles, and a title can be wrong. A floor taken from one stops at the sheets question.
- **A new house is the answer to "Is all of this new work?"**, and goes to the list by the way every answer goes. The other kinds hand on nothing, and the question is not asked again for them either: "some of it is there already" would take the doubt off. Every line and total of such a job is in doubt instead, by that one open question (P1217). This takes the place of the one exception in [ADR 0219](0219-ten-questions-that-each-change-something-each-once.md).

Not taken:
- **the kind out of a title block**: it often says it, but a job's drawings come from several hands and times. It is shown, and a person picks (P1213);
- **a list of words that decides**, with no AI: papers speak of rules, neighbours and past plans in the same words.

## Consequences

- A person answers one question more a job. Two AI calls a job, none where no paper speaks of a house or of building work and no drawing has words that may.
- Another file in the job's folder asks it again.
- After an extension, a refurbishment or a mix nobody is asked which walls are old: the first sheet says that all is counted as new (#372).
- A run begun before this is asked once, and keeps its readings.
