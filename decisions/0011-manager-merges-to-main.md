# 0011. Andrei merges into main when every check is green; the merged branch is deleted

Date: 2026-12-01. Status: **accepted** by Florin, in chat with Andrei: "merge it in the main, man. You don't need my
approval. As long as everything passes, merge the main and delete the branch." and "main is done, you do it".
Amends ADR 0005 (Florin merged to `main`) and ADR 0008 (the integration branch was never deleted).

## Context

`main` now exists (made by Florin from the integration branch, same commit). Today the push gate blocks every
session from merging pull requests (`gh api` writes to `pulls/*/merge`) and from writing `main`, on purpose.

## Decision

```mermaid
flowchart LR
    pr["PR: integration branch -> main"] --> ck{"all checks on the head sha<br/>completed and green?<br/>(tests, actionlint, Claude review)"}
    ck -- no --> stop["no merge; Andrei reports"]
    ck -- yes --> m["Andrei merges (merge commit)"]
    m --> del["CI deletes the merged head branch;<br/>next work starts a fresh branch from main"]
```

1. Andrei opens a pull request from the integration branch into `main` when a batch of work is merged there.
2. The push gate allows exactly one merge command: `gh api -X PUT repos/<repo>/pulls/<n>/merge -f merge_method=merge`
   as its own Bash call, only when the pull request's base is `main`, its head is a `claude/*` branch, and every
   check run on the head sha has completed with success, the Claude review included. The gate reads the checks
   itself, through the GitHub API, and fails closed (any error, pending or missing check = blocked).
3. After the merge, CI deletes the pull request's head branch, the integration branch included (ADR 0008 kept it
   before). Work then goes on in a fresh `claude/*` branch made from `main`.
4. `main` stays protected from direct pushes by the push gate. Only this merge path writes it.
5. Florin still sees every pull request and its Claude review, and can stop a merge by saying so.

## Options considered

1. Florin presses merge. Rejected by Florin: he does not want to approve each one.
2. Let sessions push to `main`. Rejected: no review, no checks.

## Consequences

- The Claude review on GitHub becomes the last gate before `main`; a red check means no merge.
- Built by the loop engineer as W1.22 (gate and CI change, principal engineer reviews).
