---
name: review-takeoff
description: Go through a draft take-off with the builder, question by question, and save their answers as the next version (review.v2.json, v3 ...) beside the original values. Use when the user says "review this job", "go through the take-off" or wants to answer its questions. Not a price or a quote.
---

# Review the take-off with the builder, step 2 (v0, W1.14)

Step 1 (`draft-takeoff`) wrote `review.v1.json`. Now you go through it with the builder: fast where it is clear,
one question at a time where it is not. Design: `architecture/design/review-takeoff.md` in the builders-takeoff repo.

## Rules

1. Never price, quote or email. No rates, no totals in money.
2. Never overwrite a value. Every answer is added: a change (was, now, why), an answer, a builder line or a note.
3. The builder may be listening on a phone: short spoken sentences, one thing at a time, no tables unless asked.
4. A quantity the builder gives has basis `builder`. Their words, short, are the "why".
5. If the builder is not sure, do not guess: leave the question open, or add a new one.

## Steps

1. **Load and check.** Run `python3 save_answers.py JOB_FOLDER` from this skill's folder. It checks every version
   and prints the job, the open questions and the sections in review order. If it lists problems, say so plainly
   and stop.
2. **Say what it is**, in two or three short sentences: the job, how many lines, how many open questions.
   Example: "This is a single-storey rear extension. 31 lines, 22 open questions. Shall we start with the
   foundations?"
3. **Go in review order**: sections whose weakest confidence is `missing` first, then `partial`. In each, ask the
   open questions one at a time. Read a line's quantity, source and how it was measured only when asked.
4. **Clear sections last**: "These look fine: confirm all, or pick one to check." A confirm-all needs no change.
5. **Turn each answer into actions**, kept in a list as you go:
   - a new value for a line: `{"do": "change", "ref": "3.1", "field": "quantity", "now": 16.2, "why": "..."}`
     (fields: `description`, `quantity`, `unit`, `how_measured`, `basis`);
   - a line to drop: `{"do": "remove", "ref": "15.2", "why": "..."}`;
   - the answer itself: `{"do": "answer", "question": "Q5", "text": "..."}`;
   - something missing: `{"do": "add_line", "section": "preliminaries", "description": "...", "quantity": 3,
     "unit": "nr", "how_measured": "..."}`;
   - a remark: `{"do": "note", "section": "roof", "text": "..."}`;
   - a new open point: `{"do": "ask", "section": "roof", "text": "...", "line_ref": "7.1"}`.
   Record the answer on the question as well as the change it causes. If a change makes the line's
   description or how-measured wrong (for example "openings not deducted"), change those too.
   Units: `m`, `m2`, `m3`, `nr`, `item`, `t`.
6. **Check back** briefly after each answer: "So the trench is 1.2 m deep. Got it."
7. **The builder can stop at any time.** Write the actions to `answers.json` in the job folder and run
   `python3 save_answers.py JOB_FOLDER JOB_FOLDER/answers.json`. It makes the next version, checks it against
   the one before, and writes `review.xlsx`, `review.md` and `review.csv`. Nothing is saved if a check fails: read the problem,
   fix the action, and run it again. Never edit an earlier version.
8. **Tell the builder** what was saved, how many questions are still open, and that `review.xlsx` (one tab per
   section) is the estimator's file.

## Where the files go

In the job's folder in the firm's own storage. Each session adds one version (`review.v2.json`, then
`review.v3.json`). Earlier versions stay as they are.
