# 0257. Measured before the run: for new jobs only

Date: 2027-01-01. Status: **accepted** (Florin, 1 Jan 2027, to the architect's proposal: "Okay, yeah").

## Context

Our own measure of a job was sealed before every scoring, known jobs too, each time with conditions of its own. Florin asked what a seal is, and whether we make things too complicated.
On a known job a seal proves little: we built on it.

## Decision

- **A job the tool has never read:** measured first, by a session that builds nothing. The builders do not see the measure, and its hash stands on the ticket. That is all of it.
- **A known job:** no seal and no special conditions. The replay names the rooms that moved, not whether they are right; a moved room is held against a measure, made then if missing.
  What a replay cannot play (a prompt, pictures, the AI's version) needs fresh readings, scored against a measure.
- To Florin we say "measured before the run".

## Not changed

The shut jobs stay unopened ([ADR 0231](0231-half-of-each-new-batch-is-shut.md)), the seals already posted stand, and a firm's own take-off stays shut to the sessions that build and score
([ADR 0104](0104-firm-take-offs-read-only-by-the-answer-key-builder.md)).

How it is done now: [evals-standard.md](../architecture/design/evals-standard.md#what-we-compare-with).
