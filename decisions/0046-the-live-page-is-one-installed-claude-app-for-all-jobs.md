# 0046. The live page is one installed Claude app for all jobs; one chat per job

Date: 2026-12-10. Status: **accepted** 2026-12-10 by Florin (grill, Q12 and Q13). Settles the open point of
ADR 0045 (how the page updates live from the customer's PC).

## Decision

1. **The live page is a Claude artifact installed as a desktop app** from the Claude desktop app (Windows or Mac).
   Installed, it reads files on the PC and can notify. We publish it once; each customer installs it once.
2. **One app for all jobs.** It watches one folder (`Take-offs`), one sub-folder per job, and lists every job with
   its station, percent, time left, and "waiting for you" when the grill needs the customer. Clicking a job opens its
   live view (ADR 0045). Several jobs may run at once.
3. **One chat per job.** The grill for a job happens in that job's own Claude chat; the app links to it.
4. **Any Claude on that PC may run the job** (the Claude desktop app with our plugin, or Claude Code): the app reads
   only the trace file the run writes. The firm's data never leaves the PC.

## Options considered

- A panel inside the chat (MCP App): scrolls away with the chat, reported not rendering in Claude desktop.
- A plain artifact, not installed: cannot read the job folder.

## Consequences

- Phone alerts use Claude's own notification, not the app's (the app notifies on the PC).
- To test first: whether the app can open by itself when a job starts.
