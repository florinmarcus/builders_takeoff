# The BIM-model route: the full circle and the life cycle of one element ("Build a BIM model")

**What this page is for:** start here for the BIM-model route. It shows the whole route on one picture, then the one
life cycle every element follows (wall, door, window, room, roof), then a worked example, then links down to the
detail pages. Both route pictures draw code, the AI and the BIM model in separate lanes.

> Where am I: [architecture](../ARCHITECTURE.md) → **this page** (level 1: the route's entry page). Code: `bim/`. Words: **BIM model** =
> objects that know what they are; **IFC file** = the format it is saved in ([domain model](domain-model.md),
> glossary); **the AI** = Claude reading drawings; **the BIM model validator** = the BIM model's add API and its checks.

**Vector pages and picture pages.** A PDF page is drawn as lines (vector), is a picture (a scan, an image PDF), or
both. The route does not fork: vector finders read the lines, the pixel finder reads the pictures, every finder runs on
every page, and all candidates meet at the resolver before the drawing expert (the AI) labels and code measures
(stage 4 in [variation, stage by stage](#variation-stage-by-stage)). The picture, what is built, and where the
outside-wall prototype stands against it: [bim-reader.md, vector pages and picture pages](bim-reader.md#vector-pages-and-picture-pages-scans-image-pdfs-one-flow).

## The route: who does what

This diagram is ADR 0094's diagram, drawn with lanes: as designed, code makes every number, the AI only names, and the BIM model
is its own box with one interface (add calls in, Accepted or Refused out). Solid: built and tested. Dashed: not
built yet. What each step does for each element: [the table](#built-by-element).
Before step 1, [discovery](discovery.md) (designed, not built) finds which kinds of work are in the job and rules out the rest.

```mermaid
flowchart LR
    pdf["PDF drawings<br/>of one job"]
    subgraph code["Code: makes every number"]
        direction TB
        job["1. Job<br/>read the title blocks"]
        page["2. Page<br/>find the drawing boxes<br/>and their scales"]
        drawing["3. Drawing<br/>pull candidates, each with an id;<br/>label where code can; measure<br/>bim/reader: walls, inside doors,<br/>windows, outside doors"]
        qty["5. Quantities<br/>from the BIM model,<br/>free of any standard"]
        nrm["NRM mapping, bim/draft<br/>NRM 2 section per item,<br/>or 'not settled'"]
        draft["6. Draft take-off<br/>one workbook, bim/draft"]
        job --> page --> drawing
        qty --> nrm --> draft
    end
    subgraph bimbox["The BIM model: bim/bimmodel, always valid"]
        direction TB
        api["4. add calls<br/>add_storey, add_wall, add_opening,<br/>add_room, add_dimensions,<br/>close_storey"]
        checks{"checks<br/>contract, then the rules<br/>of each element"}
        state[("accepted elements<br/>ids W1, D1 ...<br/>in memory")]
        api --> checks
        checks -- "Accepted: id" --> state
    end
    subgraph ai["The AI, as designed: names only, never a number"]
        direction TB
        aijob["unclear or picture<br/>title blocks"]
        ailabel["stage 2: label every<br/>candidate by id"]
        review["optional reviewer<br/>raises questions only,<br/>changes no number"]
    end
    db[("SQLite evidence<br/>page, mark, crop, how measured<br/>per element")]
    ifc[("IFC file<br/>saved BIM model, P221")]
    pdf --> job
    job -. "code cannot read" .-> aijob
    drawing -- "candidates, by id" --> ailabel
    drawing -- "one add call per element" --> api
    checks -- "Refused: rule, numbers,<br/>nearby ids, hint" --> drawing
    state -.-> qty
    state -.-> ifc
    state -.-> db
    draft -.-> review
    classDef todo stroke-dasharray: 5 5
    class job,page,qty,aijob,review,db,ifc todo
```

- **Code lane.** Job, page, drawing, quantities, draft. Everything that makes a number is here (ADR 0094 decision 8).
  The BIM model and the quantities know no measuring standard; NRM is a thin mapping between quantities and the draft,
  so NRM 2 needs no rebuild ([ADR 0097](../../decisions/0097-every-number-has-a-basis-levels-before-areas.md)). Built for what the list holds: [the draft](draft.md).
  Built today: the drawing level for outside walls of one storey (`bim/reader`), which offers each wall to the BIM model
  validator, on generated sheets and on real plans; and inside walls, rooms, inside doors, windows and outside doors (W1.318) by the rough rooms reading
  (`proto/w1232/`, on real plans; its parts in `bim/reader/job/` are product code). Some plain quantities are built:
  [bim model](bim-model.md#storeys-and-wall-heights-w1207).
- **The BIM model lane.** One interface: `add_storey`, `add_wall_type`, `add_wall`, `add_opening`, `add_room`, `add_dimensions`,
  `close_storey`. Every call is checked; the
  answer is **Accepted** (an id) or **Refused** (rule, numbers, nearby ids, hint), and a refusal leaves the BIM model
  unchanged. It is returned, never raised: what is raised, and what each kind costs, is [when something breaks](faults.md#the-kinds). Built: the contract and the checks on each of these ([bim model](bim-model.md)).
- **The AI lane, as designed.** Three jobs: title blocks code cannot read (not built), labels (stage 2 below: built, run by a Claude
  session, never by our server), and the optional reviewer, who raises questions and changes no number (not built).
  Today there is a fourth: the rough rooms reading (`proto/w1232/`) also asks the AI to trace walls and piers no finder gives whole.
  Code measures on the drawn lines near each trace, and where an end or a pier's side has none, the AI's own place is kept:
  [a known exception to principle 3, waiting for Florin](bim-reader-job.md#known-exception).
- **Evidence.** SQLite keeps why we believe each element: page, mark, crop, how measured (ADR 0094 decision 3).

## What it holds

This shows the BIM model's elements and how they link, and where each is kept: built ones say "built", the rest are
not built yet (eaves and ridge levels, the IFC file from the BIM model, evidence and traces in SQLite). A door and a window are
one element, an opening, with its kind (built, W1.216).
Every number carries its own basis and, when assumed or missing, a question ([bim model, part B](bim-model.md#part-b-additions-designed-not-built)).

```mermaid
erDiagram
    STOREY ||--o{ WALL : holds
    STOREY ||--o{ DIMENSION_STRING : holds
    STOREY ||--o{ ROOM : holds
    WALL ||--o{ OPENING : hosts
    ROOM }o--|{ WALL : "bounded by"
    DIMENSION_STRING }o--o{ WALL : "measures (P222)"
    STOREY ||--o{ LEVEL : "has (not built)"
    QUESTION }o--o{ WALL : "lists ids"
    WALL ||--|| EVIDENCE : "why we believe it"
    WALL ||--o{ TRACE : "each offer and answer"
    STOREY {
        string name "built: open or closed"
        float floor_level "built: a Value"
        float height "built: floor to floor, a Value"
        float footprint_area "built: check 5"
    }
    WALL {
        string id "built: W1, W2 ..."
        line axis "built"
        float thickness "built"
        bool external "built"
        float height "built: inside walls always their own"
    }
    DIMENSION_STRING {
        string id "built: D1, D2 ..."
        float overall "built"
        floats chain "built"
    }
    OPENING {
        string id "built: O1, O2 ..."
        string kind "built: window or door"
        float offset "built: along the wall"
        float sill "built: above the floor level"
        float width "built"
        float height "built"
        string shape "built: rectangle or arched"
    }
    ROOM {
        string id "built: R1, R2 ..."
        rings outline "built: each edge names a wall's face"
        float area "built: inside the outline (W1.232)"
        float height "built: floor to ceiling"
    }
    LEVEL {
        string kind "not built: eaves, ridge"
        float height "not built"
        string basis "not built"
    }
    QUESTION {
        string id "built: Q1 ..."
        string cause "built: one per cause and storey"
    }
    EVIDENCE {
        string drawing "built in memory: Source"
        int page "built in memory: Source"
        string how "built in memory: Source"
        string crop "not built: SQLite"
    }
    TRACE {
        int round "not built: SQLite"
        string rule "not built: SQLite"
        string hint "not built: SQLite"
    }
```

| Kept in | What | Built |
|---|---|---|
| the BIM model (memory) | storeys, walls, openings (windows and doors), rooms (W1.232), roofs (W1.330), dimension strings, each with its source | yes ([bim model](bim-model.md)) |
| IFC file | each element as its IFC entity: storey `IfcBuildingStorey`, wall `IfcWall`, door `IfcDoor`, window `IfcWindow`, room `IfcSpace` | only the first reader writes one, on our test sheets (`bim/reader/write.py`); from the BIM model: no (P221) |
| SQLite evidence and traces | page, mark, crop, how measured; each offer, its answer and round | no (ADR 0094 decision 3); today each offer, answer and round is a line of the run's trace file (`bim/reader/offer.py`) |

## Next elements, in the order builders price

This shows the elements after walls and levels, a to f in the order builders price, each tied to the route step
that reads it (dashed: not built, or built in part as said here); one line each ([work plan](../../requirements/workplan.md)). Of b, rooms with their floor and ceiling area are built (W1.232); of c, type and status of inside walls (W1.228); of a, inside doors (W1.254) and windows and outside doors (W1.318), both
a prototype step; of d, slopes and their edges (W1.330, a prototype step, which missed two of its four marks: what the AI picked is `assumed` until a person says yes or picks the sides; [the BIM model](bim-model-roof.md), [the reader](reader-heights.md#roofs)). The rest of b and c, wall finish and skirting above all, is designed, not built: [inside the building](bim-model-inside.md) (W1.227).

```mermaid
flowchart LR
    s3["3. Drawing"] -.-> open["a. openings: plan places, schedule<br/>sizes by mark; validator: mark in the<br/>schedule, width fits the gap;<br/>host wall, rooms either side"]
    s5["5. Quantities"] -.-> fin["b. room finishes: floor and ceiling<br/>area built (W1.232); then perimeter,<br/>wall faces gross and net, a shared<br/>opening deducted in both rooms"]
    s3 -.-> wt["c. wall type and status:<br/>external, loadbearing, partition;<br/>new, existing, demolish, not known<br/>(not known: one grouped question)"]
    s3 -.-> roof["d. roofs: slopes with their pitch,<br/>true area, edges by kind (built,<br/>W1.330, prototype); rainwater<br/>goods later"]
    s1["1. Job"] -.-> scope["e. drawing scope: one drawing per<br/>storey and kind (latest revision),<br/>the rest logged not in scope;<br/>no plan: the job fails early"]
    s3 -.-> fac["f. facade zones by material<br/>on elevations: later"]
    classDef todo stroke-dasharray: 5 5
    class open,fin,wt,roof,scope,fac todo
```

## The full circle

This diagram shows the test the route is built against (ADR 0094 decision 10, D2): a known BIM model in, our BIM
model out, compared. Solid: built and tested. Dashed: not built yet. Part A and part B are the two halves of
W1.161 (full circle, step 1).

```mermaid
flowchart LR
    src[("1. reference BIM model<br/>first one: the Duplex<br/>IFC file, public")] --> draw["2. code draws<br/>PDF plans<br/>bim.plans, bim.sheets,<br/>bim.firm_sheet (1:50)"]
    draw --> reader["3. the drawing reader<br/>bim/reader<br/>walls by code"]
    reader -- "external walls,<br/>firm-style sheet" --> gate{"4. the BIM model validator<br/>add API + checks<br/>bim/bimmodel"}
    gate --> ours[("5. our BIM model<br/>always valid")]
    ours --> cmp["6. compare with<br/>the original<br/>bim.score"]
    src --> cmp
    ours -.-> qty["quantities and<br/>a draft line<br/>later (ADR 0098), W1.160"]
    classDef todo stroke-dasharray: 5 5
    class qty todo
```

1. **Reference BIM model (first one: the Duplex).** A public house (buildingSMART, CC BY 4.0). We know every wall,
   door and room in it.
2. **Code draws PDF plans.** One plan per storey, cut at 1.2 m, printed as an A1 sheet at 1:100 (black walls, the
   first test bed). Built. Part B adds the firm-style sheet: 1:50, hatched walls, door swings, dimension chains
   (`bim.firm_sheet`, [below](#full-circle-step-1-part-b-a-sheet-in-a-firms-style-w1161-increment-2)). Built.
3. **The drawing reader.** Reads the walls of one storey from a sheet, by code, and offers the external ones to the BIM
   model validator (`bim.reader.offer`; the first test bed's reader, `bim.reader.walls`, writes an IFC file itself:
   [drawing reader](bim-reader.md#from-a-firm-style-sheet-into-the-bim-model-validator-w1161-part-b-increment-3)).
4. **The BIM model validator.** One add call per element; plain code checks it and answers accepted or refused. Built
   ([bim model](bim-model.md)).
5. **Our BIM model.** Only what the BIM model validator accepted. Always valid. Held in memory; saving it as an IFC file is P221.
6. **Compare with the original: the score.** Our walls against the original's, wall by wall, in bands (within 10,
   25, 50%). Built: `bim.score`, its rules frozen before the first run ([below](#the-score-our-bim-model-against-the-original-wall-by-wall-w1167)).
7. **Quantities and a draft line.** Later, not in the first step: "Drawing to BIM model first; quantities and the
   draft later" ([ADR 0098](../../decisions/0098-drawing-to-bim-model-first.md), proposed). W1.160.

## The life cycle of one element

This diagram shows the seven stages every element goes through, in three lanes (code, the AI, the BIM model), from
a shape on a drawing to an element in our BIM model or a question; same for every element, only stage 5's rules
differ (ADR 0094 decisions 5, 8, D9 to D11).

```mermaid
flowchart TD
    subgraph code["Code: makes every number"]
        s1["1. find candidates<br/>each gets an id"]
        s2c["2. label<br/>where code can"]
        s3["3. measure<br/>metres + source"]
        s4["4. offer: one add call<br/>add_wall, add_opening, add_room"]
    end
    subgraph ai["The AI, as designed: names only"]
        s2a["2. label by id;<br/>never a number"]
    end
    subgraph bimbox["The BIM model: the BIM model validator"]
        s5{"5. check<br/>element rules now;<br/>storey rules at close_storey"}
        s6{"6. answer"}
    end
    subgraph settle["Code: settles the answer"]
        ok["7. settle: accepted<br/>ready for quantities"]
        rounds{"3 rounds used?"}
        un["7. settle: unresolved<br/>logged with its trace,<br/>becomes a question;<br/>the run goes on"]
    end
    s1 --> s2c --> s3 --> s4 --> s5 --> s6
    s2c -- "walls: every one;<br/>others: code cannot" --> s2a --> s3
    s6 -- "Accepted, with an id" --> ok
    s6 -- "Refused: rule, numbers,<br/>nearby ids, hint" --> rounds
    rounds -- "no: look again" --> s1
    rounds -- "no: measure again" --> s3
    rounds -- "yes" --> un
```

1. **Find candidates.** Code pulls shapes from the drawing's vectors. Each candidate gets an id.
2. **Label.** The AI labels candidates by id from a closed set: every wall candidate ([W1.172](bim-reader.md#the-drawing-expert-labels-every-candidate-w1172-replaces-a-labeller-only-on-a-tie)),
   other things only when code cannot say what they are. By design the AI never makes a number or a position; the rough rooms
   reading's traces are [a known exception to principle 3, waiting for Florin](bim-reader-job.md#known-exception).
3. **Measure.** Code measures the candidate in metres and records its source: drawing, page, how measured.
4. **Offer to the BIM model validator.** One add call per element.
5. **Check.** The BIM model validator runs the element's own rules at once. Rules about the whole storey (the walls close, the
   footprint area) run when the drawing reader says the storey is done.
6. **Answer.** Accepted, with an id (`W1`, `W2` ...). Or refused, with the rule broken, the numbers, the ids of
   elements nearby and a hint. A refusal leaves the BIM model unchanged. The drawing reader looks again (back to stage 1)
   or measures again (back to stage 3), at most 3 rounds.
7. **Settle.** Accepted: ready for quantities. Still refused after 3 rounds: marked unresolved, logged with its whole
   trace, and it becomes a question for the estimator. The run goes on.

Every stage writes one trace line: run id, stage, inputs (candidate ids), for an AI call its prompt version, request
and response, the BIM model validator's answer, the round, the outcome (D11). Traces of firm drawings stay in S3, never in git.

<a id="built-by-element"></a>
What is built, by element. "Rough": run by the rooms prototype, `proto/w1232/`, one look again in place of 3 rounds:

| Element | 1 find | 2 label | 3 measure | 4 offer | 5 check | 6 answer | 7 settle | Trace |
|---|---|---|---|---|---|---|---|---|
| External wall | built: four finders and the resolver | built: the drawing expert, in a session | built | built (`bim/reader/offer.py`); rough on real floors | built: checks 1 to 7 | built | built: 3 rounds, then a question | built: one JSON line a step |
| Internal wall | the same finders; the AI traces what they miss, rough | rough | built (`bim/reader/job/faces.py`) | rough | built: element checks 2, 3, 4, 6 (1 and 5 look at external walls only), and [type, status, own height](bim-model-inside.md#the-checks) | built | rough | rough: each wall's answer |
| Inside door | built ([as built](reader-doors.md#inside-doors)) | rough | built | rough (`proto/w1232/doors.py`) | as the next row, and `leaf-size`, `status-unanswered` | built | rough | rough |
| Window, outside door | built on held outside walls (`bim/reader/job/openings.py`, `opening_tags.py`, `opening_schedule.py`; W1.318) | built: a closed list, by id | built | built: `add_opening` (W1.216), offered by `proto/w1232/openings.py` | built: `opening-size`, `opening-in-wall`, `opening-in-height`, `openings-overlap` | built | not built | not built |
| Room | built: the space between held walls (`bim/bimmodel/regions.py`) | built: names off the sheet's text; its ceiling, rough | built | rough (`bim/reader/floor/rooms.py`) | built: the room rules | built | rough | rough |
| Roof | built ([as built](reader-heights.md#roofs)); the reading [missed two of four marks](../results/roofs.md) | rough (`proto/w1330/`) | built | built: `bim/reader/job/roof_offer.py`; run by the prototype only | built: [the roof checks](bim-model-roof.md#roof-checks) | built | rough: 3 rounds, then a question | not built |

## Variation, stage by stage

This shows the route as seven stages: inside each, what varies and how it is handled; on each arrow, the fixed shape
handed on. Up: [architecture](../ARCHITECTURE.md#containers). Zoom into the walls stage:
[drawing reader, finders and the resolver](bim-reader.md#design-for-variation-finders-and-the-resolver-w1170).
History: [ADR 0099](../../decisions/0099-design-for-variation.md).

```mermaid
flowchart TB
    subgraph s1["1. pages"]
        v1["varies: title blocks, several drawings<br/>per sheet, revisions, line styles"] --> m1["title-block readers (plug-ins);<br/>a style profile per sheet, from its vectors"]
    end
    subgraph s2["2. dimension marks (paper mm, no scale needed)"]
        v2["varies: ticks or arrows, 4500 or 4.500,<br/>tiers, a number beside or on the line"] --> m2["mark finders (plug-ins): line, its ticks,<br/>its text, the span it measures"]
    end
    subgraph s3["3. scale and main angle"]
        v3["varies: printed text, a bar, none,<br/>text drawn as lines; a plan at 45 deg"] --> m3["scale sources vote; accepted only when<br/>dimension marks agree; main angle from<br/>the lines' directions"]
    end
    subgraph s4["4. walls"]
        v4["varies: hatch, grey fill, two heavy lines,<br/>layered, cavity leaves, clutter, pictures"] --> m4["finders (plug-ins) read the style profile, all run;<br/>the resolver: leaves, outer ring, evidence;<br/>the drawing expert (the AI) labels every candidate"]
    end
    subgraph s5["5. openings"]
        v5["varies: symbols, tags, a schedule or none"] --> m5["opening finders (plug-ins);<br/>the schedule as one more source"]
    end
    subgraph s6["6. BIM model validator"]
        v6["little varies"] --> m6["each check a small function in a list;<br/>tolerances as data (rules register)"]
    end
    subgraph s7["7. quantities, draft"]
        v7["varies: NRM 1 or NRM 2,<br/>the firm's layout"] --> m7["rule cards as data;<br/>the NRM mapping a table"]
    end
    s1 -- "drawing list + style profile per sheet" --> s2
    s2 -- "dimension marks: line, ticks, text, span (paper mm)" --> s3
    s3 -- "one checked scale + the main angle per drawing; printed spans (metres)" --> s4
    s4 -- "resolved walls (sheet metres, evidence)" --> s5
    s5 -- "walls and openings: mark, width, height, host" --> s6
    s6 -- "the BIM model (metres, basis, source)" --> s7
    s7 --> out["take-off lines: quantity, unit, NRM code, wall ids"]
```

| Stage | Fixed shape it hands on | Mechanism for variation | Built |
|---|---|---|---|
| 1. pages | drawing list (drawing id, page, box on the page, kind, level) and a style profile per sheet (fill colours, line weight bands, hatch angles, layer names: data) | title-block readers as plug-ins; the AI labels a page none can read | no: one page is given |
| 2. dimension marks | per mark: its line, its ticks or arrows, its text, the span it measures, in paper mm; needs no scale | mark finders as plug-ins | number rows only (wrong on real plans: 30 of 34 refused) |
| 3. scale, main angle | one checked scale and the drawing's main angle; printed spans (value in metres, the span it measures) | sources (printed text, scale bar, title block) vote; accepted only when spans of dimension marks agree (1%); none agree: a question. Finders measure angles from the main angle | printed text only |
| 4. walls | resolved walls: faces in sheet metres, leaves, evidence | finders, all run, reading the style profile (a picture page: one more finder reads its pixels, W1.174); the resolver (leaf pairing, outer ring, ranking by evidence); the drawing expert (the AI) labels every candidate, code measures | four finders (hatch, fill, two lines, pixels), the resolver but for leaf pairing, the labels |
| 5. openings | opening: mark, width, height, host wall | finders for door and window symbols and tags; a schedule as one more source | inside doors (W1.254); windows and outside doors (W1.318) |
| 6. BIM model validator | walls and openings in the BIM model, metres, a basis per number | a list of small checks; tolerances as data | walls, openings, rooms ([the rules](bim-model.md#rules-and-tolerances-written-before-the-code)) |
| 7. quantities, draft | take-off lines that point at wall ids | rule cards as data; the NRM mapping a table (NRM 2 = a new table) | the list, the NRM 2 section of each item and the draft workbook, for what the list holds ([draft](draft.md)); no rule cards |

The rules every stage follows:

1. **Fixed hand-overs.** A stage hands the next the shape in the table above. A new drawing style never changes a
   hand-over shape; it adds a plug-in or data inside one stage.
2. **Plug-ins: all run, evidence decides.** One interface, many implementations. Every plug-in runs on every drawing
   and each result carries its evidence. The stage's resolver ranks by evidence counts in a fixed order, never by
   which plug-in ran first; a tie is labelled or becomes a question; every loser is traced with its reason.
3. **Or data.** A tolerance lives in the [rules register](rules-register.md); a style profile, a repair table and a
   measuring rule (rule card) are data. Changing one is a data change, one at a time, with a re-run of the real plans.
4. **A functional core.** Plug-ins and resolvers are pure functions on immutable data. The one stateful object is the
   BIM model validator, which guards the BIM model ([bim model](bim-model.md)).
5. **The AI is a labeller, never a finder.** As the drawing expert (W1.172) it labels every candidate: it gets tile
   pairs (the page as printed, and the same with numbered candidate lines) and answers per id from a closed set
   (outside wall, inside wall, not a wall), plus the tiles where it sees a wall code missed. Code checks every
   label. The AI never returns a coordinate or a number; code measures. The rough rooms reading departs from this:
   [a known exception to principle 3, waiting for Florin](bim-reader-job.md#known-exception) ([drawing reader](bim-reader.md#the-drawing-expert-labels-every-candidate-w1172-replaces-a-labeller-only-on-a-tie)).
6. **Drawing habits are pieces, switched on by evidence.** What one firm's drawings do (a floor pattern, a window
   frame drawn as lines) is one file in `bim/reader/habits/`, run only where its evidence is found, so it cannot move
   a drawing without it ([drawing reader, layers](bim-reader.md#layers-the-core-apart-from-drawing-habits-w1177)).
7. **Three kinds of wall, kept apart:** wall candidate, wall, take-off line ([domain model](domain-model.md#three-kinds-of-wall-kept-apart)).

Options weighed, with their cost:

| Option | Cost | Why not, or why |
|---|---|---|
| One path per drawing style, chosen by a style guess | small now | a wrong guess loses the whole drawing; styles mix on one sheet |
| The first plug-in that matches wins | small | order decides, not evidence; finders become coupled |
| A score from 0 to 1 per candidate | small | invented weights nobody can check; counts of evidence can be checked |
| **Chosen: all plug-ins run; ranked by evidence counts; fixed hand-overs** | a resolver per stage; each plug-in tested alone | a new style is a new plug-in, tested alone; nothing else changes |

Later, not built (Florin, 18 Dec): the tool learns new drawing and take-off styles by adding habit pieces; later the
AI may propose a habit, and the same gates accept or refuse it.

```mermaid
flowchart LR
    miss["a miss on a new<br/>firm's drawing"] -.-> prop["a habit piece proposed<br/>(a developer; later the AI)"]
    prop -.-> gates{"the same gates:<br/>red flavour first,<br/>leave-one-out, ratchet"}
    gates -. "pass" .-> reg["the registry"]
    gates -. "fail" .-> no["refused, with the reason"]
    classDef todo stroke-dasharray: 5 5
    class miss,prop,gates,reg,no todo
```

## A worked example: three answers from the BIM model validator

This is the real output of `bim/bimmodel` for a 10 x 8 m box of 300 mm walls on storey "Ground" (wall centrelines:
corners at (0, 0), (10, 0), (10, 8), (0, 8), in metres). Source on every add: drawing A-100, page 1, "faces of the
black wall shape".

1. **A good wall is accepted.** The south wall: outer face from (-0.15, -0.15) to (10.15, -0.15), inner face from
   (0.15, 0.15) to (9.85, 0.15). Faces parallel; thickness 300 mm, inside 100 to 600 mm; it crosses nothing.
   Answer: **Accepted, id W1**.
2. **A 50 mm pair is refused.** Two lines 50 mm apart, at y = 0.20 and y = 0.25, from x = 2 to x = 8. Answer:
   **Refused**, rule `thickness`: "The wall is 50 mm thick (100 to 600 mm)." Numbers: thickness 0.050, min 0.100,
   max 0.600. Nearby: W1. Hint: "Check the scale, and that both faces are this wall's (not a lining or a frame)."
   The BIM model is unchanged; no id is used. The drawing reader looks again: most likely a lining on W1's inside face.
3. **Storey done with 3 of 4 walls is refused.** The east and north walls are added (W2, W3); the west wall is
   missed. The drawing reader says the storey is done. Answer: **Refused**, rule `walls-close`: "An end of W1 at (0.000,
   0.000) meets no other wall's end." Numbers: x 0, y 0, ends met 0, gap 8.0 m. Nearby: W1. Hint: "A wall missing,
   or read too short: look along the gap." The storey stays open. The drawing reader looks along the gap, finds the west
   wall (W4), and says done again: **Accepted, storey Ground closed**.

## The detail pages

- [bim model](bim-model.md): the BIM model validator, stages 4 to 6. What goes in, what comes back, every rule and its tolerance.
- [drawing reader](bim-reader.md): stages 1 to 3, for walls today.
- [drawing reader, a whole job](bim-reader-job.md): built for walls and rooms of one floor, inside doors, windows and outside doors, and the level finders;
  the rest designed, not built (W1.222): the drawing list of a job, the
  walls of every storey, parts of a building, heights and openings from elevations and sections; what a picture page
  changes in each step.
- [drawing survey](drawing-survey.md): what the firms' drawings look like, so the drawn plans (box 2) copy them.
- Below on this page: the test bed, box 2 of the full circle (plans and sheets drawn from a BIM model).
- Built (W1.207): storeys, wall heights and plain wall quantities read from the BIM model: [bim model, storeys and wall
  heights](bim-model.md#storeys-and-wall-heights-w1207).
- Built (W1.216): openings (a window or a door in a wall) and wall areas net of them: [bim model, openings in
  walls](bim-model.md#openings-in-walls-w1216).
- Built (W1.228): inside walls with a type, a status and their own height, and their length and gross area by type.
- Built (W1.232): rooms between the walls held, their checks, floor and ceiling area by room, and the floor check
  ([inside the building](bim-model-inside.md#rooms-found-by-code-from-what-the-bim-model-holds)); fed by the rough rooms reading (`proto/w1232/`).
- Built (W1.254), a prototype step: inside doors, their size, tag and count ([as built](reader-doors.md#inside-doors)).
- Built (W1.318, W1.325), a prototype step: windows and outside doors from the plan and the schedule ([as built](reader-windows.md#outside-openings)); its windows are [on the list](quantities.md#windows) (W1.389).
- Designed, not built: linings ([inside the building](bim-model-inside.md), W1.227).
- Not built yet, no design doc: the NRM quantities from the BIM model (W1.160).
- The decisions: [ADR 0094](../../decisions/0094-route-builds-a-bim-model.md) (decision 10 above all).

## The test bed: plans drawn from a BIM model (W1.151)

Box 2 of the full circle, first form. Step 1 of the full circle (W1.161; ADR 0094 decision 10) came after it and is built:
code draws the reference BIM model's (first one: the Duplex) ground floor as drawings that look like a firm's (D3), the drawing reader reads its external walls,
the comparer scores them (D12).

This diagram shows how code draws one plan per storey from a BIM model, and how the test checks every object is on
it.

```mermaid
flowchart LR
    ifc[("BIM model<br/>(IFC file)")] --> draw["storey_plans<br/>IfcOpenShell draw,<br/>cut 1.2 m above the storey"]
    draw --> plan["one plan per storey<br/>shown: GlobalId -> cut / symbol / above / below"]
    draw -. "objects IfcOpenShell leaves off" .-> ours["our outline<br/>(convex hull, y flipped)"] --> plan
    plan --> test{"test: every room, wall,<br/>door, window of the storey<br/>is on its plan"}
```

## What it does

`bim.plans.storey_plans(model)` draws one floor plan per storey with IfcOpenShell's drawing module (the same
serializer as IfcConvert), cut at 1.2 m above the storey, and records how each object is shown:

| Mark | Meaning | Drawn as |
|---|---|---|
| `cut` | the cut passes through it; a room's outline and number | solid (IfcOpenShell, or our outline when it leaves the object off) |
| `symbol` | IfcOpenShell draws only a symbol (a door swing at floor level) | IfcOpenShell's symbol |
| `above` | its body is wholly above the cut (Florin, 16 Dec, option b) | our outline, dashed; IfcOpenShell's symbol for it removed |
| `below` | its body is wholly below the cut | our outline, solid |

Our outline is the convex hull of the body seen from above, placed with the storey's `matrix3` and the y flip that
matrix leaves out (checked: our outline of each wall IfcOpenShell cuts matches its drawing within 1 mm on paper).

## The test (on demand)

`tests/test_bim_plans.py`, marker `bim` (deselected by default): `uv sync --group bim`, then `uv run pytest -m bim`
(all tests marked `bim`: [how to run them](loop.md#the-loop-for-one-work-item)). Input: the public Duplex Apartment model (buildingSMART community, CC BY 4.0), fetched at test time
from a pinned commit, sha256 checked, cached outside git. The reference key is read from the BIM model by containment:
Level 1 holds 10 rooms, 21 walls, 8 doors, 4 windows; Level 2 holds 10, 25, 8, 18.

Step 1 history (16 Dec): three cuts (0.6, 1.2, 2.0 m) missed 10 walls near the ceiling (S3
`takeoff/bt-cloud/ifc-target/STAGE1-STEP1.md`). Florin chose: one cut at 1.2 m, everything above it dashed, as a test,
red first. Red (commits eb2c6e1, 73ac44d): 22 objects missing (14 wholly above the cut; 8 Level 2 windows that run
down from Level 1, left off every plan by IfcOpenShell). The pinned key: 6 (Level 1) and 8 (Level 2) objects lie
wholly above the cut. Green: all 7 tests pass; Level 2 shows 57 cut, 12 above, 7 symbol, 4 below.

## Dependencies

Group `bim`: `ifcopenshell==0.8.4` (LGPL-3.0, used as a library). 0.9.0's draw module fails (an SVG class lookup on
a raw pointer), so the version is pinned.

## Stage 1, step 2: sheets, the drawing reader, the comparer (16 Dec)

This diagram shows how a plan becomes a printed sheet, what the drawing reader takes from it, and where the comparer
will score it against the reference key.

```mermaid
flowchart LR
    plan["storey plan<br/>(step 1)"] --> sheet["bim.sheets.sheet<br/>A1, 1:100, title,<br/>printed scale, 0-5 m bar"]
    sheet --> pdf["sheet PDF (vector)<br/>Chromium, or PyMuPDF in tests"] --> reader["bim.reader.read_walls<br/>Wall: axis, thickness (m)"]
    plan --> key["bim.sheets.sheet_key<br/>objects on the sheet (mm)"]
    reader -. "Wall to bim.compare.Found<br/>not built yet" .-> cmp["bim.compare<br/>object by object, bands"]
    key --> cmp
```

Solid: built and tested. Dashed: not built yet. Nothing makes a `bim.compare.Found` today: the drawing reader returns
`Wall` objects in sheet metres (y down), the comparer reads wall runs in sheet mm; the step that turns one into the
other is not written. The drawing reader's own test checks its walls against the reference key directly
([drawing reader](bim-reader.md)).

- `bim.sheets.sheet(plan)`: the A1 sheet as SVG. Style fixed before any drawing reader ran: cut walls black (Revit poche,
  as on B-004), room labels as IfcOpenShell prints them, objects above the cut dashed. Changed for the drawing reader
  (16 Dec, [drawing reader](bim-reader.md)): the style is written inline on every path and text (PyMuPDF ignores a
  `<style>` sheet), and only cut walls are filled; cut windows, doors, stairs are outlined, as architects draw (the
  first sheets filled every cut object, and a 4.8 m door frame read as a wall).
- `bim.sheets.sheet_key(model, plan)`: each room, wall, door and window of the storey on the sheet (mm). A room's
  point is its printed label; its area is its outline as drawn (the Duplex hallways' bodies give a footprint of 0).
- `bim.compare`: rooms by the found shape holding the label point, banded by area; walls by the share of their axis
  a found run lies beside (parallel within 15 degrees, within 300 mm); doors and windows by a door arc within 1 m.
  Bands as ADR 0074. Standard library only; tests in the default suite (`tests/test_bim_compare.py`).

Step 2 result (S3 `takeoff/bt-cloud/ifc-target/STAGE1-STEP2.md`): 2a sheets pass (both sheets: 10/10 room numbers
in the text layer, the scale printed, black fills). 2b stopped: the old route's page reader ran (2 drawing pages);
its wall picture found no walls on either sheet; its wall runs did not run (they needed an AI step this baseline
left out). The old route was removed by ADR 0095; the drawing reader (`bim/reader/`) replaces it. Stop rule: the room finder and the comparison were not run.

## Full circle step 1, part B: a sheet in a firm's style (W1.161, increment 2)

This shows how code draws the reference storey as a firm would, at 1:50 on A1, straight from the reference BIM
model's geometry: walls hatched by type, door swings, windows, dimension chains with an overall per side.

```mermaid
flowchart LR
    ifc[("reference BIM model<br/>(the Duplex IFC file)")] --> ref["bim.reference<br/>storey_walls, external_walls<br/>outline, openings (m)"]
    ref --> draw["bim.firm_sheet.firm_sheet<br/>A1, 1:50, plan in sheet mm"]
    draw --> walls["walls cut at 1.2 m:<br/>outline per piece between openings,<br/>hatch by type"]
    draw --> open["doors: leaf + quarter arc;<br/>windows: frame + glass line"]
    draw --> dims["per external side: chain at the<br/>opening edges, then the overall;<br/>tick ends, mm text"]
    draw --> title["title, SCALE 1:50 @ A1,<br/>0-5 m bar"]
    walls & open & dims & title --> svg["sheet SVG, printed to a<br/>vector PDF (PyMuPDF in tests)"]
```

The old 1:100 black-fill sheet (`bim.sheets`) stays for the old tests; the drawing reader moves to this sheet in
increment 3. Choices, fixed before the code (17 Dec):

| Rule | Value | Why |
|---|---|---|
| Scale, paper | 1:50 on A1 landscape (841 x 594 mm): 20 paper mm per metre; plan centred in the area left of a 120 mm wide title panel | [drawing survey](drawing-survey.md): 1:50 on A1, panel on the right |
| What is cut | a wall, door or window whose body spans 1.2 m above the storey | as `bim.plans` |
| Wall shape | the wall's minimum rectangle seen from above, cut into pieces at its openings that span the cut height (a door, a window); a wall whose outline is not a rectangle (more than 4 hull points) is drawn whole | walls are straight in step 1 |
| Hatch by type | wall type name holds "Brick": diagonal lines at 45 degrees, 1.5 mm apart; "CMU" or "Block": cross-hatch at 45 and 135 degrees, 2 mm apart; any other: outline only (studs) | survey: walls hatched by type, never solid black |
| Wall style (W1.171) | `firm_sheet(model, storey, style=...)`: `hatch` (above, the default), `fill` (each piece a grey filled outline), `two-line` (each piece's sides as separate lines, no fill, no hatch). Drawn apart from the drawing reader, for its metamorphic test: the same building in each style must give the same walls | survey: solid or grey fill and two heavy lines are the commonest other styles |
| Flavours (W1.175) | `firm_sheet(..., flavours=(...))`: what real plans draw that is not a wall, one flavour per cause found on a real plan: `floor_pattern` (short dashes in pairs at 45 degrees over the floor plate and 1 m past it), `site_line` (a kerb, two lines 0.1 m apart, 2.5 m outside the building), `cavity_leaves` (each outside wall as two leaves and a cavity), `second_plan` (the plan again beside it, walls lined up). They combine. The full circle runs on every flavour: [bim-reader.md, the loop](bim-reader.md#the-loop-that-stops-us-going-in-circles-w1173-w1175) | real-plan causes (bim-reader.md, "Why code misses walls") |
| Printed as (W1.174) | `bim.printer.print_pdf(svg, medium)`: `vector` (the SVG as it is) or `picture` (the whole sheet printed to one grey picture, its text kept as vectors on top, as F-002's ground floor; dpi and JPEG quality can be set). The drawing does not change, only how it is printed. The full circle runs every style and flavour both ways: [bim-reader.md, picture pages](bim-reader.md#picture-pages-walls-found-from-pixels-w1174) | F-002: walls in a picture, text as vectors; picture pages on other jobs (drawing survey) |
| Line weights | wall outlines 0.35 mm, hatch 0.13 mm, doors and windows 0.18 mm, dimensions 0.13 mm | a firm's heavy cut line, light hatch |
| Door | leaf as a line from the hinge, square to the wall, as long as the opening; a quarter arc (SVG arc) from the leaf's end back to the far jamb; hinge at the opening's first end, swing to the inside | survey: door swings on 8 of 8 jobs |
| Window | the opening's outline plus one glass line along the wall's middle | |
| External walls (the reference key) | walls marked `IsExternal` (Pset_WallCommon) whose outline touches the convex hull of all such walls within 10 mm: the Duplex's party walls are marked external but sit inside | the IFC flag alone would count party walls |
| Dimension chains | per side of the external walls' outer hull: tier 1, 1.0 m outside: break points at every corner and opening edge on that side; tier 2, 1.6 m outside: the overall. Witness tick: a 45 degree line 2 mm long; text in whole mm, 2.5 mm high, above the line (turned for vertical sides) | survey: tick-ended chains, 2 or 3 tiers outside |
| Same drawing twice | byte-identical SVG | a test bed with no noise |

Test (`tests/test_firm_sheet.py`, marker `bim`, red first). Pass marks: Duplex Level 1 has 4 external walls (pinned);
each external wall's cut pieces are on the sheet as closed outlines (corners within 0.5 paper mm) with hatch lines
inside and no fill; no path on the sheet is filled black; every cut door of the storey has an arc; each of the 4 sides
has an overall equal to its outer length in mm (within 1 mm) and a chain whose parts sum to it; "SCALE 1:50" is in
the text; two runs byte-identical; the printed PDF keeps every dimension text in its text layer.

Code map: `bim/reference.py` (the reference storey's walls, openings and external walls, in metres);
`bim/firm_sheet.py` (the drawing).

## The score: our BIM model against the original, wall by wall (W1.167)

**Frozen 17 Dec 2026, before the first run.** Any change needs Florin's yes, through the manager, one change at a
time (ADR 0098). A change is a new dated row in the table below, never an edit of a row.

This shows the score: our accepted walls and the original's walls brought into one frame, paired, then each pair
banded and each miss split.

```mermaid
flowchart LR
    ours[("our BIM model<br/>accepted walls")] --> frame["into the original's frame<br/>(the sheet's known placement)"]
    ref[("the original<br/>external walls of the storey")] --> axes["axis, thickness,<br/>joined-centreline length"]
    frame & axes --> pair{"pair: parallel 5 deg,<br/>300 mm apart,<br/>overlap half"}
    pair -- "paired" --> bands["length band, thickness band<br/>(10, 25, 50%)"]
    pair -- "original left" --> missed["missed: found wrong"]
    pair -- "ours left" --> invented["invented: found wrong"]
    bands -- "outside 10%" --> mwrong["measured wrong"]
```

| Rule | Value (frozen 17 Dec) |
|---|---|
| What is scored | the external walls of one storey: the original's (`bim.reference.external_walls`) against every wall our BIM model accepted on that storey |
| One frame | our walls (sheet metres, y up) move into the original's plan frame by the sheet's known placement: x - origin x / 20, y + origin y / 20 at 1:50 (`FirmSheet.origin`, paper mm). Generated drawings only: the drawing reader never sees it |
| The original's wall | from its body seen from above: the minimum rectangle; axis = its long midline; thickness = its short side |
| Length, both sides | the joined-centreline length: the axis between the points where it meets the axes of its two neighbours in the loop (walls in order round the centre of their outer hull). Ours already end there; the original's are extended or trimmed to them |
| Pair | a wall of ours and one of the original's when their axes are parallel within 5 degrees, the distance between the axis lines is 300 mm or less, and they overlap along the axis by half the shorter length or more. One to one; the closest pairs first (by axis distance, then by ids) |
| Length band | by number (ADR 0074): abs(ours - original) / original: within 10%, within 25%, within 50%, over 50% |
| Thickness band | the same bands on thickness |
| Missed | an original wall with no pair: found wrong |
| Invented | a wall of ours with no pair: found wrong |
| Measured wrong | a pair whose length or thickness is outside 10% |
| Headline | walls paired / original walls; pairs with length and thickness both within 10%; missed; invented. Target: all within 10%, none missed, none invented (D12). Not met on our own generated drawing: stop, read the traces, report (D14) |

Code: `bim/score.py` (plain code, standard library). Tests: `tests/test_score.py` (default suite, made-up walls, red
first: each rule pass and fail) and `tests/test_score_duplex.py` (marker `bim`: the Duplex ground floor end to end:
drawn, printed, read, scored against the target).

First run (17 Dec 2026, rules as frozen, Duplex Level 1 drawn by `bim.firm_sheet`, read by `bim.reader.offer`):
original walls 4, paired 4, within 10% 4 (lengths 17.383, 8.383, 17.383, 8.383 m against the same to the mm;
thickness 417 mm against 417), missed 0, invented 0, measured wrong 0. The target is met on our own generated
drawing; one clean drawing style, one storey, external walls only.

| Date | Change to the score | Florin's yes |
|---|---|---|
| 17 Dec 2026 | first version, above | brief W1.167 (rules written and frozen before any run) |
