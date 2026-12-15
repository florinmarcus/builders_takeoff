# 0073. We score only against the drawings-only golden set

Date: 2026-12-15. Status: **accepted** (Florin decided, 15 Dec: "everything that could not possibly be extracted
from drawings, we ignore. That's not our score."). Supersedes ADR 0060 decisions 1 and 3 in part (below).
Builds on ADR 0034 (eval numbers), ADR 0060 (the drawn tag). Item W1.51.

## Context

- The firm's take-offs were written at the end of delivery, not at the time of selling. They hold work agreed later
  and usual items that no drawing shows. Our draft reads only the drawings.
- ADR 0060 made the drawings-only score the headline but kept the full score as a second column. Reports and
  agents kept quoting the full score (for example "F-002 14%", when 8 of its 14 measured lines are on no drawing).
  Florin has said three times: do not compare against what no drawing shows. Keep the two apart.

## Decision

```mermaid
flowchart LR
    ideal[("ideal set<br/>IDEAL/F-0xx/takeoff.*<br/>input, never changed")] --> b["python -m evals.drawn_set<br/>plain code"]
    tags[("drawn-tags.json<br/>ADR 0060 tag")] --> b
    b --> set[("drawings-only set<br/>IDEAL_DRAWN/F-0xx/takeoff.*<br/>drawn + unsure lines only")]
    b --> log[("drawn-removed.json<br/>ref, code, unit, qty, tag, pages searched")]
    log --> fl{"Florin reads it<br/>approve"}
    fl --> set
    set --> sc["every scorer<br/>judge, compare, ledger, money, totals"]
    ideal -. refused .-> sc
```

1. **The golden set we score against is the drawings-only set.** Per job, a new file in the same format as the
   ideal set, holding only the firm lines whose ADR 0060 tag is final drawn or unsure (unsure stays in). Lines not
   drawn are removed. The rows are blanked, not renumbered, so every firm ref and every memo keyed on it stays the
   same.
2. **A removal log per job** (`drawn-removed.json`: ref, NRM code, section, unit, quantity, tag, pages searched; no
   firm text). The builder prints it. **The set does not count until Florin has read it**: `approve` records who
   read it, and every scorer refuses an unapproved set (AGENTS.md Measuring rule 5).
3. **Only one score.** Every scorer reads firm lines through one place (`evals.run.firm_takeoff`), which refuses a
   golden folder that is not an approved drawings-only set (no `drawn-set.json`), a job it does not hold, or a
   take-off changed since it was built. The `--drawn` flags of `qty_compare compare` and `ledger add-qty` and the
   `keep` set of `money_right` are gone: there is no full-score path left.
4. **The full-set score is never computed, reported, quoted or compared again.** A firm line no drawing shows is not
   our miss. Old ledger rows scored on the full set stay in `evals/scores.csv` as history; the ledger table hides
   them, and `--history` shows them labelled "old".
5. A job with no tags, or tags that no longer fit its take-off, is refused by the builder (exit 2, the job named,
   nothing written). It is never kept whole. The holdout is never tagged (ADR 0060), so it is not scored until a
   decision says how (parking lot P175).
6. Only two readers may read the ideal set: the drawn tagger (`evals.drawn`) and the builder (`evals.drawn_set`).

### What this supersedes in ADR 0060

- Decision 1, "the full score is the second column": superseded. There is no second column.
- Decision 3, the `--drawn` flags and "without the flag, the full score": superseded. The tag (decision 2) and the
  prompt rules (decision 4) stand.

## Risk

- **The tag can be wrong** (ADR 0060's risk stands): a not-drawn line that a drawing does show leaves the set. The
  removal log and Florin's approval are the guard; P146 (a hand check of not-drawn lines the drafts find) stays open.
- On small jobs the set is small (F-002: 6 measured lines in ADR 0060's evidence), so one line moves the score a lot.
- Blanked rows in an `.xlsx` keep other cells' cached values; a formula that pointed at a removed row keeps its old
  value. Our reader reads cached values only; the file is for our scorers, not for Excel.

## Consequences

- AGENTS.md Measuring rules 5 and 6, the method page and the evals design say it at the top. The headless review
  rubric is to make a report or doc that quotes a full-set score "fix first" (gate files: parking lot P178).
- The manager tags the cloud jobs and builds the drawings-only files from S3 after this merges; Florin approves the
  removal logs; then the baselines are scored again on the new set.
