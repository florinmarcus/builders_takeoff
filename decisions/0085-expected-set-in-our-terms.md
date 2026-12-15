# 0085. The expected set: the firm's take-off rewritten once in our terms, scored by plain code

Date: 2026-12-15. Status: **accepted** (Florin, 15 Dec 2026: "stop teaching the scorer to guess"). Item W1.86.
Design: [evals: the expected set](../architecture/design/evals.md#the-expected-set-w186-adr-0085). Builds on ADR 0073
(drawings-only set), ADR 0074 (bands), ADR 0079 (line classes), ADR 0084 (frozen ruler, stage score). Supersedes, for
scoring, the stage score's word matching (W1.79, W1.82: item words, aliases, word forms, family rows); that code stays.

## Context

The stage score (W1.72) joins a firm line to our nodes by words: item words, aliases, word forms, place words,
family rows. W1.79 and W1.82 added rule after rule, each with a tech golden case, and each moved the ruler by a few
lines. The scorer was learning to guess what the firm meant, line by line, on every run. The firm's line does not
change between runs; only our side does. So the guess should be made once, checked, approved, and frozen.

## Decision

```mermaid
flowchart LR
    ds[("drawings-only set<br/>(approved, ADR 0073)")] --> r1["rewrite run 1<br/>expected_rewrite.v1"] & r2["rewrite run 2<br/>(independent)"]
    dic[("dictionary nodes")] --> r1 & r2
    r1 & r2 --> diff{"plain code:<br/>same node, building,<br/>storey, dimension?"}
    diff -- agreed --> sum
    diff -- disputed --> v["verify<br/>expected_verify.v1<br/>reads the cited pages"]
    v --> sum["plain code: sum per<br/>node + building + storey"]
    sum --> exp[("expected.json<br/>expected.md")]
    exp --> ok{"Florin approves<br/>the job's table"}
    ok --> judge["expected judge<br/>join on the key, bands"]
    run[("our run: inventory,<br/>house, draft")] --> judge
```

1. **Expected line** = one dictionary node + building + storey (when the node is measured per storey or room) + the
   node's NRM unit + a quantity, with `from`: the firm refs summed into it. A firm item split over several lines is
   summed. One firm line goes to one node, or to `no_node` with a reason (not scored).
2. **Units are never guessed.** A firm line in another unit than its node's is `unit_differs` (not scored), unless
   the line's own text prints the dimension that converts it (m3 and m2 by a thickness, m2 and m by a height or
   width). The model names the dimension's text; code checks it is in the firm text, parses it and converts.
3. **Built by a model, twice, independently** (`expected_rewrite.v1`): the job's drawings-only firm lines, the
   dictionary nodes, the job's buildings and storeys. Plain code diffs run 1 and run 2 per firm line; agreed lines
   are accepted.
4. **Disputed lines are verified** (`expected_verify.v1`): both answers and the drawing pages (scan transcripts) the
   line check cited. The verifier picks run 1, run 2 or a third answer, citing the page and what it saw. It never
   changes a firm quantity: where the drawings plainly give another one it flags `firm_vs_drawing` with its own
   value and page, for Florin.
5. **Approved per job.** Code writes `expected.json` and the review table `expected.md` (line, firm refs, quantity,
   agreed or verified, flags). Florin approves each job's table (approver, date, file hash). Every scorer refuses an
   unapproved or changed expected set, and one built from a drawings-only take-off that has since changed.
6. **The plain judge** (`evals/expected_judge.py`) joins our lines on node + building + storey. Where either side
   has the node at building level (no storey, or `all`), both sides are summed over storeys for that node and
   building. Inventory: found or not found. House and draft: |ours / expected - 1| in the ADR 0074 bands: within
   10, 25, 50%, over 50, not found; and ours-only. No words, no aliases, no pull.
7. **Where it runs.** The model calls run in a Claude session (cloud or the firm's), through `extract.tasks.run_task`
   and `claude -p`, as the other prompt steps (rule 5). Firm text never enters git (rule 1): prompts and code only;
   the expected set lives outside the repo, in its own folder beside the drawings-only set.
8. **The ruler.** Once a job's expected set is approved, it is the ruler for that job: the stage score's word
   matching (W1.79, W1.82) is no longer used to score it. The code is kept for the runs already scored with it.

## Consequences

- No more scorer rules per loss: a wrong join is a wrong expected line, fixed once, in the review table, by Florin.
- Building ids must match: the judge refuses a run whose buildings differ from the expected set's.
- A firm line on no node of the dictionary is visible as `no_node`: a dictionary gap, not a silent loss.
- Cost: two rewrite runs and one verify per job, once per job (not per run).
- NRM: units and the per-storey level follow the dictionary's nodes, which follow NRM 1 (section numbers only).
