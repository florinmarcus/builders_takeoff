# Evals: scoring a draft take-off

> Where am I: [architecture](../ARCHITECTURE.md) → **this page**. How a change is proved: [evals standard](evals-standard.md). Decisions: scores on the drawings-only golden set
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

1. **Ideal set** (by hand from Florin's own terminal with the `bt-answer-key` profile, no module builds it; `evals/run.py` `firm_takeoff` reads it): the firm's take-off cleaned by fixed, logged rules (notes, zero lines, items NRM 1 counts inside
   an element's rate). Wording, splits and quantities stay as written. Every removal is shown to Florin.
2. **Drawings-only set** (`evals/drawn_set.py`, ADR 0073): only the firm lines of class DRAWN or IMPLIED (ADR 0079);
   NOT SHOWN lines leave, logged and approved. Every scorer refuses any other golden folder (a job with no firm
   quantities has no drawings-only set: its scope-basis key is refused if the approved set lists it, step 7). The class of each line:
   the line check (`evals/drawn.py`, `evals/drawn_check.py`, `evals/miss_buckets.py`), run when a job is added.
   Laptop or cloud (W1.202), by the answer-key builder only ("Who reads what", below). The line check reads the job's scan: `transcripts/`, `scrapbook.json`, `specs.json`.
   The scan code (`extract.pages --render`, `extract.scrapbook`, `extract.transcribe`, `extract.specs`) left main
   in W1.152; a new job's scan runs from a scratch worktree of commit `d404357`, outside git, and its files stay in
   S3 under `takeoff/bt-cloud/extract-root/ks-F-0xx/`. Building into an approved set clears its approval (all jobs),
   so a cloud build never writes over the live set (`takeoff/bt-cloud/drawn-set-v2/`). S3 is read only unless
   Florin says (AGENTS.md): every upload below waits for his OK, asked by the manager. Every step runs with the answer-key builder's login
   (profile `bt-answer-key`), never in an everyday session:
   1. copy the whole live set to scratch, and the job's ideal folder from `takeoff/bt-cloud/ideal-tagged-v2/F-0xx/`
      (the ideal set's S3 copy; a job not there is not built in the cloud until it is uploaded from
      Florin's own terminal); run `evals.drawn` on the scratch ideal copy, then
      `evals.drawn_set --out` the scratch copy, for new jobs only (a job already in the live set is never rebuilt
      this way: that needs its own brief);
   2. upload only the new job folders `drawn-set-v2/F-0xx/` (absent before, so nothing live changes: no scorer reads
      a job the live marker does not list) and the scratch marker as `drawn-set-v2/drawn-set.pending.json`;
   3. Florin reads the new removal logs; the builder session runs `approve --out` on the scratch copy (or a fresh
      copy with the pending marker as `drawn-set.json`) and replaces `drawn-set.json` with the approved marker.
3. **Expected set** (`evals/expected_set.py`, ADR 0085, 0086, 0088): the drawings-only lines rewritten once in our
   terms (node, building, storey, unit, quantity), checked twice by the AI and by plain code, approved by Florin, then
   static: the answer key. `evals/expected_judge.py` joins our lines to it on node + building + storey, no model,
   per stage of a saved run: key set (`keyset.json`), measured quantities (`house.json`), draft.
   Node names come from `method/dictionary.v2.json` (`evals/dictionary.py`). Since version 2.8 (W1.204) a node added later carries `since`; `dictionary.as_of(dic, "2.7")` gives an older list back, so an older prompt-bench record replays against the nodes it saw. The rewriter's prompts are tried first
   on small invented jobs (`evals/bench_expected.py`, ADR 0080).

4. **Answer key v4** (`evals/answer_key.py`, ADR 0105, 0106): the expected set plus our lines measured from the
   drawings, built by plain code from an `edits.json` kept beside the key (outside git). Every line: `source`
   (`firm` or `ours`), `confidence` (high, medium, low) and `evidence` (firm refs; or pages and how). A firm line not
   on the drawings is `removed` with why and evidence; one our line `replaces` stands for is replaced whole. The
   key's `gaps`: id, question to the estimator, why (evidence), lines affected, default. An optional `basis_note`
   (plain words, never empty) says which standard the take-off follows, e.g. a trade package measured by NRM 2 work
   sections (ADR 0107); `expected.md` prints it for the approver. A `default` line is never
   high and always named by a gap. Our line records its `methods`; `headline: true` tags it when 2+ independent
   methods agree within 5% (never in unit `item`), else it is a gap with a default. **No holes
   ([ADR 0110](../../decisions/0110-no-holes-every-line-with-a-number-is-scored.md), Florin 22 Dec):** every line
   with a number is scored by the plain judge (`answer_key.scored`, used by `expected_judge`), defaults and low
   confidence included; each line carries `scored`, the key carries `score_rule` and `holes` (lines with no number,
   and the firm lines it could not place: no node, unit differs). The judge compares `item` and `nr` as one unit.
   `headline` stays as the tag for a high-confidence view. An approved key from before ADR 0110 is converted with
   `python -m evals.answer_key convert --src OLD --out NEW --golden DRAWN --job J`: only `scored`, `score_rule`
   and `holes` may change (`flags_only` proves it), into a working folder, approved again there. Our line carries `from` = the firm refs it
   `replaces`. Its `firm_quantity` is the sum of the firm lines it replaces (same unit); our lines that split one
   firm line by storey or block share a `firm_group` and are compared once, on their sum. Over 10% from the firm's
   figure needs agreeing methods and a gap. **Our lines and removals apply only to the plain judge
   (`evals.expected_judge`) on a v4 key.** The pair judge headline (`evals.judge_flow`) and the ledger rows built
   from it are unchanged: they still score the drawings-only set. Moving the headline to the answer key is later
   work (P238). Gaps: at most 8, frozen before any run (`answer_key freeze`:
   date + hash), changed only by a dated `gap_changes` record that says truthfully whether run results had been
   seen: not seen (`runs_unseen: true`), or seen and passed by a red team (`runs_unseen: false` with a `red_team`
   pass record; see "Changing an approved calibrated take-off" below).

   The fields of `edits.json`, exactly:
   - `removed`: [{`ref`, `why`, `evidence`: {`pages`, `how`}}]
   - `ours`: [{`id`, `node`, `building`, `storey`, `unit`, `quantity`, `confidence`, `evidence`: {`pages`, `how`},
     `replaces`: [firm refs], `methods`: [{`method`, `quantity`, `evidence`: {`pages`, `how`}}], `default`
     (optional), `firm_quantity` (optional; set by `build` when ours replaces scored firm lines)}]. Each `method`
     is a non-empty name, and the names must differ between independent ways of measuring.
   - `gaps`: [{`id`, `question`, `why`, `evidence`: {`pages`, `how`}, `lines`: [line ids], `default`}]
   - `gaps_frozen`: {`date`, `sha256`} (written by `answer_key freeze`)
   - `gap_changes`: [{`date`, `why`, `runs_unseen`: true, `sha256_before`, `sha256_after`}], or after scores were
     seen: [{`date`, `why`, `runs_unseen`: false, `red_team`: {`verdict`: "pass", `report`: a reference to the red
     team's report or its hash, `lines`: [line ids or firm refs of this key]}, `sha256_before`, `sha256_after`}]
   - `basis_note` (optional): plain words, never empty; the standard the take-off follows (ADR 0107); `build`
     copies it into the key. We measure
   to a published standard, never a firm's habits. `check()` lists every problem; `build` and
   `expected_set.require` refuse a key with any. A key is built into a working folder outside `calibrated/`; a
   job's first key is approved by Florin with `expected_set approve`. Names: the schema is `expected.v4`.

   **The one place is `calibrated/`** (`takeoff/bt-cloud/calibrated/`, [data map](data-map.md)): our calibrated
   take-offs for the 10 work jobs (F-002, F-005, F-007, F-008, F-009, F-011, F-012, F-013, B-002, B-004), always
   the latest runnable version. It is the default: `evals.expected_judge` without `--expected`, and
   `expected_set.require(None, ...)`, read it through `evals.s3paths.CALIBRATED`. Scorers read nothing else. There
   are two things only: the firms' take-offs and our calibrated take-offs (Florin, 22 Dec). No side folder holds
   another version. The older top-level folders (`expected/`, `expected-v2/` to `expected-v6/`) and `old/` are
   history that nothing reads; never score from them.

   **Changing an approved calibrated take-off**
   ([ADR 0111](../../decisions/0111-a-calibrated-take-off-changes-only-through-a-red-team.md), Florin 22 Dec: "I'd
   rather trust Red Team than myself"). A line changes only by this route:

   1. **A fresh measure from the drawings.** Two measures are independent only if they come from separate
      sources: shared dimensions, one schedule reading, or one session's file count as one measure.
   2. **A scope check before calling a firm's figure wrong:** read the specification for the same build-up
      elsewhere in the building, and the firm's rows behind the line. Is our label narrower or wider than the
      rows? Only the calibration side (the estimator team's role, with the answer-key
      builder's login) reads the firm's rows, and only for this; the
      runtime, the drawing reader and the prototype never do.
   3. **A red team** (a fresh reviewer session) tries to defend the current number. Only its **pass** changes the
      line. A fail or "not proven" leaves the line, with the one check that would settle it.
   4. **The manager applies a pass**: the change goes into the job's `edits.json` as an `ours` line that
      `replaces` the firm line (the firm's figure stays beside it as `firm_quantity`); a label that was too narrow
      is fixed by splitting the line onto the right nodes, never by wording (the judge joins on node, building,
      storey). `build`, `check`, then `expected_set approve` with an approval text that names the red-team pass.
      The manager decides and writes; **the build step runs only in a session Florin has logged in with the
      builder profile**, because `answer_key build` reads the drawings-only set (ADR 0104).
      Florin is told, not asked: that covers the change and its write into `calibrated/` (point 6).
   5. **A gap that must change** carries the red-team record (the `gap_changes` fields above); `check` refuses a
      change made after scores were seen without a pass. The cap of 8 gaps stands: name the changed line in an
      existing gap of the same cause, or merge gaps of one cause.
   6. **The new files replace the job's files in `calibrated/`** (`expected.json`, `expected.md`, the job's row in
      the marker; the edits they were built from go beside them under `team/`, under a new name). The bucket keeps
      the replaced files as S3 object versions. One entry goes on top of `calibrated/HISTORY.md`: date, item, jobs
      changed, line counts before and after, why, who approved, and the version ids of the replaced files.
      Scores of a job before and after a change are not one series. **On a red-team pass the manager writes the
      change into `calibrated/` and tells Florin after**, with the `HISTORY.md` entry (Florin, 22 Dec 2026, asked
      whether a pass may be written without asking him first: "that's exactly the case. You need to tell me. To
      tell me only after."). This standing yes covers `takeoff/bt-cloud/calibrated/` only, and only a change a red
      team passed. Every other S3 write, and every delete, still needs Florin's own words (AGENTS.md).

   ```mermaid
   flowchart LR
       sus["a line looks wrong<br/>(geometry check, a run, a sweep)"] --> ms["fresh measure<br/>(separate sources)"] --> scp["scope check:<br/>spec + the firm's rows"]
       scp --> rt{"red team<br/>defends the current number"}
       rt -- pass --> ap["manager: edits, check, approve;<br/>build in a session with<br/>the builder login"] -- "write, then<br/>tell Florin" --> cal[("calibrated/<br/>the one place, the latest")]
       rt -- "fail or not proven" --> st["line stands"]
       ap --> hi["HISTORY.md entry;<br/>old files stay as S3 versions"]
   ```

   ```mermaid
   flowchart LR
       edits[("edits.json<br/>removed, ours + methods, gaps")] --> fz["answer_key freeze<br/>gaps: date + hash,<br/>before any run"]
       v3[("expected set v3")] & fz --> b["answer_key build<br/>+ check"] --> k[("answer key v4")]
       k --> sc["answer_key.scored<br/>every line with a number<br/>(ADR 0110: no holes)"] --> qa["(a) quantity bands"]
       k -.-> ga["(b) gaps: hits, false confidence, noise<br/>not built yet"]
   ```

5. **The estimator team** (`evals/team.py`, prompts `evals/prompts/team_*.vN.md`, W1.200): how our lines are
   measured for an answer key. A Claude session runs the AI roles as agents that read the pages; our code calls no
   model. Product code (`bim/`, `ai/`) never imports the team (`tests/test_team_isolation.py`, reads imports with
   `ast`).

   - **Weak line:** a firm line of the job's v3 expected set that is `not_scored` (unit differs, or no node), or
     sits on an `unspecified` node. The session picks the weak refs and runs `python -m evals.team prepare
     --golden DRAWN --base EXP --job F-0xx --refs R.. --scope SCOPE.json --out TEAM/F-0xx`: it writes
     `items.json` (ref, node, unit, building, storey, the firm's wording), `scope.json` (the job card's scope,
     copied by the session), `nodes.json` (our item list) and `job.json` (the job's buildings, and the storey
     names given with `--storeys`: the only names a split may use; `assign` and `compare` check them with
     `--job-info`). The firm's quantities are not in them.
   - **The lead** (`team_lead_methods.v2`) decides from `scope.json` which items are in scope and which the
     drawings show, fixes a wrong node (with the page and reason), and writes 2 independent methods per item:
     `plan.json`. Where the drawings allow, it splits an item into `parts`: (building, storey) pairs; one part
     places the whole item on that building and storey.
   - **Split items:** each estimator (`team_estimator.v2`) gives a figure for every part, adding up to its total.
     Two methods agree only when the totals and every part agree within 5%; a result without the plan's parts never
     counts. An agreed split item becomes one our line per part (`T<ref>.<building>.<storey>`), compared with the
     firm's figure once, on the sum. When two methods agree on the total but not on the parts, the item is agreed
     `unsplit`: one line at the total, on the item's own building and storey. A split item still apart after the 4th method keeps the lead's own figure
     unsplit (`team_lead_compare.v2` has no parts).
   - `team assign --k 0|1` gives each estimator one method; the estimators (`team_estimator.v2`) work blind.
   - `team compare`: two different methods within 5%, in the plan's unit, agree; one method twice, an assumed
     number or a result in another unit never does. Never an average.
   - Apart: the lead (`team_lead_compare.v2`) reads `compare.json` and answers per item `{why_apart, question, cause, next,
     own}`; `question` becomes the gap's question, `cause` groups gaps.
     A `next` method: the session appends it to that item's `methods` in `plan.json`, a fresh blind estimator
     measures it (`team assign --k 2`, then `--k 3`), and `team compare` runs again over every result. After 3
     methods the lead may give `own`: its own measure (method, positive quantity, unit, evidence), the 4th
     method. `own` never goes back through `compare`: it goes straight to `team edits --lead`.
   - `team edits --lead LEAD.json`: agreed: our line with both methods; not shown: removed; out of scope:
     nothing; still apart: the lead's own number as a `default` with a gap. An item with no plan or compare
     entry is refused.
   - Gaps are grouped by cause: `team edits` writes one gap per still-apart item; when there are more than the
     cap, the session merges gaps of one cause (for example "which rooms get which floor finish?") into one gap
     naming all their lines, before freezing.
   - **Before freezing, the session adds by hand** to `edits.json`: a gap for every agreed line over 10% from the
     firm's figure (question, why, evidence, lines, default), and one gap per whole element the firm left out of
     scope ("by others, or left out?", default by others; `lines: []` when no line is named). The cap of 8 gaps
     holds, so keep them pointed.
   - **Trial build, then freeze:** freeze a scratch copy of `edits.json` (`answer_key freeze --edits COPY`) and
     `build` from it; fix `edits.json` until the trial build passes; only then freeze the real `edits.json` and
     build. After the real freeze, any gap change needs a dated `gap_changes` record.
   - **Deduction lines:** a firm line with a negative quantity deducts (openings off a wall area). The estimators
     measure the opening area as a positive number; `team edits` gives our line, and its methods, the firm line's
     sign, so it subtracts (F-008: brick, render and planted wall openings).
   - The firm's figure: `build` sets `firm_quantity` from replaced scored lines in the same unit; for a
     `not_scored` ref, `team edits --golden DRAWN --job F-0xx` reads the firm's line only after measuring and sets
     it when the firm's unit is ours (a negative figure too: a deduction line is compared like any other). A line the firm measured in another unit has no 10% check (the units do not
     compare); its gap, if any, is the session's call.
   - **Geometry check (manual, before freezing; manager rule 21 Dec):** every AGREED our line (two methods within
     5%) more than 10% from the firm's figure is checked against one independent geometry figure, chosen
     by element: wall areas against perimeter x storey height less openings; floor and ceiling areas against the
     sum of the storeys' floor areas; roof areas against the roof plan's footprint (x the slope factor for a pitched
     roof); one-per-dwelling counts against the dwelling count. It passes when ours is within
     10% of that figure and nearer to it than the firm's. It fails when it is not, or when no such figure
     applies. A line that fails: our line comes out of `edits.json`, and the firm's line it replaced stays in the
     key as the scored default (as for a still-apart default, next bullet); its gap names it and says why. A line
     that passes stands, with its gap (`default`: ours). Every line kept is scored (ADR 0110). The session records
     the figure used in the gap's `why`. No code does this check yet.
     **The firm's figures are checked too** (ADR 0111, 22 Dec). Which lines: every scored firm line for which one
     of the geometry figures above applies (wall, floor, ceiling and roof areas; one-per-dwelling counts). It is
     suspect when it is more than 10% from that figure. A firm line with no such figure stands and is not
     reported. A suspect line is a suspicion, not a verdict: the firm's figure is neither kept on trust nor replaced
     on the spot. It is reported to the manager and goes the route in "Changing an approved calibrated take-off"
     (step 4): fresh measure, scope check, red team, then the change. No code does this check yet either.
     Also (manager rule 22 Dec, F-013): our biggest scored lines with no firm figure in the same unit get the same
     check against an independent figure (an agent that sees no team files): wall areas, roof slope areas, eaves
     and similar. Within 10% passes. A fail keeps the line as a default (low confidence, still scored, ADR 0110
     rule 4), its quantity the geometry figure or ours where better argued, named in an existing gap; the gap cap
     of 8 is kept.
   - A still-apart `default` over 10% from the firm's figure is refused by `build` (ours stands against the firm
     only when methods agree; the trial build shows it). The session then takes our line out of `edits.json` and
     keeps the firm's figure: a ref on a scored line keeps that line, scored, and the item's gap names its id
     (`X..`); a `not_scored` ref stays in `not_scored`, a hole listed in the key's `holes`, and its gap has
     `lines: []`. The gap's default is the firm's figure. Every other still-apart default of ours is scored.

   ```mermaid
   flowchart LR
       scope[("job card scope")] & items[("the firm's weak lines")] --> prep["team prepare"] --> lead["lead: in scope? shown?<br/>2 independent methods,<br/>parts by block and storey<br/>team_lead_methods.v2"]
       lead --> e1["estimator 1: method 1<br/>blind"] & e2["estimator 2: method 2<br/>blind"]
       e1 & e2 --> cmp["team compare<br/>2 methods within 5%,<br/>same unit: agreed"]
       cmp -- apart --> next["lead: next method<br/>team_lead_compare.v2"] -- "next: plan.json, assign --k 2|3" --> e3["fresh blind estimator"] --> cmp
       next -- "own: the 4th method" --> ed
       cmp --> ed["team edits --lead<br/>agreed: our line; not shown: removed;<br/>still apart: the lead's own + gap"]
       ed --> geo{"geometry check:<br/>agreed ours over 10% from the firm<br/>(still-apart over 10%: firm's figure kept)"}
       geo -- "passes: ours stands" --> hand
       geo -- "fails or no geometry: firm's figure kept, scored" --> hand
       hand["session adds gaps:<br/>over 10% from the firm;<br/>whole elements left out"] --> ak["answer_key freeze, build"]
   ```

   Every step's file stays beside the key (outside git). The plain judge shows every score on a v4 key twice:
   `expected-score.json` holds `firm_only` beside the firm's plus ours, and the report (`expected-score.md`)
   prints a "firm only" row under each job. `firm_only` scores only the firm lines still in the v4 key: lines our
   lines replaced and lines removed as not on the drawings are not in it, so it is not the v3 score.

6. **Which standard** (`evals/nrm2.py`, `method/nrm2-map.v1.json`, ADR 0107): a whole-building take-off
   measures to NRM 1 elements (our nodes' codes); a trade-package take-off (a dry-lining package and the like)
   measures to NRM 2 work sections, from the job card's scope. The map gives each node a work section and an item
   in our own words, by section number only; banded items (by height for partitions, by width on face for wall
   linings, by girth for decoration; `nrm2.band`) take band edges passed in from the private NRM repo. W1.205,
   checked against the NRM 2 text there: where NRM 2 measures an item in another unit, the map entry says
   `nrm2_unit` and `use` names our node in that unit (fair ends and architraves by length, dictionary 2.9); where
   NRM 2 has no item (a niche, a false chimney breast, making good at a junction), the entry says `nrm2_item: none`
   and names the `nearest` work. A node not in the map is refused for a trade package. **Built: the map and these helpers only; no scorer
   or judge calls them yet.**

7. **A job with no firm quantities** (`answer_key build-scope`, ADR 0108; B-004): its key has basis `scope`: our
   lines only, measured by the team, its gaps, and the job card's scope (package, in and out, by others), hashed
   into the marker row. Approval covers the key and its scope; `expected_set.require` skips the drawings-only set
   for it and refuses a key whose scope changed, or that holds a firm line. The scope names the job's buildings
   (`scope["buildings"]`); a key with no lines of ours is refused.
   Team route for such a job: there are no firm refs, so the session writes `items.json` by hand from the scope,
   one item per element in it (ref `S1`, `S2`, ...; node, unit, building, storey; no firm text), plus `scope.json`,
   `nodes.json` and `job.json`. Lead, estimators and compare run as in step 5. `team edits --scope-job` (no
   `--golden`) writes our lines with `replaces: []`; an item the lead finds on no page gets no line. Geometry
   check: every agreed line with an independent geometry figure (the per-element figures of step 5) passes when it
   is within 10% of that figure; there is no firm figure to be nearer to. A line with no applicable geometry figure
   stands on its two agreeing methods. A line that fails stays in `edits.json` as a low-confidence default whose
   quantity is the geometry figure (or ours where better argued, said in its evidence), named in a gap ("two
   methods agree but the geometry does not"); it is scored (ADR 0110 rule 4). Then
   `answer_key freeze` and `build-scope`. `require` refuses a scope-basis key when the approved drawings-only set
   it is given lists the job, or when that set is not approved.

### Known blind spots of the estimator team

Measured on real jobs; the product's own take-off must be checked against each.

- **Outside-wall gross areas** (F-008, 21 Dec): two independent methods agreed on outside walls of 831 m2 net, against
  612 m2 in the firm's take-off and about 610 m2 from perimeter x storey height less openings. Both methods
  overcounted returns and the full height of tall single-storey parts. Hence the geometry check in step 5.
  22 Dec: that geometry figure used a wall height of about 8 m; printed levels give 9.2 to 11.0 m, and a red team
  then passed a change of the brick and render lines. A geometry figure is itself a measure: check its inputs.
- **The firm's number is presumed right** (Florin, 26 Dec; 664 of 1,211 lines carry it) until something is obviously
  wrong: when we are more than 10% from such a line, it is measured afresh before anything of ours is changed to match
  it, and it changes only by step 4. A report of misses says how many are on such lines.
- **The firm's figure taken on trust** (22 Dec sweep, 10 jobs): 660 of 1,203 lines carried the firm's figure with
  no measure of ours. Of about 50 suspect lines measured, the causes were: our label narrower than the firm's rows
  (outside-wall block that also held inside cavity walls), a firm measuring gross where our rule is net, a firm
  multiplying every wall length by a fixed 2.4 m, and parts of a building left out.
- **Shared blind spots**: two measurers read "outside wall" the same narrow way; a second measure reused the
  first's dimensions. Hence the scope check and the red team in step 4.
- **Firm deduction lines** (F-008): openings deducted on separate negative lines; fixed in `team edits` (the sign).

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
| everyday | drawings (`takeoff/drawings/`), our outputs (`takeoff/bt-cloud/`, our calibrated take-offs in it), logs | the ideal set and the drawings-only set (inside `takeoff/bt-cloud/`), raw firm take-offs (`takeoff/answer-key/`), raw second-firm jobs (`jobs/`), and any other folder under `takeoff/` | AWS user `bt-session` (`tools/aws/everyday-policy.json`); `expected_judge` without `--golden` |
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
full take-off on its approved scope-basis key (ADR 0108, step 7). The plain judge (`evals.expected_judge`)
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
**Two verdict rules on made-up changes** (`python -m evals.reader_rules_sim`, fixed seed, about a minute). Today's rule against a count of jobs: better when 3 or more jobs go up and none down, worse
when 3 or more go down and none up. Which one we use is open, for Florin (P311). Each touched job moves by a clump of 1 to 7 rooms on one floor: "does nothing" up or down alike, "good" up 9 times in 10,
"bad" down 9 times in 10. Saved: the AI's saved answers on both sides. Fresh: the AI asked again, 5% of rooms differ between two readings. 500 changes a cell; luck moves a number near 5% by 2 points, one near 50% by 4.
**Silent errors are left out:** the made-up changes hold none, so "worse" here comes from McNemar and the margin only. In use, "worse" is said more often than this table shows.

| Jobs touched: a third / half / all | Today, saved | Count of jobs, saved | Today, fresh | Count of jobs, fresh |
|---|---|---|---|---|
| does nothing, called better | 1 / 1 / 1% | 5 / 6 / 0% | 2 / 1 / 1% | 5 / 3 / 0% |
| does nothing, called worse | 20 / 21 / 27% | 5 / 5 / 0% | 13 / 16 / 23% | 5 / 4 / 1% |
| good, found | 9 / 26 / 51% | 40 / 50 / 41% | 8 / 18 / 49% | 21 / 25 / 40% |
| bad, caught | 64 / 80 / 96% | 35 / 55 / 47% | 49 / 71 / 93% | 24 / 32 / 44% |

The count of jobs cries "worse" far less and finds more good changes that touch few jobs. It also lets 45 to 76% of the bad ones pass as "not proven", against 4 to 51% today, and noise costs it more: one shaky room can make a job "down".

**Tests:** `tests/test_reader_compare.py` and `tests/test_reader_compare_holes.py` (the red team's findings), each number worked out by hand beside it; `tests/test_reader_rules_sim.py`. **Code:** `evals/paired.py` (the statistics,
reads no file; `evals.compare` takes `binom_p` from it), `evals/reader_scores.py` (the adapter), `evals/reader_compare.py` (pairing,
verdict, report, command), `evals/reader_rules_sim.py` (the two rules). Written rule only: no gate checks that it was run.

<a id="how-far-we-trust-the-count"></a>
## How far we trust the count (W1.270, 27 Dec 2026)

```mermaid
flowchart LR
    count[("AI count,<br/>frozen")] --> copy["copy with<br/>54 planted mistakes<br/>(code, fixed seed)"] --> check["checker: a fresh AI session,<br/>the plan and the lists only"]
    count --> check --> code["code: caught,<br/>missed, false alarm"]
    check -->|"alarms on the<br/>real count"| second["second session:<br/>which of two<br/>statements is right"] --> look["developer looks<br/>at each"] --> again["scores with the mistakes<br/>put right (a scratch copy)"]
```

**Is the checker any good?** 8 floors of 8 jobs, 9 kinds of mistake, two runs. Mark: 80% caught in each run, at most 5 false alarms for
100 items. **Met.**

| Planted | Run 1 | Run 2 |
|---|---|---|
| Clear ones caught, of 36 | 33 | 35 |
| Subtle ones caught, of 18 | 16 | 17 |
| All caught, of 54 | 49 (91%) | 52 (96%) |
| of these, the right kind named | 47 | 49 |
| False alarms, on 616 items listed | 1 | 1 |

Missed in run 1: 2 of 6 missing rooms, 2 of 6 missing doors, 1 of 6 pairs of rooms made one. In run 2: 1 missing room, 1 pair made one.
Every mark too many, moved mark and wrong width was caught. **What is not on the list is harder to see than what is wrong on it.** One big missing
room was named in both runs, but pointed to more than 1 m from the planted place: by the rule it is a miss, and the one false alarm.

**What is wrong in the real count?** One run on each of 20 floors of 9 jobs, 896 rooms and doors: 6 alarms. 5 confirmed (0.6%), 1 not settled: the
second session said no, the developer yes. The 5 are all in one job, one mistake repeated; no room is wrong. Which they are is not written
here until Florin has done his sample.

**Do our results move?** Rooms: no. Inside doors, 18 floors of 8 jobs, two readings, before and after the 5 are put right:

| Inside doors | All: before | All: after | That one job: before | after |
|---|---|---|---|---|
| Found in the right wall | 79.7% / 80.0% | 78.5% / 78.8% | 88.5% / 86.5% | 85.6% / 83.7% |
| Printed width within 10% | 75.6% / 75.6% | 74.3% / 74.3% | 90.8% / 90.8% | 87.7% / 87.7% |

We lose 5 places in each reading and gain none: **the drawing reader misses the same 5, so nothing showed it.** This is the shared mistake we
feared. Mark: at most 2% wrong (met), and no result moves more than 2 points (met for all jobs together, **missed for that one job**, 2.8 to
3.1 points). By the rule fixed beforehand the manager decides if the count is corrected, with a new freeze (P309).

**What this cannot show.** The checker, the count, the second session and the drawing reader are the same AI. A mistake they all make stays unseen, and
planted mistakes are ours, not the AI's own. 91% to 96% is for mistakes like the planted ones. B-002 has no current reading, and one floor of F-002 has
door scores for one reading only: both are checked, neither is in the score table. No floor was fresh.

**What went wrong on the way.** A first round of all 36 sessions was set aside before any alarm was read: file names were not given, so 26 sessions had not
opened every door schedule. Its result, matched later: 50 and 48 of 54 caught, 3 of 6 wrong widths missed, the same 6 alarms on the real
count, and 3 width alarms guessed from the plan that no session raised once it had the schedule. In the planting, 4 of the 54 were no mistake by the counting
rules and were drawn again before any run.

**Code:** `proto/w1270/` (`plant.py`, `match.py`, two prompts). **Tests:** `tests/test_planted_mistakes.py`. Rules and marks: [brief](../../requirements/briefs/W1.270.md).

## Commands

```
python -m evals.drawn_set ...                                 # build the drawings-only set (answer-key builder only)
python -m evals.expected_set rewrite|verify|measure|count ...  # build the expected set (answer-key builder only)
python -m evals.expected_judge ...                            # our lines against our calibrated take-offs: the one a session runs
python -m evals.reader_compare --before READING ... --after READING ...  # two versions of the drawing reader (a session runs it)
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
