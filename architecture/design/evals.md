# Evals: scoring a draft take-off

> Where am I: [architecture](../ARCHITECTURE.md) → **this page**. Decisions: scores on the drawings-only golden set
> ([ADR 0073](../../decisions/0073-score-on-the-drawings-only-golden-set.md)), bands by number only
> ([ADR 0074](../../decisions/0074-scores-are-bands.md)), target 100% within 10%
> ([ADR 0083](../../decisions/0083-target-100-within-10.md)), the expected set
> ([ADR 0085](../../decisions/0085-expected-set-in-our-terms.md)), the answer key with our lines and gaps
> ([ADR 0105](../../decisions/0105-answer-key-holds-firm-and-our-lines.md),
> [ADR 0106](../../decisions/0106-answer-key-is-opinionated-and-holds-expected-gaps.md)). Clean slate: [ADR 0095](../../decisions/0095-clean-slate-for-the-bim-model-route.md).

```mermaid
flowchart LR
    firm[("firm take-off<br/>(laptop, never git)")] --> ideal[("ideal set<br/>fixed cleaning rules, laptop<br/>copy in S3 ideal-tagged-v2<br/>read by evals.run.firm_takeoff")] --> drawn["drawings-only set<br/>drawn + implied lines<br/>evals.drawn_set"]
    drawn --> exp["expected set<br/>in our terms, approved once<br/>evals.expected_set"]
    exp --> key["answer key v4<br/>firm + our lines by source,<br/>confidence, evidence, gaps<br/>evals.answer_key"]
    key --> plain
    key -.-> gaps["gap score: hits,<br/>false confidence, noise<br/>(not built yet)"]
    ours[("our draft take-off<br/>(BIM route: not built yet)")] -.-> judge
    ours -.-> plain
    drawn --> judge["pair judge, count once<br/>evals.judge_flow"]
    exp --> plain["plain judge<br/>evals.expected_judge"]
    judge & plain --> bands["bands: within 10 / 25 / 50%,<br/>>50%, unit mismatch, not found"]
    bands --> ledger[("evals/scores.csv")]
    bands --> cmp["before vs after<br/>evals.compare (McNemar)"]
    classDef todo stroke-dasharray: 5 5
    class ours,gaps todo
```

Solid: built and tested. Dashed: not built yet. The judges and bands run today on saved drafts of the old route
(`evals.run --dry-run`) and on invented cases ([tech golden](tech-golden.md)).

All firm data stays on Florin's laptop or in S3 under `takeoff/` (ADR 0041, 0042). Git holds numbers only: opaque
job ids, NRM codes, units, quantities and counts (ADR 0034). The AI calls in the judges go through `ai/`
([model calls](model-calls.md)).

## The golden set

16 cases, one firm. The split is fixed (seed 20261203) and never redrawn; new jobs are added beside it.

| Set | Jobs | Use |
|---|---|---|
| work | F-002, F-005, F-007, F-008, F-009, F-011, F-012, F-013 | tuning and rungs (rungs on F-002, F-007, F-008, F-009, F-011, F-012) |
| holdout | F-003, F-006, F-010 | milestones only; never tune on it |
| left out | 5 jobs | no measured reference (ADR 0020) |

The second firm's jobs (B-001 to B-004) have their own split: [second-firm split](second-firm-split.md).

1. **Ideal set** (laptop only, no module builds it; `evals/run.py` `firm_takeoff` reads it): the firm's take-off cleaned by fixed, logged rules (notes, zero lines, items NRM 1 counts inside
   an element's rate). Wording, splits and quantities stay as written. Every removal is shown to Florin.
