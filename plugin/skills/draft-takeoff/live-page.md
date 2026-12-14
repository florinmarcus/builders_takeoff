# The live page: the customer follows the job and answers there (ADR 0071)

The page is `live-view/index.html` at the plugin's root (two folders up from this file). Installed as an app in the
Claude desktop app, it reads `~/Take-offs/<job>/` itself and saves the customer's answers there. Nothing passes
through you: never copy trace lines to the page, and never write an answer yourself.

```mermaid
flowchart LR
    run["the run<br/>(plain code)"] -- "trace.jsonl, qN.png" --> folder[("~/Take-offs/JOB/")]
    folder --> app["live page app<br/>(reads every 2 s)"]
    app -- "Yes, typed or spoken words:<br/>one line in answers.jsonl" --> folder
    folder -- "the run waits on it" --> run
```

## First job on this computer: publish the firm's own copy

The page can read the folder only when it belongs to the firm's own Claude account (the platform allows file access
to no one else's), so you publish it here, once:

1. Look for `~/Take-offs/live-page.json`. It holds `{"url": "<artifact url>"}`? The page is published: go to step 4.
2. Publish `live-view/index.html` with the `Artifact` tool: `file_path` that file, `icon` "chart", capabilities
   `{"desktop": {}, "dictation": {}}`. No other capability: the page needs no database and no comments.
3. Write the url to `~/Take-offs/live-page.json` (make the folder if it is missing).
4. Open the page beside the chat (`Artifact`, `action` "open", that url) and tell the customer, in one short
   message: "Click Install as app, open the app, then Allow access to Take-offs. Your jobs show there and you answer
   my questions there." Wait for their "done" once; on later jobs, skip this message.

No `Artifact` tool here, or the publish is refused? Stop before the run and tell the customer plainly: the live
page is needed to answer the questions, and it could not be published from this app. Do not carry answers from the
chat into `answers.jsonl` yourself: that is the hand step this page removes.

## While a job runs

- Start the run with the job folder under `~/Take-offs/` (the run writes `trace.jsonl` there as it goes).
- When it reaches the clarifying questions it waits on `answers.jsonl` by itself. You do nothing on the page.
  Tell the customer once in the chat: "Questions are waiting for you in the Take-off live app."
- Never answer a question for the customer, never "accept the recommended answer" for them (ADR 0045 point 4).
- A bad line in `answers.jsonl` stops the run with the line number. Tell the customer what it says; do not edit the
  file yourself.

## What goes on the page

Only what the run writes to the job folder: plain-word steps, the question, its drawing piece, the final take-off.
The folder stays on the customer's PC (ADR 0046 point 4).
