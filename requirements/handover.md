# Handover: manager state, 31 Dec 2026, early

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
- **How right it is, on 13 houses it was worked on:** floors 1.7% over net, 4.6% wrong gross; before the joined rooms work 3.2% under and 10.5% ([house by house](../architecture/results/fresh-measure.md)). Against our own measure, not against an estimator, and not proven on new houses.
- **Not covered yet:** outside walls, outside doors and windows in the draft, roofs, heights off the drawing.

## Open on GitHub

`main` is at `dcd6f546`, **the trial commit**; only pages may merge until Florin's trial is over. Trust GitHub, not this table. The tickets are GitHub issues: eight epics, one list, its rules in [epics.md](epics.md).

| PR or branch | What | State |
|---|---|---|
| 384, `claude/bim-w1.462` | one more test for landings and halls, from the drawings to the draft | green, merges after the trial |
| 386, `claude/bim-w1.446-misses` | the schedule finder's two misses mended, and much faster; the run does not use it yet | one gap to mend (door numbers with no letter), then the tester counts, then it merges |
| `claude/saved-w1.469-stop1` | stop 1 proposes the schedules found | built; waits for 386 and its count |
| `claude/saved-w1.472-rest` | the rest of the plain words at stops 2 and 3 | built; its whole suite and a review still to run |
| `claude/saved-w1.447-outside-doors` | outside doors on the list | next piece; four files clash with `main` |
| W1.473, issue 383 | GitHub runs the tests of the whole run | built, **not on GitHub**: its session may not push its branch until Florin allows it there |
| 293, `claude/gates-w1.459` | at most four measuring pieces open | **Florin merges it**, a gate file |
| 121, 271, 272, 288 | older work | nothing is closed before Florin has looked: [saved branches](saved-branches.md) |

**A green tick on GitHub does not say that the run works.** Its test job lacks the bim tools, so about 200 tests skip themselves, those from PDF to draft among them. Until W1.473 is in: no merge without the whole suite run with `--group bim` on the exact head joined with `main`, its passed, skipped and commit named in the PR.

## Next, in this order

1. Done in the night: W1.446, W1.470, W1.462, W1.471 and the first part of W1.472. `8286a86e` stays the older safe commit to go back to.
2. Both houses ran once more on `dcd6f546`, each through its three stops to a draft, with no crash and no floor lost; P-011 took 8.4 minutes from start to draft, an AI answering. **A fresh folder of each waits at stop 1** in the trial session.
3. **Florin tries the run on that commit**, P-011 first, then P-012, with the [trial guide](trial-guide.md) beside it. `main` stands still until it is over.
4. First after it, W1.474: a yes about a room's size settles only the room, not the walls beside it, and one question never joins two facts. Until then the helper says so.
5. Only after the trial, part 1 before part 2: Florin labels 39 rooms by eye, not knowing which outline is ours (part 1; pictures 3 and 39 are counted apart), then the whole of F-012 (part 2). Then the reference is mended, all houses are scored again, and a decision record puts Florin's eye above our AI measure.
6. Then the pieces of the table, W1.447 first. W1.458 comes before any new rule in `main()` of `proto/w1232/build.py`.

The rest is in the tickets.

## Waiting for Florin

1. The trial, the labels, PR 293, and the yes to push W1.473's branch, in that session.
2. A word on saving to S3: the last two runs of the trial session, the trial itself, and the tester's newest 12 MB. Until then they are only on those machines.
3. The saved branches: what may be dropped; and `claude/saved-bim-w1.254-finder`, an older copy, to delete.
4. A word on ADR 0215 (the single run) and on W1.398 with ADR 0187.
5. A new job from a firm, **opened by nobody** before the blind test; an estimator for half a day, for the timed test.

## Where things are

All in S3, under `takeoff/bt-cloud/` ([data map](../architecture/design/data-map.md)).

| What | Where |
|---|---|
| Our calibrated take-offs, the only ones to score from | `calibrated/` |
| What stood on the sessions' machines, up to 30 Dec morning | `backup-2026-12-28/`, `backup-2026-12-30/` |
| Tonight's readings and scores by house, the labels and, apart, their key | `backup-2026-12-30-night/tester/` |
| The run folders of P-012 and P-011, and the note for Florin: first runs, then the second ones, on `8286a86e` | `backup-2026-12-30-night/trial/`, `trial-2/` |

All three are there and were checked after the upload; start with each README. **No developer opens a `reference/`, `key/`, `log/` or `scores_SHUT_to_developers/` folder.**

## Rules to have in mind

- For the night of 30 to 31 Dec only, Florin let the architect's session decide and merge in their place, but never a PR that changes `.github/`, gate files, `bim/reader/core/` or `tools/layers.json`: those stay Florin's (AGENTS.md, Branches and S3). It gives no other session anything, and ends in the morning.
- A missed score holds no merge; a wrong number, lost data, a leak or a crash does. Florin's own eye on pictures is the best measure.
- Both measurements stay: the known houses, and the full blind one ([ADR 0213](../decisions/0213-a-measurement-is-done-by-five-rules-and-measured-two-ways.md)).
- Holdout, never tuned on or read: F-003, F-006, F-010, B-001, B-003. Unseen planning houses: nobody opens any P-0xx but 003, 009, 010, 011, 012, 014, 015 and 017 before the second blind test.
- Push at each whole step, at least every hour. A branch behind `main` takes `main` in before its push; after one timeout of the review, run it by hand with `--time-limit 570` (P1145).
- A developer's session can take a second piece on a new branch, once the manager says so.
- The account's weekly use: at 90% nothing new starts, at 95% all stop and the work moves to the other account (Florin, 30 Dec).

## How we work with Florin (from their own words)

- They listen rather than read, and dictate: one point at a time, short, plain, business first. Pictures one at a time.
- Always net and gross, never the share of rooms right.
- Say compromises early and openly. No guess told as a fact.
- Every result carries its scope: which houses, how many, what was left out.
- Decide the small things; ask about product, scope and anything that drops work.
- The product owner keeps the one list of open tickets, sets their order, and closes a ticket only after checking it on `main`; the manager reports it done, with each mark's number (relayed by the product owner's session, 30 Dec).
- For new kinds of S3 writes, deletes and merges outside this repo, a session needs Florin's own words.
