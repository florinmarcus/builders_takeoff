# 0250. One place starts the AI, and each question is recorded

Date: 2027-01-01. Status: **proposed**; accepted when its pull request is merged. Brief: [W1.514](../requirements/briefs/W1.514.md).
Design: [the one caller](../architecture/design/model-calls.md#the-one-caller-w1514), [minutes and calls](../architecture/design/run.md#minutes-and-calls-w1514).

```mermaid
flowchart LR
    r["bim/reader, bim/run"] --> a["ai/: the one caller"]
    m["the BIM model, the lists,<br/>the draft"] -. never .-> a
    a -. never .-> r
```

## Context

The reading started the AI by itself and gave up when it was busy, so a busy minute could lose a floor. `ai/` waited already, and the reading did not use it. No run said how long it took.

## Decision (the architect, 31 Dec 2026 and 1 Jan 2027)

1. One caller, in `ai/`. Only the reader and the run may import it; it imports nothing of `bim/`.
2. The reading's command stays word for word, the question its last word.
3. Busy: wait and ask the same again, four times. It is no second try of a refused answer.
4. `ai.jsonl` takes the place of `ai.json`: a line when a question is put and one when its answer is there. No money (Florin, 31 Dec 2026).
5. The house's minutes come from `clock.json`, which the run owns. The status file stays a file that the run never reads.

## Not chosen

- **The caller in `bim/reader/`**: the scorers would import the reader to ask a question.
- **One time for all**: the calls' seconds added up are more than the time that passed, as floors are read side by side.
- **The answer cache of `ai/`**: a second look must be a fresh one.

## Consequences

- A busy service can hold a question back for seven and a half minutes before the step stops.
- A new caller of the AI fails a test until it goes through here.
