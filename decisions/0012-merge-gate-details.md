# 0012. Merge gate details: skipped checks, .github changes, caps, sha pin

Date: 2026-12-01. Status: **accepted** by Florin on 2026-12-01, in chat with Andrei ("Yes"). Amends ADR 0011 (accepted), whose rule "every check run completed with
success" did not match the gate as built (W1.22) and reviewed (principal engineer: ship 802d00b). The Claude review on
pull request #1 found the mismatch.

## Decision

1. **Skipped checks are allowed** when the job does not run for that event (for example the integration-branch
   cleanup job). The checks `test`, `actionlint` and `review` must each be **success**, from GitHub Actions.
2. **A pull request that changes anything under `.github/` is never merged by Andrei.** Florin merges it himself,
   because a pull request could change the workflow that reviews it.
3. **Caps:** fewer than 300 changed files (300 or more is refused) and at most 100 check runs (the gate reads one
   page of 100 and refuses if it cannot read every run). Fail closed.
4. **Optional sha pin:** the merge command may add `-f sha=<head>` so GitHub refuses if the head moved. Making it
   required is parking lot P39.

## Consequences

- loop.md, tools/gates.py and this ADR now say the same thing.
- Pull request #1 was merged by Florin with this mismatch open; this ADR closes it.
