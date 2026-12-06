# 0034. Baselines in git: ids, codes and numbers, no text

Date: 2026-12-06. Status: accepted (Florin, 6 Dec 2026: "the first numbers can go in ... It's not a problem ...
They gave us permission to use those golden sets. No legal problem there."; and "I need a baseline ... so I can do
McNemar on them"). Building the packs is P122, not started (Florin: not now). Numbers in git: Florin, 6 Dec 2026: the golden sets are
cleared for our use by the firm; they are cleaned sets, not the files the customer sent.

## Context

`evals.compare` (ADR 0033) needs, for each side, which firm lines are covered: the judge's per-line verdicts. Those
sit only on the laptop, beside each take-off (`~/bt-eval-runs/<run>/<job>/plain/judge-nrm.json`). Git holds the
ledger (`evals/scores.csv`) and the final sums (`evals/totals.csv`): numbers per job, not per line. So the baseline
for every comparison (today `notes-v4`, house v4, 2026-12-05) exists on one machine only. Lose the laptop and no
later change can be tested against it.

Rule 1 (AGENTS.md) keeps the firm's take-offs, prices and names out of git, and our take-offs with them (their
text comes from the firm's drawings). The quantity check (split-aware, and Bland-Altman before against after)
needs the numbers on both sides. The firm has cleared the golden sets for our use (Florin, 6 Dec 2026), so their
numbers may come in under rule 10 with this record; their text and the firm's name stay out.

```mermaid
flowchart LR
    run[("laptop: run folder<br/>take-off + judge-nrm.json")] --> pack["evals baseline pack<br/>(code, no model)"]
    pack --> git[("git: evals/baselines/&lt;label&gt;/&lt;job&gt;.json<br/>ids, codes, kinds, units, quantities, hashes")]
    git --> cmp["evals.compare<br/>McNemar on coverage and quantities,<br/>Bland-Altman on quantities"]
    run --> cmp
```

## Decision

1. Every run that is a baseline, or a ledger row someone may compare against, gets a pack in git:
   `evals/baselines/<label>/<job>.json`. Per firm line: id, NRM 1 code, unit, quantity, kind, our line id. Per
   line of ours: id, unit, quantity. Plus the run's set (work or holdout), the ideal set's hash, the judge
   prompt's hash and the take-off's hash, so a pack is tied to exactly what was judged.
2. No text: no descriptions, no firm name, no job names beyond the F-0xx ids, no prices. The pack is written by
   code; a test checks that every value is an id, a code, a kind, a unit, a number or a hash.
3. `evals.compare` reads a pack as side A or B: McNemar on coverage and on quantities within tolerance (same firm
   line, before against after), and Bland-Altman of ours against the firm per item, before against after. A
   baseline needs nothing from the laptop.
4. Work set and holdout packs sit apart (`set` in each file) and are reported apart. Holdout packs are written only
   at milestones (AGENTS.md, measuring and scoring 2).
5. The same kinds of value (F-0xx ids, NRM codes, units, quantities, counts, verdicts; no text, no firm name) may
   also appear in plan files and design docs that report eval results.
6. Open, not decided here: a backup of the ideal sets' text (descriptions), outside git, so a new run can still be
   judged after a lost laptop. Florin decides where.

## Consequences

- Coverage and quantities compared against any packed baseline from any clone, laptop or not.
- Small: about 50 to 600 lines a job, some kB each.
- Firm line ids are rows of the ideal set: if an ideal set is rebuilt, its hash changes and old packs no longer
  compare with new runs; the tool refuses, and the baseline is re-judged.
- The firm's quantities per line are in git (cleared, above); a future agreement with another firm needs its own
  record before its numbers come in.
