# 0269. B-001 and B-003 get one blind score on the frozen release, and are open jobs after it

Date: 2027-01-01. Status: **accepted** (Florin, 1 Jan 2027, in the architect's session: "I think you should unlock even the B001 and B003. We can still eval against them. Separate session"; and later the same night: "I think we should start using all 4 [of the second firm's] jobs. We'll ask for more jobs from [it], but I think it's helpful at this point to start using those as well."). When each is opened is the architect's plan, told to Florin. Changes the holdout of the second firm ([its split](../architecture/design/second-firm-split.md)). Item W1.576.

## Context

Two of the second firm's four past jobs were locked: nobody had opened them. They are the nearest we have to the first pilot's kind of job, and a lock that is never used tells nothing.

## Decision

| When | B-001 and B-003 |
|---|---|
| **Until their blind score is told** | measured by us first, and sealed; then run once, on the frozen release (ticket 600); then scored. Each by a session apart. Developers open nothing of them and hear no room, place or size |
| **After it** | open jobs to learn on, as B-002 and B-004 are |
| **Always** | the firm's own take-offs, quotes and prices stay shut: the truth is our own measure |

- B-002 and B-004 are in use now.
- `SHUT` in `evals/keep.py` still refuses both today. The commit that takes them off comes with that run, when their measures are sealed.
- Of B-003, which has 334 pages, the floors are picked by a rule written down before anybody opened it.
- F-003, F-006 and F-010 stay shut.

## Price

After that one score the second firm has no job left that we have not seen. New jobs, which Florin asks the firm for, are the next blind set.
