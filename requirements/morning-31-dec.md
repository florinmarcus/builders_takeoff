# For Florin, the morning of 31 December

**Kept by the product owner through the night of 30 Dec, so that a session on another account can carry on from here.** What it links to is the truth; this page only gathers it. Drop it once every row is settled.

## What to do, in this order

1. **The trial**, about an hour: [the guide](trial-guide.md). On P-011 if the run holds on tonight's `main`, else on P-012. Please do not open the [first real run](../architecture/results/first-real-run.md) page before it.
2. **The 38 rooms**, one image each, then **the whole house** (W1.466). The tester holds the pictures and sends them when the trial is done, or when asked.
3. The decisions below.

## What only Florin can decide

| | What | Why it matters |
|---|---|---|
| 1 | Merge PR 293 (W1.459): at most four pieces of measuring work open at once | it changes a check, so it is Florin's; it stops the pile of branches coming back |
| 2 | The push review stops after 240 seconds. Raise it, or keep pieces small? | W1.452 went through by hand with 570 seconds; the ceilings piece timed out three times |
| 3 | [The saved branches](saved-branches.md): which may go | nothing is deleted before |
| 4 | The ring of outside walls closed where walls touch (`saved-w1.398-shut-ring`, ADR 0187): yes or no | it waits for this only |
| 5 | PR 121, open since 19 Dec: land it or close it | it changes the reader's core |
| 6 | Are [the epics](epics.md) and [the journey](user-journey.md) right? Steps 7 and 8 of the journey are not walked yet | then both pages go to `main` |
| 7 | An estimator for half a day, from outside both firms? | only this tells if checking is faster than measuring |
| 8 | A new, unopened job for the next blind test | every known house helped to build the reader |
| 9 | How many questions or minutes a job may cost, and what score is good enough for a pilot | the marks for E4 and E7 |

## For the session that takes over

- **The watch**: every half hour until 08:00 London time on 31 Dec, look at GitHub, the manager and the architect; judge against one `main` round the BIM model; a line to Florin. It runs as two scheduled tasks on the first account ("Takeoff watch"); on another account it has to be set again.
- **Who decides tonight**: the architect merges, by Florin's word of 30 Dec, 18:21 UTC; the product owner gives a yes or no on each PR. For that night only.
- **A missed score does not stop a merge tonight** (Florin, 20:09 UTC): it is written down as it is. Red tests, a crash, lost data and wrong numbers on plain geometry still do.
- **The morning report** says: what reached `main`, what did not and why, whether we are on course, the architect's view, and the decisions above. Florin listens to it: plain sentences, no tables, no dashes.
- Said yes to so far: PRs 291, 294, 295, 296, 297, 298.
