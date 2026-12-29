# 0139. The AI says what a schedule heading we do not know holds

Date: 2026-12-29. Status: **accepted** (the manager, 29 Dec 2026, on Florin's rule: a few fixed rules in code, the rest to the AI by id, never a list of exceptions that grows).
Brief: [W1.316](../requirements/briefs/W1.316.md). Design: [inside doors](../architecture/design/bim-reader-job.md#inside-doors).

## Context

A door schedule's column counts only when every word of its heading is known. On one real job the heading names the structural opening and adds words of its own, so no size of the whole job is read.
One general rule would read it: a heading that names one kind and a size is that kind. The same rule reads "structural opening incl. lintel" and "leaf vision panel width" as the opening and the leaf.
The two differ in meaning only.

## Decision

1. Code still settles every heading whose words it knows. One that names one leaf or opening, a size, and words we do not know goes to the AI, by column id, once a schedule.
2. The AI says: structural opening, door leaf, neither, cannot tell. Code refuses a kind the heading does not name. Code reads every number.
3. A size read this way is `assumed`, with the heading as its question. It is never sure, and never takes the place of a size read without the AI.
4. Rejected: the general rule with a doubt and no AI. It takes sizes from a wrong column.

## Consequences

- One more AI call for a job with such a heading; none for the others.
- The estimator confirms the heading once for all its doors on a storey.
- No word is added to `door_words.json` for one firm's heading.