2. **Drawings-only set** (`evals/drawn_set.py`, ADR 0073): only the firm lines of class DRAWN or IMPLIED (ADR 0079);
   NOT SHOWN lines leave, logged and approved. Every scorer refuses any other golden folder. The class of each line:
   the line check (`evals/drawn.py`, `evals/drawn_check.py`, `evals/miss_buckets.py`), run when a job is added.
   Laptop or cloud (W1.202). The line check reads the job's scan: `transcripts/`, `scrapbook.json`, `specs.json`.
   The scan code (`extract.pages --render`, `extract.scrapbook`, `extract.transcribe`, `extract.specs`) left main
   in W1.152; a new job's scan runs from a scratch worktree of commit `d404357`, outside git, and its files stay in
   S3 under `takeoff/bt-cloud/extract-root/ks-F-0xx/`. Building into an approved set clears its approval (all jobs),
   so a cloud build never writes over the live set (`takeoff/bt-cloud/drawn-set-v2/`). S3 is read only unless
   Florin says (AGENTS.md): every upload below waits for his OK, asked by the manager:
   1. copy the whole live set to scratch, and the job's ideal folder from `takeoff/bt-cloud/ideal-tagged-v2/F-0xx/`
      (the ideal set's S3 copy; a job not there is not built in the cloud until the manager uploads it from the
      laptop); run `evals.drawn` on the scratch ideal copy, then
      `evals.drawn_set --out` the scratch copy, for new jobs only (a job already in the live set is never rebuilt
      this way: that needs its own brief);
   2. upload only the new job folders `drawn-set-v2/F-0xx/` (absent before, so nothing live changes: no scorer reads
      a job the live marker does not list) and the scratch marker as `drawn-set-v2/drawn-set.pending.json`;
   3. Florin reads the new removal logs; the manager runs `approve --out` on the scratch copy (or a fresh copy with
      the pending marker as `drawn-set.json`) and replaces `drawn-set.json` with the approved marker.
3. **Expected set** (`evals/expected_set.py`, ADR 0085, 0086, 0088): the drawings-only lines rewritten once in our
   terms (node, building, storey, unit, quantity), checked twice by the AI and by plain code, approved by Florin, then
   static: the answer key. `evals/expected_judge.py` joins our lines to it on node + building + storey, no model,
   per stage of a saved run: key set (`keyset.json`), measured quantities (`house.json`), draft.
   Node names come from `method/dictionary.v2.json` (`evals/dictionary.py`). The rewriter's prompts are tried first
   on small invented jobs (`evals/bench_expected.py`, ADR 0080).

4. **Answer key v4** (`evals/answer_key.py`, ADR 0105, 0106): the expected set plus our lines measured from the
   drawings, built by plain code from an `edits.json` kept beside the key (outside git). Every line: `source`
   (`firm` or `ours`), `confidence` (high, medium, low) and `evidence` (firm refs; or pages and how). A firm line not
   on the drawings is `removed` with why and evidence; one our line `replaces` stands for is replaced whole. The
   key's `gaps`: id, question to the estimator, why (evidence), lines affected, default. A `default` line is never
   high and always named by a gap. Our line records its `methods` and is scored by the plain judge
   (`headline: true`) only when 2+ independent methods agree within 5%; else it is a gap, not a number, and
   `answer_key.scored` (used by `expected_judge`) leaves it out. Our line carries `from` = the firm refs it
   `replaces`. Its `firm_quantity` is the sum of the firm lines it replaces (same unit); our lines that split one
   firm line by storey or block share a `firm_group` and are compared once, on their sum. Over 10% from the firm's
   figure needs agreeing methods and a gap. **Our lines and removals apply only to the plain judge
   (`evals.expected_judge`) on a v4 key.** The pair judge headline (`evals.judge_flow`) and the ledger rows built
   from it are unchanged: they still score the drawings-only set. Moving the headline to the answer key is later
   work (P238, open PR #122). Gaps: at most 8, frozen before any run (`answer_key freeze`:
   date + hash), changed only by a dated `gap_changes` record that says the run results were not seen.

   The fields of `edits.json`, exactly:
   - `removed`: [{`ref`, `why`, `evidence`: {`pages`, `how`}}]
   - `ours`: [{`id`, `node`, `building`, `storey`, `unit`, `quantity`, `confidence`, `evidence`: {`pages`, `how`},
     `replaces`: [firm refs], `methods`: [{`method`, `quantity`, `evidence`: {`pages`, `how`}}], `default`
     (optional), `firm_quantity` (optional; set by `build` when ours replaces scored firm lines)}]. Each `method`
     is a non-empty name, and the names must differ between independent ways of measuring.
   - `gaps`: [{`id`, `question`, `why`, `evidence`: {`pages`, `how`}, `lines`: [line ids], `default`}]
   - `gaps_frozen`: {`date`, `sha256`} (written by `answer_key freeze`)
   - `gap_changes`: [{`date`, `why`, `runs_unseen`: true, `sha256_before`, `sha256_after`}] We measure
   to a published standard, never a firm's habits. `check()` lists every problem; `build` and
   `expected_set.require` refuse a key with any. A new key goes to a new folder; Florin approves it with
   `expected_set approve`. Names: the schema is `expected.v4`; keys built with it go to the folder `expected-v5/`
   (`expected-v4/` holds v3 keys).

   ```mermaid
   flowchart LR
       edits[("edits.json<br/>removed, ours + methods, gaps")] --> fz["answer_key freeze<br/>gaps: date + hash,<br/>before any run"]
       v3[("expected set v3")] & fz --> b["answer_key build<br/>+ check"] --> k[("answer key v4")]
       k --> sc["answer_key.scored<br/>ours only when 2+ methods<br/>agree within 5%"] --> qa["(a) quantity bands"]
       k -.-> ga["(b) gaps: hits, false confidence, noise<br/>not built yet"]
   ```

