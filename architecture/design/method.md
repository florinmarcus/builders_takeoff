# The method: route, cheap tests, rungs, scoring (13 Dec 2026)

> Where am I: [map](../README.md) → **method**.

How we make and measure a take-off now. Read this before any work on the house route or the evals. It is the hub:
each part links the stage contract or ADR that holds the detail. Florin's decisions of 12 and 13 Dec.

> **We score only against the drawings-only golden set** (Florin, 15 Dec,
> [ADR 0073](../../decisions/0073-score-on-the-drawings-only-golden-set.md)). A firm line no drawing shows is not
> our miss. Never quote, compare or report a full-set number. Every scorer refuses any other golden folder.
>
> **Line check: three classes** (Florin, 15 Dec, [ADR 0079](../../decisions/0079-line-check-drawn-implied-not-shown.md)).
> Drawings can be incomplete; what follows by common sense counts.
> - **DRAWN**: a page names or draws it (a dimensioned wall; an item named only in the spec).
> - **IMPLIED**: a page shows something that plainly needs it (an identical upstairs room's walls; a drawn room's
>   floor finish; making good after a drawn opening).
> - **NOT SHOWN**: nothing on any page points to it (an extra garage with no sign anywhere; a provisional sum).
>
> Scored set = drawn + implied. In doubt between implied and not shown: implied.
>
> **How we fix** (Florin, 15 Dec, [ADR 0084](../../decisions/0084-error-analysis-loop.md)): the judge and scorers are
> frozen; a loss is a row in the findings register first; a fix counts when its stage score rises on 2 jobs; a full
> rung once a week. The loop: [improvement loop](improvement-loop.md).

```mermaid
flowchart LR
    dict[("dictionary v2<br/>nodes per NRM 1 element")] --> ks["Inventory<br/>WHAT the job has"]
    ks --> t1{"test 1<br/>complete vs drawings?<br/>plain code"}
    t1 --> t2{"test 2<br/>short circuit vs firm<br/>named exact, same unit"}
    t2 -- "flat: no cheap fix left" --> house["house<br/>HOW MUCH, per entry"]
    t2 -- "a fix moves it" --> ks
    house --> draft["draft<br/>one line per entry"] --> judge["judge<br/>pair judge headline"]
    judge --> dd["deep dive<br/>by stage"] --> ks
```

E-numbers here are as the night log gives them; E48 to E51 meant different things on different worker branches,
so check the [experiment log](../../requirements/overnight-results.md) row before quoting one.

## The route: dictionary, inventory (code: key set), house, draft, judge

