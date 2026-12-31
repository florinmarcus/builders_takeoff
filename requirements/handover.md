# Handover: manager state, 31 Dec 2026, morning

For the next manager session, one page, overwritten at each handover (git keeps the old ones). It is written so that a session on **another
account** can go on from GitHub and S3 alone. Open [ARCHITECTURE.md](../architecture/ARCHITECTURE.md),
[bim.md](../architecture/design/bim.md) and [bim-model.md](../architecture/design/bim-model.md) first: the gates block edits, commits and
starting a session until you have. Then this page, the [work plan](workplan.md) and the [parking lot](parking-lot.md).

## Before a new account can start

All of it, with the one prompt to paste and the three roles it starts, is on [start the team](start.md). Sessions of the old account cannot be reached from the new one: only what is on GitHub and in S3 comes along.

## Where we are

```mermaid
flowchart LR
    pdf["a folder of PDFs"] --> g1{"stop 1:<br/>the right sheets?"} --> rd["rooms, inside walls,<br/>doors, stairs"] --> g2{"stop 2:<br/>is it right?"} --> list["quantities,<br/>with doubts"] --> g3{"stop 3:<br/>ten questions<br/>at most"} --> draft["draft take-off"]
```

- **One command goes from drawings to a draft**, with three stops for a person: [the single run](../architecture/design/run.md). Two real houses, P-012 and P-011, went through it. **The page of that run, `architecture/results/first-real-run.md`, says what it found: nobody shows it or tells it to Florin before the trial.**
- **How right it is, on 13 houses it was worked on:** floors 1.7% over net, 4.6% wrong gross; before the joined rooms work 3.2% under and 10.5% ([house by house](../architecture/results/fresh-measure.md)). Against our own measure, not against an estimator, and not proven on new houses.
- **Not covered yet:** outside walls, outside doors and windows in the draft, roofs, heights off the drawing.

## Open on GitHub

`main` was at `06a44c8e` when this was written: pages only since `dcd6f546`, so its code is **the trial's**. Code merges only once Florin's trial is over. Trust GitHub, not this table. The tickets are GitHub issues: eight epics, one list, its rules in [epics.md](epics.md).

| PR or branch | What | State |
|---|---|---|
| 386, `claude/bim-w1.446-misses` | the schedule finder's two misses mended, and much faster; the run does not use it yet | one gap to mend (door numbers with no letter), then the tester counts, then it merges |
| 384, `claude/bim-w1.462` | one more test for landings and halls, from the drawings to the draft | green, merges after the trial |
| 293, `claude/gates-w1.459` | at most four measuring pieces open | **Florin merges it**, a gate file |
| 288 | W1.424: a room's outline cut once by the lines on its ceiling, step 1 | older; not closed before Florin has looked |
| 272 | W1.372: the stair's opening comes off the floor above, assumed and asked | the same |
| 271 | W1.349: where one room stops and the next starts | the same |
| 121 | W1.183: the reader that is given the outline, a core change | the same |
| `claude/docs-second-blind-test`, `claude/saved-blind-test-w1.475` | the brief and the seals of the second blind test, W1.475 | the test is over and both pages are on `main` (PR 419): nothing left on them, kept as the record of what was sealed when |
| 417, issue 383 (W1.473) | GitHub runs the tests of the whole run | **Florin merges it**, it changes the checks |
| `claude/saved-w1.472-rest` | the rest of the plain words at stops 2 and 3 | built; its whole suite and a review still to run |
| `claude/saved-w1.469-stop1` | stop 1 proposes the schedules found | built; waits for 386 and its count |
| `claude/saved-w1.447-outside-doors` | outside doors on the list, issue 320 | begun; four files clash with `main` |

All the others: [saved branches](saved-branches.md).

