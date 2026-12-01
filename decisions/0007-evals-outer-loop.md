# 0007. Evals: the outer loop

Date: 2026-12-01. Status: **accepted** by Florin on 2026-12-01 (revision 3), in chat with Andrei: "Yes, okay, fine, but that's post
Thursday." The build starts after Thursday's discovery. Asked for by Florin. Built the way planning-harvest does it (Victor). Revision 2
adds the planning-harvest evals team's review (metrics, corrections, release blockers, mistakes to skip).
Revision 3: until discovery, no baseline, regression or McNemar (item 13); no tracking of how the estimator works.

## Context

The inner loop (ADR 0005) checks that the code and the files are right. It does not say whether a take-off is
good. For that we need ground truth, a held-out set, and scores we can compare from one skill version to the next.

## Decision

```mermaid
flowchart LR
    subgraph gold["Golden set (private store, never in git)"]
        j["Jobs: drawings"]
        gt["Ground truth:<br/>estimator's take-off<br/>+ the estimator's questions"]
        ans["Answer key:<br/>the estimator's answers<br/>to our questions"]
    end
    j --> s1["Step 1 skill"] --> v1["v1"]
    v1 & gt --> e1{"Score step 1<br/>code first,<br/>judge for wording"}
    v1 & ans --> sb["Scripted builder<br/>(headless)"] --> s2["Step 2 skill"] --> v2["v2"]
    v2 & ans --> e2{"Score step 2<br/>code first,<br/>judge for the talk"}
    e1 & e2 --> r[("Scores only in git:<br/>job ref, hash, numbers")]
    real["The pilot estimator's real<br/>v1 to v2 corrections (consent)"] -.->|"new labels"| gt
```

1. **Ground truth** is the estimator's own take-off per job, and the estimator's answers to our questions. These are firm
   files: they live in the private store, with consent and a decision record (ADR 0001), never in git. Git holds
   only job references, file hashes and scores. A firm's job gets an opaque id in git (`F-001`); the map from id to
   job stays in the private store, because an address, client or firm job number identifies the client.
2. **Golden set files** are versioned and never edited (`golden.v1`, `holdout.v1`); a change is a new version.
   Their hashes are listed in a manifest in git.
3. **Holdout.** A fixed split is never used while improving a skill. Start: the 11 public council jobs, with the
   tester's blind measurements as a weak golden set, split 8 to work on and 3 held out. Hertsmere 26/1654/HSE is
   in the 8 (it was W1.5's development job). The tester draws the other 7 and the 3 at random with a fixed seed in
   W1.16; the split file lives in the private store, and git holds only its hash. Holdout job references and their
   ground truth go only to the eval runner and the tester, never in a builder's brief or first message; a holdout
   score from a builder session is void. Andrei checks this in every brief. Replace with the estimator's take-offs
   as they arrive.
   **Weak set scores are labelled "consistency"**, never accuracy: same model family.
4. **Step 1 scores, plain code first:** per line matched to the ground truth, quantity within a tolerance per unit
   and basis; items missed; items invented; sections present or not applicable as the estimator agrees; guesses
   where the estimator had a written figure; questions raised where the estimator also had doubts.
   **Source confirmed (rule 4):** on a sample of lines per job, the tester, or a judge given the drawing page, marks
   whether the cited drawing and page really show that figure: found or not found. The share found is reported for
   every run.
5. **Step 2 scores:** a scripted builder answers from the answer key, run in headless Claude Code. Plain code checks
   that v2 is valid, keeps every v1 value, and that each answer lands as the expected change.
6. **LLM judge only where code cannot judge:** matching lines worded differently, whether each question is
   needed and clear, and the step 2 conversation (one question at a time, plain words, turn count). A rubric file,
   three runs per case. Calibrated against Florin's or the estimator's labels on a sample (agreement and Cohen's
   kappa, with n).
7. **When:** plain-code scores on every skill change (headless, small, cheap); judge evals by hand before a skill
   release and on a schedule. **A release needs:** "source confirmed" at or above 95% (floor set by Florin, 2026-12-01); no worse on
   the holdout than the pinned baseline (from when W1.16 has built the golden set; until then, item 13 applies:
   "source confirmed" at or above 95% plus the per-item read); and, once one exists, at least one
   estimator-measured job. The weak set
   alone can never pass a release. While the set is small, the decision is the per-item difference read by Andrei
   and Florin, not an automatic pass; McNemar's exact test per item once n is big enough.
8. **The real loop:** with the firm's consent, each v1 to v2 difference shows where step 1 was wrong. Those become
   new golden cases. More jobs from the pilot estimator means better tests.

9. **Metrics (step 1), all by code, each with n beside it:**
   - **Coverage first:** the share of the estimator's line items found, weighted by cost (a missed item hurts
     more than a rough one). Weights come from a fixed table per section and unit, in our own words, versioned
     with the golden set; never from firm prices.
   - **Quantity error:** cost-weighted, per line and per section; and a per-line pass or fail within a tolerance
     per unit, so two runs can be paired (McNemar).
   - **Spurious lines** (precision).
   - **Asked versus guessed:** where a dimension is missing, did it ask, or invent one?
   - **Confidence calibration** per dimension: does "missing" or "partial" really predict bigger error? A
     reliability table, not one score.
   - **Run noise:** 2-3 runs of the same job, so a real change can be told from noise.
   - Code also checks schema, units, arithmetic in "how measured", section sums, and quantities against the
     dimensions shown. The judge only asks "is the how-measured note honest?", after calibration.