The **Inventory** ([ADR 0078](../../decisions/0078-the-stage-is-named-inventory.md); code name `keyset`, "key set"
in older records) sits between Scan and House: across all pages, per building, every item of work the drawings show
(dictionary item, building, storey, unit, where shown, type known or to confirm), before anything is measured.
Inventory work comes **before** houses (Florin, 13 Dec 07:16: "tested too early"). A house only measures what the
inventory lists, so a missing entry is a loss no house can win back. Houses wait until the inventory passes the cheap
tests. **Test 1 is enforced (W1.44, 14 Dec):** the house stage runs it first and refuses an inventory with a miss
(exit 4, `test1.refused.json`, no model call) unless an accept file names each miss with a reason
(`--accept-test1`, kept in the house's `_meta.test1`). Test 2 needs the firm's lines, so it stays a report.

```mermaid
flowchart TD
    d[("dictionary.v2.json<br/>built from take-offs,<br/>a general node per element")] --> k["2 Inventory (extract.keyset)<br/>Claude lists entries;<br/>code checks, then FREEZES"]
    s[("scan: transcripts,<br/>specs.json (spec documents read whole, W1.45),<br/>schedule rows")] --> k
    k --> f[("keyset.json, frozen<br/>listed / question / not_on_job")]
    f --> h["3 house (house v13)<br/>measures only listed entries"]
    h --> r["4 draft (draft v13)<br/>code writes one line per entry;<br/>Claude writes words only"]
    r --> j["5 judge<br/>pair judge (headline),<br/>node judge (view)"]
    j --> l[("6 score: evals/scores.csv")]
```

| Step | Owns | Code | Contract / ADR |
|---|---|---|---|
| Dictionary v2 | the nodes: one per item kind, by NRM 1 element, with a general node per element (v2.1) and the unit NRM 1 uses (v2.4). Built bottom-up from the work jobs' take-offs; v2.2 adds a second firm's 4 jobs | the dictionary build (laptop) | [dictionary](dictionary/README.md) ([build](dictionary/build.md), [model](dictionary/model.md), [levels](dictionary/levels.md)), ADR 0055, ADR 0057 |
| Job inventory | WHAT this job has: entries on nodes, with type, storeys, rooms, source sheet, expected count from schedule rows. Code checks it, one retry, then freezes it with hashes. Prompt `keyset.v2.md` by default; opt-in `keyset.v3.md` (W1.47, storey finishes) and `keyset.v4.md` (W1.49, finishes by type and layer, services by type) until a rung says better | `extract/keyset.py`, `extract/schedules.py`, `extract/sheetmap.py`, `extract/fillcheck.py` | [2-keyset.md](dictionary/stages/2-keyset.md), [2-schedules.md](dictionary/stages/2-schedules.md), [freeze.md](dictionary/freeze.md), ADR 0057 |
| House | HOW MUCH: quantities per listed entry from a frame of printed figures; every number cited; a whole-plan check against the outline it cites | `extract/house*.py` (house v8 to v13) | [3-house.md](dictionary/stages/3-house.md), ADR 0058 (proposed) |
| Draft | one line per entry at its node's `line_at`, by code; rule 4: an assumed basis is flagged on its line; it trusts `house.json`: a house that gave a whole NRM group no answer (no quantity, no question) is refused at the house, kept as `house.failed.json` (ADR 0068 step 1) | `extract/draft.py`, prompt `draft.v13.md` | [4-draft.md](dictionary/stages/4-draft.md), ADR 0054 |
| Judge | pairs our lines with the firm's and scores | `evals/judge_flow.py` (pair), `evals/judge_node.py` (node) | [5-judge.md](dictionary/stages/5-judge.md), ADR 0056, ADR 0059 (proposed) |

Stage paths are under `architecture/design/dictionary/stages/`. Contract: [dictionary README](dictionary/README.md).

## Cheap tests before full runs: test 1 and test 2

A full rung (houses, drafts, judge on 6 jobs, twice) costs hours. Two cheap tests come first, on the inventory alone
(Florin, 13 Dec 07:39). One general fix per loop; keep it if no job drops. **A full rung only when the cheap tests
are flat**: the last fixes no longer move them.

```mermaid
flowchart LR
    ks[("frozen inventory")] --> t1["test 1: complete vs drawings<br/>python -m extract.fillcheck OUT --job F-0xx<br/>plain code, no firm data, any job"]
    ks --> t2["test 2: short circuit vs firm<br/>python -m evals.drawing_tags ...<br/>golden jobs only"]
    t1 --> m1["named misses:<br/>sheet unread, schedule row,<br/>legend row, storey, services, facing"]
    t2 --> m2["named exact % and<br/>same unit % per job"]
    m1 & m2 --> fix{"one general fix<br/>no job drops?"}
    fix -- yes --> keep["keep, re-freeze"]
    fix -- "flat for a loop" --> rung["full rung"]
```

### Test 1: drawings completeness (fillcheck, sheet map, sheet roles)

`extract/fillcheck.py` (E54), plain code, no firm lines. It checks the inventory against the drawings: every page
read or skipped with a reason; every schedule row an entry or "not ours" with a reason; every legend item an entry
or a line type; floor, wall and ceiling finishes on each storey; services named on the drawings; each facing named
on an elevation; each sheet that must yield is the source of an entry.

Catching is not repair (W1.75): with `route.py --fix-turn`, the misses test 1 can cite pages for go back to the
model once (`extract/keyset_fix.py`); code takes an entry only with evidence words printed on the page and naming the
item, else a question or the miss stays; then the inventory is refrozen and test 1 runs again
([extract](extract.md)).

Storey finishes and services (W1.46, cloud baseline 14 Dec: F-007 no floor finish entry at all, F-002 finishes on the
ground floor only, 16 firm lines; F-008 passed test 1 with 0 misses yet the firm measured 12 lines in 5.6, 5.7, 5.8
and 5.14, F-009 5.6 too):

- **Storey finishes.** The storeys are those a proposed floor plan shows with rooms (storey from the plan title,
  rooms from the transcript), and those an entry names. Each needs a floor (3.2), wall (3.1) and ceiling (3.3)
  finish entry or question on that storey or on `all`. Miss: `storey ff: no wall finish`.
- **Skirting (W1.64, ADR 0082).** Each storey a plan draws with rooms needs a skirting entry or question (3.2.1 m);
  a timber or unnamed skirting its decoration (3.2.1 m2). W1.81: the decoration alone (m2) does not hold a storey;
  a plan with rooms and no storey in its title needs a skirting in m too.
- **Keys by shape (W1.81).** A schedule the inventory typed `not_takeoff` but shaped as a key (a symbol and an item
  on every row) whose items map to services nodes is a miss: `key <s> typed not_takeoff but holds N take-off items`.
- **Printed by unit (W1.64).** An item a drawing prints and NRM 1 measures by length or area needs an entry in that
  unit: dpc, tray, closer, coping (2.5.1 m); flashing (2.3.2 m); toothing, chase, tie into existing (7.1.1 m); screed
  (3.2.1 m2). An entry of the element in another unit does not hold it. Implied: a glazed roof with walls needs its
  abutment flashing; new walls on an altered building need their junction (7.1.1 or 2.5.1 m), only where a proposed
  sheet prints the joint (toothing, tie into existing; W1.67).
- **Document pages (W1.67).** A page the scan classed as no drawing (under A3, few lines) with a text layer is a
  document page, skipped with that reason, not "not read". A drawing sheet not read is still a miss.
- **Services.** A 5.x group's words printed on a proposed drawing (sheet title, tags and labels, notes, schedule
  rows; never the transcriber's prose, never a line saying no, not, existing or by others) need an entry or a
  question in that group. Miss: `services 5.6: 'radiators' on P005, no entry or question in group 5.6`. No words, no
  miss: drawings only. Builder's work (5.14) only where printed (boxing, access panel, builder's work): on a job with
  services it is usual, and the estimator adds it. The sheet-kind map (`extract/sheetmap.py`) says what each kind of sheet must
