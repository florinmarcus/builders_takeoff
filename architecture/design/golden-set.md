# The golden set: how it is built, checked and changed

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](evals.md) → **this page**. For the answer-key builder (a restricted login:
> [who reads what](evals.md#who-reads-what-two-access-levels-w1196-adr-0104)) and for the manager, who changes a calibrated take-off (step 4). A
> developer of the drawing reader does not need it. The jobs, their split and the scores: [evals](evals.md).

**Which set counts: the calibrated take-off. It is the one we score against** ("answer key" is another name for it).
The ideal set, the drawings-only set and the expected set are only the steps that lead to it.
"Golden set" is the name for the whole lot. One older scorer, the pair judge, still reads the drawings-only set ([evals](evals.md#the-golden-set)).

This shows the steps below, by number, from the firm's take-off to our calibrated one.

```mermaid
flowchart LR
    firm[("the firm's take-off")] --> s1["1. ideal set<br/>cleaned"] --> s2["2. drawings-only set"] --> s3["3. expected set<br/>in our terms"] --> s4["4. answer key,<br/>and how it changes"]
    s5["5. estimator team<br/>measures our own lines"] --> s4
    s6["6. which standard:<br/>NRM 1 or NRM 2"] -.->|"no scorer uses it yet"| s4
    s7["7. a job with no firm quantities:<br/>our lines only"] --> cal
    s4 -->|"first key: Florin approves;<br/>a change: a person checked ours,<br/>or red team, then the manager"| cal[("calibrated take-off:<br/>the one we use")]
```

1. **Ideal set** (by hand from Florin's own terminal with the `bt-answer-key` profile, no module builds it; `evals/run.py` `firm_takeoff` reads it): the firm's take-off cleaned by fixed, logged rules (notes, zero lines, items NRM 1 counts inside
   an element's rate). Wording, splits and quantities stay as written. Every removal is shown to Florin.
2. **Drawings-only set** (`evals/drawn_set.py`, ADR 0073): only the firm lines of class DRAWN or IMPLIED (ADR 0079);
   NOT SHOWN lines leave, logged and approved. Every scorer refuses any other golden folder (a job with no firm
   quantities has no drawings-only set: its scope-basis key is refused if the approved set lists it, step 7). The class of each line:
   the line check (`evals/drawn.py`, `evals/drawn_check.py`, `evals/miss_buckets.py`), run when a job is added.
   Laptop or cloud (W1.202), by the answer-key builder only ("Who reads what" on the [evals page](evals.md)). The line check reads the job's scan: `transcripts/`, `scrapbook.json`, `specs.json`.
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
   static: what the answer key starts from. `evals/expected_judge.py` joins our lines to it on node + building + storey, no model,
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
   figure needs agreeing methods and a gap, or [a person's check](#a-person-checked-it). **Our lines and removals apply only to the plain judge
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
     (optional), `firm_quantity` (optional; set by `build` when ours replaces scored firm lines), `checked` (optional: [a
     person checked it](#a-person-checked-it))}]. Each `method`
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

   <a id="a-person-checked-it"></a>
   **Changing a line: a person checked ours** ([ADR 0127](../../decisions/0127-a-result-a-person-checked-becomes-the-calibrated-number.md), built: `check`
   and `table` in `evals/answer_key.py`, `evals/expected_judge.py`; no calibrated file has such a line yet). A line of ours that a person has checked on the drawing becomes the calibrated number, as a test keeps a checked result. The record says the line, the
   picture and the day, and how it is measured by NRM 1; the firm's figure stays beside it. It guards against change and is no proof that we are right: a match is reported
   as "same as the checked result", apart from the rest. Never on a holdout job. Writing such a change into `calibrated/` needs
   Florin's own words: his standing yes (point 6) is for a red team's pass only. Where nobody has looked, the way below holds.

   ```mermaid
   flowchart LR
       o["our line in edits.json,<br/>with a checked record"] --> c{"answer_key check:<br/>all six fields? a firm figure beside it?<br/>not a holdout job? can such a look<br/>show the line's quantity?"}
       c -- no --> r["refused"]
       c -- yes --> k[("the key; expected.md lists it<br/>beside the firm's figure")] --> j["plain judge: counted apart,<br/>'same as the checked result'<br/>or 'moved from' it"]
   ```

   How it looks on the line, invented values:

   ```json
   "checked": {"by": "owner", "date": "2026-01-31", "picture": "P003, room outlines drawn over the plan",
               "what": "every room's outline, on both floors", "shows": "outline area",
               "why_differs": "the firm took the whole floor, walls included"}
   ```

   - All six fields, and no other: a name has no place in it. `by` is a role, `owner` or `estimator` (`CHECKED_BY`; an AI is neither). `picture` is what the person had in
     front of them, `what` what they looked at on it. How the line is measured, as NRM 1 takes it, stays in the line's own `evidence.how`.
   - **`shows` is what that look can support** (`SHOWS`, `look_shows`), and it must fit the line:

     | `shows` | Supports |
     |---|---|
     | `outline area` | m2 of `ceiling`, `false_ceiling`, `floor_finish`, `low_floor`, `upper_floor`; the ceilings of F-007 are the example |
     | `run length` | a line in m |
     | `count` | a line in nr |
     | nothing does | m2 of a wall, a wall finish or a skirting's face (it needs a height); m3, t, item and any other |

   - **It supports the quantity only.** The finish or type in the node's name stays as it was: nobody has checked it.
   - Refused too: a line that is not ours, one that stands for no firm line, and one with no number or no firm figure in the same unit beside it.
   - **What it stands in for:** two methods that agree, and the rule for ours over 10% from the firm's figure (methods and a gap); `why_differs` says why instead. Where our
     lines split one firm line, every one of them must be checked. `headline` still means two methods that agree.
   - **It changes no gap.** That still needs a red team's pass. So where a frozen gap names the firm line ours replaces, our line keeps that line's id.
   - **The plain judge** joins as always, then takes out every row that holds a checked line, match or miss: it is in no band and no count of the other lines. The report counts
     them by themselves: within 10% is "same as the checked result", the rest (not found and another unit too) "moved from the checked result", then each with its
     difference. A row that also adds up lines nobody checked goes with them, and says so.

   **Changing an approved calibrated take-off**
   ([ADR 0111](../../decisions/0111-a-calibrated-take-off-changes-only-through-a-red-team.md), Florin 22 Dec: "I'd
   rather trust Red Team than myself"). Where no person has checked our line on the drawing, it changes only by this route:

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
