# 0219. The ten questions of the third stop each change something, and each is asked once

Date: 2026-12-31. Status: **proposed** (the manager said yes to the first point on 31 Dec).
Brief: [W1.471](../requirements/briefs/W1.471.md). Design: [which doubts](../architecture/design/run.md#which-doubts), [one fact](../architecture/design/questions.md#one-fact). It narrows [ADR 0212](0212-one-run-with-human-gates-before-more-reading-rules.md): ten a job stays the most.

## Context

On two known houses the first three of the ten questions changed no number whatever the answer (all new? which finishes? which wall type?), and two asked of one room twice in other words. The draft then printed a yes and a no on one line.

## Decision

- A question is asked only where its doubt makes a number of this draft a guess, read off the list's own lines. It counts also where our code cannot work the true answer in yet.
- One exception: "is it all new work?" is always asked, and first. No line moves by it, but nothing we read says that a wall is existing: not asked, it would pass for new in silence. Till a person says "all new", the draft's first sheet says that some of it may be existing or to be demolished.
- What moves no number is told on the draft's first sheet, "To confirm", once a job. Its question stays in the draft.
- Two questions that set the same two sizes of one room side by side are one, and one answer goes on both; the first sheet says so.
- The flat ceiling is one question for the whole job, answered for all or room by room: flat below and sloping in the loft is one answer. The question says so. No kind with an answer that takes something off is ever one question for the job, and a stair is asked on each floor.
- Of the same size, a question with an answer the code can use comes first.

Not taken:
- **only questions with an answer that moves a number in our code today**: most answers are only written down, so a drawn house would be left with none;
- **"existing" searched for on the sheets**, to ask only then: a word missed is a silent mistake;
- **a run of the list for each answer**, to see what moves: 15 runs for 7 questions on a drawn house, and it says no more than the lines do;
- **leaving out one of the two wordings where it is made**: the reading rules are frozen, and the draft must still hold every doubt.

## Consequences

- With no answer no line, number or doubt of the draft changes; its first sheet has up to three sentences more.
- If one floor is read again, an answer on the ceilings of all floors is not used and is asked again.
