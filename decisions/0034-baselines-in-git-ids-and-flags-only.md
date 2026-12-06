# 0034. Baselines in git: ids and flags only

Date: 2026-12-06. Status: proposed (Florin's yes to write it, 6 Dec 2026: "I need a baseline ... so I can do
McNemar on them", and nothing lost if the laptop is).

## Context

`evals.compare` (ADR 0033) needs, for each side, which firm lines are covered: the judge's per-line verdicts. Those
sit only on the laptop, beside each take-off (`~/bt-eval-runs/<run>/<job>/plain/judge-nrm.json`). Git holds the
ledger (`evals/scores.csv`) and the final sums (`evals/totals.csv`): numbers per job, not per line. So the baseline
for every comparison (today `notes-v4`, house v4, 2026-12-05) exists on one machine only. Lose the laptop and no
later change can be tested against it.

Rule 1 (AGENTS.md) keeps the firm's take-offs, prices and names out of git, and our take-offs with them (their
text comes from the firm's drawings). A verdict file holds no text: firm line ids (`R2`, the row in the ideal
set), NRM 1 codes, the kind (`same`, `covers`, `none`) and our line ids.

```mermaid
flowchart LR
    run[("laptop: run folder<br/>take-off + judge-nrm.json")] --> pack["evals baseline pack<br/>(code, no model)"]
    pack --> git[("git: evals/baselines/&lt;label&gt;/&lt;job&gt;.json<br/>ids, codes, kinds, hashes")]
    git --> cmp["evals.compare<br/>McNemar on coverage"]
    run --> cmp
```

## Decision

1. Every run that is a baseline, or a ledger row someone may compare against, gets a pack in git:
   `evals/baselines/<label>/<job>.json`. Per firm line: id, NRM 1 code, kind, our line id. Plus the run's set
   (work or holdout), the ideal set's hash, the judge prompt's hash and the take-off's hash, so a pack is tied to
   exactly what was judged.
2. No text, no quantities, no firm or job names beyond the F-0xx ids. The pack is written by code; a test checks
   that every value is an id, a code, a kind or a hash.
3. `evals.compare` reads a pack as side A (or B) for McNemar on coverage. The quantity check (split-aware) still
   needs the take-offs and the ideal sets on the laptop; it says so when they are missing.
4. Work set and holdout packs sit apart (`set` in each file) and are reported apart. Holdout packs are written only
   at milestones (AGENTS.md, measuring and scoring 2).
5. Open, not decided here: a backup of the laptop's take-offs and ideal sets (encrypted, outside git) so the
   quantity check survives a lost laptop. Florin decides where.

## Consequences

- McNemar on coverage against any packed baseline from any clone, laptop or not.
- Small: about 50 to 600 lines a job, a few kB each.
- Firm line ids are rows of the ideal set: if an ideal set is rebuilt, its hash changes and old packs no longer
  compare with new runs; the tool refuses, and the baseline is re-judged.
- Quantity agreement is not covered until the backup (5) is decided.
