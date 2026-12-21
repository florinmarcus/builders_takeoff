# Evals: scoring a draft take-off

> Where am I: [architecture](../ARCHITECTURE.md) → **this page**. Decisions: scores on the drawings-only golden set
> ([ADR 0073](../../decisions/0073-score-on-the-drawings-only-golden-set.md)), bands by number only
> ([ADR 0074](../../decisions/0074-scores-are-bands.md)), target 100% within 10%
> ([ADR 0083](../../decisions/0083-target-100-within-10.md)), the expected set
> ([ADR 0085](../../decisions/0085-expected-set-in-our-terms.md)). Clean slate: [ADR 0095](../../decisions/0095-clean-slate-for-the-bim-model-route.md).

```mermaid
flowchart LR
    firm[("firm take-off<br/>(laptop, never git)")] --> ideal[("ideal set<br/>fixed cleaning rules, laptop<br/>read by evals.run.firm_takeoff")] --> drawn["drawings-only set<br/>drawn + implied lines<br/>evals.drawn_set"]
    drawn --> exp["expected set<br/>in our terms, approved once<br/>evals.expected_set"]
    ours[("our draft take-off<br/>(BIM route: not built yet)")] -.-> judge
    ours -.-> plain
    drawn --> judge["pair judge, count once<br/>evals.judge_flow"]
    exp --> plain["plain judge<br/>evals.expected_judge"]
    judge & plain --> bands["bands: within 10 / 25 / 50%,<br/>>50%, unit mismatch, not found"]
    bands --> ledger[("evals/scores.csv")]
    bands --> cmp["before vs after<br/>evals.compare (McNemar)"]
    classDef todo stroke-dasharray: 5 5
    class ours todo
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
3. **Expected set** (`evals/expected_set.py`, ADR 0085, 0086, 0088): the drawings-only lines rewritten once in our
   terms (node, building, storey, unit, quantity), checked twice by the AI and by plain code, approved by Florin, then
   static: the answer key. `evals/expected_judge.py` joins our lines to it on node + building + storey, no model,
   per stage of a saved run: key set (`keyset.json`), measured quantities (`house.json`), draft.
   Node names come from `method/dictionary.v2.json` (`evals/dictionary.py`). The rewriter's prompts are tried first
   on small invented jobs (`evals/bench_expected.py`, ADR 0080).

## Who reads what: two access levels (W1.196, ADR 0103)

```mermaid
flowchart LR
    subgraph key["answer-key builder only<br/>S3 takeoff/answer-key/ and jobs/<br/>AWS role bt-answer-key"]
        raw[("firm take-offs (raw)")] --> ideal[("ideal set")] --> drawn[("drawings-only set")]
    end
    drawn -->|"python -m evals.expected_set<br/>(and evals.drawn_set, evals.drawn)"| exp
    subgraph everyday["everyday: every other session and the runtime<br/>AWS role bt-everyday"]
        dwg[("drawings<br/>takeoff/drawings/")]
        out[("our outputs<br/>takeoff/bt-cloud/")]
        exp[("approved expected sets<br/>takeoff/expected/")]
    end
    exp -->|"evals.expected_set.require(EXP, None, job)"| judge["plain judge<br/>evals.expected_judge"]
```

| Level | May read | Never reads | How it gets there |
|---|---|---|---|
| everyday | drawings (`takeoff/drawings/`), our outputs (`takeoff/bt-cloud/`), approved expected sets (`takeoff/expected/`), logs | raw firm take-offs, ideal set, drawings-only set (`takeoff/answer-key/`), raw second-firm jobs (`jobs/`) | AWS role `bt-everyday` (`tools/aws/everyday-policy.json`); scorers call `require(EXP, None, job)` and `expected_judge` without `--golden` |
| answer-key builder | the above, plus `takeoff/answer-key/` and `jobs/` | - | AWS profile `bt-answer-key` (`tools/aws/answer-key-policy.json`, only Florin assumes it); only `python -m evals.expected_set`, `evals.drawn_set`, `evals.drawn` |

The firm's raw take-off, the ideal set and the drawings-only set all hold firm lines: they are one level. Locally the
builder keeps them in a folder named `answer-key`. The approved expected set is the only answer key the rest of the
system sees; `require` without the drawings-only set still checks the approval and the file hash.

Enforced in two layers:

1. **AWS (the lock).** `tools/aws/`: the everyday policy allows only its prefixes and denies the answer-key ones; the
   builder role adds them; a bucket statement denies `takeoff/answer-key/` to everyone but the builder role. Florin
   applies them (steps in ADR 0103).
2. **Repo (the guard rail).** `tools/gates.py`: the hook blocks a Bash or PowerShell call, or a Read, Grep, Glob, Edit or Write
   path, naming those prefixes or an `answer-key` folder, unless every command in the call is one of the build
   commands above (or `aws s3 cp|sync|ls --profile bt-answer-key`). The push gate and CI fail on code outside the
   build modules that names them (`firm_raw_code_problems`).

The older firm-line scorers (`judge_flow`, `judge_nrm`, `judge_node`, `kinds`, `qty_compare`, `qty_groups`,
`totals`, `money_right`, `compare`, `miss_buckets`, `run`) read the drawings-only set: they are answer-key level now,
and the gate blocks them on an `answer-key` folder. Moving them to the expected set: P238.

## Scores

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
python -m evals.drawn_set ...                                 # build the drawings-only set (laptop)
python -m evals.expected_set rewrite|verify|measure|count ...  # build the expected set (laptop or cloud)
python -m evals.expected_judge ...                            # our lines against the approved expected set
python -m evals.judge_flow ...                                # pair judge, count once: the headline
python -m evals.judge_node --golden IDEAL --runs RUN [RUN ...] # node judge: a view
python -m evals.compare --golden IDEAL --a RUN [RUN ...] --b RUN [RUN ...]
python -m evals.ledger [--label TEXT] [--set work|holdout]
python -m evals.totals --golden IDEAL --runs RUN [RUN ...] [--label TEXT]
python -m evals.run --golden FOLDER --dry-run                 # score saved drafts
```

Each command's `--help` lists its arguments. Results of past experiments are in git history (ADR 0095 names the
commit).
