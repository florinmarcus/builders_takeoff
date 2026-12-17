# Evals: the runner and scorer (W1.16)

> Where am I: [map](../README.md) → [method](method.md) → **this page**.

> **ADR 0095 (clean slate, 17 Dec):** the old house route (`extract/`) and the old plugin are gone. What stays here:
> the scorer (bands on the drawings-only golden set), the pair and node judges, the expected set, the line check
> (`drawn_check`, `drawn`, `miss_buckets`) and `evals/dictionary.py` (the node names the expected set and the node
> judge use; data in `method/`). The AI calls go through `ai/` ([model calls](model-calls.md)). Sections below that
> name `extract/` describe the old runs these numbers came from; they are trimmed in the docs PR.

Built to [ADR 0017](../../decisions/0017-evals-run-on-florins-laptop.md) (proposed) on top of
[ADR 0007](../../decisions/0007-evals-outer-loop.md), and runs the drafter and reviewer loop of
[ADR 0018](../../decisions/0018-drafter-reviewer-loop.md). Plain code, standard library only. It runs on Florin's
laptop, against a golden folder that never comes into the repo.

> **We score only against the drawings-only golden set** (Florin, 15 Dec,
> [ADR 0073](../../decisions/0073-score-on-the-drawings-only-golden-set.md)). A firm line no drawing shows is not
> our miss. Never quote, compare or report a full-set number. `evals.run.firm_takeoff` refuses any golden folder that
> is not an approved drawings-only set (no `drawn-set.json`, a job it does not hold, or a take-off changed since it
> was built); only the tagger (`evals/drawn.py`) and the builder (`evals/drawn_set.py`) read the ideal set.
>
> **Line check classes** (Florin, 15 Dec, [ADR 0079](../../decisions/0079-line-check-drawn-implied-not-shown.md)):
> **DRAWN** (a page names or draws it: a dimensioned wall), **IMPLIED** (a page shows something that plainly needs
> it, by common sense: an identical upstairs room's walls; a drawn room's floor finish; making good after a drawn
> opening), **NOT SHOWN** (nothing on any page points to it: an extra garage). Scored set = drawn + implied; in
> doubt between implied and not shown: implied.

```mermaid
flowchart LR
    ideal[("IDEAL/F-0xx/takeoff.*<br/>+ drawn-tags.json")] --> b["python -m evals.drawn_set<br/>--golden IDEAL --out IDEAL_DRAWN --jobs ..."]
    b -- "no tags, or tags that do not fit" --> no["refused, exit 2, nothing written"]
    b --> set[("IDEAL_DRAWN/F-0xx/takeoff.*<br/>drawn + implied rows; refs kept<br/>drawn-removed.json (with class), drawn-set.json")]
    set --> ap["approve --by Florin"] --> sc["firm_takeoff: every scorer"]
```

```mermaid
flowchart LR
    subgraph laptop["Florin's laptop"]
        g[("golden folder<br/>F-001/ drawings + takeoff.csv/.xlsx<br/>columns.json, holdout.json<br/>golden.vN.json (left_out)")]
        run["evals/run.py"]
        cc["Claude Code headless<br/>draft-takeoff skill"]
        g --> run
        run -->|"copy of the drawings"| cc --> v1[("review.v1.json")]
        g --> imp["importer.py<br/>firm take-off to our lines"]
        imp --> m["match.py<br/>section + unit + words.json"]
        imp --> s
        v1 --> m --> s["score.py"]
        v1 --> sc["source_check.py<br/>+ pdftext.py"]
        sc --> s
        s --> rep[("report.json, report.md<br/>opaque ids + numbers")]
        imp --> j["judge.py (P107)<br/>claude -p, no tools<br/>descriptions only"]
        v1 --> j --> jr[("judged.md<br/>same / within shares")]
    end
    rep -->|"numbers only"| git[("git")]
```

## The golden set at a glance