## Scores

The scored lines are the firm's DRAWN and IMPLIED lines (ADR 0073, 0079). The plain judge (`evals.expected_judge`)
on a v4 key also scores our own lines measured from the drawings, only where 2+ independent methods agree within 5%,
and leaves out firm lines the key removed as not on the drawings (ADR 0105). The pair judge headline and the ledger
are unchanged (P238 moves them later).

- **Per firm line:** |ours / firm - 1| on the count-once group totals (`evals/count_once.py`, `evals/qty_groups.py`):
  within 10%, within 25%, within 50% (cumulative), and the counts >50%, unit mismatch, not found. Always a band with
  numbers ("within 25%: 29/46 = 63%"), never a word label. Money the same (`evals/money_right.py`).
- **The pair judge** (`evals/judge_flow.py`, judge v3) gives the headline: plain code holds the order; the AI answers
  small questions (NRM code per firm line, `judge_nrm.py`; kind of line, `kinds.py`, ADR 0048; pairs by meaning,
  `judge.py`). It remembers its verdicts (ADR 0032) and votes 3 times per new line. The node judge
  (`evals/judge_node.py`, ADR 0056) is a view.
- **Totals** (`evals/totals.py`): final sums by job, NRM group and element. **Quantity bands before vs after:**
  `evals/qty_compare.py`. **Second units** (nr or m2, m or m3): `evals/alt_units.py`.
- **Ledger** (`evals/ledger.py`): one row per job per judge run in `evals/scores.csv`; after every ledger run the new
  file goes to Florin's private page "Take-off scores".
- **Older pieces still used by the above:** the word matcher (`match.py`, `words.json`), the importer for firm
  spreadsheets (`importer.py`), the source check (`source_check.py`, `pdftext.py`), job scores (`score.py`), the
  runner (`run.py`: golden folder, split, contestants; no default drafter until the BIM route drafts).

## One change at a time (a rung)

Change one thing, run the jobs twice, compare with `python -m evals.compare` (ADR 0033, 0036): two drafts a side, a
line covered only when both cover it, a job worse only beyond its own measured noise. Keep the change only if McNemar
on the firm lines says better (pooled p < 0.05, no job significantly worse), or it fixes a named failure and harms
nothing. Say "not yet better", not "dropped". Every bug a run finds gets a case in the technical golden set first
([tech golden](tech-golden.md), ADR 0066).

## Commands

```
python -m evals.drawn_set ...                                 # build the drawings-only set (laptop or cloud)
python -m evals.expected_set rewrite|verify|measure|count ...  # build the expected set (laptop or cloud)
python -m evals.expected_judge ...                            # our lines against the approved expected set
python -m evals.answer_key build --base EXP --edits E.json --golden DRAWN --out EXP5 --job F-0xx  # answer key v4
python -m evals.judge_flow ...                                # pair judge, count once: the headline
python -m evals.judge_node --golden IDEAL --runs RUN [RUN ...] # node judge: a view
python -m evals.compare --golden IDEAL --a RUN [RUN ...] --b RUN [RUN ...]
python -m evals.ledger [--label TEXT] [--set work|holdout]
python -m evals.totals --golden IDEAL --runs RUN [RUN ...] [--label TEXT]
python -m evals.run --golden FOLDER --dry-run                 # score saved drafts
```

Each command's `--help` lists its arguments. Results of past experiments are in git history (ADR 0095 names the
commit).
