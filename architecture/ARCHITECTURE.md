# Architecture

> Where am I: [CLAUDE.md](../CLAUDE.md) → [AGENTS.md](../AGENTS.md) → **this page**: level 0, the whole system.
> Solid: built and tested. Dashed: not built yet ([work plan](../requirements/workplan.md)). How the levels work:
> [ADR 0096](../decisions/0096-architecture-on-top-designs-hold-the-how.md).

Zoom in from here: every part links to its design page; every design page links back here.
`python tools/where.py <topic>` jumps to a leaf.

## Principles

The one list, taken from the designs. Every session starts with it, and every brief names the ones its task must keep
([how it is enforced](design/gates.md#big-picture-first-w42)).

The route: PDF drawings -> drawing reader -> BIM model validator -> BIM model -> quantities -> NRM mapping -> draft take-off.

1. **The BIM model is always valid.** The validator is the only way in: it accepts or refuses every add ([bim-model.md](design/bim-model.md#interface)).
2. **Every quantity is read from the BIM model**, never straight from a drawing ([bim.md, the route](design/bim.md#the-route-who-does-what)).
3. **Code finds, the AI labels by id, code measures.** The AI never gives a number or a position ([bim-reader-job.md](design/bim-reader-job.md)).
4. **Every number has a basis.** A missing one is a question, never a guess ([bim-model.md, basis and questions](design/bim-model.md#part-b-additions-basis-and-questions-built-storeys-built-by-w1207-eaves-and-ridge-designed-not-built)).
5. **A new drawing style is a plug-in or data; the core stays closed** ([bim.md, variation](design/bim.md#variation-stage-by-stage), [layers](design/bim-reader.md#layers-the-core-apart-from-drawing-habits-w1177)).
6. **Vector pages and picture pages are one flow**, with two ways in ([bim-reader.md](design/bim-reader.md#vector-pages-and-picture-pages-scans-image-pdfs-one-flow)).
7. **NRM is a thin mapping at the end.** The BIM model and the quantities know no standard ([bim.md, the route](design/bim.md#the-route-who-does-what)).
8. **Prove it by the full circle, and fail early** ([the full circle](design/bim.md#the-full-circle), [early checks](design/code-guidelines.md)).
9. **Biggest money first.** Rank work, questions and faults by what a mistake costs on the whole job, not by how many lines it touches or its percentage. Small things get a sensible default, marked as assumed, not a question; a number not read stays missing (principle 4) ([questions.md](design/questions.md#biggest-money-first)).

## Two views

This shows the two halves of the docs: what the product does, and how we build and test it.

```mermaid
flowchart LR
    subgraph run["RUNTIME: what the product does"]
        r1["bim.md, the route"] --> r2["bim-reader.md"] --> r3["bim-model.md"]
    end
    subgraph dev["DEVELOPMENT TIME: how we build and test it"]
        d1["loop.md, gates.md"] --- d2["code-guidelines.md"] --- d3["testing.md"] --- d4["evals.md, tech-golden.md"]
    end
    dev -. "tests and gates" .-> run
```

Runtime: [bim.md](design/bim.md), [bim-reader.md](design/bim-reader.md), [bim-model.md](design/bim-model.md),
[draft.md](design/draft.md), [model-calls.md](design/model-calls.md), [review-file.md](design/review-file.md). Development time:
[loop.md](design/loop.md), [gates.md](design/gates.md), [code-guidelines.md](design/code-guidelines.md), [testing.md](design/testing.md) (no fix
without a failing flavour), [evals.md](design/evals.md), [tech-golden.md](design/tech-golden.md).

## Context

This shows who is involved and what passes between them: we build and test, the firm uses, the estimator checks.

```mermaid
flowchart LR
    subgraph ours["Our environment: build and test (ADR 0001)"]
        us["builders-takeoff<br/>repo, sessions, gates"]
        lap["Florin's laptop<br/>golden-set runs"]
    end
    subgraph firm["The firm's environment: use"]
        s3[("firm storage<br/>S3 takeoff/")]
        est(["estimator"])
    end
    pub[("public documents<br/>or drawn by code")] -- "test inputs" --> us
    s3 -- "drawings, firm take-offs:<br/>read only, with consent<br/>(ADR 0042, 0043)" --> lap
    lap -- "numbers only:<br/>scores, counts (ADR 0034)" --> us
    us -. "the product:<br/>nothing ships yet" .-> s3
    s3 -. "draft take-off<br/>+ questions" .-> est
    est -. "answers,<br/>corrections" .-> s3
```

## Containers

This shows the parts and their links: PDF in, draft out, scored and gated; NRM is a thin mapping before the
draft, so the BIM model and the quantities know no measuring standard ([ADR 0097](../decisions/0097-every-number-has-a-basis-levels-before-areas.md)).

```mermaid
flowchart LR
    up[("the job's files")] -.-> disc["discovery: what is in this job;<br/>the rest is ruled out, and shown"]
    disc -. "only the sheets needed" .-> pdf
    pdf[("PDF drawings")] --> vecf["a page drawn as lines:<br/>vector finders read its lines"]
    pdf --> pixf["a page that is a picture (a scan,<br/>an image): the pixel finder reads its pixels<br/>(tested on code-made pictures only)"]
    vecf --> reader["drawing reader, bim/reader/<br/>all candidates meet at the resolver;<br/>the AI labels, code measures"]
    pixf --> reader
    vecf --> rough["rough rooms reading, proto/w1232/<br/>one real floor: walls, rooms, inside doors,<br/>windows, outside doors;<br/>the AI labels, and traces what no finder gives"]
    rough -- "add calls" --> gate
    habits["reader layers: core/ closed;<br/>finders/ and habits/ open:<br/>one habit piece each, on evidence"] --> reader
    learn["later: learns new drawing and<br/>take-off styles as habit pieces;<br/>the AI may propose one, the same<br/>gates accept or refuse it"] -.-> habits
    reader -- "add calls" --> gate["BIM model validator<br/>bim/bimmodel/"]
    gate -- "Refused + hint" --> reader
        gate --> wq["wall quantities<br/>bim/bimmodel/quantities.py<br/>face areas, girth (W1.207)"]
    wq -.-> qty["quantities<br/>free of any standard"]
    gate -.-> ifc[("IFC file")]
    reader --> ifcr[("IFC file<br/>(first reader's own,<br/>test sheets only)")]
    qty -.-> list["the list of a job<br/>bim/joblist/"]
    list --> nrm["NRM mapping, bim/draft/<br/>NRM 2 section per item,<br/>or 'not settled'"]
    nrm --> draft["draft take-off<br/>one workbook"]
    draft -. "does not fit yet (P320)" .-> rfile["review file: takeoff/"]
    rfile --> scorer["scorer<br/>evals/, method/"]
    scorer --> ai["the AI calls<br/>ai/"]
    gates["gates, hooks,<br/>push review<br/>tools/"] --> repo[("every commit<br/>and push")]
    classDef todo stroke-dasharray: 5 5
    class disc,qty,ifc,learn todo
```

**Vector page or picture page.** A PDF page is drawn as lines (vector), is a picture (a scan, an image PDF), or both.
One flow, two ways in: the vector finders read the lines, the pixel finder reads the pictures, every finder runs on
every page, and all candidates meet at the resolver before the AI labels and code measures:
[bim-reader.md, vector pages and picture pages](design/bim-reader.md#vector-pages-and-picture-pages-scans-image-pdfs-one-flow)
(what is built, and where the outside-wall prototype stands against it); which jobs hold picture pages:
[drawing survey](design/drawing-survey.md).

How each stage takes many drawing styles without an if-else per style: [bim.md, variation stage by stage](design/bim.md#variation-stage-by-stage)
([ADR 0099](../decisions/0099-design-for-variation.md), proposed). How a fix for one drawing habit stays away from
drawings without it: [bim-reader.md, layers](design/bim-reader.md#layers-the-core-apart-from-drawing-habits-w1177).

## Parts

| Part | Folder | Design (zoom in) | Built |
|---|---|---|---|
| The route: full circle, runtime in lanes, what it holds (level 1) | `bim/` | [bim.md](design/bim.md) | plans, sheets, comparer |
| The single run: one command from PDFs to the draft, with three human gates | `bim/run/`, `proto/w1451/` | [run.md](design/run.md) | yes, on houses drawn by code, and tried on [two real ones](results/first-real-run.md): floors, ceilings, inside walls, inside doors |
| The BIM model viewer: prototypes of its look only, on a made-up house (W1.547). Nothing in `bim/` or `proto/` imports them, and the folder goes out the day the real viewer is wired | `prototypes/bim-model-viewer/`, on its branch | the ticket, #542 | no: not wired to a BIM model |
| Discovery: which kinds of work are in the job; what does not apply is ruled out and shown. One product: the job decides, not the firm | none | [discovery.md](design/discovery.md) | no |
| Reader: plan sheet PDF to walls | `bim/reader/` | [bim-reader.md](design/bim-reader.md) | outside walls of one storey, offered to the validator, on generated sheets and real plans |
| Reader pieces for walls, room names, inside doors, windows and outside doors (W1.318), levels and roofs | `bim/reader/job/` | [bim-reader-job.md](design/bim-reader-job.md) | yes, each tested on small drawn cases; the whole-job flow round them is designed only |
| The rough rooms reading: a prototype, but where **every room and door result is run**: one floor's walls, rooms, inside doors, windows and outside doors (W1.318) into the BIM model. Its scorers: `proto/w1236/` (rooms), `proto/w1254/` (doors), `proto/w1268/` (walls) | `proto/w1232/` | [reader-walls.md](design/reader-walls.md#two-looks), how to run: [README](../proto/w1232/README.md) | rough, run by a Claude session; the AI's traces are [a known exception to principle 3](design/bim-reader-job.md#known-exception), waiting for Florin |
| Asking the AI for the reading of a floor: the check, the second try and the record, through `ai/caller.py`; the prompts, the pictures and the text helpers | `bim/reader/floor/` | [model-calls.md](design/model-calls.md#the-floors-reading-it-asks-through-the-one-caller) | yes, moved out of the prototype as it was (W1.482), and so is the first step, which finds the strips of wall and asks nothing (`find.py`, W1.500), the reading of the walls (`walls.py`, W1.504), and that of the printed names, the spaces and the rooms (`names.py`, `spaces.py`, `space_doubts.py`, `rooms.py`, W1.533), and four of the steps that ask (`look_*.py`, W1.561); the other steps that ask are still in `proto/w1232/` |
| Ceiling heights and storey levels, from the numbers the sheets print: the AI points by id, twice; code does the sums (W1.332) | `bim/reader/job/heights/`, run by `proto/w1332/` | [heights.md](design/heights.md) | yes, run by a Claude session on five known houses, **one mark of four missed** ([result](results/heights.md)); nothing puts its result into a list by itself yet |
| BIM model validator (level 2, with a level 3 example) | `bim/bimmodel/` | [bim-model.md](design/bim-model.md) | yes: walls, wall types, storeys and heights, openings, rooms, holes in a floor, holes in a ceiling, [floor that a person gave](design/bim-model-inside.md#floor-that-a-person-gave) in a space held with none, roofs ([their page](design/bim-model-roof.md)), dimension strings. Not: linings ([inside the building](design/bim-model-inside.md)) |
| The AI calls: typed, stateless | `ai/` | [model-calls.md](design/model-calls.md) | yes: the one caller of the AI, used by `bim/reader/` and `bim/run/` alone (W1.514); the typed tasks are used by the scorer only |
| Plain quantities from the BIM model: wall and opening areas, the outer face of the outside walls (W1.331), centre line, outer girth; partitions by type, floor and ceiling areas, inside doors by size | `bim/bimmodel/quantities.py` | walls and openings: [bim-model.md](design/bim-model.md#storeys-and-wall-heights-w1207); inside: [bim-model-inside.md](design/bim-model-inside.md#the-quantities) | yes; run on real floors for partitions, rooms and doors |
| Roof quantities: slope area, lengths of ridge, hip, valley, eaves and verge | `bim/bimmodel/roof_quantities.py` | [bim-model-roof.md](design/bim-model-roof.md#roof-quantities) | yes; read by `proto/w1330/` only, not in the list yet |
| The list of a whole job: floors, ceilings, skirting, doors, wall lengths; wall areas where a height was read on a sheet (W1.293); questions, answers, not measured (W1.272) | `bim/joblist/` | [quantities.md](design/quantities.md) | yes, on buildings drawn by code; run on six real jobs beside our calibrated take-offs, no answers given: [bands, house by house](results/first-lists.md#whole-houses-beside-our-calibrated-take-offs-w1294-28-dec-2026) |
| The questions on that list: who can answer, one at a time, what each answer changed, the job as if we had stopped sooner (W1.284) | `bim/joblist/questions.py`, `answers/` | [questions.md](design/questions.md) | yes, on buildings drawn by code and one known house, where one person has answered twelve |
| Draft take-off: the list by NRM 2 work section, each question once, what is not measured, one workbook (W1.317, W1.334) | `bim/draft/` | [draft.md](design/draft.md) | yes, for what the list holds, on buildings drawn by code; run on six real houses before and after W1.334: every quantity the same, no doubt lost but the "do not scale" one, dropped on purpose (P375) |
| The BIM model viewer's file: what the page draws from, and the test that turns red when the BIM model changes (W1.570) | `bim/viewer/` | [viewer.md](design/viewer.md) | yes, on drawn houses; the file also on 27 real ones |
| The second measurement: every job measured again, as a person with a ruler would, blind to the tool; it raises doubts and changes no number | none | [measurements.md](design/measurements.md) | no: by hand, house by house |
| The rest of the quantities | none | none: work plan W1.160 | no |
| The review file | `takeoff/` | [review-file.md](design/review-file.md) | format and checks; the draft [does not fit it yet](design/review-file.md#does-the-draft-fit) |
| Scorer, calibrated take-offs, golden set | `evals/`, `method/` | [evals.md](design/evals.md), [golden-set.md](design/golden-set.md), [tech-golden.md](design/tech-golden.md) | yes |
| Gates, hooks, where, push review, parking lot | `tools/`, `.claude/`, `.github/` | [gates.md](design/gates.md); parking lot: [loop.md](design/loop.md) | yes |
| Testing the reader: flavours, full circle, the two gates | `tests/`, `tools/real_run.py`, `tools/duplex_ai_run.py` | [testing.md](design/testing.md) | yes |
| SQLite evidence and traces; IFC file from the BIM model | none | none: parking lot P221 | no |

## Levels

This shows the zoom: each level has more diagrams and fewer words than the one above.

```mermaid
flowchart TD
    l0["Level 0: this page<br/>context, containers, parts"]
    l0 --> l1["Level 1: how it runs, what it holds<br/>runtime in lanes, data (bim.md)"]
    l1 --> l2["Level 2: one part zoomed in<br/>states, sequence, interface (bim-model.md)"]
    l2 --> l3["Level 3: one algorithm, only where needed<br/>(check 1 in bim-model.md)"]
    adr[("ADRs: the why")] -- "link to" --> l1
```

## The doc map

This shows every design doc on one tree: the route's pages first, then the other parts, then cross-cutting pages.

```mermaid
flowchart TD
    arch["ARCHITECTURE.md"] --> bim["design/bim.md<br/>the route"]
    bim --> onerun["design/run.md<br/>the single run and its<br/>human gates"]
    onerun --> part["design/part-of-a-job.md<br/>only some floors or rooms<br/>are theirs"]
    onerun --> oldw["design/old-work.md<br/>new work, a new finish,<br/>or it stays"]
    bim --> disc["design/discovery.md<br/>what is in this job (designed)"]
    disc --> ptr["design/sheet-pointers.md<br/>notes that point to another<br/>sheet (designed)"]
    ptr --> two["design/two-sheets.md<br/>two sheets that disagree<br/>(designed)"]
    bim --> reader["design/bim-reader.md"]
    reader --> rext["design/reader-extend.md<br/>add a habit or a finder"]
    reader --> rjob["design/bim-reader-job.md<br/>a whole job, and a page each for<br/>scale, walls, rooms, heights,<br/>doors and windows"]
    rjob --> hts["design/heights.md<br/>ceiling heights and storey levels"]
    rjob --> hoe["design/heights-off-elevations.md<br/>window heights by numbered lines<br/>(the checks built, nothing calls them)"]
    bim --> bm["design/bim-model.md"]
    bm --> bmi["design/bim-model-inside.md<br/>partitions, linings, inside doors,<br/>rooms (all built but linings:<br/>designed)"]
    bm --> bmr["design/bim-model-roof.md<br/>roofs: slopes, sides, checks"]
    bmi --> bmc["design/bim-model-ceiling.md<br/>a sloping ceiling, cut once<br/>(cut and heights built,<br/>nothing calls it)"]
    bim --> list["design/quantities.md<br/>the list of a whole job"]
    list --> asked["design/questions.md<br/>its questions and answers"]
    list --> meas["design/measurements.md<br/>when a measurement is done,<br/>measured two ways"]
    list --> how["design/measuring.md<br/>how we measure, beside NRM 2"]
    list --> dr["design/draft.md<br/>the draft take-off"]
    bim --> survey["design/drawing-survey.md"]
    arch --> calls["design/model-calls.md"]
    arch --> rf["design/review-file.md"]
    arch --> evals["design/evals.md"]
    evals --> std["design/evals-standard.md<br/>what we measure;<br/>is a change better?"]
    evals --> tg["design/tech-golden.md"]
    evals --> bsplit["design/second-firm-split.md"]
    arch --> loop["design/loop.md"]
    loop --> gt["design/gates.md"]
    arch --> testing["design/testing.md"]
    arch --> cg["design/code-guidelines.md"]
    cg --> ddd["design/domain-model.md"]
    arch --> rr["design/rules-register.md"]
    arch --> dm["design/data-map.md<br/>S3: what, who, which code"]
    arch --> flows["flows.md"]
    arch --> adr[("decisions/")]
```

| Doc | What |
|---|---|
| [design/heights.md](design/heights.md) | each room's ceiling height and each storey's levels, off the numbers the sheets print (W1.332) |
| [design/heights-off-elevations.md](design/heights-off-elevations.md) | the height of a window or an outside door that no sheet prints: numbered lines, two blind looks, code's checks (step 1 built, W1.437, nothing calls it) |
| [design/data-map.md](design/data-map.md) | where the firms' files live in S3: each prefix, who writes and reads it, the code that reads it (`evals/s3paths.py`) |
| [design/run.md](design/run.md) | the single run: one command from a job's drawings to the draft, its three human gates and the clock; built, run on drawn houses and tried on two real ones (W1.451) |
| [design/faults.md](design/faults.md) | when something breaks: how an error goes up, what it costs, and the log of it (W1.567) |
| [design/run-questions.md](design/run-questions.md) | the single run, gate 2: what a person is asked of each floor beside its scale and outline: how high the ceiling is, and which sides join a neighbour |
| [design/run-door-height.md](design/run-door-height.md) | the single run, gate 2: one height for the inside doors, given by a person; which doors take it, and what the line says |
| [design/part-of-a-job.md](design/part-of-a-job.md) | only some floors or rooms are their work: the one cut of the finished list, the sheet of the rest, and the questions at the stops (W1.543) |
| [design/old-work.md](design/old-work.md) | on an altered house a person says of each floor and ceiling whether it is new work, a new finish, or stays as it is (W1.569) |
| [design/wall-colours.md](design/wall-colours.md) | our code finds the colour of each part of an inside wall on the plan, so that a person says once of each colour: new, or standing already (W1.596) |
| [design/wall-types.md](design/wall-types.md) | a person gives the type of each inside wall at the stops, and the draft lists them by it, floor by floor (W1.546) |
| [design/discovery.md](design/discovery.md) | the first stage, high level, not built: what is in this job, what is ruled out and how that is shown |
| [design/sheet-pointers.md](design/sheet-pointers.md) | a note such as "refer to drawing 210": the register of the sheets, how each pointer is found, tied to its sheet, followed and told (designed, not built, W1.598) |
| [design/two-sheets.md](design/two-sheets.md) | two sheets that say different things of one thing: the same thing or only alike, what cannot be, what speaks for each, what is asked (designed, not built, W1.598) |
| [design/reader-extend.md](design/reader-extend.md) | the recipe: add a drawing habit or a wall style finder; never touch the core |
| [design/bim-reader-job.md](design/bim-reader-job.md) | reading a whole job, the top page: its flow, what each step hands on, the labels, the drawing list, parts of a building; and where each part below is |
| [design/reader-scale.md](design/reader-scale.md) | the scale of a drawing: which one, how it is proved, when it is asked about |
| [design/reader-walls.md](design/reader-walls.md) | the walls: the drawing's extent, faces, curved, slanted and hatched ones, layers, ends, gaps, corners, the ring shut, the AI's two looks |
| [design/reader-rooms.md](design/reader-rooms.md) | what makes a room: open lines, glass screens, names, a second space, stairs |
| [design/reader-heights.md](design/reader-heights.md) | level finders, heights, roofs |
| [design/reader-doors.md](design/reader-doors.md) | openings, and inside doors |
| [design/reader-windows.md](design/reader-windows.md) | windows, outside doors, the sheets that print sizes, roof lights |
| [design/bim-model-inside.md](design/bim-model-inside.md) | inside walls with a type and a status, their length and gross area by type (built, W1.228); rooms, their floor and ceiling areas and the floor check (built, W1.232); inside doors, their size, tag and count (built, W1.254, prototype step); linings (designed, not built, W1.227), the quantities read from them, and a build order that starts on a real job |
| [design/bim-model-ceiling.md](design/bim-model-ceiling.md) | a sloping or stepped ceiling: the room's outline cut once by lines, into pieces that share their edges (the cut and a height for each piece built, W1.424, nothing calls it; measuring designed) |
| [design/bim-model-roof.md](design/bim-model-roof.md) | roofs as flat slopes: what is held, the checks, the slope area and the lengths by kind (built, W1.330) |
| [results/jobs.md](results/jobs.md) | how many jobs and drawings we have, by kind, and how right the tool was on each kind; kept after every scored run |
| [results/blind-test.md](results/blind-test.md), [results/blind-test-2.md](results/blind-test-2.md), [results/inside.md](results/inside.md), [results/reader.md](results/reader.md), [results/fresh-measure.md](results/fresh-measure.md), [results/first-real-run.md](results/first-real-run.md), [results/outside-and-openings.md](results/outside-and-openings.md), [results/night-28-dec.md](results/night-28-dec.md), [results/evals.md](results/evals.md), [results/gates.md](results/gates.md), [results/first-lists.md](results/first-lists.md), [results/money.md](results/money.md), [results/roofs.md](results/roofs.md), [results/heights.md](results/heights.md) | what each run found: two blind tests on new houses, inside the building, our numbers against a fresh measure, the first real run from PDFs to a draft, windows and outside walls and wall areas, one night on a whole draft and two new houses and doubts and heights and windows and roofs, our scoring, the gates, the first rough lists, where the money of a job is, six known roofs, ceiling heights; nobody has to read them, no rule lives only there |
| [design/gates.md](design/gates.md) | every gate: what it checks, and how; for a session one has stopped, and for whoever changes one |
| [design/golden-set.md](design/golden-set.md) | how the golden set and our calibrated take-offs are built, checked and changed; for the answer-key builder and the manager |
| [design/quantities.md](design/quantities.md) | the list of a whole job from the BIM model: what each line is, what is read by eye, questions to the estimator and their answers, what is not measured (W1.272) |
| [design/questions.md](design/questions.md) | the questions of that list: who can answer which, the order, what each answer does, what it changed, and what fewer questions would have cost (W1.284) |
| [design/measurements.md](design/measurements.md) | the five rules every measurement keeps, the two ways each job is measured, and where each measurement stands (W1.455); read before any measuring work |
| [design/measuring.md](design/measuring.md) | how we measure: where each thing starts and stops, what comes off, the NRM 2 section, what a room is, where we differ from NRM (W1.311) |
| [design/draft.md](design/draft.md) | the draft take-off: the list by NRM 2 work section, what is not settled, what is not measured, the workbook (W1.317) |
| [design/viewer.md](design/viewer.md) | the BIM model viewer's file, and what turns red when the BIM model changes (W1.570), and its page (W1.573); [its look](design/viewer-look.md) |
| [design/evals-standard.md](design/evals-standard.md) | what we measure for any result (net and gross, names apart), and how a change is proved better: five steps, two measures, what fools us, the report |
| [design/evals-by-house.md](design/evals-by-house.md) | the tools that print net and gross by house: rooms, walls, doors, and what of it the draft warned of |
| [design/drawing-survey.md](design/drawing-survey.md) | the drawings of the 8 work-set jobs: kinds, scales, style |
| [design/second-firm-split.md](design/second-firm-split.md) | the second firm's 4 jobs: profile and the 2 work / 2 holdout rule |
| [design/code-guidelines.md](design/code-guidelines.md), [design/domain-model.md](design/domain-model.md) | layers, names, one job, early checks; contexts and words |
| [design/rules-register.md](design/rules-register.md) | every threshold and its evidence |
| [flows.md](flows.md) | code path to design page: the table the sync gate reads |
| [../context/README.md](../context/README.md) | why, users, NRM |
| [../production/README.md](../production/README.md) | what reaches a firm (nothing yet) |
| [../decisions/](../decisions/) | every ADR, numbered |