Two golden sets. This page is about the **business** golden set below (the firm's jobs, laptop only): is our
take-off good? The **technical** golden set ([tech-golden](tech-golden.md), design) is synthetic jobs with exact
answers in git: is our code right? L1 and L2 run in every pytest; L3, a code-drawn box house, runs before a rung.

```mermaid
flowchart TB
    g[("golden folder, laptop<br/>16 cases from one firm<br/>golden.v3.json")] --> w["work set (8)<br/>F-002 F-005 F-007 F-008<br/>F-009 F-011 F-012 F-013<br/>tune and baseline here"]
    g --> h["holdout (3)<br/>F-003 F-006 F-010<br/>never tuned, milestones only"]
    g --> lo["left out (5)<br/>F-001 F-004 F-014 F-015 F-016<br/>no measured take-off"]
    w --> i[("ideal sets, laptop<br/>firm's lines minus logged<br/>notes, zero lines, NRM 1 in-rate items")]
    i --> j["judge v2"] --> l[("evals/scores.csv")]
```

- Split made once (seed 20261203, a quarter held out) and never redrawn; new jobs are added beside it. A leaked
  holdout job means a new split version and the old holdout retired (ADR 0007).
- The firm's raw take-off stays as it is. The ideal set is a copy with logged removals only.

## Contestants

```mermaid
flowchart LR
    job[("F-001<br/>drawings + firm take-off")] --> L["loop<br/>takeoff.loop JOB<br/>up to 3 rounds"]
    job --> S["single<br/>takeoff.loop JOB --single-pass<br/>drafter + checks, no reviewer"]
    job --> PL["plain (--plain)<br/>claude -p + prompts/plain.v1.md<br/>drawings only, no skill"]
    job --> E["external NAME<br/>F-001/external/NAME/<br/>review.v1.json or spreadsheet"]
    L & S & PL & E --> sc["same scoring<br/>against the firm take-off"]
    sc --> T["one table per contestant<br/>with cost and time"]
    sc --> P["loop against single,<br/>plain against loop, plain against single:<br/>jobs better, worse, same"]
```

- **loop** and **single** run by default; `--single-pass` runs single only. Both call the real loop (W2.7):
  `python -m takeoff.loop JOB_DIR [--single-pass] [--max-budget-usd N]`, writing
  `review.v1.json` and `loop.log.json` in JOB_DIR (`--loop-cmd` to change it). From the log the runner keeps only
  numbers: rounds, verdict, cost, seconds. The loop itself: [takeoff-loop.md](takeoff-loop.md) (W2.7).
- **plain** (`--plain`, added to the others; with `--single-pass` it runs plain and single): Claude as the
  customer uses it, the drawings and one plain prompt. A headless `claude -p` in the run-folder copy of the
  drawings, with the prompt from `evals/prompts/plain.v1.md` (versioned; its sha256 goes into the report), worded as
  a builder would. No `--plugin-dir`, no skill, no method files; `--strict-mcp-config`, no web, `--output-format
  json`, `--max-budget-usd`, `--no-session-persistence`; tools Read, Write, Glob, `Bash(python:*)`,
  `Bash(pdftotext:*)`. Its `takeoff.csv` goes through the importer with a fixed column map (section, description,
  quantity, unit; header case ignored; section is free text, so it pairs with any section) and is scored on its
  lines only. No takeoff.csv, or not those columns: a failed draft, counted. `--dry-run` scores
  `F-001/plain/takeoff.csv`.
- **Cost and time:** each job row shows dollars and seconds (loop log, or the plain run's `total_cost_usd` and wall
  clock); totals add them up, failed runs included.
- **External** (`--external NAME`, for example another firm's agent): a `review.v1.json` is scored in full; a
  spreadsheet goes through the column map and is scored on its lines only (coverage, quantity, missed, added).
- **Plain against loop** and **plain against single** answer "does our agent beat the customer's own prompt?"
  on coverage and quantity in tolerance (plain has no sources or sums to compare).
- **Loop against single** is a read for Andrei and Florin, job by job, not a test: no McNemar until the golden set
  is built (ADR 0007 item 13).

## Source check interface

Agreed with the take-off builder, whose loop calls it every round (ADR 0018 decision 1):

```
check_review(review: dict, job_dir: str | Path) -> dict
{"lines": [{"ref", "drawing", "page", "also", "items": [{"item", "kind": "figure"|"label", "found"}],
            "status": "found"|"not_found"|"no_text"|"no_figure"|"not_cited", "why"}],
 "cited", "found", "not_found", "no_text", "no_figure", "not_cited", "share"}
share = found / (cited - no_text), or None
```

## The parts

| File | What it does |
|---|---|
| `evals/importer.py` | Reads the firm's take-off (CSV, or `.xlsx` with `zipfile` and XML) with a column map: section, description, quantity, unit. Maps their unit and section words to ours. Rows with no quantity are skipped. |
| `evals/match.py` | Pairs our lines (as they stand, removed lines out) with theirs: same unit, same section (or theirs has none), and enough shared words. Words become keys through `evals/words.json`, our own synonym list, versioned. Best pairs first; leftovers are listed for the judge later. |
| `evals/score.py` | Per job and in total, each share with k and n: coverage, quantity within tolerance (per unit), missed, added, asked versus guessed, schema valid, sums in "how measured". Totals add up k and n; they never average shares. |
| `evals/pdftext.py` | Text of one PDF page, standard library only. Finds objects by scanning (a broken xref or a bad `/Length` does not stop it), reads object streams, FlateDecode, `/ToUnicode` maps and form XObjects, and joins glyphs that sit side by side. |
| `evals/source_check.py` | For each cited line, opens each cited page (main drawing and `also`) and looks for the figures and quoted labels in "how measured". |
| `evals/judge.py` | The judge (P107, ADR 0027 proposed). The word matcher misses most real pairs (hand check: 14 of 30 firm lines covered, 3 found). For each firm line, one `claude -p` call per 120 lines (no tools, no connectors, prompt `prompts/judge.v1.md` on stdin, lines sent as F1.., O1..) says which of our lines is the same piece of work (`same`), a wider item that includes it (`within`), or `none`. Descriptions only, no quantities. Reported beside the word score, never instead: `same` is a strict lower bound, `same or within` a generous upper bound. Run on finished run folders: `python -m evals.judge --golden G --runs DIR.. --out FILE`. About $0.30 a job and contestant. |
| `evals/run.py` | Finds the jobs, makes the holdout split once, runs each contestant on each job, scores them, writes the report. |

## Rules

```mermaid
flowchart TB
    line["cited line"] --> items{"figures or<br/>quoted labels<br/>in how measured?"}
    line -- "no drawing cited" --> nc["not_cited"]
    items -- none --> nf["no_figure<br/>(not in the share)"]
    items -- yes --> txt{"every cited page<br/>has text?"}
    txt -- no --> nt["no_text<br/>(judge later)"]
    txt -- yes --> share{"at least one found,<br/>and half or more?"}
    share -- yes --> f["found"]
    share -- no --> n["not_found"]
```

- **Figures** are the numbers in "how measured", less the line's own quantity, any result after `=`, and small
  whole numbers under 10 (counts and divisors). A cited 6.528 (metres) matches 6528 on the drawing (millimetres),
  allowing for the rounding of the cited figure. **Labels** are text in quotes, matched without regard to case.
  Half, not all, because a worked figure (1.65 x root 2) is never printed on the drawing.
- **Sums:** each "= r" must agree with the sum before it, and the last result with the quantity, within 1%.
  "less A + B" means less the sum. Words and bracketed remarks are skipped; "200 mm" counts as 0.2.
  A note with no sum is not counted.
- **Tolerance** (version 1, our own starting values): m, m2 5%; m3, t 10%; nr and item exact.
- **Holdout:** made once with seed 20261203 and kept in `holdout.json`: a quarter of the jobs, none with fewer than
  4. The runner never redraws it; a job added later is listed as "not in the split". `--holdout` scores the
  holdout set instead of the work set.
- **Failed runs are counted, never dropped:** an import or draft failure is a job with a stage and a reason. A
  failed draft found nothing: all the firm's lines go into coverage (none found) and missed, and it counts in the
  loop-against-single table. A failed import is left out of the totals (nothing to score against); report.md says
  so.
- **Left out by the golden list** ([ADR 0020](../../decisions/0020-golden-v2-measured-references-only.md)): jobs
  in `left_out` of the newest `golden.vN.json` (no measured reference) are not split, run, scored or counted.
  Their files stay. The report says only how many.
- **The drafter cannot see the answer key:** the run folder (`--out`, default `~/bt-eval-runs/<time>`) must be
  outside the golden folder and outside the repo, so the drafter, working there, never finds the firm's take-off.
  The single-pass and plain calls run with `--strict-mcp-config` (no connectors, such as the laptop's Gmail and Drive) and
  `--disallowedTools WebFetch,WebSearch`. The loop (W2.7) does the same for its drafter and reviewer.
- **Hostile PDFs:** the reader skips objects nested too deep to be real, stops at a page tree that points back at
  itself, and cuts any decoded stream at 50 MB.
- **Nothing from the firm leaves the laptop:** job folders must be named `F-001`, the golden folder must be outside
  the repo, and the report holds ids and numbers only. Import errors are cut to their kind ("column not found").
  `match.json` per job stays under the run folder on the laptop.

## Scores and the ledger (ADR 0030, P109)

> **13 Dec: the headline changed.** The headline is now the **drawings-only** score from the **pair judge** with
> count once: firm lines tagged drawn (blind to our drafts, 3 votes, a finder recheck, unsure counts as drawn; since
> 15 Dec the classes are drawn, implied, not shown, ADR 0079); the
> full score is second. The node judge (ADR 0056) is a view. Before a full rung, the inventory passes test 1
> (`extract.fillcheck`) and test 2 (`evals.short_circuit`). Coverage and judge v2 below are the older series, kept
> for the ledger's history. Route, cheap tests, rungs and the judge: [the method](method.md).

**Scores are bands, by number only (ADR 0074, Florin 15 Dec).** Per firm line, |ours / firm - 1| on its item group's
count-once totals: within 10%, within 25%, within 50% (cumulative), and the exclusive counts <=10%, 10-25%, 25-50%,
>50%, unit mismatch, not found (an edge falls in the lower band). One function gives them: `judge_flow.bands`, from
the saved matches; `qty_right` keeps `{ref: band}` per group, and within 25% is the old "quantity right". Never a
word label: always the band with numbers ("within 25%: 29/46 = 63%"). Money the same: his counted money within 10,
25, 50% (`money_right.money_within`; within 25% is the old "money right").

**Target (Florin, 15 Dec 2026; ADR 0083): 100% of lines and 100% of money within 10%** (means over the work set).
The ledger prints "100% within 10%". It replaces 85% (ADR 0075) and the 60% target of 12 Dec. Coverage stays a guard.

```mermaid
flowchart LR
    g["item groups<br/>(saved matches, count once)"] --> b["judge_flow.bands"]
    b --> l[("scores.csv: b10 b25 b50 over50<br/>unit_mismatch not_found<br/>qty_le10/25/50 money_le10/25/50")]
    b --> c["qty_compare: McNemar<br/>within 10, 25, 50%"]
```

```mermaid
flowchart LR
    ideal[("ideal set per job<br/>laptop, NRM 1 recalibrated")] --> j["judge v2<br/>same / covers / none<br/>3 votes, remembered"]
    draft["draft v5 take-off"] --> j
    memo[("judge-memo.json<br/>laptop, per job")] <--> j
    j --> row["one row per job<br/>ids and numbers only"]
    row --> ledger[("evals/scores.csv<br/>in git")]
    ledger --> t["python -m evals.ledger<br/>per job, mean across jobs"]
```

| Score | Meaning | Role |
|---|---|---|
| Line bands, money bands (within 10, 25, 50%; ADR 0074) | firm lines of the drawings-only set (ADR 0073: class drawn or implied, `evals/drawn.py`, ADR 0060, ADR 0079) per band of their group total (pair judge, count once); `qty_compare compare`, `ledger add-qty` (column `drawn` = `set`) | the score since 15 Dec ([method](method.md)); no full-set score exists. Old ledger rows on the full set (`drawn` empty or `yes`) are history, shown only with `--history`, labelled old |
| Coverage | ideal lines we price: same + covers in the same NRM 1 group | guard (headline until 12 Dec) |
| Same | ideal lines with a one-to-one line | guard: covers cannot inflate |
| Qty ok | same pairs within tolerance (5% m, m2; 10% m3, t; exact nr, item) | guard |
| Unpaired ours | our lines no ideal line points to | guard: no coverage bought with bulk |
| $ | judge plus draft cost per job | guard |

- Each row records the ideal file hash, judge, tag, draft and review prompt hashes and the commit. A change in any
  of them is a break in the series.
- The judge remembers (ADR 0032): a verdict is kept while what it rested on is unchanged (a match: our line still
  there word for word; a none: our lines in that NRM 1 group unchanged). Other lines get 3 runs, made at once, and
  the majority is saved. A stalled call (timeout, 300 s by default) or a failed one gives no answer and is asked
  again; it is not counted as a vote. Same draft, same score; a draft change is re-judged only where it changed. A plain-code pairing was
  tried first and dropped: it found 15 of 892 pairs (firm lines are short, ours long).
- Means are across jobs, not lines. Work set and holdout are never mixed; the holdout is scored at milestones only.
- **Quantity rows (ADR 0053).** `python -m evals.ledger add-qty --golden IDEAL --weights DIR --runs RUN ... --label
  TEXT [--once]` writes one row per job per draft with `qty_lines`, `qty_right`, `money_right` (within 25%; the target is within 10%, ADR 0075),
  `count_mode` (plain or once) and the hashes of the counting rule and the firm tag rules. No coverage columns; the
  table shows them apart, per mode. Every `judge-flow.json` score records its `count_mode` (judge_flow writes plain,
  `qty_compare rescore` writes the mode it used); every reader of saved groups (`judge_flow.load_flow`) refuses a file
  with no mode, another mode, or, in once mode, other rule hashes than today's.
- A change is kept when mean coverage goes up on the work set and the guards do not get worse.
- Florin sees the ledger without the laptop: a private claude.ai page (Data artifact "Take-off scores") reads a copy of
  `scores.csv`. Claude uploads the new copy after every ledger run. It holds the same ids and numbers as git.
- Ideal sets: the firm's take-off, cleaned by laptop rules (headings, totals, duplicates), then the NRM 1 rule:
  lines NRM 1 counts inside an element's rate (fixings boxes, mortar ingredients, notes) come out, each logged.
  Wording, splits and quantities stay as the firm wrote them.

### Is a change more than noise? (ADR 0033, read with ADR 0036)

`python -m evals.compare --golden IDEAL --a RUN.. --b RUN..` takes judged scorings of the same jobs: one run
folder per draft, two drafts a side for a fair test (ADR 0036). A line is covered on a side only when every draft covers
it, missed only when every draft misses it; flips are left out. A job's noise is the lost plus won between the first two
before drafts; a job is worse only when its loss is significant and larger than that noise. Quantities use the first
draft of each side.

```mermaid
flowchart LR
    a["before: judge-nrm.json<br/>per job"] --> m["McNemar per firm line<br/>lost vs won, exact p"]
    b["after: judge-nrm.json<br/>per job"] --> m
    m --> p["pooled p, sign test over jobs,<br/>jobs significantly worse"]
    p --> v{"better / worse /<br/>no clear change"}
    a & b --> q["quantities: our line vs<br/>sum of firm lines paired to it"]
```

- Keep: pooled p < 0.05 in favour and no job significantly worse; or a named failure fixed and nothing harmed.
- Baselines (ADR 0034, accepted, packs not built yet: P122): each baseline's per-line verdicts packed into git as ids,
  codes, kinds, units, quantities and hashes, no text (`evals/baselines/<label>/<job>.json`), so coverage and
  quantities compare from any clone.
- Noise: between two drafts about 11% of firm lines flip with no real change (2026-12-05, 8 jobs); 9% on
  2026-12-06, when F-002 came out "significantly worse" against itself. So (ADR 0036): two drafts a side, a line
  counts only when both drafts agree, and a job is worse only beyond its own measured noise. Baseline: `notes-v4` and
  `notes-v4-r2`. Repeats in `evals.compare`: built (W1.36, P128 closed).
- Quantities are split-aware: the firm splits one item by room or floor; comparing each part with our one line
  made 27% of area and length pairs look over twice too big; against the sum, 5% do. House v4, work set: areas
  13% within 5%, lengths 16%, counts 57%; all units 57% within 25%.
- Matched work (W1.34, shown beside the rest, not yet the headline): every firm and our line the judge linked
  ("same" or "covers") forms one group; per unit, closeness = smaller sum / larger sum; equal firm quantities in one
  group are layers of one area and count once; items are left out. It answers "on work we both wrote, how close are
  the quantities", which the bucket sums of `evals.totals` cannot: they add unlike lines (doors and hinges in one
  "nr"). 6 work jobs, two drafts a side: house v4 67%, room sizes 67%, draft v6 69% (totals: 41%, 43%, 43%).

### Final sums, in plain code (P116)

`evals/totals.py` sums both take-offs by unit at three levels (job; NRM 1 group; NRM 1 element), plus the element's
size (lines with equal quantities, within 0.5% rounding, in one element are layers of one area and count once; the rest
are added; 5% merged different walls, P119 fix C), and
compares them. No model: firm codes come from the cached tags, ours from the section column. Rows go to `evals/totals.csv`.
A person's split of one item into many lines does not change a sum.

```mermaid
flowchart LR
    tags[("nrm-tags.json<br/>firm codes, cached")] --> s["sum by unit<br/>job, group, element, size"]
    draft["our take-off<br/>section = code"] --> s
    s --> c["per bucket: within tolerance,<br/>within 25%, closeness, extra"]
    c --> led[("evals/totals.csv")]
```

Baseline 2026-12-04, work set: closeness 47% (job), 41% (group), 39% (element), 43% (size); within 25%: 7%, 15%,
16%, 21%. Of the firm's m and m2 elements, about 1 in 4 has nothing of ours under the same code
in the same unit; across all units only 15 of 265 elements (6%) are truly missing, and 46 (17%) are there in
another unit (recount 2026-12-05).
Diagnostic for now, not a headline: we write each layer of a build-up as its own line (7 m2 lines on one wall
element), so our element sums are often 2 to 3 times the firm's; the firm splits by room, so its sums are right
only when added. Layers and splits pull the sum opposite ways; money is the measure that adds both (no price list
yet; parking lot P116).

### Quantities by group (P131)

`evals/qty_groups.py` compares totals, not line pairs. The judge links each firm line to one of ours, so splits on
either side break the pair check (on 6 work jobs, 244 of 688 same pairs had different units and 157 differed over
2x). Here one model call per NRM 1 group sorts both sides' lines into items of work (`prompts/qty_groups.v1.md`:
same scope, same place, layers never added); plain code adds each side per unit and bands the totals with
`score.TOLERANCE`. Groups are kept per job in the run folder (`qty-groups.json`, laptop) and reused while their lines
are unchanged. First run (sm-r1, 6 jobs, 241 items compared): 34% within tolerance, 57% within 25%, median ratio
1.0. Diagnostic, not in the ledger.

A blind referee (scratch script, 11 Dec, experiment E10) measured the 21 biggest gaps from the job's own documents
without seeing either number: the documents back ours 4, the firm's 2, neither 9 (closer to ours 5, to the firm's 4),
and 6 cannot be measured from the documents (heights, foundation depth, tiling extent, door sizes). So the firm's
take-off is not the truth on big gaps; a gap the documents cannot settle is a question, not an error.

