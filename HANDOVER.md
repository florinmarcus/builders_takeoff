# HANDOVER: read first, then delete

> For the next coordinator session. Once you have taken this on board, delete this file and the `@HANDOVER.md` line in CLAUDE.md, in one commit.


Read first: AGENTS.md; on the laptop, the running log `~/bt-ideal/handover/night-1213.md` and the old account's memory `~/.claude/projects/C--work-job-github-builders-takeoff/memory/`. The log: newest at the bottom.

## State
- main = 4f1f2e7 (pushed by Florin). Tag `takeoff-house-api-v1.0.0` on it (the generic api-v1.0.0 was deleted).
- This checkout (builders-takeoff) is detached at f5ef6ec; Florin's grill WIP is in stash "florin-grill-wip".
  The stop hook's "279 commits not pushed" is a false positive (detached HEAD) -> answer BLOCKED with that reason.
- Florin pushes; sessions commit locally only. Push command pattern: from the branch's worktree,
  `git push origin HEAD:main`.

## Running sessions
1. **rung6** (local_9c201085-c26c-4fb8-a7e9-834f18263e8a), branch claude/sleepy-ishizaka-188463, from 4f1f2e7.
   All 6 work jobs x 2 drafts, drawings-only headline, McNemar vs sm and rung 5, deep dive on 2 worst jobs.
   Finding: house v15 drops whole groups (F-007 d1 2.7, d2 8.7, F-012 d1 8.2); draft refuses; run continues
   with `--allow-lost`, logged in allow-lost.jsonl. ETA ~2 h from ~18:00. When done: relay table to Florin,
   upload ledger rows to the "Take-off scores" page (slug bc78271f-e6dd-47e8-b9c8-4319bdc6f9b3; upload_asset from
   scratchpad, then db_write datasets/scores).
2. **split-calls** (local_8fa3c15b-5a5e-4002-b8f7-b9551aa2ef1c), branch claude/typed-model-calls from 4f1f2e7:
   b6ae63c (where.py topic fix, ADR 0062 accepted + tag name, API pieces-on-one-key rule + test) and 4ff2f5f
   (ADR 0064 typed model functions, replay identical). Full suite running. Asked next: `measure_entries` must
   return every entry given (missing = error fixed in same session), check group routing (8.x), L2 case, offline
   rerun of F-007/F-012 houses on rung 6 key sets. When green: give Florin the push command.

## Decisions today (in memory / ADRs)
- Drawings-only score is the headline (ADR 0060, accepted). Goal 60% qty and 60% money, 6 work jobs.
- Software, not AI: one typed function per model task; fresh session per task; failed check resumes the same
  session with the error text, max 2 fixes, then the job's stage fails; replay/cache = inputs -> final output only.
- Split model calls (ADR 0063), typed functions (ADR 0064, proposed), house API (ADR 0062, accepted),
  whole tender pack intake (ADR 0061, proposed, PARKED until 60%).
- Tags carry the library name: takeoff-house-api-vX.Y.Z.
- Docs = diagrams, few words, findable via where.py and architecture/README.md; review before code.
- builders_estimate: pinned to takeoff-house-api-v1.0.0; answered their P29 (pieces on one key allowed, own ids).

## Next
1. Rung 6 result -> Florin (table, McNemar, deep dive). Ledger upload.
2. Push typed-calls branch once green + lost-groups fix.
3. Fix from rung 6 deep dive, one change at a time; grow tech golden with a bigger synthetic house
   (box house missed the lost-groups bug).

## Florin's standing rules (from the old account's memory)
- Replies to Florin: short bursts, caveman style, one point at a time. No costs. Explain jargon plainly.
- Drawings only: draft what drawings show; usual items are the estimator's at review. Headline = drawings-only.
- Bid stage input is PDF (ADR 0061, parked: whole tender pack later).
- Every investigation and brief starts with `python tools/where.py <topic>`; decisions land in docs the same day.
- Software, not AI: plain code owns everything deterministic; each model task is one typed function (ADR 0064).
- Deep-dive review (estimator-style) after each design and each rung: pass or rework.
- The manager owns git, gates, ADR numbers and merges; never ask Florin about them. Florin pushes to main.
- Never ask BOK for more; Florin runs the BOK session himself.
- Plan docs in sync: diagram, facts and steps tables updated with every log row.
- Tags name the library: `takeoff-house-api-vX.Y.Z`.
- Archive sessions as soon as their work is merged.

## Final merge (13 Dec, late): what landed and what is open
Branch claude/final-merge-1213 = main 4f1f2e7 + this handover + rung 6 WIP (36ac6bf, E91) + typed model calls
(claude/typed-model-calls 0769834: where fix, ADR 0062 accepted, API pieces rule, ADR 0064 typed functions).
Merged on Florin's order ("merge everything, no matter how bad"); the full suite was NOT run on it.
Open, in order:
1. **3 failing tests** (full suite on 4ff2f5f: 1557 passed, 3 failed). `tests/test_split_calls.py::test_the_first_round_calls_run_at_the_same_time`
   (the key set's first round now runs inside typed tasks; the timing fake likely no longer sees the parallel calls), and `tests/test_tech_golden_l2.py::test_l2_house_refuses_a_number_off_a_sheet_with_no_scale[small|mm]`
   raise `ModelAnswerError` (extract/tasks.py:189) after the ADR 0064 refactor: the P138 refusal (number off a blind
   sheet) now goes through the fix loop and raises instead of refusing. Fix so the refusal still happens, then run
   the full suite (`uv sync --group extract`; `uv run pytest -q --ignore=tests/test_gates.py`, gate tests apart).
2. **Rung 6 is unfinished:** runs still going on the laptop, ~/bt-eval-runs/rung6 (PLAN.json, rung.log, runs/rung6-d1|d2,
   allow-lost.jsonl). Score with research/rung6/score.sh, then compare (drawings-only) vs sm and rung 5, ledger rows,
   scores page upload, deep dive on the 2 worst jobs.
3. **The "lost groups" are not lost:** 4 of 8 houses (F-007 d1 2.7, d2 8.7, F-012 d1 and d2 8.2) answered every
   entry of a group as a question ("not dimensioned"). The draft guard groups_missing (LOST_GROUP_MIN = 3) counts an
   all-question group as lost and refuses; rung 6 used --allow-lost. Decide: change the guard to count only entries
   with no result (rules register row first), and look at why house v15 asks instead of measuring those groups.
4. Groups 9, 9.x and 13 match no CALLS_V15 part and default to svc (nothing dropped); make the routing explicit.
