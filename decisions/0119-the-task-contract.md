# 0119. The task contract: hand-off, develop, test and evaluate, verify

Date: 2026-12-27. Status: **accepted** by Florin on 27 Dec 2026, for the four parts (his yes came through the manager).
Fresh eyes (point 6) is his ask of the same day; its details are the manager's.
Brief: [W4.5](../requirements/briefs/W4.5.md). The rules: [AGENTS.md, The task contract](../AGENTS.md). The picture and
the detail: [loop.md](../architecture/design/loop.md#the-loop-for-one-work-item).

```mermaid
flowchart LR
    h["1. hand-off<br/>manager"] --> d["2. develop<br/>developer"] --> t["3. test and evaluate<br/>developer"] --> v{"4. verify<br/>manager"}
    v -- "all four hold" --> m["merged: done"]
    v -- "not yet" --> d
```

## Context

Florin, 27 Dec 2026: "Do we have a definition of done of a task? How a manager hands off a task, how a manager verifies
the task, and how a developer develops the task and evaluates and tests the task."

AGENTS.md had "Done means": seven points, all about the developer's commit. It did not say what a hand-off must hold, or
what the manager checks before a merge. Its test was "tests pass". Tests run on drawings made by code, so a change could
be green and still read real drawings worse.

## Decision

1. **One contract, four parts**, in AGENTS.md in place of "Done means". Every rule of "Done means" is kept in it.
2. **Done means all four parts hold.** "Tests pass" alone is not done.
3. **Testing and evaluating are two things.** A change that can alter what the drawing reader finds is also compared on
   real floors, before and after, two readings a side. "Better" is said only when the comparison says it. Florin said yes on
   27 Dec 2026 to five steps, cheapest first, and to stopping at the first failure; they are written in full in
   [the eval standard](../architecture/design/evals-standard.md) (W1.269). The words are better, worse and not proven.
4. **A task that cannot be evaluated where it was built is not done.** The developer says so; the manager arranges it.
5. The brief template has a heading for every line of the hand-off.
6. **Fresh eyes, once per task**, as part of verify. Florin, 27 Dec 2026: "I want a completely new perspective of the code,
   but I don't want to get into an infinite loop." So a separate reviewer sees the goal, the design page and the code, and
   not what the developer or an earlier review said. And it ends by count: one fresh review, one round of fixes, no second
   fresh review. For a change to what the drawing reader finds, to a number, or to how we score; not for documents only.
   How it runs: [loop.md](../architecture/design/loop.md#the-loop-for-one-work-item).

Nothing here changes an earlier decision: two runs a side is [ADR 0036](0036-two-runs-a-side-against-measured-noise.md),
the loop over all practice jobs is [ADR 0116](0116-what-functional-means-and-one-loop-for-every-piece.md), the roles are
[ADR 0117](0117-three-roles-developers-are-separate-sessions.md).

## These are written rules

Most of the contract is kept because people and sessions keep it. Read from `tools/gates.py` and `tools/review.py` on
27 Dec 2026:

| Part | A gate enforces | Nothing enforces |
|---|---|---|
| 1. Hand-off | A commit that changes code (`bim/`, `ai/`, `takeoff/`, `tools/`, `tests/`, `evals/`) needs a brief for its item that names a principle by number and says how it is kept | Every other line of the brief: goal, scope, inputs, who has the problem, the eval, marks and decision rule, jobs seen, when to stop. That marks came before the work. A docs-only commit needs no brief at all |
| 2. Develop | The design page was opened before an edit or a commit (opened, not understood). The flow doc changed with its code, or the commit says why not. The commit starts with an item ID. An open parking row has a priority, at most 10 `ship`. A change to the drawing reader's core has a reason line and a hand-built test | A failing case first (but for the core's hand-built test, and that need not have failed). One change at a time. Invented values. The NRM line. A new ADR for a decision, no edit to an accepted one. A new file for a changed prompt. That a shortcut was parked |
| 3. Test | The push gate and CI run pytest; red blocks. The gates' own tests run in the push gate only when a gate file changed, in CI always | The drawing reader's PDF tests: they skip in both places, because neither installs the `bim` group |
| 3. Evaluate | Nothing | All of it: that a comparison was run, on which floors, how often, and what the report says |
| 4. Verify | The merge command is refused unless `test` and `actionlint` are green, every other check is finished with none failed, and the head has a review record `ship` (or `skipped`). It is refused for the checks and the reader's core, which Florin merges. After two "fix first" in a row the branch takes no more pushes | That the manager read the diff, that the tests would fail without the change, that totals add up, that claims fit the jobs. Fresh eyes: that it was run, once, and what the reviewer was given. The grid, the archive, the word to Florin. Who runs the merge command: no gate knows a session's role |

**The headless review stands between the two.** It must say `ship` before a push goes out, and it reads the brief and the
diff for scope, untested behaviour, firm data and docs that no longer match. It is a judgement, not a check: it can miss
things. The session under review also writes the record (P17).

Florin keeps his own right to merge on GitHub without checks. That is on purpose, not a gap.

## Open: no new automatic check is approved

Florin's yes is to the written rules. He has not approved any of these; each changes the gates or CI, and waits for him:

- the start hook shows the role;
- a developer cannot merge;
- a comparison is required before a merge;
- CI installs the `bim` group, so the drawing reader's PDF tests run there (found while writing this).

## Consequences

- Briefs take longer to write, and a change to the drawing reader takes longer to finish.
- A pull request can be green and wait, because its comparison or its fresh review has not been run.
- One fresh review can miss things a second would find. That is the price of an end.
- The contract names `evals.reader_compare` and the eval standard, both from W1.269, which goes into `main` first.