### Kinds of firm line (ADR 0048)

`evals/kinds.py` sorts every ideal line into one of four kinds and scores each by its own test: measured (a quantity
in m, m2, m3, t, nr: covered and quantity), package (work priced as one: covered, where "covers" counts), allowance
(provisional sums: reported, not scored) and running the job (scaffolding, fees, management: left out). Rules decide
first; a model (`prompts/line_kind.v1.md`) decides "item", "sum" and blank-unit lines, cached beside the ideal set
(`kind-tags.json`, laptop). Headline: coverage on measured and package lines. The old coverage column stays in the
ledger.

The firm's workbooks (surveyed 11 Dec, experiment E11) come in five layouts: a measuring-tool export (one row per
shape: subject, layer, space, label, measurement, unit), a priced bill by trade, a summary of priced packages, free
calculation sheets (room tables, lengths by widths by depths, pitch factors) and non-measuring sheets (spec index,
door schedule, price checks). Where an ideal set was read from a summary whose packages have calculation sheets
behind them, those measurements were read in as measured lines (golden v2: two work jobs), each checked against the
cell it came from. The data dictionary per job is on the laptop beside the ideal sets.

### Drawing-only view (E51, Florin 13 Dec 2026)

Only what the documents show is drafted; usual items (sockets, carpet, radiators no document shows) are the
estimator's to add at review. So beside the headline the scorer reports coverage on the firm lines a draft could
have found from the documents. The ideal set and the headline do not change.

```mermaid
flowchart LR
    sc["short circuit<br/>firm line -> node -> inventory"] --> t["evals/drawing_tags.py<br/>plain code"]
    ks[("frozen inventory<br/>entry sources")] --> t
    t --> f[("drawing-tags.json<br/>beside the ideal set, laptop")]
    f --> j["judge_nrm summary:<br/>drawing_n, drawing_covered"] --> l[("ledger: drawing_lines,<br/>drawing_covered")] --> m["Drawing-only column<br/>next to Coverage"]
```

