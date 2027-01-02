# Data map: where the firms' files live in S3 (W1.208)

**Purpose:** one place in git that says what is in S3, who writes it, who reads it, and which code in git reads it,
so a new session finds every file through this page and `evals/s3paths.py`, never from memory.

> Where am I: [architecture](../ARCHITECTURE.md) → **this page** (level 2: data, not a part).
> Code: `evals/s3paths.py` (the bucket, region and every prefix, as one constant); `evals/keep.py` (every run keeps itself). Rules: no firm's files in git
> (AGENTS.md rule 1); cloud sessions read only under `takeoff/`, never the firm's own lines there (ADR 0042, 0104); writes need Florin's own words, but for a new folder (ADR 0231, below; and one standing yes, 22 Dec 2026: a red-team-passed change into `bt-cloud/calibrated/`, told to him after).

Bucket `builders-estimate-jobs-090536882862`, region `eu-west-2`. A session logs in with
`aws login --remote --region eu-west-2`. Read only unless Florin says; for a new folder
worth keeping the architect may say yes, never for deleting, moving or overwriting (ADR 0231); a run's own folder needs none (ADR 0241). No firm names here: a job's folder is its id
(`F-0xx`, `B-0xx`), written as `<job>`.

## The map

This shows the prefixes under `takeoff/`, what writes them and what reads them.

```mermaid
flowchart LR
    subgraph s3["s3://builders-estimate-jobs-090536882862/takeoff/"]
        drw[("drawings/{job}/<br/>the firms' drawings")]
        firm[("the firms' own take-offs<br/>(answer-key builder only)")]
        ideal[("bt-cloud/ideal-tagged-v2/<br/>the ideal set (builder only)")]
        plan[("planning-sets/P-0xx/<br/>public planning drawings,<br/>for blind tests only")]
        cards[("bt-cloud/job-cards/")]
        drawn[("bt-cloud/drawn-set-v2/<br/>drawings-only lists")]
        cal[("bt-cloud/calibrated/{job}/<br/>+ expected-set.json, HISTORY.md<br/>the one place, the latest")]
        ptr["bt-cloud/expected-CURRENT.md<br/>pointer: calibrated/"]
        out[("bt-cloud/outlines/{job}.json")]
        proto[("bt-cloud/proto-w1.206/")]
        lists[("bt-cloud/proto-w1.226/,<br/>proto-w1.228/<br/>first rough lists")]
        rr[("bt-cloud/real-run-*")]
        runs[("bt-cloud/runs/{house}/{run}/<br/>every run of ours, a new folder each")]
        old[("bt-cloud/old/ and the older<br/>top-level sets: history,<br/>nothing reads them")]
    end
    firm -->|"by hand, fixed rules (laptop)"| ideal --> ds["evals/drawn.py,<br/>evals/drawn_set.py"] --> drawn
    drw & cards & drawn --> team["evals/team.py,<br/>evals/expected_set.py<br/>(estimator team sessions)"] --> cal
    drawn -.->|"builder only: staleness"| req
    ptr -.-> cal
    cal --> req["evals.expected_set.require<br/>default: s3paths.CALIBRATED"] --> pj["evals.expected_judge<br/>(plain judge)"]
    drawn --> hj["evals.judge_flow, evals.ledger<br/>(pair judge headline; Florin's<br/>terminal only, until P238)"]
    drw --> rd["tools/real_run.py,<br/>tools/expert_run.py"] --> rr
    plan & drw --> keep["evals/keep.py,<br/>round the run command"] --> runs
    drw & cards & out --> pr["prototype sessions<br/>(scratch branch)"] --> proto
    pr -- "the manager,<br/>with Florin's yes" --> lists
    dir["the Planning-harvest Director<br/>(another project)"] --> plan --> blind["checker, then<br/>blind test sessions"]
    ses["every session,<br/>with Florin's yes"] --> bak[("bt-cloud/backup-*/<br/>what stood only on<br/>their machines")]
    drw --> est["estimator sessions,<br/>blind, printed numbers only"] -- "the manager,<br/>with Florin's yes" --> wt[("bt-cloud/wall-tables/{job}/")]
```