give (a services plan yields group 5, a drainage plan 5.3 and 8.6, and so on) and where on the sheet.

The house enforces it (W1.44): `extract.fillcheck.gate` runs in `python -m extract.house8` before any model call.

```mermaid
flowchart LR
    ks[("frozen inventory")] --> g{"test 1 misses<br/>(or no result)?"}
    g -- "none" --> house["house runs<br/>house.json as before"]
    g -- "each named in<br/>--accept-test1 + reason" --> house2["house runs<br/>_meta.test1 = accepted misses"]
    g -- "any miss not named" --> stop["refused, exit 4<br/>test1.refused.json<br/>no model call"]
```

Why: the F-007 cloud baseline (14 Dec) had 8 test 1 misses (no floor finish entry, a whole NRM group missing, 5
door rows held only by a catch-all), the house ran anyway, and about 5 firm lines that test 1 had named were lost.

### Every sheet has a role: source, check, duplicate, not ours

No sheet is ignored (Florin, 13 Dec 10:45; E71). Each sheet is one of:

| Role | Meaning |
|---|---|
| source | an entry cites it |
| check | a repeat view, a report or a survey: it cross-checks entries (a section against a plan, the ground report against foundation depth, a CCTV survey against drainage, existing plans against strip-out) |
| duplicate | the same image as another sheet |
| not ours | logged file skips only: CDM, planning forms, ecology, building control |

Reports are read by their text layer (E72). Uncited sheets went from 66 to 3 (E70). Re-measuring from check
sheets is not built yet.

### Test 2: short circuit, named exact, same unit

The share of the firm's lines whose placed node is a listed entry of the frozen inventory (ADR 0057,
[6-score.md](dictionary/stages/6-score.md)). Golden jobs only: the firm's take-off tests a list, never builds one. First built as
`evals/short_circuit.py`; now `python -m evals.drawing_tags --golden IDEAL --build DICT_RUN --keysets KS_ROOT --jobs ...`
(`evals/drawing_tags.py`), which scores the named lines in two columns. The fill loop: one general fix (a rule, a
prompt version or a node) naming the sheet kind and the rule, `python -m extract.keyset OUT --job F-0xx --rebuild RULE`,
re-freeze, keep only if no job drops.

