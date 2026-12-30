# 0214. At most four pieces of measuring work are open at once, held by the gate

Date: 2026-12-30. Status: **accepted** by Florin on 30 Dec 2026: "Okay, do it then", after "What's the point of shoving more instructions in if they are not enforced?" and "we'll slow down like crazy. If we serialize every work".
Design: [gates, open measuring work](../architecture/design/gates.md#open-measuring-work-w1459).

```mermaid
flowchart LR
    a["start, start, start"] --> b["about 65 branches<br/>nobody can join"]
    c["four open at most"] --> d["one lands"] --> e["the next starts"]
```

## Context

"Done means merged" and "one thing at a time" were written rules, and the manager broke both. What a gate held was kept. One piece at a time would be too slow.

## Decision

1. At most four unmerged branches that change `bim/` or `proto/`. Saved branches count, and a branch with its saved copy (the same item) is one piece. Saving itself is never refused, so no work is lost. Only a merge, or Florin deleting one, frees a place.
2. It is checked twice: when a session is opened, by the line `Work: measuring, <item>` or `Work: other, <what>` in its first message; and at every push, by the files it changes, whatever that line said.
3. All other work is free: the screen, pages, reviews, look-ups.
4. The branches from before this rule are not counted until one is picked up again.

## Consequences

- With four open, a fifth waits even when a developer is idle. Four is a guess; Florin can change it.
- Finished work that was never pushed is not seen. It is not reported as progress.
- A push now asks GitHub once more, a second or so, when it changes the measuring code.
