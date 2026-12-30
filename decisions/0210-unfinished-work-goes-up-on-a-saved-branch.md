# 0210. Unfinished work goes up on a saved branch

Date: 2026-12-30. Status: **proposed**; accepted when Florin merges its pull request. Florin asked for it on 30 Dec 2026: "All this work that's not in GitHub branches is worrying me" and "I don't want to drop them. I still want to review them before we drop it".
Design: [the gates](../architecture/design/gates.md), "Saved branches".

```mermaid
flowchart LR
    old["one door to GitHub:<br/>the full review"] --> lost["work turned down<br/>stays in a container<br/>that can vanish"]
    new["a second door:<br/>saved, never merged"] --> kept["nothing is lost,<br/>main is as safe as before"]
```

## Context

Every push had to pass the tests and the review, and two "fix first" closed a branch name. So the work most in need of a second look was the work that could not leave its container.

## Decision

1. A branch named `claude/saved-*` goes up without tests, review or cap.
2. Firm files, secrets, gate files, and files under `reviews/` that are not review records are still looked for in every commit, and refused. A made-up record in the right form is not told apart, as on any branch (P17).
3. A saved branch is never merged: the merge gate refuses it and its CI is always red.
4. Work comes back on a new `claude/*` branch and is reviewed in full, against `main`.

## Not chosen

- Dropping the review, or raising the cap: weakens what guards `main`.
- Private storage only: safe, but nobody can read or compare it there.

## Consequences

- A person could still merge a red pull request by hand on GitHub: `main` has no branch protection (no paid plan). As before.
- Saved branches need looking through; each is kept or dropped by Florin.
