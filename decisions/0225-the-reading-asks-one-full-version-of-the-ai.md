# 0225. The reading asks one full version of the AI

Date: 2026-12-31. Status: **proposed**; accepted when its pull request is merged.
Design: [the AI calls, one version](../architecture/design/model-calls.md#one-version-w1481).

```mermaid
flowchart LR
    f["a family name"] --> n["the newest that day:<br/>it changes with no commit"]
    v["one full version,<br/>in one place"] --> e["it changes by a commit<br/>and an evaluation"]
```

## Context

Every step of the reading asked the AI by its family name. A new version could read our drawings from one day to the next, and nobody would know: no commit, no score, no word in the draft.

## Decision

1. One constant holds the full version, beside the one function that asks. Every step takes it from there. A family name given by hand is refused.
2. The version fixed is the one that the family name gave on 31 Dec 2026, read off a real call's own output. So nothing changes that day.
3. An answer by another version, by more than one, or by none that is named, is refused like any wrong answer.
4. The reading's folder holds a record: the version asked for, and who answered each question. A reading begun by one version does not go on by another.
5. Another version is a change of the reader: a commit of its own, and the evaluation.

## Not chosen

- The newest version, whatever read the houses of our scores. The saved answers of the second blind test were counted: 617 of 617 looked at name the very version fixed here. They are not all the saved answers there are.
- The version in the floor's mark: every saved reading, and every answer a person gave on it, would be thrown away.
- Only a warning where another one answers: nobody reads it, and the numbers are in the draft by then.

## Consequences

- When a version is withdrawn, the reading stops with the reason, until somebody changes it on purpose.
- A stand-in for the AI in a test has to name its version.