- **Drawing** = a counted line (no allowance, running item, option or provisional sum) whose placed node is a
  listed entry of the job's frozen inventory, and that entry has a document source: a drawing sheet (locator or
  type page P..., or schedule rows) or a spec item (S...). The tag says which (`source`).
- **Not** = usual items, `other`, off the list, or the element rule only (`on_list_tc`, the upper bound).
- `python -m evals.drawing_tags --golden IDEAL --build DICT_RUN --keysets ~/bt-extract --jobs F-0xx ...`
  A new inventory version: re-run it, so the tags follow the list.
- **Covered, same unit** (E61): a named line on its exact node whose unit is the node's NRM 1 unit. Lines in
  another unit are counted apart as a known gap.
- **Shown** (E54) = a counted line whose node's NRM group is one the job's sheets must yield, by the sheet-kind map
  (`extract/sheetmap.py`: transcribed sheet kinds and schedule kinds), read from the scan only. `drawing` depends
  on the inventory, so an inventory target on it is met by definition; the inventory target (test 2) is the exact-node
  share on `shown` lines, with all lines beside it. Group level is generous: a group a sheet shows may hold layers
  no sheet names (F-002's finishes).
- **Named** = shown, and the node's own words are printed on a sheet that yields its group, or (P140) on the
  pages of an inventory schedule whose kind shows it (`SCHEDULE_GROUPS`: a finish schedule names finishes, a door
  schedule doors). `sheet_words(pages, texts, ks, rows)`: the inventory gives each schedule's kind, code's rows its
  pages. Before P140 a finish named only on its schedule was shown but never named. Measured 13 Dec on the 6 work
  jobs: F-012 named 61 to 71 and named exact 48 to 50, F-011 named 334 to 335, the rest unchanged; drawing and
  counted exact unchanged on every job, so `drawing-tags.json` and the judge v2 columns do not move.

## The question loop, measured (ADR 0038)

```mermaid
flowchart LR
    house["house.json<br/>questions"] --> e["expert oracle<br/>Claude as estimator,<br/>sheet images"] & f["firm oracle<br/>firm take-off<br/>(ceiling)"]
    e & f --> m["answers into a copy of the house<br/>quantities ANS-…, assumptions"] --> d["draft v5"] --> j["judge v2, compare<br/>against the baseline draft"]
```

`evals/oracle.py` answers the house's questions two ways and writes the answers back as house quantities and
assumptions (expert answers tagged "assumed by simulator"); answered questions leave the list. The draft then
runs as usual. The firm arm reads the firm's take-off, so it is the ceiling, never a product path. From v2 each answered figure names the house figure it corrects ("replaces"); code swaps the value and recomputes the draft lines that use it (`--swap-run`, no model), so an answer cannot be ignored. Answers with no house figure are new work and still need the draft. The grill (`python -m evals.grill SRC DEST --arm firm|expert --job F-0xx --swap-run RUN`) asks one question at a time, top down (the story, the big figures, then the gaps biggest first), each question seeing the answers before it; at the end it lists the changes for the estimator to confirm, and code swaps them in. Firm answers: closeness 70% to 79% (experiment log E8).

The live harness (`python -m evals.live`, [live view](live-view.md)) and the grill read the older route's
`OUT/house.json` and `OUT/draft.json` (whole house, draft v5), so since W1.50 `evals.live` runs
`extract.route --older`; `extract.route` alone now runs the house route to a review file (P173 moves the grill).

## The stage score (W1.72, ADR 0084)

`evals/stage_score.py`: each stage of a run against the drawings-only firm lines (ADR 0073), plain code, no model,
deterministic (the same files give byte-identical output). The ruler for every fix after W1.72
([improvement loop](improvement-loop.md)). It reads, never re-judges; it adds no judge rule.

```mermaid
flowchart LR
    g[("drawings-only set<br/>firm lines: measured, unit not item")] --> i & h & d
    ks[("plain/keyset.json")] --> i["inventory, per firm line<br/>covered | another unit | missing | no code<br/>same element x.y and the item named"]
    hs[("plain/house.json")] --> h["house, per element x.y, firm unit, family<br/>our total vs firm total, ADR 0074 bands<br/>a layer never summed with its whole"]
    jf[("plain/judge-flow.json")] --> d["draft, per firm line<br/>pair judge, count once (money_right.regroup)<br/>--pull: with the code pull (a flag)"]
    i & h & d --> o[("stage-score.json + .md")]
    o --> c["--a RUN --b RUN: every line or row that moved, better or worse"]
```

| Stage | Unit of count | Rule |
|---|---|---|
| Inventory | firm line | covered: a listed entry whose node sits in the line's NRM element (x.y) and whose item the firm text names (`item_named`, W1.79), in the firm unit or an `also` unit; another unit: that item listed, not in that unit; missing: not listed (in doubt: missing); a general node (`general_node`, W1.82: its stem only general, unspecified, not stated, finish, as `floor_finish.unspecified_finish`) covers a line of its own sub-element (x.y.z) in the firm unit when no named entry does ("carpet to bedrooms"), never across sub-elements (roof structure 2.3.1 is no roof covering 2.3.2); no code: the judge's code cache has none. A third level that differs alone (firm 3.3.2, ours 3.3.1) is the same item: the firm's x.y.z is the judge's tag, ours the dictionary's placement, and the judge's pull reads one item across one element's sub-codes |
| House | element row | rows by NRM element (x.y), firm unit and node family (`judge_flow.family`). A firm line joins the one family of ours in its element and unit whose item its text names (`item_named`); a whole and its layer both named: the whole. A line naming none or two wholes, and a whole family no line names, go to the element's rest row `*`; a cell's one general whole family is its rest row (W1.82): unnamed lines group with it, a named family keeps its own row. A layer (`layer_of`: its dictionary `layer` ranks below the cell's best, whole < finish < board, tile, screed < plaster, skim < insulation < paint < extra over; or its stem is a part of another node's stem in the cell) keeps its own row and is never summed with the whole; a layer the ranks do not hold is refused. Plain sums both sides; check figures left out. Ours only in other units of the element: unit mismatch; nothing: not found. Ours with no firm line there: `ours_only`, not scored |
| Draft | firm line | `judge_flow.bands` on the saved pair-judge groups, count once (`money_right.regroup(once=True)`): the headline's bands. `--pull` adds the judge's code pull (ADR 0081); off by default until Florin says which way the ruler is frozen |

The item test (`item_named`, W1.79) is the judge's (`judge_flow.names_item`: item words, `WORD_ALIAS`,
`COMPOSITE_WORDS`; its rules untouched), read on word parts: a compound's head names its item ("brickwork": brick;
tails `work`, `works` only, never "bathroom" or "plasterboard"); `ITEM_ALIAS` (basin: whb, washbasin, handbasin); a
room phrase ("bath room") names no item; a general or unspecified node is also named by its element's own words
("ceilings": `ceiling.unspecified_finish`; W1.82: only a general node, not `roof_cover.insulation_unstated`). W1.82:
a two-letter whole stem names its node ("WC", "W.C.", "WCs": `sanitary.wc_nr`; not "in", "on", "up" inside a stem);
`ITEM_ALIAS` also batten: strip light, fluorescent; wc: toilet; ufh: underfloor heating; paint and decoration: coat;
trim: architrave; railing: iron fencing; installation and distribution: water point; fd30: fire rated, fire door (a
phrase matched on the text, hyphens as spaces; the element still matches: a misspelling or another NRM element stays
a finding, never an alias); word forms: plural "ies" (gullies: gully), "-ing" (trenching: trench, turfing: turf;
never a dictionary item word or `ING_KEEP`: heating, lighting, roofing), an item tail (sandstone: stone; never
padstone, an item of its own); the item word decides: words after a place word (to, at, abutting, over, on, in ...) name a node only when
the words before name no dictionary item of the line's element, or one in the node's own sub-element ("flashing to
glazed roof" names no rooflight and no roof structure; "plasterboard and skim to ceilings" still names the ceiling
finish). Every row of these tables needs a case in `tests/test_tech_golden_w179.py` or `tests/test_tech_golden_w182.py`.

Every stage counts the same firm lines: `judge_flow.base_of` (measured, a quantity, a unit other than item). It refuses
a golden folder that is not an approved drawings-only set (`drawn_set.require`). A stage whose file is missing
(no keyset.json, house.json or judge-flow.json) is `null`, the others are scored.

    python -m evals.stage_score --golden DRAWN_SET --run RUN --job F-007 --job F-012      # RUN/stage-score.json, .md
    python -m evals.stage_score --golden DRAWN_SET --a RUN_A --b RUN_B --job F-007 --job F-012   # stage-compare.*

