# 0002. Work tracking in the repo, not GitHub issues

Date: 2026-12-01. Status: accepted.

## Context

We need one list of work. Agents read it, briefs cite its item IDs, and hooks check commit messages against it.

## Decision

- The work plan is `requirements/workplan.md`, with item IDs (`W1.2`). Shortcuts are in
  `requirements/parking-lot.md` (`P3`). IDs are never reused.
- No GitHub issues for now.
- Later, pilot firms may report problems as GitHub issues, or by message. The manager copies each into the work plan
  or parking lot with an ID, and links the issue.

## Options considered

1. GitHub issues as the main list. Rejected for now: a second source of truth; agents in this environment reach
   GitHub only through REST calls, slower than reading a file; issues are not versioned with the code.
2. A project board (Monday.com or similar). Rejected: the same, plus another account.

## Consequences

- The work plan must stay short. Finished items are removed; git history keeps them.
