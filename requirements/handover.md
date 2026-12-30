# Handover: manager state, 30 Dec 2026, night

For the next manager session, one page, overwritten at each handover (git keeps the old ones). It is written so that a session on **another
account** can go on from GitHub and S3 alone. Open [ARCHITECTURE.md](../architecture/ARCHITECTURE.md),
[bim.md](../architecture/design/bim.md) and [bim-model.md](../architecture/design/bim-model.md) first: the gates block edits, commits and
starting a session until you have. Then this page, the [work plan](workplan.md) and the [parking lot](parking-lot.md).

## Before a new account can start

1. The Claude GitHub app is on this repository, for that account.
2. A cloud environment for this repository. No setup script of ours is needed: `uv sync --group bim` in the session does it.
3. AWS: Florin logs the session in, `aws login --remote --region eu-west-2` ([data map](../architecture/design/data-map.md)). Test it by listing, not by writing.
4. Sessions of the old account cannot be reached from the new one. Only what is on GitHub and in S3 comes along.
5. The first message, to paste:

> You are the manager of builders_takeoff. Read requirements/handover.md first, then the pages it names. Tell me in five short lines where we are and what you do next. Start nothing before I say yes.

## Where we are

```mermaid
flowchart LR
    pdf["a folder of PDFs"] --> g1{"stop 1:<br/>the right sheets?"} --> rd["rooms, inside walls,<br/>doors, stairs"] --> g2{"stop 2:<br/>is it right?"} --> list["quantities,<br/>with doubts"] --> g3{"stop 3:<br/>ten questions<br/>at most"} --> draft["draft take-off"]
```

- **One command goes from drawings to a draft**, with three stops for a person: [the single run](../architecture/design/run.md). Two real houses, P-012 and P-011, [went through it](../architecture/results/first-real-run.md).
- **How right it is, on 13 houses it was worked on:** floors 0.8% over net, 4.7% wrong gross; before the joined rooms work 3.2% under and 10.5% ([house by house](../architecture/results/fresh-measure.md)). Against our own measure, not against an estimator, and not proven on new houses.
- **Not covered yet:** outside walls, outside doors and windows in the draft, roofs, heights off the drawing.

## Open on GitHub

`main` was at `8286a86e` when this was written; trust GitHub, not this table.

| PR or branch | What | State |
|---|---|---|
| 299, `claude/docs-night-30-dec` | these pages | after the first run of both houses |
| 301, `claude/bim-w1.437` | ceilings cut by their lines, window heights; nothing on the list uses them yet | ready; after the first run of both houses |
| `claude/bim-w1.462` | landings and halls taken for a stair are counted, and asked | in work |
| `claude/bim-w1.446` | code finds the door and window schedules | in work |
| `claude/bim-w1.468` | a floor whose stairs step fails is listed all the same | in work |
| 293, `claude/gates-w1.459` | at most four measuring pieces open | **Florin merges it**, a gate file |
| 121, 271, 272, 288 | older work | nothing is closed before Florin has looked: [saved branches](saved-branches.md) |

## Next, in this order

1. Done: the stairs step (PR 300). **Its merge, `8286a86e`, is the safe commit to go back to.**
2. The trial session runs P-012, then P-011, once each on that commit. Nothing moves `main` until both are done.
3. Then the ready pieces go in one at a time, until 05:00 UTC on 31 Dec: 299, 301, W1.468, W1.462, W1.446, W1.447. A piece that breaks the run is taken back by a PR.
4. Both houses run once more on the last `main`, and P-011 waits at stop 1. **Florin tries the run on that commit**, and `main` stands still until the trial is over.
5. Florin labels 38 rooms by eye, not knowing which outline is ours (part 1), then the whole of F-012 (part 2). Part 1 before part 2, and only after the trial. Then the reference is mended, all houses are scored again, and a decision record puts Florin's eye above our AI measure.
6. Beside all this, one session each, never two in `bim/joblist/held.py` at once: W1.462, W1.447, W1.446. W1.458 comes before any new rule in `main()` of `proto/w1232/build.py`.

The rest is in the [work plan](workplan.md).

## Waiting for Florin

1. The trial, the labels, and PR 293.
2. The saved branches: what may be dropped; and `claude/saved-bim-w1.254-finder`, an older copy, to delete.
3. A word on ADR 0215 (the single run) and on W1.398 with ADR 0187.
4. A new job from a firm, **opened by nobody** before the blind test; an estimator for half a day, for the timed test.

## Where things are

All in S3, under `takeoff/bt-cloud/` ([data map](../architecture/design/data-map.md)).

| What | Where |
|---|---|
| Our calibrated take-offs, the only ones to score from | `calibrated/` |
| What stood on the sessions' machines, up to 30 Dec morning | `backup-2026-12-28/`, `backup-2026-12-30/` |
| Tonight's readings and scores by house, the labels and, apart, their key | `backup-2026-12-30-night/tester/` |
| The run folders of P-012 and P-011, and the note for Florin | `backup-2026-12-30-night/trial/` |

Both are there and were checked after the upload (30 Dec, 22:20 UTC); start with each README. The trial folder holds the first runs, not those on `8286a86e`. **No developer opens a `reference/`, `key/`, `log/` or `scores_SHUT_to_developers/` folder.**

## Rules to have in mind

- For the night of 30 to 31 Dec only, Florin let the architect's session decide and merge in their place, but never a PR that changes `.github/`, gate files, `bim/reader/core/` or `tools/layers.json`: those stay Florin's (AGENTS.md, Branches and S3). It gives no other session anything, and ends in the morning.
- A missed score holds no merge; a wrong number, lost data, a leak or a crash does. Florin's own eye on pictures is the best measure.
- Both measurements stay: the known houses, and the full blind one ([ADR 0213](../decisions/0213-a-measurement-is-done-by-five-rules-and-measured-two-ways.md)).
- Holdout, never tuned on or read: F-003, F-006, F-010, B-001, B-003. Unseen planning houses: nobody opens any P-0xx but 003, 009, 010, 011, 012, 014, 015 and 017 before the second blind test.
- Push at each whole step, at least every hour. A branch behind `main` takes `main` in before its push; after one timeout of the review, run it by hand with `--time-limit 570` (P1145).
- A developer's session may push to its own branch only: a new piece is a new session, with its branch named at the start.
- The account's weekly use: at 90% nothing new starts, at 95% all stop and the work moves to the other account (Florin, 30 Dec).

## How we work with Florin (from their own words)

- They listen rather than read, and dictate: one point at a time, short, plain, business first. Pictures one at a time.
- Always net and gross, never the share of rooms right.
- Say compromises early and openly. No guess told as a fact.
- Every result carries its scope: which houses, how many, what was left out.
- Decide the small things; ask about product, scope and anything that drops work.
- The product owner keeps the one list of open tickets, sets their order, and closes a ticket only after checking it on `main`; the manager reports it done, with each mark's number (relayed by the product owner's session, 30 Dec).
- For new kinds of S3 writes, deletes and merges outside this repo, a session needs Florin's own words.
