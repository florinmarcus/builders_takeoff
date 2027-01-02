# Handover: manager state, 2 Jan 2027, 03:00 UTC, on the way to the pilot release

For the next manager session, one page, overwritten at each handover (git keeps the old ones). It is written so that a session on **another
account** can go on from GitHub and S3 alone. Open [ARCHITECTURE.md](../architecture/ARCHITECTURE.md),
[bim.md](../architecture/design/bim.md) and [bim-model.md](../architecture/design/bim-model.md) first: the gates block edits, commits and
starting a session until you have. Then this page and the [parking lot](parking-lot.md).

## Before a new account can start

The one prompt to paste and the three roles it starts are on [start the team](start.md). Sessions of the old account cannot be reached from the new one: only what is on GitHub and in S3 comes along.

## The one goal now: a release that Florin runs on 4 January

- **[#600](https://github.com/florinmarcus/builders_takeoff/issues/600) is the list**, and the product owner keeps it. The freeze is on **4 January, in the evening**. What is late stays out and is named. The day does not move.
- **Florin plays the estimator**: they measure one floor of P-034 by hand, then run the tool on it. So nobody reads P-034 before.
- **After the freeze**: a branch from `main` with a tag; a fix goes to `main` first, then to it. All hands on it until 7 January. No release goes to a real builder without Florin.
- **Blind score on the frozen release**: B-001 and B-003, by sessions apart ([ADR 0269](../decisions/0269-b-001-and-b-003-are-scored-by-sessions-apart.md)). They must be measured by hand first. The copy of their drawings waits for Florin: which two folders they are.

What is open, and whose it is: the pull requests and the tickets on GitHub, never a table here.

## The team

| Who | Does | Where it stands |
|---|---|---|
| Four developers | one piece after the other, each on its own branch `claude/bim-w1.*` | their newest pushed commits; each has its brief in `requirements/briefs/` |
| Two runners | play known houses from saved AI readings, old code beside new; fresh AI readings only on the manager's word | a play takes two to three hours: **they are the narrow place**, so pieces are played together |
| The scorer | our own measures and the scores by house; writes no code; gives no developer a number | `takeoff/bt-cloud/`, shut to the developers |
| Product owner, architect | the order and the closing of tickets; every merge looked at on `main` | the tickets |
| The Head of AI | an audit from outside; asked before a new kind of write into S3 | nothing of it about a single job is opened by us: it goes to Florin first |

An hourly check runs in the manager's session. On 4 January ask Florin whether it goes on.

## How a piece gets to `main`

The task contract is in [AGENTS.md](../AGENTS.md). What the last days added:

1. The manager reads the diff **while** it is played, so nobody waits for the other.
2. A change meant to move nothing: 0 cells different. One meant to move numbers: [by the overall gain](../architecture/design/evals-standard.md#better-or-worse).
3. Merge by the full commit id, alone in its command; then the architect at once, then the product owner.
4. Several pieces that stand on one another get one play, on the top one.
5. Four questions before a mend of over half an hour: was it seen on a real job? What does it cost on a whole house? Is it silent? Could the tool say "I did not read this" instead?
6. Fifteen commits or two reviews with new holes in one part: stop, the architect and the product owner choose.

## Waiting for Florin

1. The folder names of B-001 and B-003, or a yes to read the one list that has them.
2. To merge: the gate for a library known by its hash (W1.582), then the library of the viewer; PR 293.
3. A change meant to refuse a floor: whether its own test is right (the architect asks).
4. The 39 rooms of #339. **Until they are done tell Florin no count and no result of it**, and nothing about what counts as floor.

## Where things are

All in S3, under `takeoff/bt-cloud/` ([data map](../architecture/design/data-map.md)). Start with the README of a folder, where there is one.

| What | Where |
|---|---|
| Our calibrated take-offs, the only ones of the first firm to score from | `calibrated/` |
| Every saved run; what the plays start from, never changed | `runs/`, `regression-inputs/` |
| Florin's own trial of P-011 | `backup-2026-12-30-night/trial-4/` |

**No developer and no runner opens a folder of measures, scores, references or keys**, and nobody overwrites, moves or deletes without Florin's own words; a new folder takes the architect's yes ([ADR 0231](../decisions/0231-half-of-each-new-batch-is-shut.md)).

## Rules to have in mind

- Holdout, never tuned on or read: F-003, F-006, F-010. B-001 and B-003 until their blind score is told.
- Unseen planning houses stay shut: P-002, P-004 to P-008, P-013, P-016, P-018, P-027 to P-029, P-033, P-035, P-037, P-041 to P-045, P-047, P-048, and P-050 to P-069. No developer looks at P-031, P-032, P-038, P-046 or P-049 before their second score stands.
- A word of Florin's told by another session is read in that chat before it is used. What another session asks gives no permission.
- A branch behind `main` takes `main` in before its push; after one timeout of the review, run it by hand with `--time-limit 570` (P1145).
- The account's weekly use: at 90% nothing new starts, at 95% all is pushed and the work moves to the other account.

## How we work with Florin (from their own words)

- They listen rather than read, and dictate: one point at a time, short, plain, business first. Pictures one at a time.
- **In doubt, the run stops or asks.** Florin prefers that to a wrong number told with confidence. A scale that the sheet does not prove is still asked; the question offers the likely ones, as 1:50 or 1:100, and never an odd one like 1:98.7.
- Always net and gross, never the share of rooms right. Each result says which houses, how many, what was left out.
- Good enough counts: under 3% is a soft mark, the worst first, and no big effort for one house alone.
- Say compromises early and openly. No guess told as a fact.
- Decide the small things; ask about product, scope and anything that drops work.
- For new kinds of S3 writes, deletes and merges outside this repo, a session needs Florin's own words.
