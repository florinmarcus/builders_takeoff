# 0228. A change is replayed on the known houses, and every room that moves is named

Date: 2026-12-31. Status: **proposed** (Florin asked for a baseline on 31 Dec 2026; the shape is the architect's, after a red team, on #438).
Brief: [W1.486](../requirements/briefs/W1.486.md). Design: [replay](../architecture/design/evals.md#replay).
Stands beside [ADR 0118](0118-a-reader-change-is-compared-by-job.md), which says whether a reading got better.

## Context

A room can vanish and the total still look right. With the same saved answers of the AI there is no chance in it, so every room that moves is the change's own doing. But the answers are tied to numbers that our
code gives out: two wall strips swapped by hand made two rooms one of 17 m2, "sure", with no error. And new code asks things the AI was never shown.

## Decision

1. A change that can move a measurement is replayed on the known houses before it merges. Each room is the same, moved, or not comparable. Every room that moved is named, and nobody calls it chance.
2. Saved answers go by place, never by number. What has no match, or two, is "not comparable", and that is never green.
3. Each version runs its own steps. Only the AI is stood in for, at the one command every step calls. A call it was never asked fails the replay.
4. Two comparisons: `main` as it is now decides; the fixed baseline, `dcd6f546`, shows how far we have come.
5. A loss is accepted by the product owner, by room, in writing.

Not taken: starting an old run again (it skips every step that is done, and passes); a list of steps of the tool's own (it goes stale as files move); McNemar over the rooms of a replay (rooms of a house go wrong together).

## Consequences

- It says nothing of right or wrong, and nothing of new houses. That is step 1b.
- A new prompt or picture needs a new look by the AI: here it can only be told.
- The rows of real houses are the layout of real drawings. They stay out of this repo.