**A green tick on GitHub does not say that the run works.** Its test job lacks the bim tools, so about 200 tests skip themselves, those from PDF to draft among them. Until W1.473 is in: no merge without the whole suite run with `--group bim` on the exact head joined with `main`, its passed, skipped and commit named in the PR; and `-m bim` apart, which is left out by default ([loop](../architecture/design/loop.md#the-loop-for-one-work-item)).

## Next, in this order

1. **Florin tries the run**, P-011 first, then P-012, with the [trial guide](trial-guide.md) beside it. A fresh folder of each waits at stop 1 in the trial session, and the same two are in S3, `trial-3/run011.florin/` and `run012.florin/`: if that session is gone, a new one takes them from there, with the trial guide, on `dcd6f546`. Both houses ran once through to a draft on this code, with no crash. `8286a86e` stays the older safe commit to go back to.
2. **The second blind test** (W1.475, issue 388) **is done**: "Not decided", gross 18.3% on eight new houses, 3.5% on the eight known ones run the same way ([the results](../architecture/results/blind-test-2.md)). The product owner checks and closes 388. Its causes: issue 420 (a good scale doubted), 421 (the stair counted as floor), and a section added to 328 (a landing thrown out). Still to decide: whether the stairs step's wait for a blind test (P430) is over.
3. After the trial, issues 385 and 383. 385 is W1.474: a yes about a room's size settles only the room, not the walls beside it, and one question never joins two facts. Until it is in, the trial's helper says so.
4. PRs 384 and 386.
5. `claude/saved-w1.472-rest`, if it joins cleanly.
6. Issue 335 (W1.458, the prototype folders become product code), one step at a time.

Florin's own labels, 39 rooms by eye and then the whole of F-012, come only after the trial, part 1 before part 2; pictures 3 and 39 are counted apart.

**The roadmap is not on this page: it is the [milestones on GitHub](https://github.com/florinmarcus/builders_takeoff/milestones).** Florin said yes to it on 31 Dec; 7 and 8 are PROPOSED, not gone through with them yet. Do not take the older "Roadmap to the pilots" in the work plan for it.

## Waiting for Florin

1. The trial, the labels, and the merge of PRs 293 and 417.
2. The saved branches: what may be dropped; and `claude/saved-bim-w1.254-finder`, an older copy, to delete.
3. A word on ADR 0215 (the single run) and on W1.398 with ADR 0187.
4. A new job from a firm, **opened by nobody**; an estimator for half a day, for the timed test.

## Where things are

All in S3, under `takeoff/bt-cloud/` ([data map](../architecture/design/data-map.md)).

| What | Where |
|---|---|
| Our calibrated take-offs, the only ones to score from | `calibrated/` |
| What stood on the sessions' machines, up to 30 Dec morning | `backup-2026-12-28/`, `backup-2026-12-30/` |
| Tonight's readings and scores by house, the labels and, apart, their key | `backup-2026-12-30-night/tester/` |
| The run folders of P-012 and P-011, and the note for Florin: first runs, then the second ones, on `8286a86e` | `backup-2026-12-30-night/trial/`, `trial-2/` |
| The last runs of both houses, on the trial's code | `backup-2026-12-30-night/trial-3/` |
| The tester's newest files | `backup-2026-12-31-tester/` |
| The second blind test: runs, scores, the sealed script, and in `measurer/` the answer sheet (scoring only, no developer) | `blind-test-w1.475/` |

Florin's trial itself is saved by the trial session once it is done (they said yes). All of these are there and were checked after the upload; start with each README. **No developer opens a `reference/`, `key/`, `log/` or `scores_SHUT_to_developers/` folder.**

## Rules to have in mind

- Who merges: AGENTS.md, Branches and S3. The architect's session decided in Florin's place for the night of 30 to 31 Dec only; that ends this morning.
- A missed score holds no merge; a wrong number, lost data, a leak or a crash does. Florin's own eye on pictures is the best measure.
- Both measurements stay: the known houses, and the full blind one ([ADR 0213](../decisions/0213-a-measurement-is-done-by-five-rules-and-measured-two-ways.md)).
- Holdout, never tuned on or read: F-003, F-006, F-010, B-001, B-003. Unseen planning houses: nobody opens any P-0xx but 003, 009, 010, 011, 012, 014, 015, 017 and 019 to 026. P-027 to P-029 stay shut.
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