A fix counts when its stage is up on F-007 and F-012 and no stage is worse on either (ADR 0084 point 3): the compare
gives per job and stage the headline before and after (covered lines; rows or lines within 10%) and the count of
moves better and worse. Tests: `tests/test_stage_score.py` (the tech golden L3 key set, synthetic firm lines and
house; a planted inventory miss, a wrong unit, a house total 30% over; same bytes twice);
`tests/test_tech_golden_w179.py` (the four bugs of the first real stage score, W1.79);
`tests/test_tech_golden_w182.py` (four more from its rerun, W1.82).

## The expected set (W1.86, ADR 0085)

Florin, 15 Dec: stop teaching the scorer to guess. The firm's drawings-only take-off is rewritten ONCE in our terms
(node + building + storey + NRM unit + quantity), checked, approved per job, and frozen. Then plain code scores every
run on that key: no words, no aliases, no pull. For an approved job it supersedes the stage score's word matching
(W1.79, W1.82: `item_named`, `ITEM_ALIAS`, families); that code stays for runs already scored with it.

```mermaid
flowchart LR
    ds[("drawings-only set<br/>(approved, ADR 0073)")] --> r1["rewrite --run 1<br/>expected_rewrite.v3"] & r2["rewrite --run 2"]
    dic[("dictionary nodes,<br/>buildings from keyset.json")] --> r1 & r2
    r1 & r2 --> d{"diff (code)<br/>same node, building, storey,<br/>dimension, part_of, alternative_of?"}
    d -- agreed --> c{"plain checks (code, W1.87)<br/>general vs specific node<br/>2+ firm sub-elements"}
    c -- pass --> m
    c -- why --> v
    d -- disputed --> v["verify<br/>expected_verify.v3<br/>+ pages the line check cited"]
    v --> m["measure, twice (W1.87 rule 7)<br/>expected_measure.v1: a dimension<br/>the line does not print"]
    m --> k["count, twice (W1.99)<br/>expected_count.v1: the kinds<br/>of a line priced per point"]
    k --> s["sum (code): no twin node, alternatives,<br/>parts once, unit check, split per kind,<br/>sum per node + building + storey"]
    s --> e[("EXP/F-0xx/expected.json<br/>expected.md")]
    e --> a{"approve<br/>(Florin, per job)"}
    a --> j["expected_judge (code)<br/>join on the key, ADR 0074 bands"]
    run[("RUN: keyset, house, draft")] --> j
```

