# Extract: the house route (ADR 0028, ADR 0030)

> Where am I: [map](../README.md) → [method](method.md) → **this page**.

Reads every page of a job once, builds one model of the building, and drafts the take-off from it, measured to
NRM 1. Runs on the laptop with `claude -p`; quantities are computed in code, never by the model. Parking lot P108,
P109.

```mermaid
flowchart LR
    pdf[("job PDFs<br/>laptop")] --> pages["1 pages<br/>PyMuPDF: list,<br/>renders, text layer"]
    pages --> scrap["2 scrapbook<br/>one entry per page:<br/>kind, title, take-off?"]
    scrap --> tr["3 transcribe<br/>drawing pages marked<br/>take-off yes or maybe"]
    scrap --> specs["4 specs<br/>written documents<br/>to work items"]
    tr --> sym["5 symbols<br/>services sheets:<br/>counts from the legend"]
    tr --> rs["5b room sizes<br/>plan sheets: Claude traces<br/>walled rooms, code measures"]
    tr --> fp["5c outlines<br/>plan sheets with CAD layers:<br/>footprint and girth by code"]
    tr --> wr["5d wall runs<br/>plan CAD lines: internal walls,<br/>linings, room perimeters, skirting"]
    tr & specs & sym & rs & fp & wr --> house["6 house<br/>storeys, build-ups,<br/>elements, quantities<br/>(latest revision only;<br/>facts + printed notes)"]
    cards[("NRM 1 rule cards")] --> draft
    house & specs --> draft["7 draft v5<br/>4 writers by NRM 1 group<br/>qty = expression over q:id"]
    vocab[("house vocabulary +<br/>quantity map (W1.34)")] -.-> house & draft
    draft --> rev["8 review<br/>adds lines for unused<br/>quantities and specs"]
    rev --> csv[("takeoff.csv<br/>section = NRM 1 code")]
    house -.-> q[("questions for<br/>the designer")]
```

## Steps