| Prefix (under `takeoff/`) | What is in it | Who writes it | Who reads it | Code in git that reads it |
|---|---|---|---|---|
| `bt-cloud/calibrated/<job>/` | our calibrated take-off for each of the 10 work jobs, **always the latest runnable version**: `expected.json`, `expected.md`, `team/` traces and edits, `base/`. A change replaces the files here ([the golden set](golden-set.md) step 4, "Changing an approved calibrated take-off"); the bucket keeps the replaced files as S3 object versions | estimator team sessions (`evals/team.py`, `evals/expected_set.py build`), approved with `expected_set approve`; after approval, the manager, only after a red-team pass (the build step runs in a session Florin has logged in with the builder profile, ADR 0104); the manager then writes here and tells Florin after (his standing yes, 22 Dec 2026: this folder only, a red-team pass only; every other S3 write and every delete still needs his own words) | the plain judge; the next manager | `evals.expected_set.require` (default `s3paths.CALIBRATED`), `evals.expected_judge` (no `--expected`: this folder) |
| `bt-cloud/calibrated/expected-set.json` | the marker: each job's approval and the hash of its `expected.json` | `evals/expected_set.py approve` | `require`, which refuses a job not approved or changed since | `evals.expected_set.require` |
| `bt-cloud/calibrated/HISTORY.md` | the history of the calibrated take-offs, newest first: date, item, jobs changed, line counts, why, who approved, and the S3 version ids of the replaced files | the manager's session that applies a change (the same write, under the same standing yes) | people and sessions tracing a score back to its reference | none (read by hand) |
| `bt-cloud/expected-CURRENT.md` | the pointer: names the folder scorers use (`calibrated/`) | the manager | people and sessions, before scoring | none (read by hand); `s3paths.POINTER` names it |
| `bt-cloud/drawn-set-v2/` | the drawings-only lists: firm lines the drawings show (9 jobs) | `evals/drawn_set.py` | the answer-key builder only (ADR 0104), including the estimator team's `evals/team.py`; the pair judge headline and the ledger read it too, so they are answer-key level (P238) | `evals.drawn_set.require`, `evals.run.firm_takeoff` and `evals.judge` (under `evals.judge_flow` and `evals.ledger`), `evals.expected_set`, `evals.expected_judge` and `evals/team.py` (`--golden`) |
| `bt-cloud/job-cards/` | one job card per job: kind, scope, buildings | manager and team sessions | the estimator team, the prototype | none in product code |
| `bt-cloud/outlines/<job>.json` | hand outlines of a building (one job so far) | a session, by hand | the prototype | none in product code |
| `bt-cloud/proto-w1.206/` | the outside-wall prototype: runs, scores, BIM model add files, and the 100-run noise baseline (`w193-noise/`) | prototype sessions (scratch code on a branch, no PR) | the next manager | none in product code |
| `bt-cloud/proto-w1.226/`, `bt-cloud/proto-w1.228/` | the first two rough lists (F-013, B-002) with their raw readings, scores and, for the first, the prototype's code as a git bundle | the manager, with Florin's yes (26 Dec 2026) | the next manager | none in product code |
| `bt-cloud/wall-tables/<job>/` | wall tables of the outside of a building, made blind by an estimator session from printed numbers only (F-007 two, F-012 one): each wall's length and height with its source, each opening's size. A second opinion, not a reference | the manager, with Florin's yes (26 Dec 2026) | the manager, against our BIM model | none in product code |
| `bt-cloud/real-run-*` | drawing reader runs on real plans: traces and summaries | `tools/real_run.py --upload`, `tools/expert_run.py` | the manager | `tools/real_run.py` (`s3paths.uri("real_run")`) |
| `bt-cloud/backup-2026-12-28/`, `bt-cloud/backup-2026-12-30/`, `bt-cloud/backup-2026-12-30-night/` | what stood only on the sessions' own machines: readings, the AI's answers, scripts, code bundles. One folder a session (`manager/`, `dev-*/`, `tester-*/`, `measurer-*/`, `checker-*/`), each with a README and SHA256SUMS. **A `reference/` folder in it holds sealed measures: never opened by a developer.** That is a rule, not a lock | each session, with Florin's yes (30 Dec 2026) | the manager, to restore; a developer only the folder its brief names | none |
| `bt-cloud/regression-inputs/<house>/` | what a replay needs, copied once: for 16 P houses (33 floors, read with `dcd6f546`) and F-012 (read with `da9e5275`) one saved run each: the pages used, the settings, the AI's raw answers, what code had found; a README and SHA256SUMS. P-020 and P-022 hold no AI answers, as they stopped at the scale. **No score, reference, key or take-off in it** | the runner session, with the architect's yes (31 Dec 2026; Florin gave the architect the yeses for new folders in S3 that day, not for deleting, moving or overwriting) | the runner session, for the replay (W1.486) | none yet |
| `bt-cloud/runs/<house>/<run>/` | every run of the tool on a real house, one new folder each ([below](#every-run-keeps-itself-w1494); Florin, 31 Dec 2026: every run is kept; ticket 464). Those of 31 Dec 2026 were kept by hand and stand in `runs/LIST-2026-12-31.md`. **No score, reference, key or firm's own line in it** | `evals/keep.py`, in the session that runs: new folders only, up to 10 MB each, with no yes each time (ADR 0241) | the runner session; the manager | `evals/keep.py` (the list) |
| `bt-cloud/score-463/`, `bt-cloud/outside-score-476/`, `bt-cloud/measure-482/` | the scoring scripts with their hashes, sealed before the readings; our own measures: P-022 at 1:100, and four harvested practice jobs. **Shut to every developer and to the runner session**: a rule, not a lock | the scoring session, with the architect's and the manager's yes (31 Dec 2026) | the scoring session only | none |
| `bt-cloud/old/` | older versions of the take-offs, copied there; history that nothing reads, **never scored**. No new copy goes here: the bucket's object versions are the history now | the manager, with Florin's yes | nobody, unless tracing history | none |
| `planning-sets/P-0xx/` | drawings of new houses from public planning applications, one folder a job, with `index.csv` (council, reference, file, title, size, hash), written last. **Not the golden set and not a firm's**: no take-off beside it, its own ids. For blind tests of the drawing reader only ([the sets](evals.md#which-jobs-may-we-tune-on)). P-030 to P-049 are other kinds of job: refurbishments, extensions, fit-outs, small blocks; half of them stay shut (ticket 392). They hold names and addresses: never repeated in git, a report or a file name (Florin, 29 Dec 2026) | the Planning-harvest Director, another project of Florin's, and nobody else | the checker (does it fit?), then the blind test; the runner and the scoring session, the known and the practice jobs only; no developer. Read with the cloud environment's own AWS user, `builders-claude` (tried 29 Dec: it reads this folder, and the Director writes it with the same user). The everyday login `bt-session` is not let in: `tools/aws/everyday-policy.json` does not list this folder (P389) | none in product code |
| `drawings/<job>/` | the firms' drawings (PDF), the pilot's jobs too ([ADR 0258](../../decisions/0258-who-reads-the-firms-drawings-is-our-decision.md)). The runner and the scoring session may open those of B-002, B-004, F-002, F-008 and F-013 (Florin, 31 Dec 2026): drawings only. B-004's papers on the scope of work: one session apart, once, and nothing with prices ([ADR 0283](../../decisions/0283-one-session-makes-a-scope-page-from-a-firms-sheet.md)) | the firm, through its upload | the drawing reader runs, the estimator team, the prototype | `tools/real_run.py` (a job list names the files) |
| `bt-cloud/ideal-tagged-v2/` | the ideal set: the firm's take-off cleaned by fixed rules | by hand from Florin's own terminal with the `bt-answer-key` profile (cleaning by fixed rules) | the answer-key builder only | `evals/drawn.py`, `evals/drawn_set.py` (`--golden`) |
| `answer-key/` | the place for the firms' own take-offs (where they sit today is not recorded in git) | the firm, Florin | the answer-key builder only (a scope check against the firm's rows, ADR 0111; the ideal set's cleaning) | none (read by hand) |
| `jobs/` (beside `takeoff/`, not under it) | the second firm's past jobs: quotes and drawing packs (ADR 0051); shared with the estimate product | the estimate product | the estimate product; of our sessions, the answer-key builder only | none |

Also under `bt-cloud/`, from earlier work and named in other design pages: `survey-w1.162/`,
`profile-w1.169/`, `ifc-target/`, `market/`, `extract-root/`. The older top-level take-off folders
(`expected/`, `expected-v2/` to `expected-v6/`) stay where they are, as history (Florin, 22 Dec: "Old can stay"); their
copies are in `old/`. Nothing reads either; never score from them. There are two things only: the firms' take-offs
and our calibrated take-offs in `calibrated/` (Florin, 22 Dec). No folder beside `calibrated/` holds another version
of them.

## Every run keeps itself (W1.494)

Each run of ours on a real job is in S3 with nobody having to think of it. Why so: [ADR 0241](../../decisions/0241-every-run-keeps-itself.md).

```mermaid
flowchart LR
    c["evals.keep run<br/>FOLDER RUN --house ID"] --> t{"a new folder in S3:<br/>begun.json"}
    t -->|"no storage"| no["refused: nothing is run"]
    t --> r["the run command,<br/>as it is"] --> e["draft, a question,<br/>a failure, or broken off"] --> k["a copy beside RUN:<br/>its files, their hashes,<br/>its record"]
    k --> s{"sent, each file<br/>only where none is"}
    s -->|"yes"| ok[("runs/ID/TIME-COMMIT-WHAT/")]
    s -->|"no"| loud["NOT KEPT, said loudly;<br/>ends with 3;<br/>evals.keep again"] --> s
```

```
uv run python -m evals.keep run FOLDER RUN --house P-009 [--reading 2] [--answered-by person|test] [--code CHECKOUT] [--no-answer] [--read-again FLOOR] [--model NAME]
uv run python -m evals.keep replay P-009=SAVED_RUN ... --out OUT [--of P-009=KEPT_FOLDER] [what evals.replay takes]
uv run python -m evals.keep again RUN      # or OUT: send what is not kept yet
uv run python -m evals.keep check RUN      # fetch back every kept file of it, and lay it beside its copy
uv run python -m evals.keep list           # every run in storage
uv run python -m evals.keep try            # one harmless file: does the storage refuse a second write to its name?
```

**A folder** is `<YYYY-MM-DD-hhmmss>-<commit, 8 letters>-<what>`, the time in UTC when it began (to the minute only in those kept before W1.524, which are read as ever). `<what>` is `reading-1`, `reading-2`, or `replay-of-<the kept folder whose answers it played>`.

- **One start, one folder.** A run stops at a question and is started again; each start is kept, and its record names the one it goes on from. A folder that is there already is never shared: the start waits for the next second. The one that holds a run whole, to its draft, is the last one `finished`.
- **A replay** is one folder a house, with a part for each version it played; the commit in its name is the new version's. The answers are those of the reading it names, not copied again. One broken off [goes on in the same `--out`](evals.md#replay) as a start of its own, once `again` has sent the lost one; one that was killed is never kept as finished (W1.557).

| In the folder | What |
|---|---|
| `begun.json` | written first: house, time, commit, and whether the code was committed. Alone, it says that a run began and was never kept |
| `run/` | the run's own files, byte for byte: the questions and answers of the stops, every answer of the AI as it came (`*_raw.json`), also one refused, the record of each call (`ai.jsonl`), the logs, the list with each room's outline, floor, id, m2 and warnings, the draft, the clock and the status file |
| `questions/` | every question to the AI, word for word as it was sent, with where in RUN it was asked and with which options. A script that stands before the `claude` program writes it down and hands over. Of "what is the job" only a hash: it goes with sentences of the papers |
| `files.json` | each file of the run with its hash and size, and whether it is kept. Pages and pictures are not kept: the drawings are in S3, and the same code draws the pictures again |
| `changes.diff`, `changes/` | what stood beside the commit, where something did |
| `record-<finished, waiting or failed>.json` | **written last**, so that a folder with one is whole: what the run command ended with, the AI's version by answer, the `claude` program's version at the start and every version that carried an answer (W1.548; "not told" where the answers do not say), the effort, the versions of Python and the PDF library, a hash of each drawing and each prompt, the pages, who answered at each stop |

- **What is not told is said to be not told.** The AI's version stands in its own answers, and in those on "what is the job" beside each (W1.524). The effort does not: kept is what the machine set for it, or "not told". Who answered (`person`, `test`) is said by whoever starts the run: with a new answer and no `--answered-by` nothing begins. A question with no answer: nobody.
- **Pictures** are kept by hash alone: those of a drawn house of two floors are 11 MB. The same code on the same drawings and answers draws them again, byte for byte, and asks the same questions (a test holds that); so the record names the commit, each drawing's hash, and the versions of Python and of the PDF library. A picture whose hash is another one later is "another picture", never the same.
- **Only what the run itself wrote.** A file in another place of RUN is not sent, and is named on the screen: a score or a reference never goes along. What the screen said of a reading is not kept, as a question there may hold words of the job's papers. Of code from before W1.503 the answers to "what is the job" are left out for the same reason, hashes only; of a replay always, as nobody answers that there.
- **Paths** stand in the run's own files as it wrote them, so a run is made on our cloud machines, where no path holds a person's name.
- **A shut house** is refused, for a run and for a replay ([the list](evals.md#which-jobs-may-we-tune-on)).
- **The machine needs the `aws` program** in a version that knows `--if-none-match`: 1.46.3 does. With an older one the tool stops before the run; it never writes without.
- **Over 10 MB** nothing is sent: it goes to the architect, then `again --up-to MB`.
- **A file S3 says is there already**: fetched, and the same bytes are as good as sent (an answer lost on the way). Others are a fault, and said.
- **Broken off** by hand, or by a terminal that closes: the run is stopped too, and kept as failed.
- **A run killed outright** cannot save itself. Its next start is refused until `again` has sent it, as failed. The run may go on alone after its keeper was killed: `again` sends nothing while either is at work, or where that cannot be told; then a person looks, and adds `--ended`. Its machine gone, the list shows it as begun and not kept.
- **The list** is made from the names in storage: date, house, version, reading or replay, finished, waiting or failed. Kept by hand, before this: said so.
- **No command says yes to nothing.** `check` or `again` on a RUN that was never kept here, a list with no run in it, or a replay that made no rooms: each stops, or does not end with 0.
- **Not here:** a firm's own use of the product, which stays with the firm. Comparing them: [two kept runs on one page](evals.md#two-kept-runs).

**Tests:** `tests/test_keep.py`, on drawn houses with a stand-in for `aws` that refuses a second write.

## Rules

- **The firm's own lines are locked** (ADR 0104, [evals](evals.md) "Who reads what"): `bt-cloud/drawn-set-v2/`,
  `bt-cloud/ideal-tagged-v2/`, `answer-key/` and `jobs/` are read, of our sessions, only by the answer-key builder. The list is
  `ANSWER_KEY_S3` in `tools/gates.py`; a test holds it, this table and `evals/s3paths.py` together.
- **One constant.** Bucket, region and prefix names live in `evals/s3paths.py`; no other code holds the bucket name.
  `tests/test_s3paths.py` checks the constant matches this table. The plain judge's expected set (`--expected`) and `expected_set.require` copy through `s3paths.local_dir`; the pair judge, the ledger and every `--golden` take a local folder, which only the answer-key builder may copy from S3 (profile `bt-answer-key`);
  `tools/real_run.py` (also used by `tools/expert_run.py`) copies the files its job list names with its own
  `aws s3 cp`, and refuses any address outside `takeoff/` (`s3paths.in_bucket`), as `local_dir` does.
- **Copies are fresh and stay outside the repo.** `s3paths.local_dir` copies an `s3://` folder into a new, empty temp
  folder (`<tmp>/bt-s3-*/`) on every call, so a file withdrawn in S3 is never read from an old copy; never into git.
- **The calibrated take-offs are the default.** `evals.expected_set.require(None, ...)` and
  `python -m evals.expected_judge` without `--expected` read `calibrated/`; an unapproved or changed job is refused.
- **Holdout never read:** F-003, F-006, F-010. Of B-001 and B-003 the firm's own take-offs are never read; their drawings are read by the sessions that measure, run and score them, and by everybody once that one score is told (ADR 0279).
