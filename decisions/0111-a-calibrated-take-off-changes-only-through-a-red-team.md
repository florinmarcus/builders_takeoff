# 0111. A calibrated take-off changes only through a red team; one place, always the latest

Date: 2026-12-22. Status: **proposed** (Florin decided the points on 22 Dec through the manager; he accepts the
record). Brief W1.218. Amends ADR 0105 rule 7 (a new key goes to a new folder) and ADR 0106 rule 6 (a gap change
must state the run results were not seen); adds to ADR 0085 (who approves a changed key). Those ADRs are not edited.
The two-methods rule (ADR 0105 rule 4, the `headline` tag) and no holes (ADR 0110) stand. Design:
[evals](../architecture/design/evals.md), [data map](../architecture/design/data-map.md).

```mermaid
flowchart LR
    chk["geometry check<br/>our lines AND the firm's figures"] --> susp{"a line looks wrong?"}
    susp -- no --> keep["line stands"]
    susp -- yes --> rep["report to the manager"]
    rep --> m["fresh measure<br/>from the drawings"] --> scope["scope check: the spec and the firm's rows.<br/>Is our label narrower or wider<br/>than the rows?"]
    scope --> rt["red team: tries to defend<br/>the current number"]
    rt -- "pass" --> ch["manager applies the change:<br/>edits, build, approve.<br/>The firm's figure stays beside the line"]
    rt -- "fail / not proven" --> keep2["line stands,<br/>with the check that would settle it"]
    ch -- "write, then tell Florin" --> cal[("calibrated/<br/>the one place, the latest")]
    cal --> hist["HISTORY.md + S3 object versions"]
    ch --> fl["Florin is told after,<br/>not asked before"]
```

## Context

On 22 Dec a sweep of the 10 calibrated take-offs found 660 of 1,203 lines carrying the firm's figure with no
measure of ours, and 25 kept against our own measure. About 50 suspect lines were then measured from the drawings.
Three causes came out: our label sat on firm rows of a wider scope (outside-wall block that also held inside
cavity walls); a firm measured gross where our rule is net; a firm left out part of the building. A red team caught
errors that two measurers shared: both had read "outside wall" too narrowly, and one "second measure" had reused the
first's numbers. The geometry check ran only on our own lines and kept the firm's figure whenever one existed.

Two older rules stood in the way. A gap, once frozen, could change only with a record saying run results had not
been seen: after a score has shown the problem, that record would be false. And a changed key went to a new folder,
which left six old sets beside the current one. Florin: "do not presume I am the authority here. I'd rather trust
Red Team than myself"; two things only, the firm's take-offs and our calibrated take-offs, "no more, no less"; "I
want the calibrated to represent the latest runnable"; history may be kept like git versions.

## Decision

1. **The geometry check runs on the firm's figures too**, not only on our lines: every scored firm line for
   which a geometry figure applies (wall, floor, ceiling, roof areas; one-per-dwelling counts). More than 10% from
   that figure makes it suspect, no more. A line with no such figure stands.
2. **A line of an approved calibrated take-off changes only by this route:** a fresh measure from the drawings; a
   check of the line's scope against the specification and the firm's rows (is our label narrower or wider than
   the rows?); a red team that tries to defend the current number. Only a red-team **pass** changes the line. The
   manager applies it and approves the rebuilt key; Florin is told, not asked. A fail or "not proven" leaves the
   line as it is, with the one check that would settle it. On a pass the manager writes the change into
   `takeoff/bt-cloud/calibrated/` and tells Florin after, with an entry in `HISTORY.md` (Florin, 22 Dec 2026, asked
   whether a pass may be written without asking him first: "that's exactly the case. You need to tell me. To tell
   me only after."). This standing yes covers `calibrated/` only, and only a red-team pass. Every other S3 write,
   and every delete, still needs Florin's own words.
3. **Independent means separate sources.** Two measures that share dimensions, a schedule reading or one worker's
   file count as one.
4. **The firm's figure stays beside every changed line** (`firm_quantity`), and a label that was too narrow is
   fixed by splitting the line onto the right nodes, never by wording: the judge joins on node, building, storey.
5. **Only the calibration side reads the firm's rows**, and only to settle what a line covers. The runtime, the
   drawing reader and the prototype never do.
6. **`calibrated/` is the one place and always the latest runnable version.** The scorer reads only it. A changed
   job's files replace the old ones there; the older files stay as S3 object versions, listed newest first in
   `calibrated/HISTORY.md` (date, item, jobs, line counts, why, who approved, the version ids). No side folders.
7. **A frozen gap may change after scores were seen**, recorded truthfully: `runs_unseen: false` with a
   `red_team` record (verdict `pass`, the report it rests on, the lines it covers). `runs_unseen: true` stays the
   other route. Anything else is refused, as is any verdict but pass. The cap of 8 gaps is not lifted: a changed
   line is named in an existing gap of the same cause, or gaps of one cause are merged.

## Consequences

- `evals/answer_key.py` checks the red-team record (`_check_red_team`); the hash chain of gap changes is unchanged.
- The red team itself is a session role (a fresh reviewer that sees the drawings, the measures and the firm's rows
  as our pipeline holds them); no code runs it, and no code proves a record's report exists. The manager owns that.
- Scores for a job before and after a change are not one series; `HISTORY.md` says when the reference moved.
- The older top-level sets and `old/` are history that nothing reads. Removing them is Florin's to order.
- The approval text of a changed job names the red-team pass; "approved by Florin" is no longer required for a
  change, only for the first approval of a job.
