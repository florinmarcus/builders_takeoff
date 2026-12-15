# 0079. Line check: drawn, implied, not shown

Date: 2026-12-15. Status: **accepted** (Florin, 15 Dec). Item W1.57.
Supersedes the tag classes of [ADR 0060](0060-headline-on-drawn-lines.md) (drawn / not_drawn / unsure) and its rule
"never from what a job like this usually needs" where that removed lines the drawings plainly point to. The rest of
ADR 0060 (blind tagger, 3 votes, find check, memo) and [ADR 0073](0073-score-on-the-drawings-only-golden-set.md)
(score only on the drawings-only set) stand.

## Context

- The line check (`evals/drawn.py`) sorts every firm line before scoring. The older check `drawn_check.v1`
  (11 Dec, E13) had three answers, shown / implied / not_shown, in doubt implied. The newer `drawn_tag.v1`
  (13 Dec) has drawn / not_drawn / unsure and "never from what a job like this usually needs". It removes lines that
  plainly follow from the drawings: a drawn room's floor finish, skirting, plaster.
- Florin, 15 Dec: drawings can be incomplete; what follows by common sense counts. "A room upstairs identical to the
  room downstairs, not drawn: it still has walls." A drawn room has a floor finish even when the type is not named.
  Only work with no sign on any drawing is ignored: "an extra garage with no sign anywhere". The firm's take-offs
  are end-of-delivery, not time-of-selling.

## Decision

Three classes, one example each:

| Class | Meaning | Example | Scored |
|---|---|---|---|
| DRAWN | a page or spec item names, draws, schedules or notes it | a dimensioned wall; an item named only in the spec | yes |
| IMPLIED | a page shows something that plainly needs it, by common sense | identical upstairs room's walls; a drawn room's floor finish; making good after a drawn opening | yes |
| NOT SHOWN | nothing on any page points to it | an extra garage; a provisional sum or contingency; a general note alone | no, removed and logged |

```mermaid
flowchart LR
    line["firm line"] --> tag["tag, drawn_tag.v2<br/>3 votes"]
    tag -- drawn --> keep[("scored set")]
    tag -- implied --> keep
    tag -- "no majority" --> keep
    tag -- not_shown --> find["find check, drawn_find.v1"]
    find -- "any find: implied" --> keep
    find -- "none" --> out[("removed, logged with its class")]
```

1. Scored set = drawn + implied. In doubt between implied and not shown: implied. No majority of the votes: implied.
2. A general note alone ("all work to building regulations") is no sign. "Usual for a job like this" is no sign:
   implied needs a thing on a page that needs the work.
3. Prompt `evals/prompts/drawn_tag.v2.md` (v1 kept, not edited). Older tag files are read by class: v1's unsure is
   implied, its not_drawn is not shown (`evals.drawn.klass`). The removal log names the class.
4. A prompt change to the line check passes the bench first: `python -m evals.drawn_bench --prompt ... --live`, on
   synthetic lines with a known class (no firm data). Pass: every not-shown line removed, at most 1 implied line
   removed, no drawn line removed.

## Evidence (15 Dec, bench v1: 34 synthetic lines on two synthetic jobs, opus, 1 vote)

| Prompt | drawn kept | implied kept | not shown removed | kept or removed right | pass |
|---|---|---|---|---|---|
| drawn_tag.v1 | 14/14 | 8/11 | 9/9 | 31/34 | no (3 implied removed; an earlier run on 32 lines removed 5) |
| drawn_tag.v2 | 14/14 | 11/11 | 9/9 | 34/34 | yes (an earlier run on 32 lines also 32/32) |

Tables and misses: [evals design](../architecture/design/evals.md), "Line check bench".

## Risk

- More firm lines stay in the scored set, so scores may fall: a line the drawings imply and we did not measure is
  now our miss. That is Florin's rule.
- The bench is small and synthetic; the real tags change only when the work jobs are tagged again with v2 and
  Florin approves the new removal logs (ADR 0073).
- Implied can drift into "usual items". The bench holds not-shown lines (garage, sums, a general note, a loft
  dormer, a patio) to catch it.

## Consequences

- AGENTS.md measuring rules 2 and 6, the method page, the evals design and the rules register carry the classes.
- The drawings-only sets built from v1 tags stay valid (unsure was kept) until re-tagged; re-tagging with v2 is the
  next step on the laptop (memo keys hold the prompt hash, so every line is asked again).
