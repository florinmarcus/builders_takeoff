# 0269. B-001 and B-003 are run and scored by sessions apart, and nobody builds towards them

Date: 2027-01-01. Status: **accepted** (Florin, 1 Jan 2027, in the architect's session: "I think you should unlock even the B001 and B003. We can still eval against them. Separate session ... We don't code towards them, right?"). Changes the holdout of the second firm ([its split](../architecture/design/second-firm-split.md)) for scoring alone. Item W1.576.

## Context

Two of the second firm's four past jobs were locked: nobody had opened them. They are the nearest we have to the first pilot's kind of job, and a lock that is never used tells nothing.

## Decision

| | |
|---|---|
| **May** | be measured by us, run by the tool, and scored, each by a session apart, the measure first and sealed before any run |
| **Developers** | never open them, and never hear a room, a place or a size: only net, gross, silent, and if it ran |
| **A cause seen there alone** | gets no rule. It counts as one more job for a cause that is seen elsewhere |
| **The firm's own take-offs** | stay shut, as ever: the truth is our own measure |
| **How often** | at milestones, not for each change. The first score is the one that counts most |

- **Never tuned on** stays true of both, word for word. F-003, F-006 and F-010 stay shut.
- `SHUT` in `evals/keep.py` still refuses both today. The commit that takes one off comes with its first run, when its measure is sealed.
- Of B-003, which has 334 pages, the floors are picked by a rule written down before anybody opens it.

## Price

Each score makes a job a little less blind, as what we do next is picked with its result in mind.
