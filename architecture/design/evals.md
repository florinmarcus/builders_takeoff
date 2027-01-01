# Evals: scoring a draft take-off

> Where am I: [architecture](../ARCHITECTURE.md) → **this page**. **What we measure, for any result: [net and gross](evals-standard.md#what-we-measure).** How a change is proved: [evals standard](evals-standard.md). Decisions: scores on the drawings-only golden set
> ([ADR 0073](../../decisions/0073-score-on-the-drawings-only-golden-set.md); a job with no firm quantities on our
> calibrated take-off alone, [ADR 0108](../../decisions/0108-no-firm-quantities-scored-on-our-full-take-off.md)), scores are net and gross alone
> ([ADR 0262](../../decisions/0262-scores-are-net-and-gross-alone.md); the bands and McNemar on this page are what older tools still print, and no verdict, P1461), the expected set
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
    judge & plain --> bands["older output, no score:<br/>bands within 10 / 25 / 50%"]
    bands --> ledger[("evals/scores.csv")]
    bands --> cmp["older output, no verdict:<br/>evals.compare (McNemar)"]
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
| blind (W1.321: [38% against 68%](../results/blind-test.md); W1.475: [not decided](../results/blind-test-2.md)) | `P-0xx`, as they come. Spent, so known now: P-001 (the rehearsal), P-003, P-009 to P-012, P-014, P-015, P-017, P-019 to P-026. Next: P-027 to P-029, and the shut half of the new jobs below | whether the drawing reader is fitted to the jobs we know: rooms and floor areas | a whole take-off: there is no firm's take-off, and a planning drawing holds about a third of the detail of a building drawing |

**Shut today:** F-003, F-006, F-010, B-001, B-003, P-002, P-004, P-005, P-006, P-007, P-008, P-013, P-016, P-018, P-027, P-028, P-029, P-033, P-035, P-037, P-041, P-042, P-043, P-044, P-045, P-047, P-048.
The list is `SHUT` in `evals/keep.py`, which refuses to run one; a test holds this line and that list together. A blind test opens a house by a commit that takes it off both. Nothing is stored under P-016 and P-018 (looked up 1 Jan 2027); they stay on the list. How many jobs we have, by kind, and how right we are on each: [our jobs](../results/jobs.md).

**New jobs** ([ADR 0231](../../decisions/0231-half-of-each-new-batch-is-shut.md)): of each new batch, half is for practice and half stays shut. The draw is by a fixed seed, by kind of job, and stands on its ticket
before anybody opens a job. A shut one is used once, in a blind test; then it is known, and joins the regression.
Our own measures of the known houses are opened by one session apart, which writes no code, only to score: it gives out sums by house, and the id, floor and size of each lost room, never a room's name.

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

- **The score:** net and gross by house, and the silent part ([what we measure](evals-standard.md#what-we-measure)).
- **What the older tools print per firm line, no score any more (P1461):** |ours / firm - 1| on the count-once group totals (`evals/count_once.py`, `evals/qty_groups.py`):
  within 10%, within 25%, within 50% (cumulative), and the counts >50%, unit mismatch, not found. Money the same (`evals/money_right.py`).
- **The pair judge** (`evals/judge_flow.py`, judge v3) gives the headline: plain code holds the order; the AI answers
  small questions (NRM code per firm line, `judge_nrm.py`; kind of line, `kinds.py`, ADR 0048; pairs by meaning,
  `judge.py`). It remembers its verdicts (ADR 0032) and votes 3 times per new line. The node judge
  (`evals/judge_node.py`, ADR 0056) is a view.
- **Totals** (`evals/totals.py`): final sums by job, NRM group and element. **Quantity bands before vs after:**
  `evals/qty_compare.py`. **Second units** (nr or m2, m or m3): `evals/alt_units.py`.
- **Ledger** (`evals/ledger.py`, from Florin's terminal until P238): one row per job per judge run in `evals/scores.csv`; after every ledger run the new
  file goes to Florin's private page "Take-off scores".
- **Older pieces still used by the above:** the word matcher (`match.py`, `words.json`), the importer for firm
  spreadsheets (`importer.py`), the source check (`source_check.py`, `pdftext.py`), job scores (`score.py`), the
  runner (`run.py`: golden folder, split, contestants; no default drafter until the BIM route drafts).

## One change at a time (a rung)

Change one thing, run the jobs twice, compare with `python -m evals.compare` (ADR 0033, 0036; from Florin's own
terminal until P238, so a session's change waits there for its verdict): two drafts a
side. Keep the change only if [the gross of each job](evals-standard.md#better-or-worse) says better, or it fixes a named failure and harms
nothing. The tool's McNemar is no verdict (P1461). Say "not yet better", not "dropped". Every bug a run finds gets a case in the technical golden set first
([tech golden](tech-golden.md), ADR 0066).

This is for a draft take-off. A change to the drawing reader goes by the [evals standard](evals-standard.md), and is compared as below.

<a id="reader-compare"></a>
## Comparing two versions of the drawing reader (W1.269, W1.273)

Purpose: show which items a change to the reader wins and loses. Whether it is better is said by [the gross of each house](evals-standard.md#better-or-worse), not by this tool (ADR 0262). A Claude session can: it reads our reader's scores against our own
counts, never a firm's lines. Why: [ADR 0118](../../decisions/0118-a-reader-change-is-compared-by-job.md), changed in part by [ADR 0120](../../decisions/0120-holes-closed-in-the-reader-comparison.md).

```mermaid
flowchart LR
    b[("before: 2 readings")] & a[("after: the same 2")] --> ad["adapter<br/>evals/reader_scores.py<br/>ids, passed or not,<br/>wrong with no flag"]
    ad --> pr{"two real readings?<br/>paired by id: same items<br/>on both sides?"}
    pr -- no --> stop["stops, says why"]
    pr -- yes --> fl["printed first: floors here,<br/>floors missing<br/>evals/reader_floors.json"] --> st["b, c, McNemar p<br/>gain and margin: whole<br/>jobs, then floors<br/>evals/paired.py"]
    st --> v{"older verdict for each piece,<br/>not to be reported<br/>evals/reader_compare.py"}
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

**The verdict that the tool prints is older output: do not report it, and keep or drop nothing by it** ([the rule now](evals-standard.md#better-or-worse), ADR 0262, P1461). It prints one for each piece, none for all together: rooms that gain would hide doors that lose.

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

<a id="replay"></a>
## Replay: which rooms moved (W1.486, step 1a of #438)

Purpose: before a change that can move a measurement is merged, name every room that it moves on the known houses. A room can vanish while the total still looks right. It says what changed, never what is right. Why: [ADR 0228](../../decisions/0228-a-change-is-replayed-on-the-known-houses.md).

```mermaid
flowchart LR
    pr["a change that<br/>can move a measurement"] --> rep["replay on all known houses,<br/>BEFORE the merge"] --> r{"each room"}
    r --> same["same"]
    r --> moved["moved: named"]
    r --> nc["not comparable:<br/>the AI was not asked this"]
    moved --> who{"better, or<br/>accepted by name?"}
    who -- "no" --> stop["no merge"]
    nc --> again["counted, never green;<br/>too many: a new AI look"]
```

**How one version is replayed.** Its own command and its own steps run (`proto/w1451/run.py`, in a checkout of that commit), in a new folder, from the first step to the list, so nothing is skipped as done. Only one thing is not its own: `claude`.

```mermaid
flowchart LR
    sv[("a saved run,<br/>only read")] --> st
    step["a step asks the AI<br/>about H1, G2, RG3 ..."] --> st{"the stand-in: is it clear<br/>which saved thing stood<br/>at that place?"}
    st -- yes --> w["its saved answer,<br/>under today's number"]
    st -- "no" --> n["a word that closes and<br/>names nothing; the place<br/>is written down"]
    st -- "a call that was<br/>never made" --> f["the step fails,<br/>and is named"]
```

- **By place, not by number.** The answers are tied to numbers that our code gives out. A new strip shifts them all, and `build.py` looks a word up by its number alone. So each word goes to the thing that stands within 5 cm of where the first one stood; a space, where the two share 80%; a text, by its words too.
- **Several things at one place** are usual: a hatched wall is found by its hatching and by its two lines, and a stair's lines lie close. So a word goes first to the thing at the very same points (1 mm), then to one that is near; each only where no other fits, on either side, also none that has its word already. Two that are equal point for point stay unknown. A number never decides.
- **First the version that the AI answered** (`--read-with`; the baseline, where nothing is said) is played with its own numbers. If it puts things elsewhere than the saved run did, the answers are not its own: that house is not compared.

| A room is | When |
|---|---|
| same | nothing below |
| moved | there or not; split or joined; its outline, its floor line or its ceiling line by more than 0.05 m2, or as much of its outline elsewhere though its size is the same; its name; counted or not; in the total or listed apart; sure or in doubt; a warning less or more |
| not comparable | it stands within 0.3 m of a thing the AI was never shown, anywhere along that thing; the printed height it was given stands there no more; or, for its whole floor: a call failed in the version that the answers were given to; the question itself is another one; the AI was called for what it was never asked; it was never shown a thing whose place no file holds, as a door with no wall; the ceiling plan prints a height that the AI was not shown; or what a person said of a space at stop 2 fits none that is asked about now |

**Beside the rooms, by floor** (W1.515, step 1c): the outside walls and the doors, read off the same list. They cost the most when they are wrong, and a room says nothing of them.

```mermaid
flowchart LR
    l[("each version's<br/>own list")] --> w["outside walls: metres held,<br/>closed or open, length round,<br/>the doubts on them"] --> c{"same, moved,<br/>not comparable"}
    l --> d["doors: how many inside,<br/>how many outside"] --> c
```

| They are | When |
|---|---|
| moved | the length held or the length round by more than 0.05 m; closed or open; gone or new; a warning less or more. Doors: one more or less |
| not comparable | a thing the AI was never shown stands within 0.3 m of an outside wall, or of a door; where the walls do not close, any strip or open end it was never shown, wherever it stands; for doors, anything it was never asked whether it is one; what makes a whole floor not comparable; or a version's list names these lines in words we do not know |

**Where neither version has one** on a floor that both lists speak of, as an outside door, that is the same, and the row says how many of its floors are such. A floor that a list does not speak of is not told.

**The doubts on the totals, and what is not measured** (W1.525, step 1d), by floor and for the whole house, off the same list. They are what the draft says of its own gaps, and a change that loses one makes it look surer than it is.

| They are | When |
|---|---|
| moved | on a total of an item, a kind of doubt less or more, a line of it that waits for an answer or waits no more, its state (a question, read by eye, said by a person) gone or new, or the total itself gone or new; under "Not measured", one name less or more, or another name of the same kind. New wording of a doubt or of a reason is no move, nor is the size in the name of a space |
| not comparable | what makes a whole floor not comparable; for the whole house, one such floor |

A house in blocks has a list for each, and the totals of each stay apart: what one block loses is told though another still has it.

What is printed of a name is what stands before its colon, our own words: behind it a room's name may stand, and of that only a hash is kept.

It does not see an outside wall that moved and kept its length, nor a door's size or place: one door gone and another found is the same count. Of a house in blocks each has a list of its own; one of them open, and the floor is told as open.

**Two comparisons.** With `main` as it is now: this one decides. With the fixed baseline, `dcd6f546`: how far we have come. The baseline is made by the same tool, and never moves; a newer one may stand beside it.

**Who says yes.** A loss is accepted by the product owner, by room, in writing; never by the one who merges.

- **It needs replaying**: any code in `bim/`, in `ai/` or in the parts of `proto/` that the run uses, that can reach the list ([which check for which change](testing.md#the-replay)). Such changes merge one at a time. Nothing else waits. A new prompt, other pictures or another version of the AI cannot be replayed: they need fresh readings.
- **What is printed** holds house ids, floors, room ids, counts and m2: that may go on an issue. The rows (`rows.json`) and working folders hold the layout of real drawings: `--out` inside this repo, or any other checkout, is refused.
- **A floor's old plan** ([W1.529](bim-model-old-walls.md#in-the-run-and-the-draft)) goes along with its box, as the other sheets do. A version from before it refuses an answer that names one: that house breaks off, and is told as not compared.
- **What a person said at stop 2** is taken from the reading that was listed, never from another reading of that floor.
- **It stops rather than miss a move**: where changes here are not committed, as a replay of `HEAD` would not see them; and where two floors' names give one folder.
- **Nobody but the stand-in answers.** Before each replay it is asked who it is; where it is not found or cannot run, the tool stops. On Windows it stops at once. A house with rooms on a floor for which no call was written down is not compared.
- **On lines of their own**, not in a room's result: where a floor stops, its scale, how many wall strips were found, another question to the AI, other pictures.
- **It does not cover** new pictures and prompts, what the job is (W1.479; asked first, left unanswered on both sides, and told; P1253), a person's answers at stop 3, inside walls, stairs and windows, or the workbook. Pictures are drawn again by each version, so a changed one is only told: the answer is still the one given to the old picture.
- **Step 1b joins here**: `rows.json` holds each room by place, to be laid beside our own measures by a session that writes no code. Right and wrong, and McNemar, are not in this tool.

```
uv run python -m evals.replay P-014=RUN [P-0xx=RUN ...] --out FOLDER [--new HEAD] [--against origin/main] [--baseline dcd6f546] [--read-with COMMIT] [--at-once 2]
```

It ends with 0 only where every room, every length round the house and every count of doors is the same. Each run gets a new `--out`: where the house's folder is there already the tool stops and changes nothing, as every run is kept. A house that broke off or whose answers are not its own shows its fault and none of its rooms; one where every floor stops says so. Neither is counted as compared. **Code:** `evals/replay.py`, `evals/replay_ai.py`, `evals/replay_outside.py`. **Tests:** `tests/test_replay.py`, `tests/test_replay_outside.py`: the same code twice, and one planted fault for each kind of move.

<a id="two-kept-runs"></a>
## Two kept runs on one page (W1.536)

Purpose: today's version beside any older one, house by house: which rooms were won, lost or moved ([#464](https://github.com/florinmarcus/builders_takeoff/issues/464)). The replay plays both versions anew; this takes two runs as they were [kept](data-map.md#every-run-keeps-itself-w1494) and plays nothing, so a run can be compared whatever its age, and a second reading too. It says what changed, never what is right.

```mermaid
flowchart LR
    a[("an older<br/>kept run")] --> f{"can it be read, and<br/>compared fairly?"}
    b[("today's<br/>kept run")] --> f
    f -- "no" --> w["the house or the floor is<br/>not comparable, and why"]
    f -- "yes" --> k{"the same answers<br/>of the AI, by hash?"}
    k -- "no" --> r2["two readings:<br/>what moved may be<br/>the AI's luck"]
    k -- "yes" --> r1["the same AI answers: what moved is<br/>our code's doing or another answer<br/>at a stop, which is not compared"]
    r1 & r2 --> c["the replay's own comparison,<br/>room by room, by place"]
```

- **The first line on a pair says which of the two it is**, and every warning with it: another version of Python or of the PDF library; code stood beside the commit or changed while it ran, or nobody says whether; it is not proved that both read the same page; the answers are told apart by the folders' names alone, or what the AI was never asked is not told, as in a replay kept by hand.
- **Then a line for each floor** (W1.539): the m2 listed before and after, and the net change, so that a room that only went from one row to another does not look like a loss. Where some of its rooms cannot be compared, their part of the change stands beside it; where none can, no change is told.
- **"Moved" is two things, and the page says which**: the room itself changed (its m2, outline, ceiling or name), or only a doubt on it did ("moved, a doubt alone"). The count of moved rooms is the replay's own.
- **A doubt is said in the draft's words**, from the one table the draft has for it (`SHORT` in `bim/draft/causes.py`). What a case adds is left out ("..."), as it can come off a sheet. A kind that today's table does not know keeps its code word. The replay's own page keeps the code words.
- **Our code is never blamed alone.** What a person said at a stop moves rooms too, and is not compared: two tries to compare it each missed a way in which two answers differ (the architect cut it, 1 Jan 2027).
- **A floor left out whole** has its rooms counted as not comparable, on the page's first line too, and the command does not end with 0.
- **Which goes beside which**, where two versions are named: first the runs that stand on the same reading, a replay by the one it names; where there is none, reading 1 beside reading 1, and 2 beside 2. Of several the latest. What is left out is named, and a pair can be named by hand.
- **Nothing of today's version kept of a house**: the page says so, with the command that makes it.

| Not compared | When |
|---|---|
| the house | a run has no list, or one in a form we do not know; a room has no outline; a file is not the one that was kept, by its hash; a replay broke off, or the answers were not given to the version they are said to be of |
| a floor, and then what is said of the whole house | its drawing is another one by its hash, or the page number is, in two readings; with no hash, its file has another name, which is not printed, as it can hold an address; its scale is another one: both are told, as every room would else be lost and won; it is in one run alone |
| a room, the outside walls, the doors, the doubts | as in the [replay](#replay) |

**The same page** is proved by the mark of the reading, which is a hash of the drawing, the page, the box and a scale that a person gave; by the page's own file; by the drawing's hash and the page number; or by the reading that both stand on. **A replay does not hold which drawing and page it was cut from**: where nothing of these proves it, its floor is compared, never refused for its page, and the first line says that it is not proved. A picture that our code made never refuses a floor: another one is counted under the first line, with the AI's version, its effort, the `claude` program at the start and the one that carried each answer ("not told" in an older run), Python, the PDF library and the prompts of both. The AI's version of a run kept by hand is read from its answers. "Not told" means that the run did not write it down, and the page says that this is no doubt on the run itself.

```
uv run python -m evals.two_runs OLD NEW [--house P-009 ...]          # two versions, each a commit
uv run python -m evals.two_runs P-009=OLDER_FOLDER,NEWER_FOLDER ...   # or the pair itself
```

**Not here:** better or worse, which needs two readings a side and McNemar (#463); playing old code. It needs the storage's login and only reads; what it fetched is deleted at the end. The shut houses are refused. What is printed holds ids, floors, counts, m2, commits and dates. It ends with 0 where every pair was compared, with no floor left out. **Code:** `evals/two_runs.py`. **Tests:** `tests/test_two_runs.py`: one for each row above, and a drawn house whose two kept replays give the very rows that the replay prints of them.

## The table by house (W1.551)

How far off we are, [net and gross](evals-standard.md#what-we-measure), and how much of it the draft warned of: for every house, by one tool. **Built: the floor of rooms, the [lengths of walls](#walls-metre-by-metre), the [number of doors](#doors-one-by-one), and the verdict.**

```mermaid
flowchart TD
    m[("our own measure,<br/>a plain file")] --> r["rows, by place alone: ours<br/>beside the true rooms"]
    l[("list.json")] --> p["plain(): our lines, their outlines,<br/>their open questions"] --> r
    r --> s["over, under, missed<br/>= NET and GROSS"]
    k["KINDS: what each<br/>question can move"] --> w
    s --> w{"each m2 of the gross"}
    w -- "a question is about<br/>that very room" --> a["warned of"]
    w -- "within 5% and<br/>under 1 m2" --> b["small"]
    w -- "else" --> c["SILENT"]
    a & b & c --> h["the table by house"]
    h -- "old beside new" --> v["better, worse,<br/>or not proven"]
```

```
uv run python -m evals.net_gross plain OURS.json P-009=RUN [P-010=RUN ...]           # our file, out of runs that are done
uv run python -m evals.net_gross MEASURE.json --new OURS.json [OURS_2.json] [--old ...] [--saved]
```

- **A row.** A space of ours goes to the one true room it shares most area with, if at least a tenth of it lies there. A true room that one space of ours covers by half or more joins that space. What hangs together is one row, with one sum of ours and one true sum. So two rooms run together cost what their sum is off, and the table says beside it how many such rows there are.
- **Which question warns** is read from `KINDS` in `bim/joblist/doubts.py`, by the architect's ruling on [#482](https://github.com/florinmarcus/builders_takeoff/issues/482): of a room we hold, one that can change a floor area and names that room; of missed rooms, one that can add floor, as the next point says; or a space that the draft names there as not counted. A question that would stand there even if we were right warns of nothing (`SAYS_NOTHING`). One such question on one line warns of its whole row.
- **How much a question on missed rooms warns of.** Each missed room that the draft does not name is taken by itself: a question at a place in it, or within 0.5 m of it where the place is in no true room, as on a wall, warns of it up to the m2 it says; with no amount, of all of it. In one room two spaces in no room add up, as they never overlap; of two kinds of question the larger counts, as both may be about the same floor. What is asked there above the room itself may be other missed rooms of that floor, as one open space may hold several, and so may an amount with no place. What a floor check says is not filled is never added on top. A question with its place elsewhere, or in a room that is named already, warns of nothing.
- **An older list** does not say how many m2 a space in no room has. Then net and gross are printed, the silent part is not ("not comparable"), and the verdict says nothing of it on that house: so it is never "better" then, as the silent part may have gone up. No house is played again for it.
- **Small** is within 5% and under 1 m2: not warned of, and not called silent.
- **One reading alone is told as a blind set is**, two things and never one number (Florin, [#482](https://github.com/florinmarcus/builders_takeoff/issues/482)): did it run, with each floor that did not, its m2 and why; and net and gross of the floors that ran. A floor that was read badly has run: its error stays in.
- **Why a floor did not run** is taken from [the run's status file](run.md#the-status-file), from its last start; with none there, "why: not written down". A run that broke off has no draft: none of its floors ran. Code picks one of six fixed reasons: the run's own words may hold a file's name, so they are neither printed nor kept in our file; they stand in the status file.
- **Beside another version a floor or a house we did not read is missed whole**, else a change that makes hard floors stop would look better; warned of only where the draft says that it was not measured.
- **Ground that nobody measured** is in no sum. What we hold there is told beside.
- **The verdict** is the table ["Is a change better?"](evals-standard.md#better-or-worse). Of two readings a side the mean counts, and the larger difference between two of one side is the noise.
- **It stops** where the rows do not hold every m2 of both files once, where net is not ours less true, where warned, small and silent are not the gross, where the rooms of our list do not add up to its own total, at a house or floor that the measure does not have or that stands twice, and at a kind of question or of space that it does not know.
- **Out of our own list** (`plain`): `list.json` holds each question as data under `doubts`, written by `doubts.as_data`: its kind, floor, what it names, its place, how many m2 may be missing where that is known as it is made, and whether it is settled. Nothing is read out of words. A list made before W1.551 has no such key: the tool stops, and the house is played again. A floor of the first stop that is on no list was not measured, and the draft says so, so it counts as told. OURS.json holds outlines of real drawings: keep it outside every checkout. The [replay](#replay) does not see the key, so it is no move.
- **Who runs it.** The scoring session: the measure stays shut to the builders. The tool opens the files it is given, and no storage. It prints house ids and m2, no name and no place.
- **A vague warning.** A question of the reading that we have no kind for is `reader`, whatever it asks: one about a room's name alone counts as one about the room. It is kept as a warning, and a column says how many m2 rest on it alone (P1462).

### Walls, metre by metre

```
uv run python -m evals.net_gross_walls MEASURE.json --new OURS.json [OURS_2.json] [--old ...] [--saved]
```

OURS.json is the same file. The rules are the scorer's, fixed by hash on [#482](https://github.com/florinmarcus/builders_takeoff/issues/482) before the fresh run.

```mermaid
flowchart LR
    t["a metre of<br/>a true wall"] --> n{"one of ours beside it:<br/>of the same kind, 300 mm or<br/>less off, turned 5 degrees or less?"}
    n -- "yes, the nearest" --> h["held: counts<br/>once on both sides"]
    n -- no --> m["MISSED"]
    o["a metre of ours<br/>that holds none"] --> v["OVER"]
    m --> a{"near a wall that a<br/>question names, a wall read and<br/>not held, or a loose end?"}
    v --> b{"does a question name this<br/>wall, or is a loose end near?"}
    a & b -- yes --> w["warned of"]
    a & b -- no --> s["SILENT"]
```

- **Three tables, by one rule**, each with its own verdict, and never added together:

| Table | What it holds | Laid beside each other along |
|---|---|---|
| inside walls | | their middle |
| outside walls | open air on the other side, or earth, which is told beside | the outer face |
| shared walls | something built on the other side that is not of this job: a neighbour's house, a corridor, a shaft | the near face, the one in the room |

- **A wall of the wrong kind** is missed in the one table and over in the other, as the draft asks for the wrong thing there. Beside both stands how many metres are the same ones, and what they are called.
- **Metres, not walls**: into how many pieces either side cuts a wall does not matter. So there is no "under": a wall too short is missed for the rest.
- **Two parts, no "small"**: a wall 20 mm too long is silent by 20 mm. What lies in pieces under 0.15 m is added up beside the table.
- **What warns**: a question that can change that length and names that wall, for every metre of it that is over; for what is missed, such a question on any wall of ours within 0.5 m of it. A wall read and not held warns of one missed wall: the one at its place, or with no place the one with the least missed. An outside wall not held is one wall, outside or shared: it warns in one of the two tables, not in both.
- **An open ring** warns of a whole straight stretch, missed or over, that comes within 0.5 m of a loose end. Its question names every outside wall of the floor, so those names count for nothing.
- **A side shared only in part**: a person gave metres and no place. They are laid where the truth has shared metres beside that side, and what is left of them where the side begins. **It favours us**, so the table says how many metres they are.
- **Ours, out of the list**: `around` holds the way round the outside of each floor as the draft's own line has it, and where those walls show in the rooms: wall, from, to, written by the code that makes the line (`quantities.way_round`). So our metres are the draft's. Bare faces will not do: where a wall stops at the side of the next, its end shows and is in no face. On 12 of 32 real floors they were off, by up to 3.67 m; an outline made apart from our code showed the line right on 10 of them, and can say nothing of the two with slanting walls. A list made before has no such key and no score for outside walls, and the tool says so. Where the ring does not close there is no line: each wall counts by its face, and the table says "ring open". Which sides are shared stands in the answer of the [second stop](run.md#a-wall-shared-with-a-neighbour-w1531), not in the list (P1463).
- **Boxing, or "either way" in the measure**: no wall and no mistake. Ours there come out of the count, but a true wall nearer by takes them first. So does "can not tell", where the sheet does not show whether an outside wall is shared.
- **Beside the table** too: metres held 100 to 300 mm off; held rightly and asked about; silent stretches over 1 m, each by the id of its wall.
- **Not measured is no 0.** A floor whose walls nobody measured has `walls: null`, and one where nobody marked what is shared has neither a shared wall nor `shared_marked`: no score, and it is named.
- **Known limit: a wall not held has no length in the list** (P1463). So it warns of all that is missed of its one wall, also where it was a short piece. It favours us: beside the table stands how many metres are warned of by that alone.
- **Known limit.** Of two pairs the nearer goes first by the middle of the stretch they share, not metre by metre: it differs only where two walls of ours cross beside one true wall.

### Doors, one by one

```
uv run python -m evals.net_gross_doors MEASURE.json --new OURS.json [OURS_2.json] [--old ...] [--saved]
```

```mermaid
flowchart LR
    t["a true door"] --> n{"one of ours of the same kind<br/>0.5 m or less off?"}
    n -- "yes, the nearest" --> h["held, each once"]
    n -- no --> m["MISSED"]
    o["one of ours<br/>that holds none"] --> v["OVER"]
    m --> a{"a question on a door that we<br/>lack there, or on one of ours<br/>1 m or less off?"}
    v --> b{"does a question<br/>name this door?"}
    a & b -- yes --> w["warned of"]
    a & b -- no --> s["SILENT"]
```

- **Two tables**, inside doors and outside doors, never added together. A pair of leaves is one door. **Both wait for Florin's word** ([#482](https://github.com/florinmarcus/builders_takeoff/issues/482)): until then no score of doors by this tool is told as final. Two doors side by side in one opening are two. Windows, and openings with no door in them, are in neither.
- **By place**: the middle of the opening. The 0.5 m is a guess, so the table says how many were held further off than 0.25 m.
- **Of the wrong kind**: missed in the one table and over in the other, and told beside both.
- **What warns**: a question that can change the number of such doors, or add one. Of a door that is over, one that names it. Of a missed door, one on a door of ours within 1 m. Whether a second door stands at one opening of ours (`door_in_front`, `door_before_way`) is asked of that opening: of what is missed within 1 m, and of that door itself where it is over. And each question on a door that is not in the list warns of one missed door more: at its place, or by all the rooms it names, 0.5 m or less off, or with neither any one it may be; once over both tables, as many as can be paired. Questions on a door's width (`no_width`, `schedule`), and that on all the openings of a floor (`openings_asked`), warn of nothing. Where the draft says that a floor was not measured, all its doors are warned of.
- **Where we have numbers and no places**, as of the houses scored so far, the difference by floor is all there is: one missed and one made up cancel unseen. Net is as ever; gross and silent are "at least". Such floors are a sum of their own, and give no verdict. Warned of: as many missing doors as the draft names as lost, no more; one too many is silent, as nobody knows which of ours it is. A floor where only some doors were counted is `"in part"` in the measure: no score, and named.
- **"Either way" in the measure**: nobody can tell its kind. It is in neither table, nor is one of ours that holds it; both are told beside.
- **Ours** is what stands on the draft's lines; the file stops where its doors do not add up to them. Size, type and mark are not scored. Where nobody counted there is no score, and never a 0.
- **Known limit.** The kind `door` asks whether a door is there, or how wide it is (P1464), and no words are read. So it warns always. It favours us: beside the table stands how many are warned of by it alone.
- **Known limit.** Two doors side by side have one place in the list, the middle of their opening, so a wide pair of them can lie over 0.5 m from both true doors.

**Code:** `evals/net_gross.py`: `score`, `verdict`, `plain`; `evals/net_gross_walls.py` and `evals/our_walls.py`, their tests `tests/test_net_gross_walls.py`; `evals/net_gross_doors.py` and `evals/our_doors.py`, their tests `tests/test_net_gross_doors.py`. Tests: `tests/test_net_gross.py`, every size invented and each sum by hand.

## Old or new: a try (W1.521)

Purpose: on an altered house, tell the walls that stand from the new ones before anything is built for it. A try, no product code: [#372](https://github.com/florinmarcus/builders_takeoff/issues/372), [ADR 0253](../../decisions/0253-old-walls-from-new-by-laying-the-old-plan-over-the-new.md).

```mermaid
flowchart LR
    n["the new plan, and<br/>the walls held on it"] --> f{"code looks for the one place<br/>where both faces of a third of the<br/>walls or more lie on lines of the old plan"}
    o["the old plan of the floor,<br/>named by a person"] --> f
    f -- "none, or two alike,<br/>or over 50 mm off" --> q["does not fit:<br/>all its metres not clear"]
    f -- "one" --> j["each wall, every 0.1 m,<br/>by its two faces"]
    j --> s["both there: stands"]
    j --> w["neither: new"]
    j --> u["else: not clear"]
```

| A piece of wall | When |
|---|---|
| stands | each face that the new plan draws lies on a line of the old one that runs the same way, within 15 mm, or twice what the whole old plan is off, 50 mm at most |
| new | no such line within 50 mm of either face, whatever else runs beside it |
| not clear | one face only; or between the two distances; or it would stand, but six or more other lines run along it within half a metre, as boards and tiles do, and may lie under its faces by chance; or its floor does not fit |

- **An opening** in the new plan takes the state of the wall on both its sides, where they say the same; else it is not clear. So does a drawn piece under 0.3 m, or it keeps its own. A doorway closed up is new, in its own length.
- **The end of a wall**: under 0.3 m it takes the state of the wall before it, as a held wall runs on into the corner. Longer, it is judged by its own faces; where the new plan draws none there, it is not clear. A whole wall under 0.3 m is not clear.
- **What took its state from a neighbour is a default, so its metres are told** by floor; a floor where it is over 5% of what is called is named.
- **Over fewer floors no mark is worked out.** A house whose run holds no list stops, and is named; a floor with no old sheet was not tried. The report says how many of the floors were.
- **It fits** where both faces of at least a third of the held wall lie on the old plan, no other place more than 0.3 m away or turned comes within 90% of it, and four in five of the lines that answer one another lie within 50 mm. The old plan may be turned by right angles and a little more; it must be at the same scale, or at one that is named.
- **Taken out, not proved**: metres of what the finders take for a wall on the old plan, where the new one draws nothing. Nobody was asked whether each is a wall; and on a sheet drawn in one line weight the finders find few or none, so this number may be far too small.
- **It cannot tell** a wall rebuilt in the same place, a wall only plastered or lined where one face moved, or anything where the old plan is a picture. The box of the old plan is a person's: what lies outside it is not seen, and a wall that runs on past it counts for its part inside.

```
uv run --group bim python -m evals.old_new P-036=RUN ... --old OLD.json --out FOLDER
```

It prints ids, floors by number, counts and metres. `rows.json` holds each piece with its place, for the scorer: outside every checkout. **Code:** `evals/old_new.py`; since W1.529 the rule itself is the product's, [`bim/reader/job/old_plan.py`](bim-model-old-walls.md). **Tests:** `tests/test_old_new.py`, pairs of plans drawn by code.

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
python -m evals.replay P-0xx=RUN ... --out FOLDER             # which rooms a change moves, on saved answers of the AI (a session runs it)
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
