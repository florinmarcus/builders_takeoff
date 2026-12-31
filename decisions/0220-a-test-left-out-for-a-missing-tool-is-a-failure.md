# 0220. A test left out for a missing tool is a failure on GitHub

Date: 2026-12-31. Status: **proposed**; accepted when Florin merges its pull request.
Design: [the gates](../architecture/design/gates.md#no-test-is-left-out-for-a-missing-tool-w1473).

```mermaid
flowchart LR
    t["a test needs a tool<br/>that is not installed"] --> w{"where?"}
    w -- "GitHub (CI)" --> f["fails"]
    w -- "push gate" --> n["skips, and the gate<br/>says how many"]
    w -- "a person's machine" --> s["skips, as before"]
```

## Context

CI and the push gate installed only the `dev` group. The tests that read a PDF skip themselves when `pymupdf` or `numpy` is missing, so about 200 of them never ran there, the whole run from PDF to draft among them. The check was green all the same.

## Decision

1. GitHub's test job is the wall: CI installs the `bim` group.
2. It runs pytest with `--no-missing-tools` (`tests/conftest.py`): a test, or a whole file, skipped for a missing tool fails. A skip for another reason, such as "Windows only", stays a skip.
3. The push gate keeps its test set and its time. It says in one line how many tests it left out for a missing tool, and that GitHub runs them.
4. The tests run in two halves side by side on GitHub, so the wait does not grow: 6 min 43 s and 8 min 28 s in the first two runs, inside the 6 min 25 s to 9 min 34 s of before. The check named `test` is green only when both halves are.
5. Without the option nothing changes: a person without the group still skips.

## Not chosen

- The group in the push gate too: 7 min 58 s of tests in place of 3 min 56 s on a 4-core machine, at every push. Nothing reaches `main` without a green GitHub job, so the push need not wait for the same tests.
- Only installing the group: the next tool somebody forgets would be silent again.
- Failing on every skip: a test for Windows alone can never run on Linux.
- One job on all cores: 8 min 40 s to 12 min 59 s on GitHub, against 6 min 25 s to 9 min 34 s before.

## Consequences

- A push can pass and GitHub then be red. The developer waits for GitHub before saying a piece is done.
- `pytest -m bim` still runs by hand.
