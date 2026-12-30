# Handover: manager state, 27 Dec 2026

For the next manager session, one page, overwritten at each handover (git keeps the old ones). Open
[ARCHITECTURE.md](../architecture/ARCHITECTURE.md), [bim.md](../architecture/design/bim.md) and
[bim-model.md](../architecture/design/bim-model.md) first: the gates block edits, commits and starting a session until you have. Then this
page, the [work plan](workplan.md) and the [parking lot](parking-lot.md).

## Where we are

```mermaid
flowchart LR
    pdf["a folder of PDFs"] --> front["front door: sheets,<br/>storeys, scale<br/>(W1.274)"] --> rd["drawing reader:<br/>walls, rooms,<br/>inside doors"] --> bim[("BIM model")] --> list["first complete list,<br/>F-007 (W1.276)"]
    front -. "next: one command" .-> list
    classDef wip stroke-dasharray: 5 5
    class front,list wip
```

Dashed: in flight, not on `main`. What ran on which job, and the marks: [the grid](workplan.md#the-grid-every-piece-on-every-practice-job).
Rooms and inside doors are under their marks. The NRM mapping and the draft take-off are built, for what the list holds (`bim/draft/`); no more work on them until the BIM model is better (Florin, 29 Dec).

## In flight

| Item | Branch | What |
|---|---|---|
| W1.276 | `claude/bim-w1.276` | the first complete list, F-007: quantities, questions, answers by a rerun. Carries on W1.272, stopped after two "fix first" |
| W1.274 | `claude/bim-w1.274` | the front door; now tried on nine more jobs |
| W4.8 | one for each step | shorter pages |

**The readings of W1.276 and W1.274 exist only in the manager's container.** If it goes, they are lost.

**The night of 28 to 29 Dec**, what was tried and where each stands: [night-28-dec.md](../architecture/results/night-28-dec.md). W1.299 (PR #228) is accepted by Florin (29 Dec), W1.304 waits for a
new review; W1.305, W1.307, W1.308, W1.309 and W1.310 are on `main`. [What we may claim today](../architecture/results/night-28-dec.md#what-we-may-claim-today). The trial of picking drawn lines (R43) stopped and is dropped; four more unseen floors (R44) all missed their mark; W1.309 (PR #232) works; it missed its mark on size, 43 lines for 25, and Florin accepted that (29 Dec).
PR #228 (W1.299) and #231 (W1.310) both took ADR 0133: #231 keeps it, #228 has 0135. Whether a slightly uneven wall may be held
(ADR 0094 D17, P370) is parked, see Next. P351 is half answered: studs and boards go to their own top, finishes to the ceiling
([how we measure](../architecture/design/measuring.md#inside-walls)). Still open: heights not yet read, and for Florin: does a wall between rooms of two heights go up to the higher ceiling?

## Next

The order is in the [work plan](workplan.md#next). Florin, 29 Dec: first finish new houses drawn as lines. Two separate things are parked, one a kind of PDF, one a kind of building:

- **Kind of PDF:** pages that are pictures, or part picture and part lines (P219), whatever the building.
- **Kind of building:** old houses being altered (P370, P371, P372, P374), also when their PDF is all lines.

## Waiting for Florin

1. The sample of 6 floors, rooms and doors (W1.270, part B). Only after it: correct the count of one job's doors (P309).
2. Five questions on F-007's list, then a timed check of the list.
3. Positions traced and facts read by eye by the AI, against principle 3 (P310). Heights are settled: read by eye they may be used on any
   house, each with its sheet ([ADR 0131](../decisions/0131-heights-read-by-eye-on-any-house.md)). Holes, bays and ceilings (point 4 of ADR 0121) still wait.
   Floor levels are used on any house for the outside walls: the manager's decision, waiting for Florin's yes ([ADR 0163](../decisions/0163-how-high-an-outside-wall-is-taken.md)).
4. The verdict rule of the before-and-after command (P311).
5. The proposed ADRs: 0098, 0099, 0101, 0104 to 0109, 0111, points of 0113; which of them AGENTS.md already states as rules: P313.
6. CI running the drawing reader's tests (P314); the start hook printing the role and a developer unable to merge (W4.4); any other new
   check (W4.5).
7. A new job, never seen.
8. The AWS steps of the lock (ADR 0104): untested, the manager walks him through them. The lock is in place only once they are done.
9. The full NRM 1 text, if the client has it, into `builders_takeoff_nrm` (P245).
10. An estimator at each firm, only once something is functional ([ADR 0116](../decisions/0116-what-functional-means-and-one-loop-for-every-piece.md)).

## Rules to have in mind (each lives on the page linked)

- No list to a firm yet; developers push to new branches of their own; only facts stop work: [loop](../architecture/design/loop.md#who-does-what).
  The risk the red team named stays: we do not know yet whether the lists are what the firms need.
- The firm's numbers in our calibrated take-offs are presumed right until something is obviously wrong:
  [golden set](../architecture/design/golden-set.md).
- Lengths come from the BIM model, and every run saves its walls: [how a reading is
  scored](../architecture/design/bim-model-inside.md#how-a-reading-is-scored).

## Where things are

S3, every prefix, who writes and reads it: [data map](../architecture/design/data-map.md). Score only from `calibrated/`. Holdout, never tuned
on or read: F-003, F-006, F-010, B-001, B-003. The first rough lists and wall tables:
[results](../architecture/results/first-lists.md).

## How we work with Florin (from his own words)

- He listens rather than reads: one point at a time, top-down, short, plain. Numbers and asks first.
- His words: "calibrated take-off", "the firm's take-off", "runtime", "drawing reader", "BIM model validator".
  Never "key", "ruler", "product" or ADR and item numbers alone; name things by what they are.
- Every result carries its scope: which jobs, how many lines, what was left out. Bands by number.
- BIM model first, take-off second. No shortcut from a drawing to a quantity.
- One change at a time; reproduce a failure in a test before fixing it; prototype first, then design.
- Opinionated over undecided: a wrong default that is scored gets found and fixed; an unscored line is a hole.
- Developers need Florin's own words in their own chat for S3 writes, merges outside this repo, deletes and big
  steps. Batch those asks; give him the exact line to paste.
- Autonomy (21 Dec): the manager decides developers' questions itself; when unsure, asks 2+ independent subagents.
