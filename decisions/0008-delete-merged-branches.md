# 0008. Merged branches are deleted, by CI

Date: 2026-12-01. Status: **accepted** by Florin on 2026-12-01, in chat with Andrei ("Yes"). He asked for it: "make sure merges
delete branches after merge, enforce this somehow". First automatic run on 2026-12-01 deleted six merged branches.

## Context

Worker branches pile up after Andrei merges them. Deleting them by hand gets forgotten. The push gate blocks
`git push --delete` and `gh api` writes to refs (ADR 0005), rightly, so a session cannot delete branches today.

## Decision

```mermaid
flowchart LR
    m["Andrei merges a worker branch<br/>and pushes the integration branch"] --> test["CI tests"]
    test -- pass --> ci["cleanup job"]
    ci --> sel{"claude/* branch,<br/>tip already in the integration branch,<br/>not just created?"}
    sel -- yes --> del["delete with a lease on the checked tip;<br/>tip moved = skip and log"]
    sel -- no --> keep["keep"]
    del --> chk{"merged-branches --check:<br/>any merged claude/* branch left?"}
    chk -- yes --> red["CI fails"]
```

1. **Automatic, after the tests pass:** on every push to the integration branch, a cleanup job deletes every remote
   `claude/*` branch whose tip is an ancestor of the integration branch. Never the integration branch or `main`. A
   branch whose tip is on the integration branch's first-parent line (just created, no work yet) is kept. Each delete
   carries a lease on the tip that was checked (`--force-with-lease=refs/heads/<b>:<sha>`): if the tip moved, the
   delete fails and is logged, so newly pushed work is never removed. The job uses `GITHUB_TOKEN` with
   `contents: write` only, and lists each deleted or skipped branch in its summary.
2. **Check:** after the deletes and a fetch, `gates.py merged-branches --check` fails while any merged `claude/*`
   branch is left.
3. **Manual fallback:** the push gate allows `git push --force-with-lease=refs/heads/<b>:<sha> origin --delete <b>`
   as its own Bash call, only for `claude/*` branches (not the integration branch or `main`) that are fully merged
   after a fetch, with `<sha>` the checked tip. Everything else stays refused. Each delete is logged.
4. Florin ticks "Automatically delete head branches" in GitHub for his own merges into `main`.

## Options considered

1. Andrei deletes by hand. Rejected: not enforced.
2. Let sessions delete any branch. Rejected: a session could delete unmerged work.

## Consequences

- This loosens the push gate in one narrow, checked way, and gives one CI job write access to refs.
- Built by the loop engineer on `claude/gates-w1.13` (brief W1.13-W1.12, "Added" section).
