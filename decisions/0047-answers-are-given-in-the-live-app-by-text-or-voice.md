# 0047. Clarifying questions are answered in the live app, by button, text or voice

Date: 2026-12-10. Status: **accepted** 2026-12-10 by Florin (grill, Q16: "Wow, that would be fantastic").
Changes ADR 0045 point 5 (answers in the chat). Builds on ADR 0046 (one installed app for all jobs).

## Context

Watching a job in the app and answering in a Claude chat means switching windows for every question. With many jobs
at once it is clumsy.

## Decision

1. **The app is where the customer answers.** Each waiting question is a card with the drawing piece, a "Yes" button
   (the recommended answer), a large text box for anything else, and a microphone button (the app takes dictation).
2. **What the customer types or says goes to Claude word for word**, saved in the job folder (`answers.jsonl`).
   Claude, waiting on that job, reads it, works out what it means, and goes on; a follow-up appears on the same card.
3. **The chat is where a job starts.** It stays the record of the job's conversation.
4. With many jobs, the customer goes down the app's list and answers whichever waits.

## Consequences

- The run waits on `answers.jsonl` in the job folder (plain code), not on a chat message.
- The station is shown as "Clarifying questions" (Florin, Q15).
- To test: dictation in the installed app on Windows.
