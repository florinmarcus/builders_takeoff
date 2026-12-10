# 0045. The plugin runs a job on a live page and grills the estimator one question at a time

Date: 2026-12-10. Status: **accepted** 2026-12-10 by Florin (grill session, 11 questions, "Yeah").
Changes ADR 0038 point 1: questions go one at a time, top down, not in batches of five. Builds on ADR 0001 (two
environments), ADR 0042 (no model on our servers). Design: [live view](../architecture/design/live-view.md).

## Context

The grill (experiment log E8, `evals/grill.py`) asks one question at a time, top down: the job's story, the big
figures, then the gaps, biggest first. With perfect answers it lifted matched-work closeness from 70% to 79% on six
work jobs; the old batch of questions lifted it to 74%. A run takes minutes on a small job and an hour or more on a
big one. Today the customer sees nothing while it runs, and the answers have nowhere to point at.

## Decision

1. **The plugin is the product.** Every customer installs it in the Claude desktop app. It works in a job folder on
   the customer's PC. Nothing runs on our servers.
2. **Start:** the customer points Claude at a folder of drawings. (Starting from a planning application comes later.)
3. **While it runs:** short lines in the chat, and a live page in Claude with
   - the train line: the stations (read drawings, rooms, house, grill, take-off) and which one the run is at;
   - an overall bar with a rough time left ("56%, about 20 minutes left");
   - live activity in plain words ("Reading drawing 12 of 40: first floor plan").
4. **When the reading is done, Claude always waits** for the customer, and sends a notification. It never answers
   its own questions.
5. **The grill:** first a short intro, a few lines: what we understand, what the drawings make clear, how many
   questions are left to clarify. Then one question at a time in the chat, each with a recommended answer. The page
   shows the piece of the drawing the question is about, with what we measured drawn on it, and a link to open the
   whole drawing. Answers are given in the chat, as words or a figure.
6. **The take-off:** a table on the page, each line linked to the drawing it came from, the lines the grill changed
   marked "was 98, now 230"; and an Excel file in the job folder. The agreed changes go into the take-off in code.
7. **The page lives only while the job runs.** The record is the data in the job folder (the trace, the house, the
   grill, the take-off); the page can be rebuilt from it at any time.
8. **Tracing:** every step writes what it is doing and what it found, as it goes, to a trace file in the job folder.
   The page reads only that file.

## Options considered

- Answer the questions on the page (buttons): later; the chat works by voice and on a phone.
- Let Claude go on alone with its own recommended answers: rejected; assumed answers bring back the guessing.
- Keep a page per job after the run: rejected; the data is the record, the page is a view.

## Consequences

- Each extract step gets trace events (a small change per step); `progress.json` stays for the route.
- The grill prompt gets a new version with the short intro (`grill_asker.v2.md`).
- How a page in Claude updates live from a file on the PC is to be found out before building (design, open).
