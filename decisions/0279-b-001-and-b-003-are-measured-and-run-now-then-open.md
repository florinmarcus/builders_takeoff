# 0279. B-001 and B-003 are measured and run now, and open once that one score is told

Date: 2027-01-02. Status: **accepted** (Florin, 2 Jan 2027, in the product owner's chat: "I don't want those two locked. I want them to be used actively right now, because [the second firm] will give us more jobs. I think it's more important to use those two jobs to validate where [it] sits rather than hold them back at this stage."). The order below is the team's, told to Florin there. Takes the place of [ADR 0269](0269-b-001-and-b-003-are-scored-by-sessions-apart.md), and of steps 1 to 3 in [ADR 0278](0278-b-001-goes-to-a-market-product-after-our-blind-run.md). Item W1.576.

## Context

ADR 0269 kept both shut until the release is frozen. Both need a measure of ours and a run before anybody can learn from them, and nothing in that has to wait for the freeze.

## Decision

| When | B-001 and B-003 |
|---|---|
| **Now** | our own measure, and our tool's two readings on today's `main`, are made beside each other, each by a session that sees nothing of the other. Both are sealed, then scored. Developers open nothing of them and hear no room, place or size |
| **Once that score is told** | open jobs to learn on, as B-002 and B-004 are |
| **Always** | the firm's own take-offs, quotes and prices stay shut: the truth is our own measure |

- That first score is the only blind one. A later run on the frozen release is told as a run on a known job.
- Of B-003, which is large, the floors are picked by a rule written down before anybody opens it.
- `SHUT` in `evals/keep.py` lets both through from today, as the runs could not keep themselves otherwise. `HOLDOUT` in `evals/run.py` still holds them: it guards the firm's own take-offs.
- The market product gets B-001 once our measure and our run are sealed, and no longer waits for the freeze. All else of ADR 0278 stands: one run, the sum, names off the sheets, the log, Florin's go; B-003 never.
- F-003, F-006 and F-010 stay shut.

## Price

From that score on we have no unseen job of the second firm. Of the next ones it gives, half stay shut ([ADR 0231](0231-half-of-each-new-batch-is-shut.md)). And no code stops a developer from opening the two before the score is told: until then it is a rule only.