| Step | Who | Rule |
|---|---|---|
| rewrite | model, twice, independently (`evals/prompts/expected_rewrite.v3.md`, W1.99; v2 W1.87; batches of 60 lines, `run_task`, at most 2 fixes) | per firm line: `node` (id from the list, building from the job's buildings, storey only for a node measured per storey or room, `all` when the whole building or none said; `dimension` only as printed in the line's text, one string or two dimensions; `part_of` a line of the same item differing only by supply / fix / install / labour / material; `alternative_of` a line priced as an option for the same work; both refs must be firm lines of the job) or `no_node` with a reason. The line carries the judge's NRM 1 `code` when the set has one. v2 rules: a node takes a line only when the line's item IS its item; position words decide (below DPC, internal, wet room, ceiling); the most specific node whose words fit. v3 rules (W1.99, ADR 0088): the node rows carry the dictionary's marks; a placement on a twin node (`twin_of`) is an error naming the kept node, fixed by the model; a line priced per point that names no kind goes on its point node (`split_kinds`). The prompt names the run, so no answer cache is shared |
| diff | code (`--golden`: the lines and their codes, for the checks) | agreed: both runs give the same outcome, node, building, storey, dimension, part_of, alternative_of (two `no_node` agree); else disputed, both answers kept. Then two plain checks on the agreed lines (W1.87, ADR 0086) move lines to disputed with `why` and `with`: `general_vs_specific` (lines sharing item words, 2 or all of the shorter's, on a general and a specific node of one family) and `mixed_sub_elements` (one node fed by lines of 2+ firm sub-elements x.y.z). `counts.by_check` says how many. Every step that reads the firm lines refuses a set with no `nrm-tags.json`, or a line with no code in it: the check never switches off silently |
| verify | model (`expected_verify.v3.md`, batches of 10; the nodes of the disputed elements plus each twin's kept node; the lines of one check's cluster in one batch where they fit) | per disputed line: `run1`, `run2` or `other` (a placement, checked as a rewrite's), with `page` (one of the pages given: the line check's page, find and searched pages, up to 4 per line, scan transcripts) and `saw`. `firm_vs_drawing` (value, unit, page, saw): a flag for Florin; the firm quantity is kept. The prompt shows each line's `why` and `with` |
| measure | model, twice, independently (`expected_measure.v1.md`, `--run 1`, `--run 2`, batches of 10; ADR 0086 rule 7, Florin 15 Dec) | the lines whose final placement is in another unit than the node, that one dimension (m3-m2, m2-m) or two (m3-m) would convert, and whose text prints none (`to_measure`): `values` in metres with `page` (one of the pages given: the line check's, plus the section, elevation and detail pages of the page index, at most 6) and `saw`, or `none` with `saw`. Never a usual size, never worked back from the firm quantity |
| count | model, twice, independently (`expected_count.v1.md`, `--run 1`, `--run 2`, batches of 6; W1.99, ADR 0088) | the lines whose final placement is a point node (`split_kinds`) in the node's own unit (`to_count`): per kind the drawings show, a whole `count`, `pages` (page + count, adding up; pages given only) and `saw`; a kind not drawn left out; `none` when no kind of the family is drawn. Pages: the line check's (its page, find, searched; a comma list read as a list), then the pages the scan counted symbols on, with their legend, per-room and total counts appended, at most 6 |
| sum | code | alternatives first: of two lines joined by `alternative_of`, the first in take-off order is kept, the other not scored (`alternative`, `of`) and flagged. Then parts: lines joined by `part_of`, or of one placement whose words differ only by supply / fix / fit / install / labour / material, are one item: the first line's quantity once, the others in its `from`; a later part with another quantity: `split_differs`, flagged, not added. Node unit = firm unit: the quantity. Else only dimensions printed in the line's own text convert: one (m3 and m2 by a thickness, m2 and m by a height or width; `150mm`, `2.4 m`) or two (m3 and m by width x depth: `600 x 225mm` or `["600mm", "225mm"]`), else the two measuring runs: factors within 5% convert by their mean (`measured`, page and values in the table); further apart or one run none: `measured_differs`, not scored until Florin picks; both none: `unit_differs`, flagged `not_on_drawings`. A unit no dimension converts (nr and m2): `unit_differs`, not measured. The sum refuses without both measuring runs or with runs made for other lines. No quantity: `no_quantity`. Per node + building + storey: one expected line, `from` its firm refs, `agreed` or `verified`, flags. `review` lists the alternatives and split quantities for Florin. W1.99 (ADR 0088): the sum refuses a line on a twin node, and refuses to run without both counting runs or with runs made for other lines. Per line priced per point (`counted`): each kind's two counts within 5%, else `count_differs` (a kind one run saw and the other did not also differs), not scored; the kinds' sum (means) within 10% of the firm total: `split`, one expected line per kind (quantity: the count; `split_from` the firm ref; `from` `ref:kind`, so each kind is scored as its own line); further: `split_differs`, not scored, for Florin; no kind drawn: the line stays on its point node. A split is skipped, the line kept on its point node and flagged, when another firm line sits on one of its kinds in the building (`kept_kind_also_priced`) or the line has parts (`kept_parts`) |
| approve | Florin | reads `expected.md` (with its section "alternatives, split quantities"); `approve` records who, when, and the file's hash in `EXP/expected-set.json`. `require` refuses an unapproved job, an `expected.json` changed since, and a drawings-only take-off changed since the build |
| judge | code (`evals/expected_judge.py`) | per (node, building): when either side has it at building level (no storey, or `all`), both sides summed into one row `all`; else a row per storey. Inventory: found (a listed entry with the node, holding the building and storey, or naming none) or not found. House and draft: our total in the expected unit against the expected total, ADR 0074 bands; ours only in other units: unit mismatch; none: not found; ours with no expected line: ours only. Each firm ref takes its row's band. The run's buildings must be the expected set's, else refused |

The expected set lives outside the repo (firm text, rule 1), in its own folder beside the drawings-only set. The model
calls run in a Claude session through `claude -p` (rule 5).

    python -m evals.expected_set rewrite --golden DRAWN --keyset RUN/F-007/plain/keyset.json --out EXP --job F-007 --run 1
    python -m evals.expected_set rewrite --golden DRAWN --keyset RUN/F-007/plain/keyset.json --out EXP --job F-007 --run 2
    python -m evals.expected_set diff    --golden DRAWN --out EXP --job F-007
    python -m evals.expected_set verify  --golden DRAWN --extract EXTRACT_ROOT --out EXP --job F-007
    python -m evals.expected_set measure --golden DRAWN --extract EXTRACT_ROOT --out EXP --job F-007 --run 1
    python -m evals.expected_set measure --golden DRAWN --extract EXTRACT_ROOT --out EXP --job F-007 --run 2
    python -m evals.expected_set count   --golden DRAWN --extract EXTRACT_ROOT --out EXP --job F-007 --run 1
    python -m evals.expected_set count   --golden DRAWN --extract EXTRACT_ROOT --out EXP --job F-007 --run 2
    python -m evals.expected_set sum     --golden DRAWN --out EXP --job F-007      # expected.json, expected.md
    python -m evals.expected_set approve --out EXP --job F-007 --by "Florin 16 Dec"
    python -m evals.expected_judge --golden DRAWN --expected EXP --run RUN --job F-007   # RUN/expected-score.json, .md

Tests: `tests/test_tech_golden_w186.py` (split carpet lines summed, a strip light, a slab converted by its printed
thickness and one not, two runs differing on one line, a verifier answer with a page and a firm_vs_drawing flag, the
approval guard, the judge's bands and its building-level join); `tests/test_tech_golden_w187.py` (W1.87, ADR 0086,
T-EX02: supply and install lines once, words-only parts, split_differs, alternatives either way marked, the general
vs specific and sub-element checks, the verifier's cluster, m3 to m by two printed dimensions and not by one; rule 7
on T-EX03: a foundation wall in m2 converted by the height measured twice, within 5% and apart, none found, the
sum's refusals); `tests/test_tech_golden_w199.py` (W1.99, ADR 0088, T-EX04: lighting points 10 with 6 pendants and
4 downlights drawn split into 6 and 4; a sum of 7 flagged split_differs; within 10%; two runs apart; no kind drawn;
a kind already priced; the counter's checks; a twin refused in the answer and in the sum; the marks in v3 prompts
only).
Prompt bench: `evals/bench_expected.py`, synthetic jobs T-EX01, T-EX02 and T-EX04 (rewriter), T-EX03 (measure) and T-EX04 (count), live records (opus) replayed in
`tests/test_prompt_bench_expected.py`, no live call in CI.

## Commands

```
python -m evals.run --golden ~/golden --dry-run      # score the review.v1.json already in each job folder
                                                     # runs go to ~/bt-eval-runs/<time> unless --out says
python -m evals.run --golden ~/golden                # loop and single pass on each job, then score both
python -m evals.run --golden ~/golden --single-pass  # single pass only
python -m evals.run --golden ~/golden --single-pass --plain   # single and the plain prompt, side by side
python -m evals.run --golden ~/golden --plain        # loop, single and plain
python -m evals.run --golden ~/golden --external eddie   # also score F-nnn/external/eddie/
python -m evals.run --golden ~/golden --holdout      # the holdout set (tester and runner only)
python -m evals.run --golden ~/golden --single-pass --job F-007   # one job of the set (smoke test)
python -m evals.judge_nrm --golden IDEAL --runs RUN [RUN ...] --label TEXT   # judge v2, remembered verdicts, 3 votes per new line
python -m evals.ledger [--label TEXT] [--set work|holdout]     # the score table
python -m evals.compare --golden IDEAL --a RUN [RUN ...] --b RUN [RUN ...]   # McNemar, split-aware quantities
python -m evals.stage_score --golden DRAWN_SET --run RUN --job F-0xx   # stage score: inventory, house, draft (W1.72)
python -m evals.expected_judge --golden DRAWN --expected EXP --run RUN --job F-0xx   # plain judge on the expected set (W1.86)
python -m evals.oracle SRC DEST --arm expert|firm --job F-0xx [--golden IDEAL]   # answer the house questions (ADR 0038)
```

The golden folder: `columns.json` at the top (see `evals/importer.py`), and one folder per job with its PDFs (or a
`drawings/` folder), `takeoff.csv` or `takeoff.xlsx`, and optionally its own `columns.json`. A column map can
read several sheets (`parts`), take a column by letter (`"@D"`, for a column with no header) and read a sheet with
no header row (`"header_row": 0`). The golden list
(`golden.vN.json`, from `tools/golden_build.py`) may name jobs to leave out.

Shortcuts: parking lot P53 to P58; the loop's, P66 to P69. Not yet: the judge, McNemar, baselines (ADR 0007 item 13).

## Judge v3: a fixed workflow, and sorting what it misses (E12)

```mermaid
flowchart LR
    firm["firm lines<br/>+ NRM 1 code + kind"] --> pieces["packages into pieces<br/>(firm words only, frozen)"]
    pieces --> own["match in own NRM 1 group<br/>3 votes"] --> any["not found: match in<br/>whole take-off"] --> score["score per kind<br/>packages = share of pieces"]
    any --> sort["sort each miss:<br/>we have it / drawn, missed /<br/>not on drawings / firm's extra"]
```

`python -m evals.judge_flow` runs the judge as plain code holding the order; each model step answers small
questions and is saved (pieces beside the ideal set, verdicts remembered while the shortlist is unchanged). A piece
not found in its own NRM 1 group is looked for in the whole take-off: two estimators often file one thing under
different groups (padstones under walls or under frame). `python -m evals.miss_buckets` sorts what is still missed,
with evidence picked by plain code from the drawing readings (lines sharing the piece's words), so each bucket gets
its own fix: the judge, a method rule grounded in NRM (ADR 0049), a question for the customer, or nothing.
"Not on drawings" means not found by that word search: an upper bound.

`python -m evals.drawn_check` checks that upper bound before anything leaves the score (E13): the model picks up to
4 pages from the job's page list, reads them in full and answers shown, implied or not shown, implied when in doubt.
Only "not shown" leaves the score. The customer's take-offs are end-of-job versions, so work from outside the
drawings is not our miss; work the drawings show or imply is.

**Votes side by side (W1.34).**

```mermaid
flowchart LR
    m["memo: piece + shortlist hash"] -- "remembered" --> res["piece answer"]
    m -- "new" --> ch["chunks of 40 pieces<br/>per NRM 1 group"] --> fan["every (chunk, vote) one call<br/>WORKERS = 4 at once,<br/>inside the run's call limit"]
    fan --> v["votes back in vote order<br/>majority per piece"] --> res
    v --> m
```

Same answers, same judge-flow.json. No answer cache: the 3 votes are the same prompt on purpose.

**Headline: quantity right (E14).** "Found" is mostly generic: judged against another house's draft it still
scores 51 to 86%. The headline is the share of the firm's measured lines (not "item") whose item group, from step 8,
totals within 25% of the firm's. "Found and measured" counts only matches on our lines with a quantity, not on a
provisional sum. Every judge change is checked with the wrong-job test: a golden judged against another job's draft
must score far lower than against its own.

**One firm line, several of ours (E23).** The judge names ONE of our lines per piece, so an item we write per floor
or area joins its group with one line. `part_match.v2.md` lets a piece name every line of ours that makes the
same item; a further line counts when most votes name it, is remembered with the piece, and is saved as "more" in
judge-flow.json (`python -m evals.judge_flow ... --match-prompt part_match.v2.md`). Tested on F-009 only (2 right
drafts, the wrong-job draft): no clear change, and about half the further lines were not the same item (inner leaf
added to a wall measured once, membrane added to a slab). v1 stays the default.

**Counting rule (E25).** `python -m evals.qty_compare rescore --once` totals both sides of an item group by one
rule (`judge_flow.side_total`): a wall once, not per leaf (inner-leaf lines and outer-leaf lines each summed, the
larger is the wall), and an area once across its layers (m2 lines within 0.5% of each other count once). Rescored
on the saved judge matches, 6 work jobs: right drafts 446 -> 454 lines, wrong-job draft 81 -> 85; McNemar per
cluster no clear change. Off by default. Weak spot: two rooms or walls of the same size also count once.

**Groups mended by key, and a keyed view (E38).** The judge groups lines by words; it never sees the key, so a
keyed firm line can land in a group with none of our lines of its faces and storey. `qty_compare rescore --once
--bykey` (count mode `once-key`) mends that in code after the match: such a firm line moves to the group holding our
line of its faces, storey and unit (`judge_flow.key_regroup`). Beside the judge groups, `python -m evals.key_view
--golden IDEAL --runs RUN ...` compares both sides by key alone, faces x storey (`count_once.query`), and with
`--as-job F-0xx` scores keyed drafts against another job's firm lines: the keyed wrong-job control.
Result (E38): mending by key **loses** (F-011 v7 drafts 21 lines, p < 0.001; with our lines keyed by the firm's
word rules, right sm drafts on F-011 lose 33 and gain 10 while the wrong swap draft gains 19): moving part of a
judge group strands the lines left behind and pools the moved ones with other layers. So `--bykey` stays off and
is not recommended. The keyed view separates the right house from the wrong one (F-011 v7: 10 of 28 cells, 67
keyed firm lines in both drafts; F-007 drafts as F-011: 4 of 28, 38 lines; McNemar 53 vs 24, p 0.001) but the
wrong house still lands 31% of keyed lines, so it is a check beside the judge groups, not a score.

**Storey lines joined (E41).** Draft v10 (map v6) writes a measured line over several storeys as a total row (no
quantity, not scored) and one line per storey. The judge may pair a firm line for the whole building with our GF
line only and leave FF and SF unpaired. `--join` (on `qty_compare rescore`, `money_right`, `ledger add-qty`; count
mode `plain+join` or `once+join`) mends that in code after the match: our lines that are storeys of one total
(`judge_flow.storey_stem`: same words before the storey, same measures without the storey, layer, unit and NRM 1
code) and in no group join the group that holds a sibling. A sibling the judge grouped on its own stays; firm lines
never move (unlike E38). Older drafts have no such lines: 0 joins on 16 run-jobs.
E75 widens the siblings and narrows where they go. Siblings: draft v13 lines whose id `k:<entry>/<building>/<storey>/<part>`
matches without the storey; un-keyed lines (the old route) whose NRM 1 code, unit, layer and words match once storey
words (ground / first / second floor, GF / FF / SF / TF, level n; not finish codes such as FF-07) are removed. Groups:
only a group whose firm lines have no known storey (area tags) takes a sibling. Rung 3 (F-008, F-012): v13 joins 7 and
4 per draft, lost 1 won 5 (p 0.22); the old route names storeys on 36-45 lines per draft but has no two lines of the
same words, so 0 joins. Reported as a view ("with storey join") beside the headline, which stays on the plain match.

**Code pull (ADR 0081, W1.61, proposed; replaces ADR 0076's sub-code rule, W1.54).** `--pull` (on `qty_compare
rescore`, `money_right`, `ledger add-qty`, `scorecard`; count mode `+pull`) mends in code after the match and the
storey join (`judge_flow.code_pull`): (1) a line of ours the judge left in no group joins the one group holding a line
of ours of its item family (`judge_flow.family`: node stem or `FAMILY_ALIAS`) in the same NRM 1 element and a firm
line in its unit; (2) a firm group with no line of ours takes the one line of ours in no group of its sub-code and
unit whose node sits in the firm lines' NRM 1 element in the dictionary (`judge_flow.pairs_item`, `node_element`;
W1.63: code and unit alone paired our DPC, `ext_wall.dpc_m` written under 1.1.1, to the firm strip foundation;
T-L1-11; W1.65: element alone paired it again on `fnd.dpc_m`, 1.1.1, so a firm line's text must also name the
node's item, `judge_flow.names_item`, a plain word match on the node's stem and family words, `WORD_ALIAS`;
T-L1-12; W1.66: a composite node, a build-up or a system, is also named by its parts, `COMPOSITE_WORDS` keyed by
node: F-002 lost its floor build-up to W1.65, the firm text listing the layers only; T-L1-13). Two groups or two candidates: nothing moves. Logged in `judge-flow.json` `code_pulls` (`pulled`, `paired`,
`left_out`); the score holds `code_pulls` and `code_pairs`. Pair judge only. Why not by sub-code: on F-007 ADR 0076's
rule pulled radiators, thermostats and a programmer into the towel rail group (within 10% 20 -> 19 of 46). It can
still lift the wrong-job control (T-L1-09: one family split), so it stays off the headline until the control, run with
`--pull` on both sides (`scorecard --wrong ... --pull`), stays under its bar.

```mermaid
flowchart LR
    m["judge's match<br/>firm whole building = our GF"] --> j["storey_join<br/>+ our FF, SF (unpaired)"] --> q["qty_right<br/>sum of storeys vs firm"]
```

**McNemar per band (`evals.qty_compare compare`, E36; per band ADR 0074: within 10, 25 and 50%, all bands and the
exclusive counts per draft printed; the verdict is on within 10%, the target band, ADR 0075; 25% and 50% printed beside it).** Two drafts a side; a unit is right on a side only
when every draft has it right (ADR 0036). Unit: `--by cluster` (default; firm lines sharing a group in any draft are
one unit) or `--by line` (each counted firm line). Each job's noise is side A's first two drafts against each other;
a job is significantly worse only when it loses more than it wins, p < 0.05 and lost > noise. `--weights DIR` adds
the same McNemar on the firm's priced lines and the money share lost and won (money right's weights, laptop only).

**Counting once, by key (ADR 0052, E33).** One rule serves all three scorers (`evals/count_once.py`:
`judge_flow.side_total`, `compare.group_closeness`, the `size` level of `evals.totals`), **only behind the `once`
flag, off by default** (`--once` on `evals.qty_compare`, `evals.compare`, `evals.totals`, and on the two money views
`evals.money_right` and `evals.scorecard`, which then rebuild the item groups from the saved matches by the same rule
(`money_right.regroup`), so money right and quantity right use one rule). Without it every scorer
keeps its old rule (plain sums; equal firm quantities once in a matched group; equal quantities once at size level)
and firm lines get no area tags, so no existing score changes. The flag turns on all of it together: `count_once`
on both sides and `tag_firm` on the firm's lines. Evidence: E33, E34.

```mermaid
flowchart TB
    ours[("our line<br/>cells + layer<br/>(takeoff.csv)")] --> cell
    firm[("firm line<br/>area-tags.json<br/>faces, storey, layer")] --> cell
    cell["cell: faces, storey,<br/>coat, source, value"] --> coat["per storey and coat:<br/>distinct sources add"]
    coat --> st["storey = largest coat"]
    st --> tot["total = storeys added<br/>(or our whole-building line,<br/>if larger; a firm line of<br/>unknown storey adds, E34)"]
    plain["line with no key"] --> e25["E25: m2 within 0.5% once,<br/>a wall once not per leaf"]
```

- A coat on our side is the map's split (use or finish_code): a paint or extra-over line over a cell is that cell
  again. On the firm's side each covering layer (board, skim, plaster, screed, insulation, whole, extra_over) is a
  coat, and paint, tile and finish are one coat together, since the firm splits them by room.
- `query(rows, job=, faces=, storey=, layer=, unit=)` gives the same numbers by fixed keys: per storey (and per
  room where every line names one), then the total, with every line and cell it came from.
- Firm tags: `python -m evals.area_tags --golden IDEAL` (laptop only; writes `area-tags.json` and a log beside the
  ideal set; refuses the holdout). Rules in the module docstring: faces from the NRM 1 code and unit, storey the
  last one named in the heading path (a span "A to B" is A; GF/FF + number is a finish code, E37), layer from fixed
  words. Changed tags are logged beside the ideal set (`area-tags.changes.txt`) for Florin. Equal firm lines of one
  faces, storey and layer under different headings count once (`count_once.repeats`, E37).
- Result (E33, saved matches, no model): with firm tags the right drafts gain on F-011 ceilings, but the wrong-job
  draft gains more lines (55 to 91), through judge groups that pool a storey's walls against one line. By key
  (faces x storey, no judge groups) the right house is within 25% on 8 of 27 cells, the wrong house on 2 to 3.
  `once` stays off by default.
- Why the wrong draft gained (E34, plain code): the firm's lines with no storey were read as the whole building, so
  in a pooled wall group one wrong-house line was compared with the largest of them, not their sum. A firm line of
  unknown storey is now a part that adds (`count_once.UNKNOWN`). Wrong draft on F-011 back to 63 (plain 55); right
  drafts 140 / 168 / 139 / 153 (plain 130 / 137 / 119 / 111), ceilings kept. Over 6 jobs and 5 wrong-job controls:
  right won 50 lines, lost 5 (p < 0.001); wrong 29 / 25 (p 0.68).
- The true score (E35, flag on vs off, 6 work jobs, sm-r1/r2-g3): quantity right 30.1% -> 31.5%, money right
  26.8% -> 28.5%; wrong drafts move only on F-011, where the gap to the right draft grows. Removing the firm's
  unknown-storey tags changes no score. The judge's matching never sees the key: groups are made by meaning. On the
  keyed drafts, 57-60 of F-011's 152 grouped keyed firm lines and 8 of F-007's 16 sit in a group with no line of ours
  of the same faces and storey.

**A second unit, only when sourced (`evals/alt_units.py`).** One thing is often measured in two units that NRM 1
allows either way: windows counted or by area, a foundation by length or by volume. When the draft and house that
made a take-off sit beside it in the run folder (`draft.json`, `house.json`), each of our lines may get a second
quantity from its own numbers: a count times the size printed in its words gives nr; a count and one printed size
gives m2; a layer written as house quantities of one unit times literal factors gives that base unit. The group uses
it only in a unit none of our lines in the group has natively, so it never changes a "wrong amount". No steel weight
from a count (no length on the line). Measured 11 Dec on the 6 work jobs: of 340 different-unit misses in two drafts,
36 convert, 22 become right; 140 are lines we did not measure (item, provisional sum), 34 steel weights, 130 a
different thing linked or data not on the line. Right 31.5% -> 33.1%, wrong-job 11.4% -> 11.7%.

**Second view: money right (W1.34, Florin 11 Dec).** Quantity right counts every line the same, but 25% off on the
roof moves the price far more than 25% off on paint. `python -m evals.money_right` weights each counted firm line by
its share of the firm's own priced total and reports: money right (share of the counted money in quantity-right
lines), the same money by cause (right, wrong amount, different unit, not found), the share of his money that
quantity right does not count (item, package, allowance lines) and the costliest misses as NRM code, unit and share.
Plain code from the saved `qty_groups`; no model. The weights (shares only) are built on the laptop from the firm's
workbook line totals and stay outside git; no price or rate enters the repo. Never the headline: one firm's rates,
provisional sums and prelims can mislead, and a cheap line still counts in quantity right. Jobs whose workbook
holds quantities only (F-007, F-008) show none.

**Beside the headline: right on the gross (ADR 0050, Florin 12 Dec).** External walls (2.5) and wall finishes (3.1)
are drafted net of openings, the gross and each opening in the line's working; the firm measures some jobs gross
(E30). `python -m evals.gross_view --golden IDEAL --runs RUN ...` reuses the judge's saved matches, puts our gross
(from `plain/gross.json`) in place of the net on those lines only, and scores quantity right again: plain code, no
model, written to `plain/gross-view.json`. It is reported beside the headline and never folded into it: the
headline counts only the line's main figure.

`python -m evals.money_weights` tries the index idea (E19): active share (1/2 x sum of |our money share - his| per
NRM element and unit, at his rates), level (our priced total / his) and a risk-weighted check-first list for live
jobs (our quantity x a rate pooled from the other jobs x the miss rate there, capped). On the four priced jobs it is
noise for now: active share tells a wrong-job draft apart on one job of four, and the list is led by accessories
(ties, hinges) because one rate per code and unit gives them the element's rate. Kept as an experiment, not a score.
Round 2 (E20) prices each of our lines from the firm's most similar lines (shared words, same NRM group and unit;
else the group median), gives provisional sums no weight and caps at 5%: still noise. Accessories borrow the
group median, layers of one wall each take a full wall rate, and 40-60% of our lines find no rate.

**NRM scorecard (E20, v2 E21).** `python -m evals.scorecard`: one fixed, generic master list of questions, one per
NRM 1 sub-element (63: roof structure, roof coverings, rooflights, external walls above ground, windows, external
doors, power, lighting ...), our own short names and the NRM codes only. A job asks only the sub-elements it has:
for now, those where the firm's take-off has a counted line (measured, with a unit); absent is "-", never 0. Later
the drawings should decide which questions a job asks, so that lines only we have are judged too. Each question is
answered on quantity (qty right, size closeness) and money (his share of the money, money right; the firm's own
money only). The job score is the mean qty right over its questions, weighted by his money share where the job is
priced (F-002, F-009, F-011, F-012) and equally elsewhere. Pooled per question, the right drafts sit beside the
wrong-job drafts; a question is flagged not informative when the wrong job scores within 5 points of the right
drafts ("wrong job as good") or both are 0 ("both 0": we never get it right, so it cannot tell). v1 (E20) had 21
groups and a cost closeness from borrowed rates, dropped in v2. `--tol` rebuilds quantity right at another
tolerance from the saved groups (E22: tighter does not separate better). A wrong-job contrast is only as good as the
pairing: look-alike buildings (the F-011 and F-012 swap) fit each other nearly as well as their own drafts.
The standing control (E27) judges each golden against the drafts of all 5 other jobs: the scorecard shows the
right drafts beside the wrong mean and the best wrong draft per job (`--wrong` takes every wrong run), and a
headline check (does every right draft beat every wrong one). The best of five small samples runs high, so read a
question with few lines on the wrong mean.
Since E28 the flag is on the wrong mean, and the best wrong draft per job is checked only where the question has
at least 20 of his lines in that job (below that, one line moves the score more than the 5-point margin).

## The node judge (ADR 0056)

```mermaid
flowchart LR
    firm["firm lines"] --> place["model places each line<br/>on a dictionary node or other<br/>3 votes, memo"]
    ours["our lines: node column (v12)<br/>or placed the same way"] --> grp
    place --> grp["code: node groups"] --> sc["code: quantity right, money right, count-once"]
```

`python -m evals.judge_node --golden IDEAL --runs RUN [RUN ...]` (count-once by default, `--plain` for plain,
`--no-memo` to measure judge noise) writes `judge-flow.json` with `judge_mode: node` into a copy of the run (it
never writes over the pair judge's file). Every firm placement is logged in `node-tags.json` beside the ideal set.
`qty_compare rescore` and `money_right` rebuild node groups from the saved placements, with no model. McNemar
refuses to compare a node-judged side with a pair-judged one; `miss_buckets` and `drawn_check` refuse node files.


## Line check bench (W1.57, ADR 0079)

A prompt for the line check (`evals/prompts/drawn_tag.vN.md`) is scored on synthetic firm lines with a known class
before it tags a real job. No firm data: `evals/bench/drawn_bench.v1.json` holds 34 lines on two synthetic jobs:
T-L2 (the tech golden scan, `tests/tech_golden/l2/T-L2/transcripts`) and T-B1 (a rear extension written in the
bench: plan with a new opening, a section with a bedroom over the kitchen and no first floor plan, an elevation, a
site plan with an existing garage, a general notes sheet, three spec items).

```mermaid
flowchart LR
    b[("drawn_bench.v1.json<br/>line + expected class")] --> r["evals.drawn_bench<br/>tagger's own render, 4 lines a call"]
    p["drawn_tag.vN.md"] --> r
    r -- "--live" --> m["claude -p (opus)"] --> rec[("--record: answers by prompt sha256")]
    r -- "--replay" --> rec
    r --> t["confusion table, every miss,<br/>pass: no not-shown kept, at most 1 implied removed, no drawn removed"]
```

    python -m evals.drawn_bench --prompt evals/prompts/drawn_tag.v2.md --live --record tests/fixtures/drawn-bench/v2.json
    python -m evals.drawn_bench --prompt evals/prompts/drawn_tag.v2.md --replay tests/fixtures/drawn-bench/v2.json

`tests/test_drawn_bench.py` replays the recorded answers (no model). Live, 15 Dec, opus, 1 vote, 34 lines:

drawn_tag.v1 (fails: removes implied lines)

| Expected \ got | drawn | implied | not_shown | right |
|---|---|---|---|---|
| drawn | 14 | 0 | 0 | 14/14 |
| implied | 0 | 8 | 3 | 8/11 |
| not_shown | 0 | 0 | 9 | 9/9 |

Misses: T-B1 B11 kitchen plaster skim, B12 skirting, T-L2 L11 bedroom 2 carpet: all not_shown. An earlier v1 run on
the first 32 lines removed 5 implied lines (also the upstairs bedroom's walls and carpet, and the kitchen floor).

drawn_tag.v2 (passes)

| Expected \ got | drawn | implied | not_shown | right |
|---|---|---|---|---|
| drawn | 13 | 1 | 0 | 13/14 |
| implied | 0 | 11 | 0 | 11/11 |
| not_shown | 0 | 0 | 9 | 9/9 |

Kept or removed right 34/34. The one miss (B06, taking down the wall for the opening: drawn, said implied) keeps the
line. Two bench labels were mended after the first run, before v2 was judged on them: L09 (bedroom 1 ceiling) is on
the T-L2 finish schedule, so drawn; B06's plan says "opening formed in the existing rear wall", so drawn.
