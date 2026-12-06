# 0036. Two runs a side, judged against measured noise

Date: 2026-12-06. Status: accepted (Florin, 6 Dec 2026: "ADR, please"). Builds on ADR 0033, which stays as written;
this changes how its keep rule is read.

## Context

ADR 0033 keeps a change when McNemar on the firm lines says better and no job is significantly worse. It compared
one draft before with one draft after. McNemar treats the "before" side as fixed, but each draft is one noisy draw.

On 2026-12-06 the 8 work jobs were redrafted from the same house v4 with no change (ledger label "Noise: notes-v4
redrafted, no change 2026-12-06"). Against the first draft:

| | Lost | Won | Jobs "significantly worse" |
|---|---|---|---|
| No change at all | 74 | 64 | 1 (F-002: 11 lost, 1 won, p 0.006) |
| P120, 4 house calls | 99 | 74 | 3 |
| P120, trimmed facts (3 jobs) | 37 | 40 | 0 |

About 9% of the firm lines flip with no change, and the keep rule calls a job "worse" against itself. The P120
"worse" verdict was mostly this noise. Work-set coverage of the same code: 85% in one draft, 82% in the next.

```mermaid
flowchart LR
    a1["before: draft 1"] & a2["before: draft 2"] --> na["noise: before 1 vs before 2<br/>lost, won per job"]
    a1 & a2 --> c["each side: a line is covered<br/>when covered in both drafts"]
    b1["after: draft 1"] & b2["after: draft 2"] --> c
    c --> m["McNemar per firm line<br/>(ADR 0033)"]
    m & na --> v{"a job is worse only if it is<br/>worse beyond its own noise"}
```

## Decision

1. **Two drafts a side.** A change is scored with two drafts before and two after, from the same houses. Houses are
   built once; only the draft repeats. The judge remembers verdicts (ADR 0032), so the second draft costs well
   under a second judging.
2. **A line counts as covered on a side only when both drafts cover it**, and as missed only when both miss it. A line
   that flips between a side's own two drafts is noise: it does not count as lost or won.
3. **Noise is measured, not assumed.** The two "before" drafts compared with each other give each job's noise
   (lost plus won). A job is "worse" only when the before-after loss is significant (ADR 0033) and larger than that
   job's own noise.
4. **The current baseline** is house v4 with its two drafts: `notes-v4` and `notes-v4-r2` (laptop, outside git).
5. **Plain-code scores** (`evals.totals`, code counts before model runs) stay first: they have no judge noise.

## Consequences

- A decision costs about 1.5 to 2 times one work-set run (drafts doubled, judge less), and stops being undone by a
  lucky or unlucky draft.
- Verdicts made under ADR 0033 with one draft a side may be noise. To be re-read: P120 4 calls (mostly noise, F-011
  perhaps real), P121 vectors (no gain seen), and any earlier keep or drop that rested on a few lines.
- `evals.compare` needs repeats per side (decision 2 and 3); until then, run it twice and read both. Parking lot
  P128.
