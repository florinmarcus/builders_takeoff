# Handover: manager state, 31 Dec 2026, 09:30 UTC, after Florin's first trial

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

- **One command goes from drawings to a draft**, with three stops for a person: [the single run](../architecture/design/run.md). Two real houses, P-012 and P-011, went through it. Florin took P-011 through it themselves on 31 Dec, PDFs to draft, no crash ([what came of it](#next-in-this-order)). `architecture/results/first-real-run.md` says what our own runs found: **what it says of P-012 is not told to Florin before they try that house**, or say that they will not.
- **How right it is, on 13 houses it was worked on:** floors 1.7% over net, 4.6% wrong gross; before the joined rooms work 3.2% under and 10.5% ([house by house](../architecture/results/fresh-measure.md)). Against our own measure, not against an estimator, and not proven on new houses: of eight, the run measured six, 2.5% over net and 3.1% gross, and stopped on two over the scale ([the second blind test](../architecture/results/blind-test-2.md)).
- **Not covered yet:** outside walls, outside doors and windows in the draft, roofs, heights off the drawing.

## Open on GitHub

`main` was at `72648366` when this was written: since `dcd6f546` only pages and the checks changed, so its product code is **the trial's**. Product code merges once Florin says that the trial is over: they have still to say whether they try the second house. Trust GitHub, not this table. The tickets are GitHub issues: eight epics, one list, its rules in [epics.md](epics.md).

| PR or branch | What | State |
|---|---|---|
| 386, `claude/bim-w1.446-misses` | the schedule finder's two misses mended, and much faster; the run does not use it yet | one gap to mend (door numbers with no letter), then the tester counts, then it merges |
| 384, `claude/bim-w1.462` | one more test for landings and halls, from the drawings to the draft | green by the old checks; merges after the trial |
| 293, `claude/gates-w1.459` | at most four measuring pieces open | **Florin merges it**, a gate file |
| 288 | W1.424: a room's outline cut once by the lines on its ceiling, step 1 | older; not closed before Florin has looked |
| 272 | W1.372: the stair's opening comes off the floor above, assumed and asked | the same |
| 271 | W1.349: where one room stops and the next starts | the same |
| 121 | W1.183: the reader that is given the outline, a core change | the same |
| `claude/docs-second-blind-test`, `claude/saved-blind-test-w1.475` | the brief and the seals of the second blind test, W1.475 | the test is over and both pages are on `main` (PR 419): nothing left on them, kept as the record of what was sealed when |
| `claude/saved-w1.472-rest` | the rest of the plain words at stops 2 and 3 | built; its whole suite and a review still to run |
| `claude/saved-w1.469-stop1` | stop 1 proposes the schedules found | built; waits for 386 and its count |
| `claude/saved-w1.447-outside-doors` | outside doors on the list, issue 320 | begun; four files clash with `main` |

All the others: [saved branches](saved-branches.md).

**The checks run the whole run now** (W1.473, PR 417, merged 31 Dec): on GitHub a test left out for a missing tool is a failure. Two things are still by hand:
- A branch made before 31 Dec has the old checks, which skip about 200 tests, until it takes `main` in. Do that before any merge of the PRs above.
- The tests marked `bim`: `uv run pytest -q -m bim`, about 8 minutes ([gates](../architecture/design/gates.md)).

## Next, in this order

1. **Florin's trial.** The first house, P-011, is done: its counts are on issue 354, its faults and Florin's wishes in issues 340 and 422 to 425. **The biggest, in Florin's words: nobody said what the job was.** The second, P-012, is smaller and waits at stop 1. **Ask Florin whether they want it.** The trial session cannot be reached from another account: a new one takes `trial-3/run012.florin/` from S3, with the [trial guide](trial-guide.md), on `dcd6f546`. `8286a86e` stays the older safe commit to go back to.
2. **The second blind test** (W1.475, issue 388) **is done**: "Not decided". On the six new houses it measured, 3.1% gross; on the eight known ones, 3.5%. It stopped on the other two, and by the rule fixed before a stop counts as all missed: 18.3% for the eight. **Say both numbers, never 18.3% alone** ([the results](../architecture/results/blind-test-2.md)). The product owner checks and closes 388. Its causes: issue 420 (a good scale doubted), 421 (the stair counted as floor), 328 and 426 (a landing thrown out with the hole beside it). Still to decide: whether the stairs step's wait for a blind test (P430) is over.
3. **Issue 340, first in line**: stop 1 says what the job is, read off the planning papers (a new house, an extension, a refurbishment), and the person confirms. For a new house: the old outline is only there to compare, demolition is not in the draft, and nobody is asked about old walls.
   With it, issues 422 and 385 together: an answer that a person gives must change the draft. 422: "one space" does not join two lines, "all new" and "the ceiling slopes" change nothing. 385 is W1.474: a yes about a room's size settles only the room, not the walls beside it, and one question never joins two facts.
4. PR 384, then PR 386, then issue 420 (the scale): read the scale rightly, never doubt it less. One of the three doubts was right, and must still stop.
5. `claude/saved-w1.472-rest`, if it joins cleanly.
6. Issue 335 (W1.458, the prototype folders become product code), one step at a time.

Florin's own labels, 39 rooms by eye and then the whole of F-012, come only after the trial, part 1 before part 2; pictures 3 and 39 are counted apart.

**The roadmap is not on this page: it is the [milestones on GitHub](https://github.com/florinmarcus/builders_takeoff/milestones).** Florin said yes to it on 31 Dec; 7 and 8 are PROPOSED, not gone through with them yet. Do not take the older "Roadmap to the pilots" in the work plan for it.

## Waiting for Florin

1. Whether they try the second house; the labels; the merge of PR 293.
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
| Florin's own trial of P-011: the run folder, what was shown, the notes | `backup-2026-12-30-night/trial-4/` |
| The tester's newest files | `backup-2026-12-31-tester/` |
| The second blind test: runs, scores, the sealed script, and in `measurer/` the answer sheet (scoring only, no developer) | `blind-test-w1.475/` |

All of these are there. `trial-4/` has no README: start with its notes, and check it by its `SHA256SUMS`. The others: start with the README, where there is one. **No developer opens a `reference/`, `key/`, `log/` or `scores_SHUT_to_developers/` folder.**

## Rules to have in mind

- Who merges: AGENTS.md, Branches and S3. The architect's session decided in Florin's place for the night of 30 to 31 Dec only; that is over.
- A missed score holds no merge; a wrong number, lost data, a leak or a crash does. Florin's own eye on pictures is the best measure.
- Both measurements stay: the known houses, and the full blind one ([ADR 0213](../decisions/0213-a-measurement-is-done-by-five-rules-and-measured-two-ways.md)).
- Holdout, never tuned on or read: F-003, F-006, F-010, B-001, B-003. Unseen planning houses: nobody opens any P-0xx but 003, 009, 010, 011, 012, 014, 015, 017 and 019 to 026. P-027 to P-029 stay shut.
- Push at each whole step, at least every hour. A branch behind `main` takes `main` in before its push; after one timeout of the review, run it by hand with `--time-limit 570` (P1145).
- A developer's session can take a second piece on a new branch, once the manager says so.
- The account's weekly use: at 90% nothing new starts, at 95% all stop and the work moves to the other account (Florin, 30 Dec).

## How we work with Florin (from their own words)

- They listen rather than read, and dictate: one point at a time, short, plain, business first. Pictures one at a time.
- **In doubt, the run stops or asks.** Florin prefers that to a run that goes on, assumes, and gives a wrong number with confidence (31 Dec).
- Always net and gross, never the share of rooms right.
- Say compromises early and openly. No guess told as a fact.
- Every result carries its scope: which houses, how many, what was left out.
- Decide the small things; ask about product, scope and anything that drops work.
- The product owner keeps the one list of open tickets, sets their order, and closes a ticket only after checking it on `main`; the manager reports it done, with each mark's number (relayed by the product owner's session, 30 Dec).
- For new kinds of S3 writes, deletes and merges outside this repo, a session needs Florin's own words.
