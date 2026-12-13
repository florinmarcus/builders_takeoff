# Discovery: the Dropbox map

> Where am I: [map](../README.md) → [loop](loop.md) → **this page**.

A read-only map of a firm's Dropbox, kept on the firm's machine (W2.5, [ADR 0015](../../decisions/0015-discovery-dropbox-map.md)).
Code: [tools/dropbox_map.py](../../tools/dropbox_map.py). Steps for Florin: [docs/discovery-howto.md](../../docs/discovery-howto.md).

```mermaid
flowchart LR
    key["read-only key<br/>files.metadata.read<br/>(typed at the prompt,<br/>memory only)"] --> scan["scan"]
    scan -->|"list_folder (recursive)<br/>list_folder/continue<br/>only these two calls"| dbx[("firm's Dropbox")]
    scan -->|"each page + cursor,<br/>one transaction"| db[("registry.sqlite<br/>on the firm's laptop")]
    rules["rules.json<br/>(editable on the day)"] --> cls["classify"]
    db --> cls --> db
    db --> ask["ask: jobs, types,<br/>largest, files, golden"]
    db --> mark["mark --golden"]
    scan -->|"start, pages, waits,<br/>errors, finish or stop"| log["discovery-run.log<br/>(next to the registry)"]
    db --> status["status<br/>(run first)"]
```

## Scan: safe on a huge Dropbox

```mermaid
flowchart TB
    s["scan"] --> c{"cursor saved?"}
    c -- no --> l["list_folder"]
    c -- yes --> n["list_folder/continue"]
    l & n --> p["save page and cursor"] --> m{"has_more?"}
    m -- yes --> n
    m -- no --> k["classify, then the check:<br/>files, folders, GB, by type,<br/>share not classified"]
    n -. "429 or 5xx" .-> w["wait Retry-After, at most 600 s<br/>(or 2, 4, 8 ... s), up to 8 tries"] -.-> n
    n -. "network, timeout,<br/>cut-off answer" .-> w
    n -. "401: key expired" .-> stop["stop; run again with a new key:<br/>it carries on from the cursor"]
    n -. "certificate not checked" .-> cert["stop at once:<br/>--ca-file fix, no retry"]
```

- **Metadata only.** Path, name, extension, size, modified date, content hash, Dropbox id. No call downloads,
  uploads, moves, deletes or shares; `Dropbox.call` refuses any URL but the two listing calls, and a test checks
  that no other Dropbox URL or endpoint is in the file.
- **The key** is asked with `getpass`, kept in memory, scrubbed from error text, and never written. A test scans
  with a fake Dropbox that echoes the key in an error and checks no output or file holds it.
- **Resume.** Each page and the cursor are saved in one transaction. A rerun continues from the cursor; a rerun
  after a complete scan picks up changes since. `--fresh` starts over (golden marks are kept).
- **Trial run.** `--path /folder` lists one folder. A registry belongs to one folder; another needs `--fresh` or
  another `--out`.
- **Python 3.9 or newer**, so the Mac's own python3 runs it. `--ca-file` gives a certificate bundle when
  that Python cannot check Dropbox's certificate.
- **Team space.** `--namespace ID` sends the `Dropbox-API-Path-Root` header when team folders are missing.

## Tracing: run log, status, no empty maps (W2.8)

```mermaid
flowchart LR
    scan["scan"] -->|"makes the --out folder"| db[("registry.sqlite<br/>state: cursor, complete, root,<br/>started, last_run, finished,<br/>namespace, ca_file")]
    scan -->|"append, one line each"| log["discovery-run.log"]
    status["status"] -->|"read only"| db
    ask["ask, classify, mark"] -->|"open, never make"| gate{"map state"}
    gate -- "no file, empty, nothing listed" --> no["No map yet: run scan first"]
    gate -- "cursor not at the end" --> part["Scan not finished:<br/>run the same scan command again"]
    gate -- finished --> db
```

