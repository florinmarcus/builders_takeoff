# 0130. The person who uploads a job says which work is theirs, and the answer is saved

Date: 2026-12-28. Status: **accepted** by Florin on 28 Dec 2026. Asked: "Shall we ask the uploader which work is yours, instead of working it out from the sheets?"
Florin: "is fair to ask for some advice. But save it so we won't ask every time". Points 3 and 4 are the manager's reading of it; Florin can change them.
Brief: [W4.15](../requirements/briefs/W4.15.md). Design: [discovery](../architecture/design/discovery.md). Not built.

```mermaid
flowchart LR
    ask["first job: one short question,<br/>which work is yours?"] --> saved[("saved in the<br/>firm's storage")]
    saved --> show["next job: starts from it,<br/>and shows it"] --> job["this job's scope"]
    change["changed for this job"] -.-> job
    notes["notes on the sheets,<br/>'by others'"] -. "shown beside it" .-> job
```

## Context

[ADR 0126](0126-the-job-decides-what-is-read.md) finds the scope on the drawings, and asks where they are not sure. [A count of 28 Dec](../architecture/results/fresh-measure.md): no sheet rules out a
whole kind of work (0 of 170 cells, ten jobs by 17 kinds). Nine notes rule out parts of one, on 3 jobs. So the sheets cannot say it, and a person can.

## Decision

1. The scope of a job comes from one short question to the person who uploads it.
2. The answer is saved in the firm's storage. The next job starts from it, and it is not asked again unless it is changed.
3. Each job **shows** the saved answer, and it can be changed for that job. It is a default for a choice, not a rule about the firm.
4. The job still decides: nothing is ruled out silently, not sure means in, and a note such as "by others" is shown beside the answer.

## Consequences

- Changes ADR 0126 in part: where the scope comes from. Its rules on what is ruled out stand.
- Not settled: whether a change made for one job also replaces the saved answer.
