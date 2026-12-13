# Take-off loop: drafter, checks, reviewer, up to 3 rounds (W2.7)

> Where am I: [map](../README.md) → plugin side → **this page**.

> A second build of this loop came from the other branch on 2026-12-03: `takeoff/loop_w27.py`. Not used by the plugin or evals; to remove (P106).

Built to [ADR 0018](../../decisions/0018-drafter-reviewer-loop.md). Code: `takeoff/loop.py`. Prompts:
`takeoff/prompts/reviewer.v3.md` (the reviewer's rubric; v2 adds "measured to the method", ADR 0021; v3 adds "not as
specified", kind `spec`, ADR 0024) and `takeoff/prompts/fixer.v3.md` (the drafter's fix round; v2 says: change a
figure, redo the whole working; v3: a `spec` finding fixes the description and `spec_ref`, never a quantity). Older
versions kept.
Plain code, standard library only (ADR 0006). It starts `claude -p` on a laptop; no model on any server (rule 5).

```mermaid
flowchart TB
    start(["python -m takeoff.loop JOB_DIR"]) --> d["Drafter: claude -p<br/>draft-takeoff skill<br/>(round 1: draft; later: fix from loop.findings.json)"]
    d --> chk{"Plain code<br/>review check +<br/>'a finding is not a source' guard"}
    chk -- problems --> next
    chk -- ok --> sc["Source check<br/>(evals/source_check.py)<br/>misses go to the drafter"]
    sc --> sums{"Sums check<br/>(evals/score.py check_sum)<br/>each '= r' right, last = quantity?"}
    sums -- "wrong (line has no question)" --> next
    sums -- right --> r{"Reviewer: fresh claude -p<br/>temp folder: job PDFs (drawings + specs)<br/>+ draft only<br/>rubric reviewer.v3.md<br/>+ method/ (NRM 1 extract + our map)"}
    r -- ship --> out
    r -- "fix_first or bad JSON" --> next{"round < 3<br/>and budget, time left?"}
    next -- yes --> d
    next -- no --> fix["wrong sums: put the line back from<br/>a round where its sums were right,<br/>else a question"] --> q["open reviewer findings<br/>become questions in v1"] --> out[("review.v1.json, .md, .csv<br/>loop.log.json")]
```

## The command

```
python -m takeoff.loop JOB_DIR [--single-pass] [--max-budget-usd X] [--max-rounds N] [--timeout S]
                               [--model M] [--claude PATH] [--job-id ID]
```

Run from the repo root. JOB_DIR holds only the job's PDFs: drawings and any specifications (ADR 0024); a folder that already has `review.v1.json` is refused.
The eval runner calls it this way (`evals/run.py`, `loop_command`). `--single-pass`: the drafter and the checks
once, no reviewer. `--claude` swaps the claude command (the tests use a fake). Exit 0: a valid `review.v1.json` is
there. 1: none. 2: bad arguments or folder.

## One round

```mermaid
sequenceDiagram
    participant L as loop.py
    participant D as Drafter (claude -p, plugin)
    participant J as JOB_DIR
    participant R as Reviewer (claude -p, temp folder)
    L->>D: draft (round 1) or fix (loop.findings.json)
    D->>J: review.v1.json (+ loop.fixes.json: finding, action, refs, why)
    L->>J: read, review check, guard, source check, sums check
    alt problems or wrong sums
        L->>J: loop.findings.json (kind check) for the next round
    else ok
        L->>R: copies of the job PDFs (drawings, specs) and the draft only
        R-->>L: {"verdict", "findings": [where, kind, what, evidence]}
        L->>J: loop.findings.json (reviewer + source-check misses), unless ship
    end
```

- **Problems skip the reviewer.** If the review check or the guard fails, the draft goes back to the drafter with
  the problems, and no money is spent on a reviewer that round.
- **The guard** (a finding is not a source, ADR 0018 decision 5). For each line added, or with a new quantity, since
  the last draft that passed: "how measured" must not cite the review or a finding, and a new quantity needs new
  working. The review check already makes every measured line cite a drawing and page, and every guess ask a
  question.
- **Wrong sums skip the reviewer too** (P85). After the source check, the evals sums check (`check_sum` in
  `evals/score.py`) reads each line's "how measured": each "= r" must agree with the sum before it, and the last
  result with the quantity, within 1%. A wrong line goes back to the drafter as a finding of kind `check` (id `A2.1`)
  and blocks ship, like a check problem. A wrong line that already has a question on it is counted (`asked`) but
  does not block: the estimator checks it anyway (P86). Why: on F-007 the fix rounds changed figures without redoing
  the sums, and "sums right" fell from 50% to 9%.
- **Source-check misses** (cited figures not found on the cited page) go to the drafter as findings of kind
  `source_check`. They do not stop a ship on their own: the check is a heuristic (parking lot P55).
- **The reviewer fails closed.** No JSON, bad JSON, a verdict other than `ship` or `fix_first`, `ship` with
  findings, or a failed call: all count as `fix_first`, with a note in the log. Findings with no drawing (or, for kind
  `spec`, no spec id) and page are kept but noted.
