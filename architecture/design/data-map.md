# Data map: where the firms' files live in S3 (W1.208)

**Purpose:** one place in git that says what is in S3, who writes it, who reads it, and which code in git reads it,
so a new session finds every file through this page and `evals/s3paths.py`, never from memory.

> Where am I: [architecture](../ARCHITECTURE.md) → **this page** (level 2: data, not a part).
> Code: `evals/s3paths.py` (the bucket, region and every prefix, as one constant). Rules: no firm's files in git
> (AGENTS.md rule 1); cloud sessions read only under `takeoff/` (ADR 0042); writes need Florin's own words (one standing yes, 22 Dec 2026: a red-team-passed change into `bt-cloud/calibrated/`, told to him after).

Bucket `builders-estimate-jobs-090536882862`, region `eu-west-2`. A session logs in with
`aws login --remote --region eu-west-2`. Read only unless Florin says. No firm names here: a job's folder is its id
(`F-0xx`, `B-0xx`), written as `<job>`.

## The map

This shows the prefixes under `takeoff/`, what writes them and what reads them.

```mermaid
flowchart LR
    subgraph s3["s3://builders-estimate-jobs-090536882862/takeoff/"]
        drw[("drawings/{job}/<br/>the firms' drawings")]
        firm[("the firms' own take-offs<br/>(read limits below)")]
        cards[("bt-cloud/job-cards/")]
        drawn[("bt-cloud/drawn-set-v2/<br/>drawings-only lists")]
        cal[("bt-cloud/calibrated/{job}/<br/>+ expected-set.json, HISTORY.md<br/>the one place, the latest")]
        ptr["bt-cloud/expected-CURRENT.md<br/>pointer: calibrated/"]
        out[("bt-cloud/outlines/{job}.json")]
        proto[("bt-cloud/proto-w1.206/")]
        rr[("bt-cloud/real-run-*")]
        old[("bt-cloud/old/ and the older<br/>top-level sets: history,<br/>nothing reads them")]
    end
    firm --> ds["evals/drawn_set.py"] --> drawn
    drw & cards & drawn --> team["evals/team.py,<br/>evals/expected_set.py<br/>(estimator team sessions)"] --> cal
    firm --> team
    drawn --> req
    drawn --> pj
    ptr -.-> cal
    cal --> req["evals.expected_set.require<br/>default: s3paths.CALIBRATED"] --> pj["evals.expected_judge<br/>(plain judge)"]
    drawn --> hj["evals.judge_flow, evals.ledger<br/>(pair judge headline)"]
    drw --> rd["tools/real_run.py,<br/>tools/expert_run.py"] --> rr
    drw & cards & out --> pr["prototype sessions<br/>(scratch code in proto/w1206/,<br/>not product code)"] --> proto
```

