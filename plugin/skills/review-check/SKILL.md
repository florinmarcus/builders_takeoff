---
name: review-check
description: Check a draft take-off review file (review.v1.json, review.v2.json ...) with plain Python, standard library only. Use when the user asks to run the review check, test the review check, or check a review file. Prints ok or the problems in plain English.
---

# Review check (runtime kit, W1.5a)

This skill proves the review file check runs here, in the Claude app (ADR 0006). It is plain code. It reads no
drawings and makes no take-off.

## What to do

1. Run the check on the bundled example, from this skill's folder:

   ```
   python3 run_check.py
   ```

2. Show the user the output exactly as printed. The first line names the Python version. The last line is `ok`,
   or the problems are listed one per line.
3. If the user asks to try a broken file: copy the `example` folder somewhere you can write, change one value in
   the copy (for example line 5.1's `unit` to `"sq m"` in `rear-extension.v1.json`), then run `python3 run_check.py <that folder>` and show
   the problems.
4. If Python is missing or the script fails to start, say so plainly and show the error. Do not install anything.
   Do not fix the code.

## Rules

- Never change the files in this skill's folder.
- The example is a made-up job. Never put a firm's files here.
- No price, no quote, no email.

Files: `run_check.py` (the runner), `takeoff/` (a copy of the core check, kept the same by a test),
`example/` (the made-up rear extension, versions 1 and 2, named `rear-extension.v1.json` and
`rear-extension.v2.json`; the runner reads them as `review.v1.json` and `review.v2.json`).
