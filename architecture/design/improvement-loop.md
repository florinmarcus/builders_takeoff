# The improvement loop: from a lost line to a fix that holds (ADR 0084)

> Where am I: [map](../README.md) → [method](method.md) → **improvement loop**.

How we pick, make and prove a fix. Decided in [ADR 0084](../../decisions/0084-error-analysis-loop.md) (Florin,
15 Dec). Why: 14 fixes with synthetic tests moved nothing on real jobs, because the ruler kept changing and a 1 to 3
line fix sits below the noise (two drafts disagree on 21 of 56 lines).

```mermaid
flowchart LR
    h["1 harvest<br/>lost firm lines"] --> r[("2 register<br/>gaps.md")]
    r --> c["3 causes and class<br/>causes.md, K-ids"]
    c --> x{"4 cross-job check<br/>seen on 2 jobs?"}
    x -- yes --> t["5 synthetic test<br/>(code path only)"]
    x -- "one job only" --> c
    t --> f["6 fix"]
    f --> s{"7 stage score<br/>up on 2 jobs,<br/>no stage worse?"}
    s -- no --> c
    s -- yes --> st[("8 register status:<br/>held on 2 jobs")]
    st --> w["9 weekly rung<br/>3 drafts, McNemar"]
    w --> h
    ruler[("frozen ruler:<br/>judge and scorers")] -.-> s & w
```

## The steps

| # | Step | Who | In | Out | Exit test |
|---|---|---|---|---|---|
| 1 | Harvest | worker | the last rung's judge files (laptop or S3 `takeoff/bt-eval-runs/`) on the drawings-only set | the firm lines lost, per job, with their band | every lost line of the job is listed |
| 2 | Register | worker, manager checks | the harvest | rows in `evals/findings/gaps.md` (G-ids): job, run, firm line ref, NRM code, unit, firm qty, our qty, band, stage, cause | a lost line has a row before any fix touches it |
| 3 | Causes and class | worker proposes, manager accepts | gap rows | a cause in `evals/findings/causes.md`: K-id, stage, class, gap rows it explains, status | every gap row names one cause |
| 4 | Cross-job check | worker | the cause | the jobs where it shows | GENERIC or COMMON-SPECIFIC: seen on 2 jobs; ONE-OFF waits |
| 5 | Synthetic test | worker | the cause | a tech golden case that fails on the old code (ADR 0066) | fails before, passes after; it proves the code path, not the fix |
| 6 | Fix | worker | the cause, the test | one change, one stage | `uv run pytest -q` passes |
| 7 | Stage score on 2 jobs | worker runs, manager reviews | the fixed stage on F-007 and F-012 (first) | before and after stage scores | its stage up on both jobs, no stage worse on either |
| 8 | Register status | manager | the stage scores | the cause's status | "held on 2 jobs", or back to step 3 |
| 9 | Weekly rung | manager runs, Florin reads | the week's held fixes | 3 drafts per job, `python -m evals.compare`, a ledger row | pooled McNemar on within 10%, no job worse (AGENTS.md rule 7) |

**Florin** decides three things only: a change to the ruler (a new ADR), the winnable lines (marked line by line),
and any rewrite of a golden line (the logged list).

**Classes.** GENERIC: any job with that kind of drawing would lose it (room finishes from room sizes). COMMON-SPECIFIC:
a kind of job or sheet that recurs (a services legend). ONE-OFF: one drawing's quirk; it waits until a second job
shows it.

**Status** of a cause: open, test written, fixed (code), held on 2 jobs (closed), not yet better.

## The stage score

