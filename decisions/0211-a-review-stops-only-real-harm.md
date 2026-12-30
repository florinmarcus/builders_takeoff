# 0211. A review stops only real harm

Date: 2026-12-30. Status: **proposed**; accepted when Florin merges its pull request. Florin, 30 Dec 2026: "Maybe we should disable the gates. I don't know. I feel like this is just bureaucracy, it's not real stuff", and yes to the manager's list of what to keep and what to drop.
Design: [the gates](../architecture/design/gates.md#the-gates), "What stops a change".

```mermaid
flowchart LR
    k["KEPT: no firm files or secrets,<br/>all tests, one review"] --> main[("main")]
    d["DROPPED: small remarks stop work,<br/>two tries close a branch,<br/>a review to save work"]
```

## Context

That morning the same review found two real holes (a secret could go up unseen; a drawing with a long dash in its name passed the check for firm files) and then closed the branch over a file name in a test that Windows does not allow. All findings weighed the same.

## Decision

1. The reviewer gives each finding a kind. A wrong number, lost data, a leak and a crash stop the change. All else is a remark.
2. Code, not the model, turns kinds into the verdict. A finding with no known kind is a failed review, never a pass.
3. Remarks stay in the review record and are listed by `python tools/review.py --remarks`. The manager reads them before a merge.
4. Two "fix first" in a row no longer close a branch.
5. The Stop hook asks for the push of your own commits only, never of those already on `main`.

This replaces the failed-review cap of [ADR 0005](0005-team-and-review-loop.md), section 3. The firm-file and secret checks, the tests, CI and the merge gate stay as they were.

## Not chosen

- Switching the gates off: the repo is public, and that morning's two holes were real.

## Consequences

- More small faults reach `main`: missing tests and pages out of step with the code. They are written down, not lost.
- The reviewer can give a real fault the kind "remark". It is told to take the kind that stops when in doubt.