10. **Corrections as labels.** Each builder change (was, now, why) becomes a candidate label with a fixed reason:
    missed item, misread dimension, wrong unit, scale, specification assumption, or builder preference. No free
    text in git. Builder preference is kept apart from errors. Label strength comes from one field the builder
    fills in on each change, "checked against the drawing: yes / no", stored with the change in the firm's review
    file, with no person's name; it reaches us only under the firm's consent record. We never track how the
    estimator works (no "drawing opened", no time spent: rules 6 and 10). Labels are promoted into versioned sets; the public
    jobs stay a frozen benchmark.
11. **Release blockers, adding to item 7 (one rule):** everything in item 7 still holds, including "the weak set
    alone never passes" and "at least one estimator-measured job once one exists". Added: any loss on a small
    must-not-miss set (structural and high-cost items) blocks; schema validity must be 100%; calibration must be no
    worse. Paired McNemar per line, on the benchmark and the holdout, becomes a blocker only once n is big enough;
    until then, the per-item difference read by Andrei and Florin decides.
12. **Mistakes to skip:** holdout misses hidden by default; if they are seen, the split is redrawn as a new version (`holdout.v2`), the old
    hash stays in the manifest, and the old holdout is retired as a benchmark; the judge made
    blind (strip job and skill identity first); judge calibration on 30+ items, one plain question each, the
    context shown, kappa per criterion; scores keyed by full job, run and line id, with failed runs counted, never
    dropped; values code can derive are never taken from the model's own labels; evals run on their own with a
    budget, not inside another job; a frozen snapshot freezes inputs only, never derived values; test runs are
    sandboxed and never write shared data; one source of scores (docs link to it, never copy numbers).

13. **Until discovery (Florin, 2026-12-01).** The estimator sessions (W2.3, W2.4) will change the golden set: its
    items, expected answers and maybe the sections. Until the golden set is built after them: no pinned baseline,
    no regression gate, no McNemar. Only the plain-code checks, "source confirmed", and the per-item read by Andrei
    and Florin. The scorer (W1.16) and the scripted builder (W1.17) are built after discovery, against the new set.

## Options considered

1. Judge everything with a model. Rejected: quantities can be checked by code, which is free and exact.
2. Only human review. Rejected: does not scale and cannot compare versions.
3. Keep labels in git, like planning-harvest. Rejected: our labels are firm files (rule 1).

## Consequences

- W1.16 builds the step 1 scorer and the weak golden set; W1.17 the scripted builder and the step 2 scorer.
- W2.3 (estimator review session 1): Florin asks the pilot estimator for 2 or 3 past jobs, with drawings and the estimator's own take-off, and written consent.
- A new ADR records that consent and where the files live before any firm file enters our private store.
