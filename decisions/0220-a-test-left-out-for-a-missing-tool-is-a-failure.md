# 0220. A test left out for a missing tool is a failure

Date: 2026-12-31. Status: **proposed**; accepted when Florin merges its pull request.
Design: [the gates](../architecture/design/gates.md#no-test-is-left-out-for-a-missing-tool-w1473).

```mermaid
flowchart LR
    t["a test needs a tool<br/>that is not installed"] --> w{"where?"}
    w -- "CI, push gate" --> f["fails"]
    w -- "a person's machine" --> s["skips, as before"]
```

## Context

CI and the push gate installed only the `dev` group. The tests that read a PDF skip themselves when `pymupdf` or `numpy` is missing, so about 200 of them never ran there, the whole run from PDF to draft among them. The check was green all the same.

## Decision

1. CI and the push gate install the `bim` group.
2. Both run pytest with `--no-missing-tools` (`tests/conftest.py`): a test, or a whole file, skipped for a missing tool fails. A skip for another reason, such as "Windows only", stays a skip.
3. Without the option nothing changes: a person without the group still skips.

## Not chosen

- Only installing the group: the next tool somebody forgets would be silent again.
- Failing on every skip: a test for Windows alone can never run on Linux.

## Consequences

- The push gate stops a branch that does not have `tests/conftest.py` yet: pytest does not know the option. Merge `main` into the branch.
- `pytest -m bim` still runs by hand.