- **Run log.** `discovery-run.log` in the registry's folder, appended on every scan, one timestamped line per
  event: `run` (path, --out, flags), `start` (from the beginning, or carrying on), `page N` (files, folders, GB and
  seconds for that page, and the totals so far), waits and retries with the reason, `stop` with the reason
  (Stop message, Ctrl+C, an unexpected error with its type), `finish`. Metadata only. Every line goes through the
  same key scrub as error text; a test plants the key in an error and greps the log for it.
- **Status.** Read only. Finished or not; files, folders, GB; started (first page of this listing), last run,
  finished at; and when stopped early, the exact scan command to carry on (Python, script, `--out`, `--path`,
  `--namespace`, `--ca-file`; never the key). Exit 0 finished, 1 no map or empty, 2 stopped early.
- **No empty maps.** `ask`, `classify` and `mark` open the registry with SQLite `mode=ro` or `mode=rw`, which fails
  on a missing file instead of making one. A zero-byte file, a file with no tables, or a registry with nothing
  listed is "No map yet". `ask` and `classify` also refuse an unfinished map and a finished one with no files;
  `mark` accepts a part-done map. Only `scan` makes a registry, and it makes the `--out` folder first.

## Classify

Rules are data: [the defaults](../../tools/dropbox_map.py) (`DEFAULT_RULES`), or a file written by `rules` and
edited on the day.

| Field | How |
|---|---|
| document type | first matching rule: extension list, name regex, path regex. Types: drawing, takeoff, quote, spreadsheet, photo, email_export, and (P48) junk, invoice, payment, variation, contract, rams, programme, schedule, report, certificate, spec, drawing_register, archive; else other |
| job | the deepest folder whose name matches a job pattern (job number, postcode), or the folder at `job_depth`, counted from where the scan started (whole Dropbox, `/Jobs/<year>/<job>`: 3; `--path /Jobs/<year>`: 1) |
| drawing number, revision | a regex on a drawing's file name (`EX-101 Rev C`, `A-201_P2`) |

### Sample check on a real Dropbox (P48, 2026-12-03)

```mermaid
flowchart LR
    old["first rules<br/>33% other"] --> s1["count other<br/>by extension"] --> s2["sample 20-25<br/>names per rule"]
    s2 --> fix["fix and resample"] --> new["added rules<br/>~12% other"]
```

- One firm's Dropbox, 94,356 files. The first rules left 33% as `other`: two thirds PDFs, then `.jfif` photos and
  `.~qsbak` backup copies.
- The added rules come after the first ones, so they only change files that were `other`. Two exceptions run first:
  Mac and Office leftovers (`._name`, `~$name`) are `junk` whatever else their name says.
- Hand-checked samples on the fixed rules: certificate 20/20, rams 20/20, spec 19/20, payment ~17/20,
  drawing ~16/20, invoice 25/25. Order matters: `payment`, `variation`, `contract` and `rams` come before the broad
  `schedule`, `report`, `spec` and `drawing` rules; `spec` is a whole word (not in*spec*tion).
- What is left: product sheets named by brand, PDFs named by a number, short names. Names cannot sort these; the
  read step can.

### Golden set and the golden builder (W2.8, ADR 0019)

The estimator picked 16 golden cases; their files are marked golden in the registry, and `golden-manifest.csv`
(kept next to the registry) gives each one a role. [tools/golden_build.py](../../tools/golden_build.py) copies them
into the golden folder on Florin's laptop ([ADR 0019](../../decisions/0019-read-golden-files-into-laptop-folder.md)).

