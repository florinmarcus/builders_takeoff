# Take-off from a planning job (W1.27)

> Where am I: [map](../README.md) → plugin side → **this page**.

The builder taps a button on a job in the planning connector's jobs card. Claude, with this plugin, makes a draft
take-off from the job's drawings and saves it in the builder's Google Drive. [ADR 0031](../../decisions/0031-takeoff-from-a-planning-job.md).
Skill: [plugin/skills/planning-takeoff/SKILL.md](../../plugin/skills/planning-takeoff/SKILL.md). The card side:
planning-harvest `architecture/design/outreach.md` section 3 (W3.62 there).

```mermaid
flowchart LR
    j["jobs card: job row<br/>(planning connector)"] --> q{"take-off link<br/>saved for this job?"}
    q -->|no| st["'Start take-off':<br/>message to Claude"]
    q -->|yes| op["'Open take-off':<br/>opens the Drive link"]
    st --> sk["planning-takeoff skill<br/>(Claude, builder's plan)"]
    sk --> ex{"Drive: Take-offs/<br/>&lt;council&gt; &lt;reference&gt;/<br/>already there?"}
    ex -->|yes| say["say where it is;<br/>offer review or redo"]
    ex -->|no| rd["council_planning_read_document<br/>pages, text, scanned page pictures"]
    rd --> m["draft-takeoff steps 3-10:<br/>specs, scale, openings,<br/>15 sections to NRM 1 cards,<br/>questions, confidence"]
    m --> chk{"run_check.py<br/>ok?"}
    chk -- problems --> m
    chk -- ok --> gd[("Drive: Take-offs/&lt;council&gt; &lt;reference&gt;/<br/>Sheet + review.v1.json + review.md")]
    gd --> sv["council_planning_save_takeoff<br/>(planned, not built: skipped if absent)"]
    sv -.-> q
```

## The message

The card's "Start take-off" button sends exactly:

```
Start a draft take-off for <council> <reference>
```

for example `Start a draft take-off for Hertsmere 26/1654/HSE`. The skill also answers
`Open the draft take-off for <council> <reference>` (looks in Drive, says where it is). A test keeps both phrases
in the skill's description (`tests/test_planning_takeoff.py`).

## Steps and code

| Step | Where |
|---|---|
| Folder name `<council> <reference>`, with `/ \ : * ? " < > \|` as `-` (`26/1654/HSE` becomes `26-1654-HSE`) | `job_files.py folder` (`folder_name`) |
| Look for `Take-offs/<folder>` in Drive; found: say where, offer review (`review-takeoff`) or redo in `<folder> redo <date>` | skill step 2 (Google Drive connector) |
| Read drawing pages: 5 page numbers a call, one scanned page picture a call | skill step 3 (planning connector) |
| Drawing `file` and `sha256` for the header: a source key (P110) | `job_files.py source` (`source`) |
| Measure: the same rules as step 1; never `scaled` from a page picture (no true size) | `draft-takeoff` steps 3-10 (specs, NRM 1 rule cards); its review loop where the agent exists |
| Check, views | `run_check.py` (bundled core copy) |
| Save: `review.xlsx` (or `review.csv`) as a Google Sheet, `review.v1.json`, `review.md` | skill step 7 (`create_file`) |
| Save the Drive link back for "Open take-off" | planned `council_planning_save_takeoff` (planning-harvest W3.62) |

## Rough costs (only when asked)

```mermaid
flowchart LR
    ask["builder asks<br/>for rough costs"] --> r{"rates given in chat,<br/>or a rates sheet in Drive?"}
    r -->|no| need["say so; list the rates needed<br/>job_files.py needed"]
    r -->|yes| map["Claude maps a rate to a line:<br/>same unit, clearly same item;<br/>not sure: asks"]
    map --> rj[("rates.json<br/>source + 'from' per rate")]
    rj --> c{"job_files.py costs:<br/>ref known, same unit,<br/>number above 0, source?"}
    c -- problems --> map
    c -- ok --> out[("rough-costs.csv:<br/>DRAFT GUESS banner,<br/>blank where no rate,<br/>total says if incomplete")]
    out --> gs["Drive: Sheet<br/>'Rough costs DRAFT ...'"]
```

- Never a rate from memory or the web. Arithmetic in plain code, not by the model. Never sent.
- Lines with basis `assumed` are marked "quantity is a guess". Provisional sums are not asked for a rate.

## Limits now

Parking lot P110 to P114: source key instead of a file hash, Florin's Drive only, no tool yet to save the link
back, step 2 needs a download and upload by hand in the chat, rough costs only as a CSV made into a Sheet.
