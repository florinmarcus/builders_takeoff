# Evals: scoring a draft take-off

> Where am I: [architecture](../ARCHITECTURE.md) → **this page**. **What we measure, for any result: [net and gross](evals-standard.md#what-we-measure).** How a change is proved: [evals standard](evals-standard.md). Decisions: scores on the drawings-only golden set
> ([ADR 0073](../../decisions/0073-score-on-the-drawings-only-golden-set.md); a job with no firm quantities on our
> calibrated take-off alone, [ADR 0108](../../decisions/0108-no-firm-quantities-scored-on-our-full-take-off.md)), bands by number only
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
    card[("job card scope<br/>(a job with no firm quantities)")] --> skey["answer key v4, basis scope<br/>our lines only<br/>answer_key build-scope"]
    skey --> plain
    key --> plain
    key -.-> gaps["gap score: hits,<br/>false confidence, noise<br/>(not built yet)"]
    ours[("our draft take-off<br/>(BIM route: a workbook,<br/>not scored yet)")] -.-> judge
    ours -.-> plain
    drawn --> judge["pair judge, count once<br/>evals.judge_flow"]
    exp --> plain["plain judge<br/>evals.expected_judge"]
    judge & plain --> bands["bands: within 10 / 25 / 50%,<br/>>50%, unit mismatch, not found"]
    bands --> ledger[("evals/scores.csv")]
    bands --> cmp["before vs after<br/>evals.compare (McNemar)"]
    rd["the drawing reader's floor areas,<br/>scored against our own measure"] --> hist[("evals/history.csv")] --> trend["results/trend.md"]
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
Job ids: `F-0xx` (first firm) and `B-0xx` (second firm), `evals/run.py` `JOB_RE`. The holdout of both firms is one
list, `evals/run.py` `HOLDOUT` (F-003, F-006, F-010, B-001, B-003): the tagger refuses it, the ledger refuses it in
the work set and marks its rows holdout even when a golden folder's `holdout.json` lists only the first firm.
`split` places the second firm's jobs by its fixed split (`SECOND_FIRM`: B-001, B-003 holdout; B-002, B-004 work),
in a new draw and over a saved `holdout.json`, also when the file lists only the first firm; the seeded draw
covers only the other jobs.

| Set | Jobs | Use |
|---|---|---|
| work | F-002, F-005, F-007, F-008, F-009, F-011, F-012, F-013 | tuning and rungs (rungs on F-002, F-007, F-008, F-009, F-011, F-012) |
| holdout | F-003, F-006, F-010 | milestones only; never tune on it |
| left out | 5 jobs | no measured reference (ADR 0020) |

The second firm's jobs (B-001 to B-004) have their own split: [second-firm split](second-firm-split.md).

### Which jobs may we tune on

Three kinds, never mixed. A result always says which kind it is from.

```mermaid
flowchart LR
    work["TUNING: 10 work jobs<br/>look, build, tune"] --> seen["score: 'known'"]
    fresh["BLIND: P-0xx, public planning drawings<br/>opened once, the code frozen"] --> once["score: 'unseen', once"]
    once -. "from then on known:<br/>the next test needs new ones" .-> seen
    hold["LOCKED HOLDOUT: 5 jobs<br/>never opened while building"] -. "a milestone only" .-> mile["take-off score<br/>against the firm's own"]
```

| Kind | Jobs | What it can tell | What it cannot |
|---|---|---|---|
| tuning (work) | F-002, F-005, F-007, F-008, F-009, F-011, F-012, F-013, B-002, B-004 | that a change works, and harms nothing | that it works on a new job: we built on these |
| locked holdout | F-003, F-006, F-010, B-001, B-003 | the whole take-off beside the firm's own, on jobs no rule was made on | anything, once it is looked at to mend something |
| blind (W1.321: [38% against 68%](../results/blind-test.md)) | `P-0xx`, as they come. Spent, so known now: P-001 (the rehearsal), P-003, P-009 to P-012, P-014, P-015, P-017. Next: P-019 on | whether the drawing reader is fitted to the jobs we know: rooms and floor areas | a whole take-off: there is no firm's take-off, and a planning drawing holds about a third of the detail of a building drawing |

How each set is built, checked and changed: [the golden set](golden-set.md), for the answer-key builder and the manager. In short:

| Set | What it holds | Who scores against it |
|---|---|---|
| ideal | the firm's take-off, cleaned | none: every scorer refuses it |
| drawings-only | its lines the drawings show or imply | the pair judge |
| calibrated (the answer key) | those lines in our terms (the expected set), plus our own measured lines and gaps | the plain judge |

- The plain judge reads only `takeoff/bt-cloud/calibrated/`, always the latest. A line in it changes by a red team's pass,
  or once [a person has checked our line on the drawing](golden-set.md#a-person-checked-it) (ADR 0127): [the golden set](golden-set.md), step 4.
  Rows with a checked line are in no band: the report lists them apart, "same as the checked result" (within 10%) or "moved from the checked result". That guards against change; it is no proof.
- When the firm's number is presumed right, and what the product's own take-off must be checked against:
  [known blind spots](golden-set.md#known-blind-spots-of-the-estimator-team).

## Who reads what: two access levels (W1.196, ADR 0104)

```mermaid
flowchart LR
    subgraph key["answer-key builder only (AWS role bt-answer-key)"]
        raw[("firm take-offs (raw)<br/>takeoff/answer-key/, jobs/")] --> ideal[("ideal set<br/>bt-cloud/ideal-tagged-v2/")] --> drawn[("drawings-only set<br/>bt-cloud/drawn-set-v2/")]
    end
    drawn -->|"python -m evals.expected_set, answer_key, team<br/>(and evals.drawn_set, evals.drawn)"| cal
    subgraph everyday["everyday: every other session and the runtime (AWS user bt-session)"]
        dwg[("drawings<br/>takeoff/drawings/")]
        out[("our other outputs<br/>takeoff/bt-cloud/")]
        cal[("our calibrated take-offs, approved<br/>bt-cloud/calibrated/")]
    end
    cal -->|"evals.expected_set.require(None, None, job)"| judge["plain judge<br/>evals.expected_judge<br/>(no --golden)"]
```

| Level | May read | Never reads | How it gets there |
|---|---|---|---|
| everyday | drawings (`takeoff/drawings/`), our outputs (`takeoff/bt-cloud/`, our calibrated take-offs in it), logs | the ideal set and the drawings-only set (inside `takeoff/bt-cloud/`), raw firm take-offs (`takeoff/answer-key/`), raw second-firm jobs (`jobs/`), and any other folder under `takeoff/`; one exception: the checker and the blind test read `takeoff/planning-sets/`, public drawings, by another login ([data map](data-map.md)) | AWS user `bt-session` (`tools/aws/everyday-policy.json`); `expected_judge` without `--golden` |
| answer-key builder | the above, plus the four guarded folders | - | AWS profile `bt-answer-key` (`tools/aws/answer-key-policy.json`, only Florin's login may use it); only `python -m evals.expected_set`, `evals.answer_key`, `evals.team`, `evals.drawn_set`, `evals.drawn`, or by hand from Florin's own terminal with that profile (cleaning the ideal set; a scope check, ADR 0111) |

The firm's raw take-off, the ideal set and the drawings-only set all hold firm lines: they are one level. The folders
stay where the [data map](data-map.md) has them; nothing moves. The builder keeps local copies under the same folder
names, or in a folder named `answer-key`. Our calibrated take-offs keep firm refs, the firm's figures beside ours and,
in `team/`, the firm's wording of the lines the team measured; they are approved and stay readable.

Without the drawings-only set, `require` still checks the approval, the file hash and the key's own checks. It cannot
check that the drawings-only take-off changed since (the plain judge's report says so), and it refuses a scope-basis
job (B-004, ADR 0108), which is proven against that set (P252).

Enforced in two layers:

1. **AWS (the lock).** `tools/aws/`: the everyday policy allows only its folders and denies the guarded ones; the
   builder role adds them; a bucket statement denies the guarded folders under `takeoff/` to everyone but the builder
   role. A folder nobody listed is closed to everyday sessions. Florin applies them (steps in ADR 0104).
2. **Repo (the guard rail).** `tools/gates.py`: the hook blocks a Bash or PowerShell call, or a Read, Grep, Glob, Edit or Write
   path, naming a guarded folder in S3 or a local folder of that name, a `cd` into one, or a copy of a whole folder
   above them (`takeoff/`, `takeoff/bt-cloud/`), unless every command in the call is one of the build commands above
   (or `aws s3 cp|sync|ls --profile bt-answer-key`). The push gate and CI fail on code outside the build modules and
   `evals/s3paths.py` that names them (`firm_raw_code_problems`).

The older firm-line scorers (`judge_flow` and the ledger rows built from it, `judge_nrm`, `judge_node`, `kinds`,
`qty_compare`, `qty_groups`, `totals`, `money_right`, `compare`, `miss_buckets`, `run`) read the drawings-only set:
they are answer-key level now. The hook refuses them on a guarded folder, so a Claude session cannot run them; they
run only from Florin's own terminal until P238 moves them onto our calibrated take-offs. `evals.expected_judge`
without `--golden` is the scorer a Claude session runs.

## Scores

The scored lines are the firm's DRAWN and IMPLIED lines (ADR 0073, 0079); for a job with no firm quantities, our
full take-off on its approved scope-basis key (ADR 0108, [the golden set](golden-set.md), step 7). The plain judge (`evals.expected_judge`)
on a v4 key also scores our own lines measured from the drawings: every line with a number (ADR 0110; before it,
only where 2+ independent methods agreed within 5%), and leaves out firm lines the key removed as not on the drawings (ADR 0105). The pair judge headline and the ledger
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
- **Ledger** (`evals/ledger.py`, from Florin's terminal until P238): one row per job per judge run in `evals/scores.csv`; after every ledger run the new
  file goes to Florin's private page "Take-off scores".
- **The history of our own measuring** is another table: [below](#history). The ledger scores the firm's lines, the history what the drawing reader measures.
- **Older pieces still used by the above:** the word matcher (`match.py`, `words.json`), the importer for firm
  spreadsheets (`importer.py`), the source check (`source_check.py`, `pdftext.py`), job scores (`score.py`), the
  runner (`run.py`: golden folder, split, contestants; no default drafter until the BIM route drafts).

## One change at a time (a rung)

Change one thing, run the jobs twice, compare with `python -m evals.compare` (ADR 0033, 0036; from Florin's own
terminal until P238, so a session's change waits there for its verdict): two drafts a side, a
line covered only when both cover it, a job worse only beyond its own measured noise. Keep the change only if McNemar
on the firm lines says better (pooled p < 0.05, no job significantly worse), or it fixes a named failure and harms
nothing. Say "not yet better", not "dropped". Every bug a run finds gets a case in the technical golden set first
([tech golden](tech-golden.md), ADR 0066).

This is for a draft take-off. A change to the drawing reader goes by the [evals standard](evals-standard.md), and is compared as below.

<a id="reader-compare"></a>
## Comparing two versions of the drawing reader (W1.269, W1.273)

Purpose: say whether a change to what the reader finds is better, worse, or not proven. It is step 4 of the
[evals standard](evals-standard.md), which says when to run it. A Claude session can: it reads our reader's scores against our own
counts, never a firm's lines. Why: [ADR 0118](../../decisions/0118-a-reader-change-is-compared-by-job.md), changed in part by [ADR 0120](../../decisions/0120-holes-closed-in-the-reader-comparison.md).

```mermaid
flowchart LR
    b[("before: 2 readings")] & a[("after: the same 2")] --> ad["adapter<br/>evals/reader_scores.py<br/>ids, passed or not,<br/>wrong with no flag"]
    ad --> pr{"two real readings?<br/>paired by id: same items<br/>on both sides?"}
    pr -- no --> stop["stops, says why"]
    pr -- yes --> fl["printed first: floors here,<br/>floors missing<br/>evals/reader_floors.json"] --> st["b, c, McNemar p<br/>gain and margin: whole<br/>jobs, then floors<br/>evals/paired.py"]
    st --> v{"a verdict for each piece<br/>evals/reader_compare.py"}
    v --> w["worse"]
    v --> bt["better on known floors:<br/>helps us decide, not proof"]
    v --> n["not proven: the reason"]
```

```
python -m evals.reader_compare --before 'BEFORE/*/r1' 'BEFORE/*/r2' --after 'AFTER/*/r1' 'AFTER/*/r2' --change "in a few words" --try 1
```

**Input.** One argument is one reading of every floor: a folder, a quoted pattern of folders, or a `.json` file of records
(`piece`, `job`, `floor`, `item`, `passed`, `wrong`, and if known `sure`, `found`, `checked`). In a folder it takes every `score.json` (rooms, `proto/w1236/score.py`) and
`door_score.json` (inside doors, `proto/w1254/score.py`), at any depth. The door file does not name its plan: it is taken from the
rooms' `score.json` in a folder above it, or from a folder named by the plan id. Reading 1 before is held against reading 1
after. Ids and numbers only: room names stand in the files and are never copied.
A result, a size or a question the adapter does not know stops the run; so does a room score made before merged rooms were seen (W1.250).
Two readings of a side that share a file, or where one holds nothing the other does not, stop it too: one reading is not two. Single floors with the same content are named.
What is identical before and after is said at the top, never refused: floor by floor, and loudly when a whole reading is. It can be honest, or the wrong file.

**Floors, printed first.** `evals/reader_floors.json` lists the counted rooms and doors of every floor the reader has been scored on, 19 floors of 8 jobs, numbers only.
The report says which are here, how many items each holds, and what is missing. While any listed floor is missing, of rooms or of doors, nothing is "better", for either, unless `--missing-because "..."` says why.
The same holds for a listed floor with no second reading: it is named, and a reading not made is a "-" in the tables, never a 0.
A floor is matched within its job by its number of items, so a floor short of a room is a missing one. A floor of a new job goes into the list once it has been read.

| Piece | A pass (default) | Other questions | Wrong with no flag |
|---|---|---|---|
| Rooms | `sure`: held, not assumed, and not more than 10% off its printed area (the scorer's own "held, not assumed" count includes the last kind) | `--rooms found`: held at all | an area more than 10% out; each counted room in a space that merges rooms (the scorer counts the space once) |
| Inside doors | `found`: in the right wall | `--doors sure`; `--doors width`: printed width within 10%, off a schedule | a wrong size or tag with no doubt; a floor's false doors with no doubt, as one count |

Rooms and doors that the scorer sets apart (stairs, shafts) are not scored, but are still watched for "wrong with no flag".
**Could be checked:** a room held as sure where the sheet prints an area, or seen to be merged; a door held with no doubt whose size or tag is in a schedule. The report says "0 of 41", never a bare 0.

**What is counted**

- **Paired by id.** An item, floor or reading on one side only stops the run. A floor read once where others were read twice
  counts on the reading made, and is said.
- **b, c and flips** (ADR 0036). An item passes on a side only when every reading passes it, fails only when every reading fails it.
  b: failed before, passes after. c: the other way. One that flips between readings is noise and in neither.
- **Wrong with no flag** is no pass, whatever the question. It is **new** when every reading after has it and none before; the rest go under "look at these". With one reading a side any new one
  counts, and the reason says so. It is **cured** when every reading before has it and none after: that is a win in b and in the gain, though the item is now a question. Fewer is not cured: it is
  shown and not won, unless the item now passes in every reading and before in none. False doors are a count: new is the fewest after above the most before, and 9 to 8 wins nothing.
- **Gain:** the change in the pass rate, each item counted by its share of readings passed.
- **Margin:** 2,000 redraws, seed 20261227: whole jobs with replacement, then whole floors within each job drawn. A job where nothing passes on either side is left out of both, and named.
- **Sure, questions, found,** before and after, for every floor, whatever counts as a pass. A line of its own names each floor where an item
  sure in every reading before is sure in none after, or where fewer are sure in all. It counts by item, so as many newly sure do not hide it. Records that do not tell what is sure get no such line.
- **By floor and by job, for information:** how many win more than they lose, and the sign test.

**The verdict,** one for each piece, none for all together: rooms that gain would hide doors that lose.

| Verdict | When |
|---|---|
| **worse**, any one is enough | anything new wrong with no flag, as above; McNemar p < 0.05 against; the whole margin below 0 |
| **better**, all are needed | McNemar p < 0.05 for; the whole margin above 0; items won on at least two jobs; no listed floor, of rooms or doors, missing or read only once without a reason; not worse |
| **not proven** | all else, with each reason: one job only, too few jobs, p, the margin holds 0, nothing won, nothing moved |

On known floors "better" is printed as "better on known floors: helps us decide, not proof". Plain "better" needs `--unseen`,
which is refused for any job in the list. "Not proven" may be kept when it fixes a known, named fault and harms nothing
(ADR 0033, point 3), and is labelled so in the tool's words: "not proven; not proved on more than n floors of m jobs".

**Few jobs.** The sign test by job can give no p under 2 / 2^n when n jobs move: 0.016 for 7, 0.0078 for 8, and under 0.05 only from 6
jobs, all the same way. The margin is easier: 4 of 8 jobs gaining already takes it off 0, at p = 0.125 by job. The tool prints a warning
whenever the margin leaves 0 and the sign test by job does not reach 0.05.

**Example, W1.267's counts:** rooms sure 248 / 248 to 255 / 255 on 19 floors of 8 jobs. b = 6, c = 0, p = 0.031, all on one floor. The
margin starts at 0. Verdict: "not proven: one job only; the margin holds 0".

<a id="reader-compare-weak-points"></a>
**Weak points we know of**

1. **"Worse" is said too easily,** and few jobs can be enough for "better" (2 of 2, or 3 of 4 to 6, each winning 4 rooms of 10 on one floor): [two rules compared](#two-verdict-rules), below.
2. **"Won on two jobs" needs one item on the second job**, even if that job loses more than it wins. A job may get worse inside a
   "better": it is listed under "where it got worse", not judged. So is a fall in sure.
3. **One reading a side is allowed**, with a warning, and on listed floors "better" then needs a reason typed. Noise is not measured, and flips look like gains.
   A floor the list does not hold, and any run with `--unseen`, is only warned about, not stopped.
4. **An item that only becomes shaky** (both readings pass, then one) is in neither b nor c. It shows in the flips and the gain.
5. **Silent errors that move about are not "worse":** many in each reading, each time on other items, are only under "look at these". Read that line.
6. **A cure counts even if the item is then not found at all.** It shows in the found column.
7. **Large jobs weigh more** in the gain: B-004 holds 153 of the 355 rooms.
8. **The count is an AI's, and no person has checked it.** A second AI found 0.6% of it wrong ([W1.270](#how-far-we-trust-the-count)).
   A change that copies its mistakes scores as better.
9. **"Wrong with no flag" sees only what the scorer sees.** A false door gone and another new on the same floor is not seen.
10. **Some things typed are not checked:** the try number, the reason for a missing floor, the question asked (`--rooms`, `--doors`), and `--unseen` for a job read but never scored (B-002). Choose before the
   run: of 20 changes that do nothing, about one reaches p < 0.05.
11. **Walls, windows and partitions cannot be compared yet** (P308).

<a id="two-verdict-rules"></a>
**Which verdict rule is open, for Florin** (P311): today's, or a count of jobs (better when 3 or more jobs go up and none down, worse when 3 or
more go down and none up). Tried on made-up changes, the count says "worse" wrongly less often and lets more bad changes pass: [the numbers](../results/evals.md#two-verdict-rules).

**Tests:** `tests/test_reader_compare.py` and `tests/test_reader_compare_holes.py` (the red team's findings), each number worked out by hand beside it; `tests/test_reader_rules_sim.py`. **Code:** `evals/paired.py` (the statistics,
reads no file; `evals.compare` takes `binom_p` from it), `evals/reader_scores.py` (the adapter), `evals/reader_compare.py` (pairing,
verdict, report, command), `evals/reader_rules_sim.py` (the two rules). Written rule only: no gate checks that it was run.

<a id="history"></a>
## The history of our measurements (W1.385)

Purpose: what the drawing reader measured, version by version, in one table, so that a trend can be seen. When a row is added, and by whom: [save it](evals-standard.md#save-it). Why: [ADR 0181](../../decisions/0181-every-measurement-is-saved-in-git.md).
The pages made from it: [the trend](../results/trend.md), and one a job.

```mermaid
flowchart LR
    f["a scorer's csv:<br/>whole versions"] --> r{"each row"}
    r -- "holdout, unknown house,<br/>text, m2 of a public house,<br/>net or gross not theirs" --> x["refused:<br/>nothing is added"]
    r --> v{"each version"}
    v -- "public houses'<br/>own rows" --> pf[("a private file,<br/>outside git")] --> pp["private pages:<br/>every house"]
    v -- "a house, floor or reading left out,<br/>floors or groups that do not add up" --> x
    v --> o{"beside the table"}
    o -- "there already, other houses, or<br/>an old row changed without naming it" --> x
    o -- "known houses whole;<br/>public ones by group" --> t[("evals/history.csv")] --> p["a page a job: floor x type,<br/>a column a version"]
    t --> q["the trend page: each type across<br/>the jobs; groups of jobs last"]
```

One row for each scored version, type, house, floor and reading, and two for each group. Numbers, hashes, ids and fixed words only.

| Column | What |
|---|---|
| `date`, `made`, `commit`, `merged` | the day it was scored; when the code was made (UTC: the order of the columns); the code; was it in `main` then, `yes` or `no` |
| `what`, `blanks`, `truth` | the type measured, one of the fixed list in `WHAT`, each with its one unit (`rooms, floor area` is what the reader holds, `the list, floor area` what the quantity list says of it: whole halls were lost between the two); what the list left empty is counted as `wrong` or `left out`; the sha256 of the sealed set of true amounts (one file a house: of their hashes, sorted and joined, the same on every row). **Only rows alike in all three stand on one trend** |
| `scorer`, `base` | the scorer's hash; the commit whose AI readings were used, its own when read afresh; two with a `+` when known and public houses were read at two, `none` when the scorer did not say. A change of either is marked on the page |
| `group` | `known`: houses we build on. `new`: public ones, first opened for a blind test, and no longer unseen. `tuned`: those of them we tuned a rule on. No row adds two groups up |
| `house`, `floor`, `reading` | an id with `r1` or `r2`; or `total` with `worse`, each house's reading with the larger gross, or `other`. `floor`: `b`, `g`, `1`, `2`, `3`, `loft`, and always `all`: the floors that were measured, together |
| `unit`, `true` | `m2`, `m` or `no.`, as the type has it, with the true amount: known houses and their total. Units are never added up together. `%` with `true` empty: public houses, [by group only](#public-houses) |
| `over`, `under`, `missed` | in that unit: [what we measure](evals-standard.md#what-we-measure) |
| `silent_count`, `silent` | wrong by more than 5%, or missed, with no question asked: how many, how much. Both empty: not counted. A length of wall has only how much; public doors and windows only the share |
| `net`, `gross` | % of the true amount |
| `note` | empty, `stopped`, `crashed`, `none given` (the list has no number of it), `none there` (a floor of a known house that has none in truth: no net or gross, only what we hold too much), `a floor stopped`; or `not scored`: a sealed measuring is there and no version is scored on it, so the row holds no number |
| `houses` | the hash of the private rows behind a group of public houses; the code writes it |
| `replaces` | empty; or the id of a wrong row that this one stands for |

<a id="public-houses"></a>
**Public houses stand in git by group only, `new` and `tuned`: no house, no floor, no sum of two groups; their doors and windows in steps of 5%.** Shares by house beside sums over the same houses, over several versions, can be solved for the true amounts, and in whole % one number of doors alone fits.
The scorer still hands in every house: the code checks that they add up, then puts their rows in the private file (`--private`) and rounds the group's. The private pages show every house: `page --private FILE --to FOLDER`.

<a id="put-right"></a>
**A wrong row is put right by a new one** that names it in `replaces`. Both stay in the table; the pages show the new one and say how many were put right. `python -m evals.history ids COMMIT HOUSE` gives the ids. A floor that changes changes its house and totals too: all of them in one file, and the version must add up again. A row already replaced cannot be named again: name the one that stands now.

**Checked:** net and gross from the three amounts, within rounding; what stopped or crashed is all missed, and what is all missed says why; every house and floor is there with both readings, and the same ones as in the versions before; a house is the sum of its floors, and the known
total of its houses (public ones: between their parts, checked before they go in the private file); silent items add up; the private file is the one the table was made with, by its hash.

**Two words, kept apart:** `not measured`: we hold no measuring of our own. `not scored`: we do, and nobody scored that version. No cell is blank, and nothing is worked out backwards.

**Kept so by tests, on every push:** the pages are what the table gives; every row in git passes the same rules; no old row differs from `main`.

**Not on this trend:** [the first blind test](../results/blind-test.md), counted another way. `evals/scores.csv` stays as it is. **Code:** `evals/history.py`; tests: `tests/test_history.py`.

<a id="how-far-we-trust-the-count"></a>
## How far we trust the count

An AI made it and no person has checked it. Tested with planted mistakes, a second AI caught 91% and 96% of them and found 0.6% of the real count
wrong; our reader misses the same ones ([the result](../results/evals.md#how-far-we-trust-the-count)). The checker, the count and the reader are
the same AI, so a mistake they all make stays unseen.

## Commands

```
python -m evals.drawn_set ...                                 # build the drawings-only set (answer-key builder only)
python -m evals.expected_set rewrite|verify|measure|count ...  # build the expected set (answer-key builder only)
python -m evals.expected_judge ...                            # our lines against our calibrated take-offs: the one a session runs
python -m evals.reader_compare --before READING ... --after READING ...  # two versions of the drawing reader (a session runs it)
python -m evals.history add FILE [--private FILE]             # save a scored version; then: python -m evals.history page
python -m evals.answer_key build --base EXP --edits E.json --golden DRAWN --out EXP5 --job F-0xx  # answer key v4 (builder only)
# the rest read the firm's lines: from Florin's own terminal only, until P238
python -m evals.judge_flow ...                                # pair judge, count once: the headline
python -m evals.judge_node --golden IDEAL --runs RUN [RUN ...] # node judge: a view
python -m evals.compare --golden IDEAL --a RUN [RUN ...] --b RUN [RUN ...]
python -m evals.ledger [--label TEXT] [--set work|holdout]
python -m evals.totals --golden IDEAL --runs RUN [RUN ...] [--label TEXT]
python -m evals.run --golden FOLDER --dry-run                 # score saved drafts
```

Each command's `--help` lists its arguments. Results of past experiments are in git history (ADR 0095 names the
commit).
