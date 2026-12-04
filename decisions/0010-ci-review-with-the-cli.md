# 0010. The GitHub review runs our own reviewer with the pinned CLI, not the action

Date: 2026-12-01. Status: **proposed**. Amends ADR 0005 section 3a (accepted), which named
`anthropics/claude-code-action`.

## Context

All our review logic is in `tools/review.py`: splitting by file, the code and context rubrics, the model rule, cost
and time caps, the record fields, and the brief lookup. The action runs one Claude call per step, so using it would
mean copying that logic into YAML, or reviewing only small diffs. The first pull request into `main` will be large.

## Decision

```mermaid
flowchart LR
    pr["Pull request into main"] --> wf["Workflow: install the Claude Code CLI,<br/>pinned to an exact version"]
    wf --> rv["python tools/review.py --ci<br/>(same code as the push gate)"]
    rv --> out["Verdict JSON in the check summary<br/>and as a PR comment"]
    rv -- "fix first, unavailable, too big" --> red["check fails"]
```

1. The workflow installs the Claude Code CLI pinned to an exact version and runs
   `python tools/review.py --ci --base <PR base> --branch <PR head>`, with the repo secret `CLAUDE_CODE_OAUTH_TOKEN`.
   Same rubrics, system prompt, read-only tools and caps as the push gate.
2. Permissions: `contents: read`, `pull-requests: write` (for the comment). Nothing else.
3. Fails closed: `fix first`, reviewer unavailable, or too big all fail the check.
4. Size: in CI only, the hard cap is 1.5 MB of diff and the cost cap $5 per run, because a pull request into
   `main` carries many items. Each run's cost goes in the summary and the action log (ADR 0009).

## Options considered

1. `anthropics/claude-code-action`. Rejected: one call per step; the review logic would be copied or cut down.
2. Keep the 400 KB cap in CI. Rejected for now: the first pull requests into `main` will be bigger.

## Consequences

- One reviewer for local pushes and for GitHub. A change to `tools/review.py` changes both.
- A large pull request into `main` can cost up to $5 to review.
