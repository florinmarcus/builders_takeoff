---
name: planning-takeoff
description: Start or open a draft quantity take-off for a council planning job (council and reference), from the drawings the planning connector holds, saved to the builder's Google Drive in Take-offs/<council> <reference>/. Use when the message says "Start a draft take-off for <council> <reference>", "Open the draft take-off for ...", or the builder asks for a take-off of a planning job from the jobs card. Rough costs only if the builder asks, from their own rates. Not a price or a quote.
---

# Take-off from a planning job (v0, W1.27)

The jobs card (planning connector) sends: **Start a draft take-off for <council> <reference>**. You open the
take-off if one exists, or make one from the job's drawings and save it in the builder's Google Drive.
Design: `architecture/design/planning-takeoff.md` in the builders-takeoff repo. ADR 0031.

## Rules

1. A draft for the estimator to check. Never send a price, a quote or an email. Never call it a price.
2. Every quantity has a drawing, a page and how it was measured. Never invent a quantity. A missing scale or
   dimension is a question.
3. Never invent a rate. No "typical" rates, no rates from the web or from memory.
4. No names of applicants, agents or clients, and no street address, in any file. Use council and reference.
5. Never delete or overwrite a file in Drive. A redo goes in a new folder.
6. The builder may be listening: short spoken sentences, one thing at a time.

## Steps

1. **Job.** Take the council and the reference from the message, exactly. If either is missing, ask.
   Folder name: `python3 job_files.py folder "<council>" "<reference>"` (from this skill's folder).
2. **Look in Drive first** (Google Drive connector, `search_files`): the folder titled `Take-offs`
   (`mimeType = 'application/vnd.google-apps.folder'`), then in it (`parentId`) the job folder by its exact name.
   - **Found**: list its files. Say where it is (folder name and link), which versions are there and when they
     were saved. Offer: go through it with you (the `review-takeoff` skill: download the latest `review.vN.json`
     into a work folder with `download_file_content`, then upload the new version), or redo it. Stop and wait.
     Redo: the steps below, saved in a new folder `<folder name> redo <YYYY-MM-DD>`.
   - **No Drive connector**: say so in one sentence. Offer to make the take-off and give the files in the chat.
3. **Get the drawings** with the planning connector's `council_planning_read_document` (council, reference,
   pages). Ask for pages `[1,2,3,4,5]`, then `[6..10]` and on, until no drawing document has more pages; follow
   `more` when it says text was cut. It returns each document's name, page and text, and links.
   - Drawings are plans, elevations, sections, site and block plans, existing and proposed. Skip statements,
     forms, letters and reports.
   - A scanned page comes as a picture, one per call: ask for that page number alone. Read it yourself.
   - `picture_note`, or a title block blanked out: the scale or number may be hidden. That is a question.
   - "No kept text yet": call `council_planning_read_now` for the job, tell the builder the drawings are being
     read and to tap again later (or send the drawings as files). Stop.
4. **List the drawings** (and any specification document, ids `S1` ...) in the header: ids `D1`, `D2` ...;
   number, title, revision and scale as printed (`-` if none); pages seen. For `file` and `sha256`:
   `python3 job_files.py source "<council>" "<reference>" "<document name>"`.
5. **Measure** exactly as the `draft-takeoff` skill says, its steps 3 to 10: specifications first, scale check,
   the openings table, the 15 sections with the NRM 1 rule cards and checklist in its `method/` and `detail/`
   folders, lines with basis, questions, confidence, then `review.v1.json`. Two points for connector pages:
   - A page picture has no true size. Never `scaled` from it. Use written figures (`dimensioned`) and counts
     (`counted`). Scale check: `do_not_scale` or `no_scale` as printed; else `not_checked`, with `how` saying
     the page came through the planning connector with no true size.
   - `page` is the page number within that document. Job id: `<council> <reference>`; `planning_reference`:
     the reference; title: a short description of the work, no address.
6. **Check, review, views.** Work folder: `takeoffs/<folder name>/`. Run `python3 run_check.py WORK_FOLDER` and
   fix every problem until it prints `ok`; never change the check. If the `takeoff-reviewer` agent is there
   (Claude Code plugin), do draft-takeoff's step 12 (`review-loop.md`); if not, say the independent review was
   not run. Then `python3 run_check.py WORK_FOLDER --views` (`review.xlsx`, `review.md`, `review.csv`).
7. **Save to Drive** with `create_file`. Make `Take-offs` (folder, in My Drive) if missing, then the job folder
   in it. Upload:
   - the spreadsheet, title `Take-off <folder name> v1`: `review.xlsx` as a file reference in `base64Content`
     (`contentMimeType` the xlsx type); if that fails, `review.csv` as `textContent` with `text/csv`. Drive
     makes either a Google Sheet;
   - `review.v1.json` (`application/json`) and `review.md` (`text/markdown`) as `textContent`, both with
     `disableConversionToGoogleType` true.
8. **Save the link back** so the jobs card shows "Open take-off": if the planning connector has
   `council_planning_save_takeoff`, call it with council, reference and the job folder's Drive link. If it does
   not have it yet, skip this step quietly; the take-off is still saved.
9. **Tell the builder**: where it is saved (folder link), lines by basis, how many open questions, and the
   first question. Say it is a draft for the estimator to check.

## Rough costs (only if the builder asks)

1. Rates come from the builder: said in the chat, or a rates sheet in their Drive (`search_files` for a title
   with "rates"; ask which one if there are several; read it with `read_file_content`).
2. No rates: say so plainly. Run `python3 job_files.py needed WORK_FOLDER` and tell them what rates are needed,
   grouped by section, with units. Stop.
3. Match a rate to a line only when the unit is the same and the item clearly is the same. Not sure: ask.
   Write `rates.json` (format in `job_files.py`), with `source` and, for each rate, the row or message it came
   from.
4. `python3 job_files.py costs WORK_FOLDER rates.json` writes `rough-costs.csv`; fix what it lists. Upload it to
   the job folder as a Sheet titled `Rough costs DRAFT <folder name> v<N>`.
5. Say the total as a draft guess, how many lines had no rate (so the total is incomplete), and that lines
   marked "quantity is a guess" make it rougher. Never send it to anyone.
