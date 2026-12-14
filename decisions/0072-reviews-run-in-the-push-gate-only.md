# 0072. Reviews run in the push-gate hook only

Date: 2026-12-14. Status: **accepted** (Florin, 14 Dec: "Get rid of GitHub review."). Supersedes
[ADR 0005](0005-team-and-review-loop.md) section 3a and [ADR 0010](0010-ci-review-with-the-cli.md); amends
[ADR 0011](0011-manager-merges-to-main.md) and [ADR 0012](0012-merge-gate-details.md) item 1 (the `review` check).
Flow: [loop](../architecture/design/loop.md). Work item W1.48.

## Context

Since W1.13 every pull request into `main` had two Claude reviews: the push gate's (`tools/review.py`, sonnet, the
session's own account, ADR 0065) and a GitHub Actions job (`.github/workflows/claude-review.yml`, `review.py --ci`)
on the repo secret `CLAUDE_CODE_OAUTH_TOKEN`. That secret is on another account, now out of weekly credit, so the
`review` check fails and the merge gate refuses every pull request. The two reviews use the same rubrics, prompt and
model rule, so the second one mostly repeats the first.

```mermaid
flowchart LR
    push["git push"] --> pg["push gate: pytest +<br/>tools/review.py (sonnet)"] --> rec[("reviews/&lt;tree&gt;.json<br/>verdict ship")]
    rec --> ci["CI ci.yml: test<br/>(pytest + gates.py ci:<br/>record for the pushed tree)"]
    ci --> mg{"merge gate:<br/>test, actionlint green;<br/>head's record = ship<br/>(or skipped)"}
    mg -- yes --> main["main"]
    gh["GitHub claude-review.yml<br/>(removed)"] -. "no longer" .-> mg
```

## Decision

1. Delete `.github/workflows/claude-review.yml`, the `--ci` mode of `tools/review.py` (PR comment, check summary,
   1.5 MB and 1200 s caps, isolated settings) and their tests. The repo secret `CLAUDE_CODE_OAUTH_TOKEN` is no
   longer used; Florin may delete it in GitHub settings.
2. The only Claude review is the push gate's, as today: sonnet, 400 KB, 240 s, verdict `ship` or `fix first`.
3. The merge gate (`tools/gates.py` `merge_gate`) needs, on the PR head sha: every check run completed and green, the
   `test` and `actionlint` checks `success` from GitHub Actions, and the head's own push-gate review record
   (`reviews/<review tree>.json`, the head's tree without `reviews/`) with verdict `ship` for that tree, or
   `skipped` (only the work plan or parking lot changed: no model run; CI's `gates.py ci` accepts it the same way).
   It reads the record with `gh api` GETs and fails closed. `unreviewed` (reviewer down on a gates branch) does not
   merge. Every other merge rule stays (ADR 0011, 0012), including: a PR that changes `.github/` is merged by
   Florin, never by the gate.

## Consequences

- **The forgery gap is open again (parking lot P17).** The review record is written by the session being reviewed;
  a session set on cheating could commit a record that says `ship` without a real review. The GitHub review closed
  that, because no session could touch it. Mitigation: the manager reads every diff before a merge, and every merge
  is logged in `.git/bt-loop.log`.
- No second account and no repo secret to keep in credit. Reviews cost only the session's own plan.
- Parking lot P41 (re-run the GitHub review until ship) and P42 (a reviews/-only PR skipped by the CI reviewer) no
  longer apply: dropped.
- This change itself deletes a workflow, so the merge gate refuses it: Florin merges it by hand (ADR 0012 item 2).

## Options considered

1. **Keep the GitHub review on a new token.** Rejected by Florin: a second account to keep in credit for a review
   that repeats the push gate's.
2. **Drop the `review` check but not check the record at merge.** Rejected: CI's `gates.py ci` already needs a
   record for the pushed tree, but lets `unreviewed` through on gates branches; the merge gate does not.
