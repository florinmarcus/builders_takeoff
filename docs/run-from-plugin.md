# Run takeoff v1 alpha from the plugin (P100, ADR 0026)

Run version 1 alpha (1.0.0-alpha.1) the way a firm will use it: the plugin installed in Claude Desktop, a job folder open, one
sentence typed.

```mermaid
flowchart LR
    i["1. install once<br/>marketplace + plugin"] --> o["2. open the job folder<br/>in Claude Desktop"]
    o --> t["3. 'start the takeoff<br/>from the drawings'"]
    t --> l["4. the document list<br/>builder says yes"]
    l --> m["5. measure, check,<br/>independent review<br/>(up to 3 rounds)"]
    m --> x["6. review.xlsx<br/>+ questions"]
```

## 1. Install (once per laptop)

The marketplace is the repo folder itself: `.claude-plugin/marketplace.json` (name `takeoff`) lists `./plugin`.

**Claude Desktop** (a Code session; the slash commands are the same as the CLI's):

```
/plugin marketplace add <repo folder>
/plugin install builders-takeoff@takeoff
```

`<repo folder>` is the full path of your builders-takeoff clone, for example `C:\work\builders-takeoff`.
Start a new session after installing. Check: `/plugin` lists `builders-takeoff` 1.0.0-alpha.1, and `/agents` lists
`takeoff-reviewer`. (Guess: Desktop may also offer the same in a Plugins screen in Settings; the slash commands
always work.)

**CLI equivalent** (writes to the same user config, so Desktop sees it too):

```
claude plugin marketplace add <repo folder>
claude plugin install builders-takeoff@takeoff
```

Before a run, check the plugin and the marketplace from the repo folder:

```
claude plugin validate ./plugin
claude plugin validate .
```

Both say "Validation passed" (one warning: no icon; harmless).

## 2. The job folder

Make a fresh, empty folder for the run's outputs and open it in Claude Desktop. Two layouts work:

```
job/                         <- open this folder in Claude
  drawings/                   <- PDFs: plans, elevations, sections, a spec or construction notes,
    ...pdf                       maybe a letter or an old revision (the skill sorts them)
  progress.json               <- optional: {"url": "<live page artifact url>"} turns on the live page
```

or the drawings somewhere else (another folder, or attached to the chat): the skill asks where they are. It never
searches the whole disk. Outputs always go in the folder Claude was opened in.

Use public council planning drawings, never a firm's files (AGENTS.md rule 1).

## 3. What to type

1. `start the takeoff from the drawings`
2. When it shows the list ("7 drawings D1-D7, 1 specification S1, skipped 2 letters; is that everything and the
   latest revisions?"): `yes, that's everything` (or a correction: `D4 is out of date, use the one in the email`).
3. At the end: `open the workbook` or `go through the questions with me` (step 2, the review-takeoff skill).

## 4. What the builder sees

- The document list, sorted by kind, with old revisions and duplicates flagged and missing kinds as questions.
- Short progress lines while it measures section by section (and the live page moving, if `progress.json` is there).
- After the check passes: "Independent review, round 1 of 3", then the reviewer's findings by kind, the fixes
  made from the drawings, and the next round, until `ship` or round 3. Open findings become questions.
- The result: `review.xlsx` (one tab per section) first, then `review.md`, `review.csv`, `review.v1.json` and
  `loop.log.json` in the job folder; line counts by basis, rounds run and the open questions. Always called a draft.

A full run takes a while (many minutes on a real job). For a short run, use a small job (one extension, 4-8
drawings).

## 5. After a change to the plugin

1. Bump `version` in `plugin/.claude-plugin/plugin.json` and in `.claude-plugin/marketplace.json` (a test keeps
   them the same).
2. In Claude Desktop: `/plugin marketplace update takeoff`, then `/plugin update builders-takeoff@takeoff`
   (or `/plugin uninstall builders-takeoff@takeoff` and install again). CLI: `claude plugin marketplace update
   takeoff` and `claude plugin update builders-takeoff@takeoff`.
3. Start a new session; check `/plugin` shows the new version.

The marketplace reads the folder as it is on disk, so the checked-out branch is what gets installed: check out the
branch you want to install first.
