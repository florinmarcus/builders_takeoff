# Live view: a job run in the plugin (ADR 0045)

> Where am I: [map](../README.md) → plugin side → **this page**.

Status: design, not built. The customer watches a take-off form, is grilled one question at a time, and gets the
take-off. The page is a view of the trace file; the data in the job folder is the record.

```mermaid
flowchart LR
    cust(["Customer<br/>(Claude desktop app)"]) -- "draft a take-off<br/>from this folder" --> plug["Plugin skill"]
    plug --> route["Route steps<br/>(plain code + Claude reading)"]
    route -- "events, as they happen" --> trace[("trace.jsonl<br/>job folder")]
    route --> data[("house.json, grill.json,<br/>takeoff.xlsx")]
    trace --> page["Live page in Claude"]
    data --> page
    plug -- "one question at a time" --> cust
    cust -- "yes / a figure" --> plug
```

## The page

```mermaid
flowchart TB
    subgraph page["Live page"]
        train["Train line: read drawings ● rooms ● building ○ draft take-off ○ clarifying questions ○ final take-off"]
        bar["56% · about 20 minutes left"]
        now["Now: reading drawing 12 of 40, first floor plan<br/>found 9 rooms on the ground floor plan"]
        q["During the grill: the question, its drawing piece with our outlines, link to the whole drawing"]
        t["At the end: the take-off table, lines linked to drawings, 'was 98, now 230'"]
    end
```

Stations (Florin, 10 Dec, Q14, Q15): six; the grill is shown to customers as "Clarifying questions"; the draft comes before the grill and the final take-off after it.

| Station | What the activity area says | Comes from |
|---|---|---|
| Read drawings | "Reading drawing 12 of 40: first floor plan" | pages, transcribe |
| Rooms | "Found 9 rooms on the ground floor plan" | room sizes, footprints |
| Building | "Ground floor 440 m2, first floor 327 m2" (any building: house, garage, office) | house |
| Draft take-off | "Draft take-off: 171 lines" | draft |
| Clarifying questions | the intro, then each question and answer; the draft lines each question is about are marked | grill |
| Final take-off | "171 lines; 22 changed by your answers", "was 98, now 230" on each | swap |

## The clarifying questions, from the customer's side

ADR 0047: answered in the app (Yes button, text box, microphone), saved to `answers.jsonl`; Claude reads it and goes on.


1. Intro, a few lines: what we understand; what the drawings make clear; how many questions are left.
2. One question at a time in the chat, with a recommended answer ("yes" accepts it). The page opens the drawing piece.
3. At the end: the changes listed, "Proceed with these changes?". On yes, code puts them into the take-off.
4. Claude always waits for the customer between steps 1 and 3, and notifies them when the reading is done.

## Trace events (one JSON line each)

`{"t": time, "station": "rooms", "pct": 41, "say": "Found 9 rooms on the ground floor plan", "ref": "P003"}`.
Plain words only, no firm text beyond drawing titles; the file stays in the job folder (rule 1, ADR 0041).

## The bridge between page and run (W1.41, proposed: ADR 0071)

Today the page reads only its artifact db and the run only the job folder; Claude copied events and answers across
by hand. ADR 0071 sets out two bridges (A: the installed page reads the folder itself; B: Claude ferries in a loop)
and waits for Florin's pick. Design answers for A, the recommended one:

1. Layer: the edge only (the page, an entry point). No Python stage changes.
2. State: `answers.jsonl` in the job folder; its reader `extract.trace.wait_answer` stays its one check.
3. Rules: one answer line is `{"t", "q": int, "text": non-empty}`; the page writes only that, checked by a test.
4. Names: none new; `trace.jsonl`, `answers.jsonl`, `qN.png` as now.
5. Two jobs: no; the page gets a file source in place of the db, not beside it.

## Open

- Settled by ADR 0046: the page is one Claude artifact installed as a desktop app; it watches `Take-offs/`, lists every job (station, percent, time left, 'waiting for you'), and opens a job's live view; one chat per job.
- To test: whether the app can open by itself when a job starts.
- Time left: from the time per drawing so far on this job, marked "about".
