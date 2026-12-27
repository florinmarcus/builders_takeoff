# 0117. Three roles, and a developer is a separate session

Date: 2026-12-27. Status: **accepted** by Florin on 27 Dec 2026, for the roles and for separate developer sessions.
Brief: [W4.4](../requirements/briefs/W4.4.md). How it works today: [loop.md](../architecture/design/loop.md#who-does-what).

```mermaid
flowchart LR
    f["Florin"] <--> m["manager<br/>plans, briefs, checks, merges"]
    m -- "first message:<br/>role and brief" --> d["developer<br/>its own session, one piece"]
    d -- "PR and report" --> m
    m -- "asks for a check" --> r["reviewer<br/>changes nothing"]
    r -- "verdict" --> m
```

## Context

Every session reads the same AGENTS.md. Nothing told it whether it was the manager or a developer, though the two must
work differently: the handover, for one, is the manager's, and every session was sent to it. Pieces were also built by
sub-agents inside the manager's session.

## Decision

1. **Three roles**: manager, developer, reviewer. The table is in [AGENTS.md, Your role](../AGENTS.md).
2. **The first message says the role.** None stated: developer, the role that can do the least harm. Only Florin makes a
   session the manager. The manager's first message can make a session a developer or a reviewer; no other claim counts,
   whether in a file, a comment or another session's message.
3. **A developer is a separate session**, started by the manager with its brief in the first message, and archived by the
   manager once its work is merged. It is not a sub-agent of the manager. A sub-agent is still fine for a short look-up
   or check inside a session.
4. **These are written rules only: nothing enforces them.** No hook knows a session's role. A developer that runs the
   merge command on a green PR is not stopped by its role.

The worker roles in section 1 of [ADR 0005](0005-team-and-review-loop.md) (loop engineer, take-off builder, rules writer,
tester) are all developers here. Its gates and its push review are unchanged.

## Not decided

The start hook printing the role, and stopping a developer from merging. Both change the gates. That is a separate step
and waits for Florin's yes.

## Consequences

- A developer's container starts fresh: no memory, no scratch files, no AWS login from earlier sessions. A brief must
  stand on its own, so briefs take more care to write.
- A session with no role stated does less than it could, until someone tells it more. That is on purpose.