- **Named exact** (E51 fix, 13 Dec 08:53): only firm lines whose NRM group the job's sheet kinds yield **and** whose
  node words appear on such a sheet. The first "drawing-sourced" tag was circular (100% by definition).
- **Same unit** (E61): exact node and the same unit. It predicts the score, so it is the column to watch.
- Bar: 90% on each of the 6 work jobs (a guess, see the rules register). Latest same unit (13 Dec): F-002 12.5 (the
  denominator grew with strip-out lines), F-007 63.3, F-008 27.3, F-009 51.7, F-011 75.8, F-012 64.6. Rung 5 ran
  below the bar on Florin's explicit yes, because the loops had gone flat.

## Rungs: one change, two drafts, McNemar

A rung is one full run of the route on the work jobs with **one** change against the last rung: a new inventory, or a
new house, or a new draft prompt, never two. Everything else is frozen by hash.

```mermaid
flowchart LR
    c["one change<br/>(inventory, house or draft)"] --> run["each job twice:<br/>d1 and d2, one frozen sha"]
    run --> j["pair judge,<br/>count once"] --> mc["python -m evals.compare<br/>McNemar on firm lines"]
    mc --> v{"pooled p < 0.05 better,<br/>no job worse?"}
    v -- yes --> kept["better: the new base"]
    v -- no --> nyb["not yet better:<br/>deep dive, next rung builds on it"]
    mc --> led[("ledger row<br/>'W1.34 v13 rung N'")]
```

- **Before a rung: the technical golden set passes.** `uv run pytest -q -m techgolden` (L1 judge and score, L2 key
  set and house logic; seconds, no model, in every pytest run). A failed case is a bug to fix first, never a tuning
  ([tech golden set](tech-golden.md)); its strict xfails are known bugs in the parking lot.
- **Two drafts a side**, a line counts only when both drafts get it; a job is worse only beyond its own noise
  (ADR 0033, ADR 0036).
- **Never edit a prompt in place.** A changed prompt is a new file (`extract/prompts/draft.v13.md`,
  `evals/prompts/*.vN.md`). Rung 1's two houses gave 91 and 333 quantities because a prompt was edited between
  them: two methods, not noise. Freeze the house per rung; both drafts from one sha.
- **Say "not yet better"**, not "dropped": nothing is thrown away, rungs build on each other (Florin, 13 Dec 06:22).
- Every rung gets a ledger row and a deep dive. Upload `scores.csv` to the "Take-off scores" page after.

**Scores are bands, by number only** (ADR 0074): within 10%, within 25%, within 50% of the firm's group total, and
the counts >50%, unit mismatch, not found; money the same. Never "right", "close" or "wrong": say "within 25%: 29/46
= 63%". **Target: 100% of lines and of money within 10%** (Florin, 15 Dec; ADR 0083); the compare
verdict is on within 10%. The results below were measured before the bands; their one number is within 25%.

Results so far, against the old route `sm` (mean within 25% 31% on 6 jobs):

| Rung | Change | Jobs | Result |
|---|---|---|---|
| 1 | draft v13 on house v8 | F-008 | lost 7, won 1, p 0.07: not yet better |
| 2 | house v11 + rule 4 flags | 6 | 19% vs 31%, lost 100 won 65, p 0.008: worse (F-007, M&E symbols) |
| 3 | house v12 (wall runs, foundations, roof) | F-008, F-012 | level, p 1.0; F-012 money 41% vs 35/27% |
| 4 | house v13 | 6 | 21% vs 31%, lost 104 won 77, p 0.053: the inventory is the limit |
| 5 | inventory E70 only | F-007, F-011 | F-007 27/26 of 56 (rung 4 20/19, sm 34/35); vs sm p 0.68 level, vs rung 4 p 0.087 |

## Drawings only: no usual items; the headline score

