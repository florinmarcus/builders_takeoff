# Live view: a job run in the plugin (ADR 0045)

> Where am I: [map](../README.md) → plugin side → **this page**.

Status: built; the page reads the job folder (ADR 0071). A person still has to try it installed (P100). The customer watches a take-off form, is grilled one question at a time, and gets the
take-off. The page is a view of the trace file; the data in the job folder is the record.

```mermaid
flowchart LR
    cust(["Customer"]) -- "draft a take-off<br/>from this folder (chat)" --> plug["Plugin skill"]
    plug --> route["Route steps<br/>(plain code + Claude reading)"]
    route -- "events, questions, qN.png" --> folder[("~/Take-offs/JOB/<br/>trace.jsonl, takeoff.csv")]
    folder -- "read every 2 s" --> page["Live page app"]
    page -- "each question" --> cust
    cust -- "Yes, typed or spoken" --> page
    page -- "one line" --> ans[("answers.jsonl")]
    ans -- "wait_answer" --> route
```

Claude starts the job in the chat and says once that questions wait in the app. It relays nothing: questions and
answers go between the run and the page through the job folder only (ADR 0071).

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

ADR 0047, 0071: answered in the app (Yes button, text box, microphone), saved to `answers.jsonl`; the run reads it
and goes on. Nothing is answered in the chat.

1. Intro, a few lines on question 1's card: what we understand; what the drawings make clear; how many questions.
2. One question at a time on the page, with a recommended answer ("Yes" accepts it) and its drawing piece.
3. At the end: the changes listed on the page, "Proceed with these changes?", answered there like any question. On
   yes, code puts them into the take-off.
4. The run always waits for the customer between steps 1 and 3; the chat says once that questions are waiting
   (an app notice is P169).

## Trace events (one JSON line each)

`{"t": time, "station": "rooms", "pct": 41, "say": "Found 9 rooms on the ground floor plan", "ref": "P003"}`.
Plain words only, no firm text beyond drawing titles; the file stays in the job folder (rule 1, ADR 0041).

A route that stops (W1.50, [extract](extract.md#the-route-end-to-end-w150)) writes one event at the stage's
station with `"state": "stopped"` and `"questions"`: the test 1 misses not accepted, or a refused house's problems.
The run does not wait; the person answers by a fixed scan or an accept file and runs again. The page shows the
words, not yet the list (P174). The house route's stages: inventory and test 1 at "building", before the house;
review file at "draft take-off", after the draft.

## The bridge between page and run (W1.41, ADR 0071, built)

```mermaid
flowchart LR
    run["the run<br/>evals/live.py, grill human"] -- "trace.jsonl, job.json,<br/>qN.png, takeoff.csv" --> f[("~/Take-offs/JOB/")]
    f -- "read every 2 s<br/>(desktop.fs, full-access)" --> page["live page app<br/>plugin/live-view"]
    page -- "append {t, q, text}" --> a[("answers.jsonl")]
    a -- "wait_answer: fails closed<br/>on a bad finished line" --> run
```

The page reads the folder itself; nothing passes through Claude. The firm's Claude publishes the page once (the
platform gives file access only to an artifact of the viewer's own organization), as `live-page.md` in the
draft-takeoff skill says. Without full-access the page shows one button (install, allow, or open permissions) and
nothing else.

1. Layer: the edge (the page) and the run's reader. No stage changes.
2. State: `answers.jsonl`; its rule `extract.trace.answer_problems`, run first by its reader `wait_answer`.
3. Rule: one line is `{"t": time, "q": whole number from 1, "text": not empty}`; the page writes only that.
4. Names: `answer_problems`, `live-page.json`; files as before.
5. Two jobs: no; the db source is gone, the folder source replaces it.

Tests: `pytest -m ui` (node and playwright) runs the page's UI checks and a question round trip on a fake
`~/Take-offs`: the run asks, the page shows it, a scripted customer answers Yes then types, the run reads both.

## Open

- Settled by ADR 0046: the page is one Claude artifact installed as a desktop app; it watches `Take-offs/`, lists every job (station, percent, time left, 'waiting for you'), and opens a job's live view; one chat per job.
- To test: whether the app can open by itself when a job starts.
- Time left: from the time per drawing so far on this job, marked "about".
