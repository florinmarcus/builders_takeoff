# Stage 6: score, and the short circuit before measuring

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: [model.md](../model.md), [2-keyset.md](2-keyset.md) (the short circuit reads the frozen key set),
[5-judge.md](5-judge.md), [5-judge-compare.md](5-judge-compare.md); AGENTS "Measuring and scoring".

```mermaid
flowchart TD
    frz[("keyset.json<br/>FROZEN")] --> sc{"short circuit (evals only)<br/>firm lines on the job's nodes<br/>(placed once, 5-judge.md)<br/>at least 90%? two shares"}
    sc -- no --> fix["stop: fix the list<br/>one prompt or dictionary change,<br/>run on all 8 jobs"]
    sc -- "yes, or no firm take-off" --> house["3 house"]
    judge["5 judge"] --> score[("6 score<br/>ledger")]
```

## Inputs and outputs

| Reads | Writes |
|---|---|
| the frozen key set and the firm placements (short circuit); `transcripts/`, `specs.json` (document-source mark); judge verdicts (score) | `short-circuit.json`, ledger rows |

## Short circuit before measuring (evals only)

Per job, compare the frozen key set with the firm's take-off: the share of firm lines whose placed node
([5-judge.md](5-judge.md), placed once per job against all dictionary nodes) is on the job's list. Below the bar
(start at **90%**, a [rules register](../../rules-register.md) row), stop and fix the list: run no house, draft or
judge for that job. The firm's take-off is used only to **test** a list, never to build a job's list. On a firm's
own job (no take-off to compare) there is no short circuit.

Changed 12 Dec after the deep dive (C3; was open question 7):

- **Two shares, both reported**: firm lines with a document source (a drawing, spec or scope page), and all firm
  lines. Every firm line counts in the second.
- **Fix the list** means one change to the key-set prompt or to the dictionary (for example a usual list), run on
  all 8 work jobs. Never a hand edit of one job's list.
- **90% stays a guess** until the first key sets are measured (the rules-register row says so).

Changed 12 Dec after deep dive 2 (N5, N6): the edge cases, exactly.

- **On the list** = **every** node of the firm line's placement is a `listed` entry of the key set (type
  `confirmed` or `to_confirm`). Only these lines count toward the bar.
- **Usual questions** are a separate share, reported, **never** counted on the list or toward any bar (N6).
- A placement on `<group>.other` (provisional sums and prelims included) counts **off** the list.
- **Has a document source** is set **by code, from the scan**, once per job, before any key set: a firm line has
  one when its placed element has at least one scan item: a `specs.json` item whose work section maps to that
  element, a code-built schedule row of a kind that maps to it, or a transcript sheet of a kind that shows it
  (the maps live in dictionary v2, `sources_map`). Element level, so an upper bound. The marks are logged beside
  the ideal set and shown to Florin, like ideal-set removals.
- `short-circuit.json`: per job, counts and shares for: on the list (all lines; lines with a document source),
  usual questions, `other`, off the list.

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | one change at a time, two runs a side, McNemar (AGENTS "Measuring and scoring") | `evals.compare` (ADR 0033, ADR 0036) | exists |
| Never | mix node and pair judges in one comparison | McNemar refuses a mixed side; `test_readers_refuse_mixing_judges` | exists |
| Never | run house, draft or judge on a job below the short-circuit bar | `short_circuit(job)` writes `short-circuit.json`; the house refuses to start without a pass | to build |
| Must | report both shares (lines with a document source; all lines) | `evals/short_circuit.py` `short_circuit`; `test_short_circuit_reports_two_shares` | exists |
| Must | count on the list only lines whose every placed node is a listed entry | `bucket`; `test_on_list_needs_a_listed_entry` (one placement per firm line today) | exists |
| Never | count usual questions or `other` placements on the list | `test_usual_and_other_never_on_list` | exists |
| Must | set the document-source mark by code from the scan, before any key set, logged | `source_marks`, `scan_marks` (`evals/sources_map.v1.json`); `test_source_marks_use_only_the_scan_schedules_with_rows`, `test_scan_marks_read_specs_and_take_off_sheets`; marks logged in `short-circuit.json` `marks` | exists |
| Never | fix one job's list by hand | `freeze` refuses a key set not made by the key-set stage (hashes); a fix is a prompt or dictionary version, run on all 8 jobs | to build |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- Every ledger row comes from two runs a side and one judge mode; no job below the bar was run past the key set.

## As built (13 Dec 2026, E45)

- **To confirm covers its element** (coordinator's decision for Florin, 13 Dec, N1): a firm line whose placed node
  has no entry counts on the list when its element has a `listed` entry of type `to_confirm` (`on_list_tc`, shown
  apart; the exact-node share is printed beside it).
- Code writes every listed entry on a general node (type `unspecified`, `unstated`, `not_stated`, or flagged
  general) as `to_confirm` with a type question (`keyset.general_to_confirm`), in every build; a key set frozen
  before the rule is rebuilt once as version 2 through the change log (`--general-rebuild`).
- First measure, 6 work jobs: counted share pooled 77.5% (exact node 52.6%); below 90% on every job.

## As built: work sections and sheet kinds (13 Dec 2026, E48)

- The document-source mark now also comes from **spec items** and **drawing sheets**, read from the scan folder:
  - **Spec items** (`specs.json`, kinds work, option, provisional sum and prime cost) count by their CAWS work
    section. A short code counts by its letter. Items numbered the firm's own way, or with no section, count by
    the item's own words.
  - **Drawing sheets** marked take-off yes or maybe (`scrapbook.json`) count by kind (plan, elevation, section,
    detail, site) and by title (roof plan, foundation, electrical, heating, drainage ...).
- **Where the map lives:** `evals/sources_map.v1.json`, our own mapping. It is not in dictionary.v2.json, so
  frozen key sets keep their dictionary hash; it goes into dictionary v2.1.
- **Logging:** `short-circuit.json` logs `marks`: element to the kinds of scan item that showed it.
  `--schedules-only` gives the E45 mark.
- **Result, 6 work jobs:** lines with a document source went from 234 to 780. Their share on the list is 82.4%
  (58.1% exact node).