| Step | Module | Writes (in OUT) | Notes |
|---|---|---|---|
| 1 pages | `extract/pages.py` | `pages.json`, renders, `words.json` | ADR 0029 (PyMuPDF; install with `uv sync --group extract`); renders 4 pages at once in processes (`RENDER_WORKERS`; threads gain nothing, PyMuPDF holds the GIL) |
| 2 scrapbook | `extract/scrapbook.py` | `scrapbook.json` | `takeoff`: yes, maybe or no per page; 4 batches sent at once (`BATCH_WORKERS`, `--workers`) |
| 3 transcribe | `extract/transcribe.py` | `transcripts/<ref>.md` | one call per drawing page, Read tool on the renders; 12 sessions at once (`TRANSCRIBE_JOBS`, route.py); an empty answer is asked once more; a page that times out is written with `error: true` and logged, the job goes on |
| 4 specs | `extract/specs.py` | `specs.json` | work items with kind (work, provisional sum, by others ...) |
| 5 symbols | `extract/symbols.py` | `symbols/<ref>.json` | M&E counts per room from the sheet's legend, on tiles at 300 dpi (`pages/<ref>/sym300/`, E15) |
| 5b room sizes | `extract/roomsize.py` | `roomsizes/<ref>.json`, crops | ADR 0044, W1.34: plan sheets whose scale bar agrees with the stated scale; room labels from the text layer; open-plan names (living, kitchen, hall, landing ...) are questions; one Opus call per 10 crops (1 m grid, printed numbers hidden) traces each outline; code snaps corners to the sheet's lines, measures area and perimeter, and keeps a size only if its own name is inside, no other room's is, and it is 8 m2 or more; 4 to 8 m2 wet rooms are kept as rough (about 15%), other 4 to 8 m2 rooms are kept as presumed with a question, under 4 m2 is a question (rules register). The house uses a size only where nothing is printed (basis `scaled`, cite RS-<ref>). Code also sums each sheet (RS-<ref>-SUM: sized area and perimeter, of which presumed, room labels, rooms not sized) so the house measures a storey whole and asks about the rooms not sized. Tested first on two CAD jobs (W1.33 brief, items 5 to 9) |
| 5c outlines | `extract/footprint.py` | `footprints/<ref>.json` | W1.34: the same floor plans as 5b, when they carry CAD layers; the layer reader (`layermeaning.py`, one cached call a sheet) names the wall and opening layers; `outline.py` measures the outer face: footprint (m2, gross) and girth (m, gross). No layers, no scale or a jagged shape is a question. The house uses them to measure each storey whole (cite OL-<ref>, basis `vector`) |
| 5d wall runs | `extract/wallruns.py` | `wallruns/<ref>.json`, `wallruns.json` | W1.34, E49, no model: the same plans as 5b; layers grouped by fixed words (structure, board, opening; insulation, hatch, furniture ... skipped); walls as parallel line pairs (centre line, thickness class, internal or external), pairs side by side one wall; lining face run from the board layers (each face once); rooms by flood between walls, boards and windows with door ways closed, perimeter per room; skirting = perimeters less door widths from the schedule rows (`schedules.py`). Services copies (M&E titles) are not measured; one sheet per storey (GA first); a sheet with no CAD layers, no scale or no structure layer is a question; a room over 60 m2 is a doubt; `--look DIR` draws runs and rooms per sheet. `for_house` gives WR-<ref> (basis `vector`, scaled: confirm). Not wired into the house yet (the house-v8 worker owns it) |
| 6 house | `extract/house.py` | `house.json` | 3 parallel calls (envelope and structure, interiors, services and external), each with every sheet's facts trimmed in code of what the house does not use (tile positions, empty fields, revision tables, notes and specs repeated across sheets; P120); `--split`: 4 calls, each with only its sheets (kind from the scrapbook, trade from the title), measured worse on the work set, not the default; code evaluates expressions; keeps the latest revision per drawing number; each sheet's facts carry its printed notes and labels (house v4: a change note such as "side extension" or "to be removed and infilled" is work); an assumption's value grounds the figures it holds |
| 6' house v8 | `extract/house8.py` | `house8/<key set run>-house.v8/house.json`, `changelog.json` | ADR 0057 stage 3, ADR 0058: reads a frozen `keyset.json` (hash checked) and measures only its listed entries; a frame call (outlines, girth, height, faces by facing, roof parts) then 3 entry calls; code checks (`check_house`, one retry) and code questions; `extract/query.py` joins key set and house (the function lives in the public `takeoff.quantities`, ADR 0060). Not in `route.py` yet |
| 5d roof plan | `extract/roofplan.py` | `roofplans/<ref>.json` | each roof plan's outline from its CAD roof layers (RP-), code only bar a cached layer read; the house's roof parts add up to it |
| 7 draft | `extract/draft.py` | `draft.json`, `RUN/F-xxx/plain/takeoff.csv` | NRM 1 cards per writer; no firm style (ADR 0030). W1.34: when the house has the fixed vocabulary (house v6, `--prompt extract/prompts/house.v6.md`; v5 = vocabulary v1), finishes and internal walls are measured in code (`extract/measures.py`) and the writer (draft v9) cites measures; see [measures](measures.md). ADR 0052: `takeoff.csv` adds `line_id`, `measures` (cells with values), `layer` after the 4 old columns |
| 8 review | `extract/draft.py --review` | lines marked `review: true` | only adds work nothing covers |
| 7 draft v13 | `extract/draft.py --prompt extract/prompts/draft.v13.md --keyset --house` | `OUT/draft13/draft.json`, `RUN/F-xxx/plain/takeoff.csv` (+ entry, building, storey, room, type status, flags) | ADR 0057: one code line per key set entry at its node's `line_at` from house v8; writer words, joins, questions only; no review ([4-draft](dictionary/stages/4-draft.md)) |
| probe | `extract/vectors.py` | prints json | P121: a sheet's CAD lines per layer to its printed scale; each board face counts once; no printed scale is a question; not in the route yet |
| outline | `extract/outline.py` | prints json | P121 step 6: a storey's outer wall girth (gross) and footprint from its wall and opening lines; gaps up to 2.5 m closed; courtyards not in the girth |
| meaning | `extract/layermeaning.py` | `layers.<sha12>.json`, `layers.png` | P121 step 5: each CAD layer of a sheet given one kind (board, wall, hatch, opening ...) by one model read of a list and a picture per layer; cached |
| check | `extract/layercheck.py` | `layercheck.json`, `overlay.png` | P121 check B: board layer in red over wall layers in grey, one model look: full, partial or unsure; for a layer that check A (`vectors.gap`, vector and house over 20% apart) flags |
| ruler | `extract/ruler.py` | prints json | ADR 0044, W1.34, being built test first: `scale_check` (stated scale against the printed bar, within 2%; no agreement is a question) and `wall_span` (span between the wall faces either side of a room from the sheet's wall-pen lines). Not in the route yet. Tests on real golden sheets, opt-in: `pytest -m golden` (`tests/fixtures/ruler/`, numbers only; drawings found by sha256 under `BT_DRAWINGS` or `~/bt-extract`) |
| all | `extract/route.py` | `route.log`, `progress.json` | runs 1 to 8 in order, skips steps already done, fixed page choices; `progress.json` (`extract/progress.py`) says which step runs and how many sheets are done |

Tests that open drawings through pymupdf (the extract group) carry the marker `extract` and are deselected by
default, like `golden` and `live`: run them on the laptop with `uv sync --group extract` and `pytest -m extract`.

## Page choices are rules

So every job in a baseline is treated the same: transcribe the drawing pages the scrapbook marks take-off "yes" or
"maybe"; count symbols on up to 6 of those that name electrical, lighting or power. Nothing is hand-picked.

## Gaps go to the human

The house step lists what the drawings do not say (a missing dimension, an unclear build-up) as questions in
`house.json`. They are the start of the questions the estimator answers after the draft (step 2, review file);
they are not shown yet (parking lot P109).

## How it is scored

See [evals: scores and the ledger](evals.md#scores-and-the-ledger-adr-0030-p109). The take-off goes to judge v2
against the job's ideal set; each run lands in `evals/scores.csv`.

```
python -m extract.route JOB_PDF_DIR --out OUT --run RUN --job F-0xx     # the whole route for one job
python -m extract.draft OUT --run RUN --job F-0xx --review              # redraft from a built house
```

## Run speed (W1.34, 13 Dec)

Where a job's time goes: rung 5, F-007, run d1 (key set v15, house v13, draft v13), read from the run's logs and
file times. No new model calls.

```mermaid
flowchart LR
    tr["transcribe<br/>7 sheets, 3 at once<br/>~350 s"] --> ks["key set<br/>build 374 s, then patch 169 s<br/>543 s"] --> fr["house: frame<br/>351 s + retry 78 s"]
    fr --> parts["house: svc, int, env at once<br/>env 286 s + retry 88 s"] --> gap["waiting to start<br/>~12 min"] --> dr["draft<br/>92 s"] --> j["judge<br/>~4 min"]
```

| Stage | Wall time | Model calls | Plain code | Already side by side | Added (W1.34) |
|---|---|---|---|---|---|
| transcribe | ~350 s | 7 sheets, 958 s in all, longest 282 s | none logged | 3 sheets at once (`--jobs`) | `--keep-same`: a sheet read from the same page, tiles, prompt and model is not read again |
| key set | 544 s | 2, one after the other (build, patch) | ~1 s | no: the patch needs the build's checks | none (the split-calls work owns its call code) |
| house | 806 s | 6, 1,182 s in all: frame, then svc, int, env at once | ~4 s | yes (3 at once) | none (as key set) |
| draft | 92 s | 1 | small | n/a | `--cache DIR` |
| judge | ~4 min a run | pieces, matches (3 votes each), groups | not logged | 4 chunks at once, votes one after another | each (chunk, vote) its own call under the same limit of 4 |

- **Model time is about 99% of every logged stage.** Plain code is seconds. The rung's own run (house to judge) took
  34 min. 12 of them were a wait: the house was done at 11:19 and the draft began at 11:32, when the chains were
  started. Starting the draft chain with the house saves more than any code change here.
- **Calls that wait for each other** set the floor: the house's frame comes before its three parts, and the key
  set's patch reads the build's checks. Two retries (78 s and 88 s) sit on that path.
- **Transcribe:** with `--jobs 7` the 7 sheets take as long as the longest (282 s, not ~350 s).
- **The answer cache** (`extract.llm.cached`; `--cache DIR` on `extract.draft`; `claude_call(..., cache=)` for any
  step that wires it) keeps each answer under sha256(model, prompt). A rerun with the same prompts asks no model and writes the same
  bytes (the stored cost and seconds too). It is opt-in, never an environment variable, and never for a rung's two
  runs: one folder would make d2 a copy of d1 and hide the model's noise (ADR 0036). The judge has no answer cache:
  its 3 votes are the same prompt on purpose; it keeps its own memo by shortlist (flow-memo.json).
- **Plain code a score run reads:** `extract.measures._load` reads `qty-map.v5.json` once per version of the file
  (it was read again for every line: 6,872 times in one ledger run) and still parses a new dict per call.

### The rung runner and one call limit (W1.34)

`python -m extract.rung PLAN.json --out DIR [--limit 24]` runs a rung's plan: every job and run at once, each
step as soon as the steps it needs are done. The plan lists tasks (`id`, `cmd`, `needs`, `lock`, `log`); a job's
two judges share a lock (one memo, d1 then d2, as before). `rung-log.json` keeps each task's start, end and exit, so
the next rung is measured, not read off file times. `extract.route` now writes each step's start and seconds to
`route.log` too.

```mermaid
flowchart LR
    subgraph before["rung 4 as run: 112 min"]
        h1["house d1"] --> h2["house d2"] --> dd["both drafts"] --> j1["judge d1"] --> j2["judge d2"]
    end
    subgraph after["extract.rung: 86 min (mock)"]
        a1["house d1"] --> b1["draft d1"] --> k1["judge d1"]
        a2["house d2"] --> b2["draft d2"] --> k2["judge d2"]
        k1 -. "one memo" .-> k2
    end
```

- **One limit for the whole rung.** Every `claude -p` call (`extract.llm`, `extract.transcribe`, `evals.judge`)
  goes through `extract.slots.run`: with `BT_CALL_SLOTS=N` (the runner sets it for its children) a call holds one
  of N slot files, locked by the operating system, so N holds across processes. A call refused for a rate limit
  or an overload is asked again after 30, 60, 120, 240 s. Unset: no limit, as before.
- **Dry run, 6 jobs x 2 runs (rung 4's recorded call times, `--mock`):**

| Order | Limit | Wall |
|---|---|---|
| rung 4 as it ran (real) | none | 112.5 min |
| rung 4's order, replayed | none | 110.4 min (the replay is 2% off) |
| `extract.rung`: houses d1 and d2 at once, each step when its own needs are done | 36 | 86.3 min |
| the same | 24 (default) | 86.5 min |
| the same | 12 | 151.9 min (too tight: a judge holds 4) |
| the same, a job's two judges at once (no memo order) | 24 | 79.3 min (not done: P153) |

- **The judge is the long pole now:** 11 to 52 min a run in rung 4 (F-009 d1 52 min, F-011 d1 37 min), one after
  the other per job. Houses are 7 to 25 min.
