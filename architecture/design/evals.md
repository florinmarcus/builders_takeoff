# Evals: the runner and scorer (W1.16)

Built to [ADR 0017](../../decisions/0017-evals-run-on-florins-laptop.md) (proposed) on top of
[ADR 0007](../../decisions/0007-evals-outer-loop.md), and runs the drafter and reviewer loop of
[ADR 0018](../../decisions/0018-drafter-reviewer-loop.md). Plain code, standard library only. It runs on Florin's
laptop, against a golden folder that never comes into the repo.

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
    end
    rep -->|"numbers only"| git[("git")]
```

## Contestants

```mermaid
flowchart LR
    job[("F-001<br/>drawings + firm take-off")] --> L["loop<br/>takeoff.loop JOB<br/>up to 3 rounds"]
    job --> S["single<br/>takeoff.loop JOB --single-pass<br/>drafter + checks, no reviewer"]
    job --> E["external NAME<br/>F-001/external/NAME/<br/>review.v1.json or spreadsheet"]
    L & S & E --> sc["same scoring<br/>against the firm take-off"]
    sc --> T["one table per contestant"]
    sc --> P["loop against single:<br/>jobs better, worse, same"]
```

- **loop** and **single** run by default; `--single-pass` runs single only. The loop command is agreed with the
  take-off builder: `python -m takeoff.loop JOB_DIR [--single-pass] [--max-budget-usd N]`, writing
  `review.v1.json` and `loop.log.json` in JOB_DIR (`--loop-cmd` to change it). From the log the runner keeps only
  numbers: rounds, verdict, cost, seconds. The loop itself: [takeoff-loop.md](takeoff-loop.md) (W2.7).
- **External** (`--external NAME`, for example another firm's agent): a `review.v1.json` is scored in full; a
  spreadsheet goes through the column map and is scored on its lines only (coverage, quantity, missed, added).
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
  The single-pass call runs with `--strict-mcp-config` (no connectors, such as the laptop's Gmail and Drive) and
  `--disallowedTools WebFetch,WebSearch`. The loop (W2.7) does the same for its drafter and reviewer.
- **Hostile PDFs:** the reader skips objects nested too deep to be real, stops at a page tree that points back at
  itself, and cuts any decoded stream at 50 MB.
- **Nothing from the firm leaves the laptop:** job folders must be named `F-001`, the golden folder must be outside
  the repo, and the report holds ids and numbers only. Import errors are cut to their kind ("column not found").
  `match.json` per job stays under the run folder on the laptop.

## Commands

```
python -m evals.run --golden ~/golden --dry-run      # score the review.v1.json already in each job folder
                                                     # runs go to ~/bt-eval-runs/<time> unless --out says
python -m evals.run --golden ~/golden                # loop and single pass on each job, then score both
python -m evals.run --golden ~/golden --single-pass  # single pass only
python -m evals.run --golden ~/golden --external eddie   # also score F-nnn/external/eddie/
python -m evals.run --golden ~/golden --holdout      # the holdout set (tester and runner only)
python -m evals.run --golden ~/golden --single-pass --job F-007   # one job of the set (smoke test)
```

The golden folder: `columns.json` at the top (see `evals/importer.py`), and one folder per job with its PDFs (or a
`drawings/` folder), `takeoff.csv` or `takeoff.xlsx`, and optionally its own `columns.json`. A column map can
read several sheets (`parts`), take a column by letter (`"@D"`, for a column with no header) and read a sheet with
no header row (`"header_row": 0`). The golden list
(`golden.vN.json`, from `tools/golden_build.py`) may name jobs to leave out.

Shortcuts: parking lot P53 to P58; the loop's, P62 to P65. Not yet: the judge, McNemar, baselines (ADR 0007 item 13).