- **The specification is an input** (ADR 0024). Specs are PDFs in the job folder like the drawings, so the copy of
  `*.pdf` gives them to the reviewer too. Rubric v3 checks each description against the specs (kind `spec`,
  evidence `{"spec": "S1", "page": 3, "note": ...}`). Quantities never come from a spec. A spec in another format
  (Word, Excel) does not reach the reviewer yet (parking lot P95).
- **The reviewer is independent.** A fresh call, no plugin, no web, no connectors, Write and Edit refused, in a temp
  folder that holds copies of the job's PDFs (drawings and specifications) and `review.v1.json` only: not the log, not the findings, not the
  drafter's reasoning.

## How it ends

| Stopped | Verdict | What happens |
|---|---|---|
| `ship` | ship | The reviewer found nothing. |
| `max_rounds` | fix_first | After round 3, the last reviewer's findings become questions in v1. |
| `budget`, `time` | fix_first | Stops before a call it cannot pay for (under $0.05) or finish (under 30 s); open findings become questions. |
| `single_pass` | ship if the checks and sums passed | One drafter call, no reviewer. |
| `drafter_failed` | fix_first | Round 1 wrote no readable file. Exit 1. |

If the last draft fails a check, the last draft that passed is put back (`restored_round` in the log). Then any
line whose sums are still wrong is put back from the latest round where its sums were right (`sums_restored`); if no
round had it right, or the put-back file fails the review check, it becomes a question on that line instead
(`sums_questions`; its quantity is kept). No line ships with working that does not give its quantity, unflagged. A question
from a finding cites its drawing and page and says why it is open; quantities are never touched. `review.md` and
`review.csv` are made again from the final file.

## The budget

The money left is shared across the calls still to come, by weight: first draft 3, fix 1.5, review 1. With
$3.00 and 3 rounds, the first draft gets $1.00 (3 of 9). Money a call does not use rolls on to the next. Each call
gets its share as its own `--max-budget-usd`.

## loop.log.json

Saved beside v1. The eval runner reads only the numbers: `rounds`, `verdict`, `cost_usd`, `seconds`.

```
{"schema": "loop.log.v1", "started", "single_pass", "max_rounds", "budget_usd", "reviewer_rubric", "fixer_prompt",
 "model_asked", "rounds", "verdict", "stopped", "ok", "cost_usd", "seconds",
 "source_share_first", "source_share_last", "sums_share_first", "sums_share_last",
 "sums_restored": [{"ref", "round"}], "sums_questions": ["Q7"], "questions_added": ["Q7"], "restored_round",
 "round_log": [{"round", "drafter": {"kind", "ok", "why", "cost_usd", "seconds", "model", "budget_usd"},
                "fixes", "problems": [...], "source": {"share", "cited", "found", "not_found", "no_text", "misses"},
                "sums": {"share", "checked", "right", "wrong", "asked", "misses": [{"ref", "quantity", "unit", "how_measured"}]},
                "reviewer": {"verdict", "findings", "note", "cost_usd", "seconds", "model", "budget_usd"},
                "changes": [{"ref", "field", "was", "now", "why"}]}]}
```

`changes` compares each round's draft with the one before, line by line; `why` comes from the drafter's
`loop.fixes.json`, else "not given". The log holds what the reviewer saw on the drawings, so it stays with the
firm's files, like the draft (rule 1).

## Tests

`tests/test_loop.py`, with a fake `claude` (a Python script run from a scenario file): ship stops early, 3 rounds
at most, open findings become questions, bad reviewer JSON fails closed, findings never become quantities without
new working, check problems skip the reviewer, a fix that breaks a sum is sent back, a sum still wrong at the end
is put back or becomes a question, a lost file is put back, single pass, the budget split, and the
command line the eval runner uses. No model, no cost.

## The method (ADR 0021, ADR 0025)

```mermaid
flowchart LR
    cards["plugin method/<br/>nrm1-rules.v1.json + nrm1-map.v1.json"] -->|always| put["put_method"]
    ext[("NRM 1 extraction<br/>optional")] -->|if found| put
    put --> d["job/method/<br/>drafter"] & r["temp/method/<br/>reviewer"]
    cards -. "missing" .-> stop["LoopError:<br/>no cards, no run"]
```

`check_cards` refuses to start without our rule cards and map. `find_method` finds the optional private NRM 1
extraction (`--nrm`, `BT_NRM_DIR`, or `resources/nrm` in a parent folder) and returns None when it is not there; a
wrong `--nrm` folder is an error. `put_method` copies the cards and the map into `method/` for the drafter (job
folder) and the reviewer (temp folder), and the extraction too when there is one. `METHOD_NOTE` tells both that
the cards are the primary source and the full text an optional deeper check. The log's `method` says which.

`sums_share_*` is right / (right + wrong) over lines with a sum we can read, as the evals count it.
`questions_added` holds the sums questions and the reviewer's.

Shortcuts: parking lot P66 to P69; sums, P85 to P88; the method, P70 to P73 (ADR 0021), P98 and P99 (ADR 0025).
