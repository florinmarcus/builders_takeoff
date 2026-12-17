# 0095. Clean slate for the BIM-model route

Date: 2026-12-17. Status: **accepted** (Florin, 16 Dec 2026: clean the repo "as clean as a baby's belly"; 17 Dec:
"I want everything clean"; the plan CLEANUP-PLAN.md approved with his answers, relayed by the manager, W1.152).
Rests on [ADR 0094](0094-route-builds-a-bim-model.md), still **proposed**: it is Florin's direction (16 Dec) and the
only route; its formal acceptance is Florin's to give. If ADR 0094 were dropped, this ADR would need a new one too.

```mermaid
flowchart LR
    old["old route and plugin<br/>dictionary, inventory, house,<br/>draft, live page, night run"] -- "removed (git keeps it:<br/>main at a15e0c8)" --> hist[("git history")]
    keep["kept: rules, gates, scorer,<br/>expected set, line check"] --> now["one route:<br/>PDF -> BIM model -> IFC file<br/>-> quantities -> draft (ADR 0094)"]
```

## Context

Weeks of experiments left about 600 files of a route we no longer run: the data dictionary and inventory (keyset),
the house, draft v1 to v13, a prompt bench, a plugin with a live page, a night runner. Agents read them as current
and reason badly. ADR 0094 sets one direction: build a BIM model from the PDF drawings, save it as an IFC file,
measure it with code under our NRM-based rules, then draft the take-off.

## Decision

1. **One route: ADR 0094.** Code measures; the AI names only what code cannot decide; the BIM model refuses every
   bad add with a reason.
2. **Removed, not archived.** No `archive/` folder: it would still turn up in every search. Every removed file is in
   git at **main `a15e0c8`** (the last commit before the clean slate): `git show a15e0c8:<path>`.
   - Code: `extract/` (but `vectors.py`, moved to `bim/reader/`), the plugin (`plugin/`, `.claude-plugin/`), the
     take-off core's API, views, step 2, loop and house-quantities API (`takeoff/api.py`, `views.py`, `step2.py`,
     `loop.py`, `loop_w27.py`, `quantities.py`; the release tag `takeoff-house-api` names no live code), the night
     run (`tools/night.py`, `tools/night/`), the Dropbox and demo tools, 57 `evals/` modules (benches, grill, oracle,
     live runner, views), their tests and fixtures.
   - Docs: `architecture/design/dictionary/`, `method.md`, `extract.md`, `measures.md`, `parts.md`, `pieces.md`,
     `prompt-bench.md`, `improvement-loop.md`, `takeoff-loop.md`, `discovery.md`, `demo-pack.md`,
     `draft-takeoff.md`, `review-takeoff.md`, `planning-takeoff.md`, `live-view.md`, `architecture/ARCHITECTURE.md`,
     `docs/`, `examples/discovery-mock/`, `reports/`, `research/`, `research_notes/`, done briefs and old-route
     notes under `requirements/`, `CLEANUP-PLAN.md`.
3. **Moved and kept:** `ai/` (typed AI calls, from `extract/`: ADR 0063, 0064), `bim/reader/vectors.py`,
   `evals/dictionary.py` and `method/` (NRM rule cards, dictionary v2 as the node names of the expected set and the
   node judge, common words, qty-map v5 for count once). `takeoff/` keeps the line format only (review file, ADR
   0004). The sample review file is test data (`tests/fixtures/rear-extension/`).
4. **Kept unchanged:** AGENTS.md rules 1 to 10; the gates and hooks; the golden-set split and scoring in bands on
   the drawings-only set (ADR 0073, 0074, 0079, 0083); the expected set (ADR 0085, 0086, 0088) and the line check;
   S3 access and consent (ADR 0041, 0042, 0043, 0051, 0092, 0093).
5. **Superseded by this ADR** (the files leave `decisions/`; each is in git at `a15e0c8`):

| ADR | Title |
|---|---|
| 0003 | Licence: all rights reserved |
| 0006 | One take-off core, two hosts |
| 0009 | Log every tool action and every hook, with the model |
| 0010 | The GitHub review runs our own reviewer with the pinned CLI, not the action |
| 0013 | The take-off core as a versioned library |
| 0015 | Discovery: a read-only map of a firm's Dropbox, kept by the firm |
| 0016 | A mock firm Dropbox for rehearsal, with write access on our own test Dropbox only |
| 0018 | Take-off loop: drafter, plain-code checks, independent reviewer, up to 3 rounds |
| 0021 | Every step measures to the method (NRM 1 extraction) |
| 0022 | Level of detail from the firm's work-job take-offs, never the holdout |
| 0023 | The deliverable is an Excel workbook with tabs |
| 0024 | The job specification is an input at every step |
| 0025 | The method ships in the plugin as rule cards in our words; the NRM text stays outside |
| 0026 | Takeoff v1 alpha runs from the plugin; the reviewer is a plugin subagent |
| 0028 | Read every page, then build one house |
| 0031 | Take-off from a planning job: planning connector in, Google Drive out, rough costs on request |
| 0038 | A grill simulator asks the estimator about gaps; its presumed answers are scored apart |
| 0039 | On a night run, a manager session decides alone; Florin reviews in the morning |
| 0040 | Only Florin ends a night run; the manager keeps briefing work |
| 0044 | The ruler: the house may use room spans read off the drawing by scale |
| 0045 | The plugin runs a job on a live page and grills the estimator one question at a time |
| 0046 | The live page is one installed Claude app for all jobs; one chat per job |
| 0047 | Clarifying questions are answered in the live app, by button, text or voice |
| 0050 | Walls net or gross of openings, per element |
| 0054 | Measured lines are written by code; the writer gives words |
| 0055 | One data dictionary, and a job key set every stage reads |
| 0057 | Data dictionary built from take-offs; job key set before the house |
| 0058 | The house measures the key set from a frame: whole-plan elements from the outline |
| 0061 | The whole tender pack goes into one house model; take-off and estimate branch from it |
| 0062 | A public house-quantities API, versioned by takeoff-house-api-v tags |
| 0070 | The review file from a house-route draft: a translator, no schema change |
| 0071 | The live page reads the job folder itself; the firm's Claude publishes its own copy |
| 0075 | Target: 85% of lines and money within 10% |
| 0077 | House services counts are checked against the scan: fix turns, then questions |
| 0078 | The stage between Scan and House is named Inventory |
| 0082 | Test 1 asks for the unit an item is measured in; the draft keeps wet rooms apart |
| 0087 | Every legend item an entry holds is counted or asked, or the house is refused |
| 0089 | Code measures room finishes: the model names rooms and finishes, code multiplies |
| 0090 | A parts stage between inventory and house, its state in SQLite |
| 0091 | The scan builds pieces of the building, with facts per page |

ADR 0090 and ADR 0091 are superseded **in full** (ADR 0094 only says it touches them). Their one live rule each
lives on in ADR 0094: SQLite keeps the evidence for each BIM object (decision 3), and the pieces are BIM objects
saved as IFC entities (decision 2). With ADR 0039 and 0040 gone, there is no night run: the manager never decides
alone.

## Consequences

- A newcomer reads AGENTS.md and `architecture/README.md` and sees only the BIM route, the scoring, the hard rules
  and the gates.
- Nothing ships to a firm today: the old plugin is gone; the BIM route's draft is not built yet. The eval runner has
  no default drafter and fails closed without one.
- Accepted ADRs that stay may still name removed ADRs or files: they are history and are not edited.