Plain code, no model, deterministic: the same files give the same number. Against the drawings-only firm lines
(ADR 0073); a NOT SHOWN line is never counted. Built in W1.72: `evals/stage_score.py`, rules in
[evals: the stage score](evals.md#the-stage-score-w172-adr-0084).

    python -m evals.stage_score --golden DRAWN_SET --run RUN --job F-007 --job F-012
    python -m evals.stage_score --golden DRAWN_SET --a RUN_BEFORE --b RUN_AFTER --job F-007 --job F-012   # step 7

```mermaid
flowchart LR
    firm[("drawings-only<br/>firm lines")] --> i & h & d
    inv[("frozen inventory")] --> i["inventory score<br/>share of firm lines with an entry<br/>of the right NRM item and unit"]
    house[("house.json")] --> h["house score<br/>per element and type:<br/>our total vs firm total, in bands"]
    draft[("draft + pair judge")] --> d["draft score<br/>count-once bands (ADR 0074)"]
```

| Stage | Score | Counts as up |
|---|---|---|
| Inventory | firm lines with an entry of the right NRM item and unit / firm lines | more lines covered |
| House | per NRM element and type: how far our total is from the firm total (ours / firm, minus 1, either way), in the bands within 10, 25, 50% | more element-types in a tighter band |
| Draft | the pair judge, count once: lines within 10, 25, 50% | more lines within 10% |

The stage score reads the frozen draft judge output; it does not re-judge. It is the ruler for every fix after W1.72.

**The expected set replaces the ruler's word matching** (W1.86, [ADR 0085](../../decisions/0085-expected-set-in-our-terms.md),
Florin 15 Dec). The firm's lines are rewritten once in our terms (node + building + storey + unit + quantity), two
model runs, a code diff, a verifier on the disputed lines, Florin's approval per job; then plain code joins our
inventory, house and draft on that key ([evals: the expected set](evals.md#the-expected-set-w186-adr-0085)). For a job
with an approved expected set, step 7 reads `python -m evals.expected_judge`; a wrong join is a wrong expected line,
fixed in its table, never a new scorer rule. W1.79 and W1.82 code stays for the runs already scored with it.

    python -m evals.expected_judge --golden DRAWN_SET --expected EXP --run RUN --job F-007 --job F-012

## What is frozen

- The pair judge, its prompts and votes, count once, code pull (ADR 0081 stays a view).
- An approved expected set (ADR 0085): changed only by a new build and Florin's approval.
- Every scorer: bands, compare, ledger, totals, the drawings-only set and its classes.
- The golden lines. A firm line that breaks NRM 1 may be rewritten only from the firm's take-off and the drawings,
  on a logged list Florin approves.

A change to any of these is a new ADR and Florin's yes. Without one, a session that finds a judge fault registers it
as a cause (stage: judge) and leaves the judge alone.

## How a session picks the next fix

1. Run `python tools/where.py findings` and read `evals/findings/causes.md`.
2. Take the open GENERIC cause with the most gap rows, seen on 2 jobs. Then COMMON-SPECIFIC. ONE-OFF last.
3. Never a cause seen only on F-002: a wrong-job draft scores the same there, so it tells nothing (ADR 0084 point 8).
4. One cause per fix, one stage per fix.
5. An inventory cause test 1 already names is not fixed by naming it again: it needs a repair (W1.75: the inventory
   fix turn, `extract/keyset_fix.py`, for K5a, K5c, K5e) and then the stage score on 2 jobs.

## Targets

- **Aim**: 100% of lines and money within 10% (ADR 0083).
- **Staged target**: the winnable lines, those the drawings give without inventing a quantity (AGENTS.md rule 4),
  marked by Florin line by line.

## Numbers in git

The register holds only what ADR 0034 allows: F-0xx ids, NRM codes, kinds, units, quantities, counts, hashes. Never
the firm's text, its name, or our line text taken from its drawings.

## Files

- The register: [gaps.md](../../evals/findings/gaps.md) (one row per lost line; a Markdown table, as the take-off-output
  gate blocks a CSV), [causes.md](../../evals/findings/causes.md) (K-ids, class, status),
  [old-vs-new.md](../../evals/findings/old-vs-new.md) (old route against new, F-007, per firm line).
- A cause that lies in the ruler, not in our route, is fixed in the expected set, never in the judge (Florin, 15 Dec):
  W1.99 ([ADR 0088](../../decisions/0088-expected-set-split-per-kind-and-one-node-per-item.md)) splits a firm line
  priced per point into the kinds the drawings show (dictionary `split_kinds`, the count step) and keeps one node per
  item (`twin_of`): the F-012 causes B and D of the W1.96 inventory deep dive.
- [ADR 0084](../../decisions/0084-error-analysis-loop.md): the decision. Fix list: [work plan](../../requirements/workplan.md) W1.72 to W1.78.
- [tech golden set](tech-golden.md): step 5. [evals](evals.md): judge, compare, ledger (step 9).
