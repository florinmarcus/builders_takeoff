# Demo pack: one page for the customer demo (P79)

> Where am I: [map](../README.md) → plugin side → **this page**.

The firm already runs one plain prompt on a PDF and likes it. This page shows what ours adds, in about 5 minutes.
Code: `tools/demo_pack.py`. Tests: `tests/test_demo_pack.py`, on made-up fixtures in `tests/fixtures/demo-pack/`.
Plain code, standard library only (ADR 0006). It reads files and writes one HTML file. No model.

```mermaid
flowchart LR
    rv[("review.v1.json<br/>our draft")] --> dp["python -m tools.demo_pack"]
    lg[("loop.log.json<br/>reviewer rounds, cost<br/>(optional)")] --> dp
    csv[("takeoff.csv<br/>plain prompt<br/>(optional)")] --> dp
    rep[("report.json<br/>evals/run.py<br/>(optional)")] --> dp
    dp --> page[("FILE.html<br/>one file, inline CSS,<br/>no scripts, no links")]
```

## The command

```
python -m tools.demo_pack JOB_RUN_DIR [--plain-csv FILE] [--report report.json] [--job ID] --out FILE.html
```

JOB_RUN_DIR holds `review.v1.json` and, if the loop ran, `loop.log.json`. The plain prompt's CSV has the columns
section, description, quantity, unit. `--job` picks the job in the report when its id is not the review's job id;
with no match, the page shows the report's totals. Exit 0: page written. 1: a file is missing or not readable.

## The page

| Part | From | Shows |
|---|---|---|
| 1. Scores | report.json | Per contestant (plain prompt, one pass, loop): coverage, quantity close, missed, added, each as k of n and a share. A missing contestant says so. |
| 2. Side by side | takeoff.csv, review | Section by section: the plain prompt's lines next to ours. Sections paired by shared words in the name. |
| 3. Our lines | review | Description, quantity, unit, drawing and page, how measured, basis, NRM 1 code, the estimator's questions. |
| 4. Reviewer | loop.log.json | Per round: verdict, findings (kind, where, what, seen on), what the drafter changed. `method` findings highlighted. |
| 5. Cost and time | loop.log.json, report.json | Total and per call. Unknown is shown as "not known". |

Every piece of text from the files is escaped: drawing text can hold anything. A test plants HTML in the review,
the CSV and the log, and checks none of it reaches the page as markup. Another checks the page holds no
`http://` or `https://`.

The page holds the firm's job content when run on a real job, so it stays with the firm's files (rule 1), like the
draft. Only made-up fixtures are in git.

Shortcuts: parking lot P79, P80.