```mermaid
flowchart LR
    m[("golden-manifest.csv<br/>case, role, path")] --> b["golden_build.py<br/>consent? key? marked golden?"]
    r[("registry.sqlite<br/>golden marks, content hashes")] --> b
    dbx[("firm's Dropbox")] -->|"temporary link,<br/>marked files only"| b
    b --> d["F-nnn/drawings/<br/>input PDFs"]
    b --> t["F-nnn/takeoff.xlsx<br/>reference"]
    b --> a["F-nnn/answer/<br/>other references, role answer,<br/>mark-ups"]
    b --> rec[("golden.v1.json<br/>+ id map next to the folder")]
```

- Refuses any file not marked golden, before a request. Asks for consent, then a key with `files.content.read`.
- Checks every download against the registry's Dropbox content hash; a mismatch is not kept.
- A stopped run carries on. `--case` builds one case first. `--dry-run` reads nothing. `delete --yes` removes the
  golden folder and the id map.
- Non-PDF inputs (CAD) are listed, not copied. A file with the same name and content is kept once.
- golden.v2 ([ADR 0020](../../decisions/0020-golden-v2-measured-references-only.md)): only jobs with a measured
  reference are scored; one case gets its BoQ as the reference, one is listed in `left_out` (files kept, never run).
  `record --version 2 --left-out "CASE: why"` writes the new version from the files in place: no key, no download,
  every hash checked, an existing version never edited.
- Golden list fingerprints (sha256 of the file; the list itself stays on the laptop):

  | Version | Written | Cases | Scored | sha256 |
  |---|---|---|---|---|
  | golden.v2 | 2026-12-03 | 16 | 15 (1 left out) | `8329fa3dc5d532125bc259785b2956790c1c3e532713757cfe1784e5d594cacf` |
  | golden.v3 | 2026-12-03 | 16 | 11 (5 left out: no measured reference) | `fce515bef02ee8e1160905f3675ac3ee89afb6f219b69f4d505ae40f5e8de078` |

  golden.v1 has no fingerprint here: it was rewritten in place when the BoQ was copied, before `record` existed.

## Rehearsal on a mock firm (W2.6, ADR 0016)

```mermaid
flowchart LR
    mock["mock_dropbox.py<br/>writes only under /Discovery-Mock/<br/>(our test Dropbox)"] --> dbx[("test Dropbox")]
    dbx --> map["dropbox_map.py<br/>(read-only)"] --> db[("registry")]
    key[("answer-key.json<br/>made up, in git")] --> score["dropbox_score.py<br/>type, job, golden recall"]
    db --> score
    db -->|"golden marks"| read["dropbox_read.py<br/>temporary link, then text:<br/>.eml + attachments, csv/xlsx, PDF title block"]
    dbx --> read
```

- `mock_dropbox.py` builds 41 made-up files for 8 jobs (2021-2024): drawings as small PDFs with a title block, old
  revisions, CAD stubs, take-offs (csv, xlsx), quotes, emails (one holds the take-off only as an attachment), tiny
  JPEGs, duplicates and "Copy of" files, admin junk. The fence refuses any write or delete outside `/Discovery-Mock/`
  before a request is made; `teardown` deletes that folder only.
- `answer-key.json` (job and type per file, golden jobs) is made by `mock_dropbox.py key`; a test keeps it in step.
- `dropbox_read.py` is separate from the map, which keeps no download call. For now it reads only under
  `/Discovery-Mock/`; reading a firm's files needs their consent and a new ADR.
- `dropbox_score.py --read` also counts golden jobs found by the read step (take-off lines inside a picked file).
- The fence checks the path argument and every `path`, `from_path` and `to_path` in the request body.
- Scores per stage: [docs/discovery-rehearsal.md](../../docs/discovery-rehearsal.md). Only the default-rules score is
  accuracy; tuned rules show fit to this mock.

## Where the data lives

The registry holds folder and file names, which may name clients and addresses. It stays on the firm's machine or
in the firm's Dropbox, never in this repo (`*.sqlite` is ignored by git) or our servers. Tests use made-up paths.
Reading any file's content is a separate step needing the firm's consent and a new ADR (ADR 0015, decision 5).