**We draft only what the drawings show.** No usual items: the estimator adds them at review (Florin, 13 Dec 05:07;
usual items fit one firm's habit and come after quoting). A usual item we cannot see is not a loss of ours.

**The only score is on the drawings-only golden set** (Florin, 15 Dec, ADR 0073). The tag (Florin, 13 Dec 12:14,
[ADR 0060](../../decisions/0060-headline-on-drawn-lines.md)): the firm lines tagged "drawn", by a tagger blind to
our drafts, 3 votes, with a finder that rechecks every "not shown" line. Classes since 15 Dec (ADR 0079): drawn,
implied, not shown; no majority is implied; v1's unsure reads as implied. Code: `evals/drawn.py`, prompts
`drawn_tag.v2.md` (v1: the first tags, E81) and `drawn_find.v1.md`; a prompt change passes the synthetic bench
first (`python -m evals.drawn_bench`, [evals design](evals.md)). Then
`python -m evals.drawn_set` writes a new golden folder with only the drawn and implied lines (same format, same refs)
and a removal log per job; Florin reads the logs and `approve` records it. Every scorer (judge, compare, ledger,
money, totals) refuses a folder that is not such a set: no full score exists any more. The earlier check is
`evals/drawn_check.py` (E13, an upper bound).

```mermaid
flowchart LR
    ideal[("ideal set")] --> b["evals.drawn_set"]
    tags[("drawn-tags.json")] --> b
    b --> set[("drawings-only set")] & log[("removal log")]
    log --> ok{"Florin approves"} --> set --> sc["every scorer"]
```

## Units: NRM unit wins; `also` second quantity; the unit gap

- **NRM 1's unit wins over the firm's unit** (Florin, 13 Dec 09:22). Dictionary 2.4 merges unit twins (one item,
  two units) into one node in NRM 1's unit (E61).
- **`also`**: where the drawings give both, an entry carries a second quantity in the other unit ("also measured
  as", E62), and the draft passes it through to its line (rung 5). Windows and doors cite schedule rows or drawn tags
  with count **and** area (E65).
- The merge is gated on test 2's same-unit column: it must recover the pre-merge exact score on every job. It failed
  once on F-011 (windows sourced from the spec, not a sheet), was rolled back (E62), then passed on all 6 after the
  openings rule (E65).
- **The known unit gap**: firm lines in a unit NRM 1 does not use (an item where NRM counts nr, a lump sum) cannot be
  same-unit. 171 lines before `also`, 135 after (13 Dec). Logged as a gap, never fitted.

## Deep dive after every rung, by stage

After every rung a fresh reviewer, an estimator's eye, reads the losses down to the drawing and gives a verdict:
**pass** or **rework**. Each loss goes to the first stage that went wrong, so each fix lands in its own stage.

```mermaid
flowchart LR
    loss["a firm line we lost"] --> k{"inventory<br/>has the entry?"}
    k -- no --> b1["inventory"]
    k -- yes --> h{"house<br/>measured it?"}
    h -- "asked, not measured" --> b2["house"]
    h -- yes --> q{"quantity right?"}
    q -- no --> b3["measured wrong"]
    q -- yes --> dr{"draft line<br/>right?"}
    dr -- no --> b4["draft"]
    dr -- yes --> b5["judge"]
    loss --> nd["not on drawings"]
```

- Buckets: inventory, house, measured wrong, draft, judge, not on drawings (and "firm count differs" where the firm
  counts another way).
- Example, rung 5 F-007 (13 Dec 12:07): inventory 5, house asked not measured 4, judge 1.5, not on drawings 12.5, firm
  count differs 4, plus internal wall runs missing. Ceiling 40 of 56 lines on the drawings.
- A steered dive (same reviewer, given a list) is a fix-check, and is labelled so.
- A bug the dive finds (a wrong output code made or could catch, not a reading gap) is reproduced in the technical
  golden set before or with its fix, and gets a row in its golden bug register ([ADR 0066](../../decisions/0066-every-golden-bug-gets-a-tech-golden-case.md)).
  The dive is done when its bugs have rows. **The synthetic case proves the code path only, not the fix**
  (ADR 0084): a fix counts when its stage score rises on 2 jobs, none worse. See the
  [improvement loop](improvement-loop.md).
- Notes: `~/bt-ideal/handover/deep-dive-*.md` (laptop). Design: `deep-dive-design-2.md` there.

## The judge: pair judge headline, node judge view

```mermaid
flowchart LR
    ours["our draft lines"] --> pj["pair judge (judge v3 flow)<br/>count once"] --> head["HEADLINE"]
    firm["firm lines<br/>(drawn tag)"] --> pj
    ours & firm --> nj["node judge<br/>both sides placed on nodes"] --> view["view beside"]
    ctl["wrong-job control:<br/>job A's draft vs job B's lines"] -.->|"bar 10%"| nj & pj
```

- **Pair judge** (`evals/judge_flow.py`, count once on, ADR 0052): the headline.
- **Node judge** (ADR 0056, `evals/judge_node.py`, E48): both take-offs placed on the dictionary's nodes; code
  compares. Noise 3.1%, stricter than the pair judge. It stays a view: its wrong-job control was 14%, over the bar.

### Wrong-job control

Score a draft against another job's firm lines. A judge that gives a wrong job more than 10% is too loose to be a
headline.

### Generic node rule (E49)

A generic ("unspecified") node never proves a match. 16 of 58 wrong-job matches came from one generic wall-finish
node; the rule brought the node judge's control to 10.0%, at the bar.

### Storey join (ADR 0059, proposed)

For a firm line with no storey, the judge may join our storey lines. A view ("once + join") beside the headline
until Florin accepts the ADR. Over rungs 2 and 3 it nets +2 lines, not significant (E50, E51).

### Code pull (ADR 0081, proposed; replaces ADR 0076's rule)

Our line the judge left in no group joins the one group holding a line of ours of its item family (node stem or a
small alias table, one NRM 1 element), never a different item that only shares the sub-code (F-007: by sub-code,
radiators joined the towel rails; within 10% 20 -> 19 of 46). A firm group with no line of ours takes the one
candidate of its sub-code and unit whose node sits in the firm lines' NRM 1 element (W1.63) and whose item a firm
line's text names, by plain word match (W1.65: `fnd.dpc_m` sits in 1.1.1 too; never a DPC for a strip foundation). A view ("+pull") beside the headline until the wrong-job control with it stays
under 10% and a rung says better.

## The decisions behind this page

All proposed. Florin accepts or changes each.

| ADR | Decision |
|---|---|
| [0052](../../decisions/0052-one-key-from-draft-to-score.md) | one key from draft to score; count once behind a flag (already in this branch) |
| [0053](../../decisions/0053-count-mode-recorded.md) | the counting mode is recorded with every score |
| [0054](../../decisions/0054-measured-lines-written-by-code.md) | measured lines are written by code; the writer gives words |
| [0055](../../decisions/0055-data-dictionary-and-job-key-set.md) | one data dictionary, and a job inventory every stage reads |
| [0056](../../decisions/0056-node-judge.md) | the node judge: the model places lines on nodes, code compares |
| [0057](../../decisions/0057-data-dictionary-built-from-takeoffs-key-set-before-house.md) | dictionary built from take-offs; job inventory before the house |
| [0058](../../decisions/0058-house-measures-the-key-set-from-a-frame.md) | the house measures the inventory from a frame; whole-plan elements from the outline |
| [0059](../../decisions/0059-judge-joins-our-storey-lines.md) | the judge joins our storey lines for a firm line with no storey |
| [0076](../../decisions/0076-judge-pulls-our-unmatched-same-code-lines.md) | our unmatched lines of the group's NRM 1 sub-code and unit join it (code pull; rule superseded by 0081) |
| [0081](../../decisions/0081-code-pull-by-item-family.md) | code pull by item family; a firm group with none of ours takes its one candidate |
| [0060](../../decisions/0060-headline-on-drawn-lines.md) | drawings-only headline score (accepted, Florin 13 Dec) |

## Where the rest lives

- Before a rung on the work set: the [technical golden set](tech-golden.md) (design), synthetic jobs with
  exact answers: L1 and L2 in every pytest, L3 (a code-drawn box house) through the full route.

- How a fix is picked, made and proved: the [improvement loop](improvement-loop.md) (ADR 0084).
- Measures, targets and the ledger: [evals design](evals.md), "Scores and the ledger".
- Thresholds and their evidence: [rules register](rules-register.md).
- Experiments E1 onward: [experiment log](../../requirements/overnight-results.md).
- Night of 12 to 13 Dec, hour by hour: `~/bt-ideal/handover/night-1213.md` (laptop).