| Prefix (under `takeoff/`) | What is in it | Who writes it | Who reads it | Code in git that reads it |
|---|---|---|---|---|
| `bt-cloud/calibrated/<job>/` | our calibrated take-off for each of the 10 work jobs, **always the latest runnable version**: `expected.json`, `expected.md`, `team/` traces and edits, `base/`. A change replaces the files here ([evals](evals.md) step 4, "Changing an approved calibrated take-off"); the bucket keeps the replaced files as S3 object versions | estimator team sessions (`evals/team.py`, `evals/expected_set.py build`), approved with `expected_set approve`; after approval, the manager, only after a red-team pass; the manager then writes here and tells Florin after (his standing yes, 22 Dec 2026: this folder only, a red-team pass only; every other S3 write and every delete still needs his own words) | the plain judge; the next manager | `evals.expected_set.require` (default `s3paths.CALIBRATED`), `evals.expected_judge` (no `--expected`: this folder) |
| `bt-cloud/calibrated/expected-set.json` | the marker: each job's approval and the hash of its `expected.json` | `evals/expected_set.py approve` | `require`, which refuses a job not approved or changed since | `evals.expected_set.require` |
| `bt-cloud/calibrated/HISTORY.md` | the history of the calibrated take-offs, newest first: date, item, jobs changed, line counts, why, who approved, and the S3 version ids of the replaced files | the manager's session that applies a change (the same write, under the same standing yes) | people and sessions tracing a score back to its reference | none (read by hand) |
| `bt-cloud/expected-CURRENT.md` | the pointer: names the folder scorers use (`calibrated/`) | the manager | people and sessions, before scoring | none (read by hand); `s3paths.POINTER` names it |
| `bt-cloud/drawn-set-v2/` | the drawings-only lists: firm lines the drawings show (9 jobs) | `evals/drawn_set.py` | the pair judge headline, the ledger, the estimator team, the plain judge and `evals.expected_set.require` (every job) | `evals.drawn_set.require`, `evals.run.firm_takeoff` and `evals.judge` (under `evals.judge_flow` and `evals.ledger`), `evals.expected_set`, `evals.expected_judge` and `evals/team.py` (`--golden`) |
| `bt-cloud/job-cards/` | one job card per job: kind, scope, buildings | manager and team sessions | the estimator team, the prototype | none in product code |
| `bt-cloud/outlines/<job>.json` | hand outlines of a building (one job so far) | a session, by hand | the prototype | none in product code |
| `bt-cloud/proto-w1.206/` | the outside-wall prototype: runs, scores, BIM model add files, and the 100-run noise baseline (`w193-noise/`) | prototype sessions (scratch code in `proto/w1206/`, not product code) | the next manager | none in product code |
| `bt-cloud/real-run-*` | drawing reader runs on real plans: traces and summaries | `tools/real_run.py --upload`, `tools/expert_run.py` | the manager | `tools/real_run.py` (`s3paths.uri("real_run")`) |
| `bt-cloud/old/` | older versions of the take-offs, copied there; history that nothing reads, **never scored**. No new copy goes here: the bucket's object versions are the history now | the manager, with Florin's yes | nobody, unless tracing history | none |
| `drawings/<job>/` | the firms' drawings (PDF) | the firm, through its upload | the drawing reader runs, the estimator team, the prototype | `tools/real_run.py` (a job list names the files) |
| the firms' own take-offs | the firm's own quantities for each job (their prefix is not recorded in git yet) | the firm | today: the drawings-only and take-off builders (`evals/drawn_set.py`, `evals/expected_set.py`, `evals/team.py`); never the runtime or the prototype. The lock that limits them to the answer-key builder (ADR 0104) is in PR #122, not merged | `evals/drawn_set.py`, `evals/expected_set.py`, `evals/team.py` |

Also under `bt-cloud/`, from earlier work and named in other design pages: `survey-w1.162/`,
`profile-w1.169/`, `ifc-target/`, `market/`, `ideal-tagged-v2/`, `extract-root/`. The older top-level take-off folders
(`expected/`, `expected-v2/` to `expected-v6/`) stay where they are, as history (Florin, 22 Dec: "Old can stay"); their
copies are in `old/`. Nothing reads either; never score from them. There are two things only: the firms' take-offs
and our calibrated take-offs in `calibrated/` (Florin, 22 Dec). No folder beside `calibrated/` holds another version
of them.

## Rules

- **One constant.** Bucket, region and prefix names live in `evals/s3paths.py`; no other code holds the bucket name.
  `tests/test_s3paths.py` checks the constant matches this table. The plain judge's expected set (`--expected`) and `expected_set.require` copy through `s3paths.local_dir`; the pair judge, the ledger and every `--golden` take a local folder, so copy it from S3 first;
  `tools/real_run.py` (also used by `tools/expert_run.py`) copies the files its job list names with its own
  `aws s3 cp`, and refuses any address outside `takeoff/` (`s3paths.in_bucket`), as `local_dir` does.
- **Copies are fresh and stay outside the repo.** `s3paths.local_dir` copies an `s3://` folder into a new, empty temp
  folder (`<tmp>/bt-s3-*/`) on every call, so a file withdrawn in S3 is never read from an old copy; never into git.
- **The calibrated take-offs are the default.** `evals.expected_set.require(None, ...)` and
  `python -m evals.expected_judge` without `--expected` read `calibrated/`; an unapproved or changed job is refused.
- **Holdout never read:** F-003, F-006, F-010, B-001, B-003.
