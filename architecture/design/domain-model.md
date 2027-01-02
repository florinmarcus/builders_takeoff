# Domain model: contexts and words

> Where am I: [architecture](../ARCHITECTURE.md) → [code guidelines](code-guidelines.md) → **this page**. Decision:
> [ADR 0068](../../decisions/0068-domain-driven-design.md) (domain-driven design, small, not a cathedral). The route:
> [ADR 0094](../../decisions/0094-route-builds-a-bim-model.md); the clean slate:
> [ADR 0095](../../decisions/0095-clean-slate-for-the-bim-model-route.md).

## Context map

```mermaid
flowchart LR
    dr["Drawings<br/>PDF pages, text, scale<br/>(bim/reader)"] --> bm["BIM model<br/>always valid: every add<br/>checked (bim/bimmodel)"]
    ai["the AI<br/>names what code cannot"] -- "labels by id, checked by code;<br/>rough traces (known exception)" --> dr
    bm -.-> q["Quantities<br/>code, our NRM rules<br/>(method/ rule cards)<br/>not built yet; plain<br/>quantities built"]
    q -.-> t["Take-off<br/>draft lines (bim/draft/);<br/>review file format (takeoff/)"]
    t --> ev["Evaluation<br/>golden sets, judges, bands (evals/)"]
    classDef todo stroke-dasharray: 5 5
    class q todo
```

Solid: built. Dashed: not built yet. What the BIM model holds and checks: [bim model](bim-model.md); plain quantities of walls,
openings and rooms are read from it (`bim/bimmodel/quantities.py`). The NRM
quantities (rule cards) have no code today.

- Each context owns its state and its validator; another context never fixes that state, it refuses it with a
  reason (ADR 0067).
- The BIM model is the aggregate that matters: every add (a wall, a room, an opening) is checked, and refused
  with a reason when it breaks a rule ([bim model](bim-model.md)): rooms close, walls join, an opening sits in one wall.
- The AI never writes to the BIM model: its answer is checked by code first. Which calls go through `ai/` and which are made
  by a Claude session: [model calls](model-calls.md).

## Three kinds of wall, kept apart

This shows one wall in its three forms: drawn (many candidates, paper units), built (one wall in the BIM model,
metres), counted (a take-off line that points at wall ids). One class per form; small separate functions translate
between them; the IFC file is a translation at the edge ([ADR 0099](../../decisions/0099-design-for-variation.md)).

```mermaid
classDiagram
    direction LR
    class WallCandidate {
        drawing side
        id: C1, C2 ...
        kind: leaf, whole, unknown
        face_a, face_b: paper mm
        primitives: vector ids used
        finder; style (trace only)
        many; may overlap
    }
    class Wall {
        BIM model side
        id: W1, W2 ...
        faces, axis: metres
        thickness, type, status
        source, basis per number
    }
    class TakeoffLine {
        quantity side
        quantity, unit, basis
        NRM code (mapping)
        wall ids
    }
    class IFC {
        IfcWall at the edge
    }
    WallCandidate --> Wall : resolver + BIM model validator
    Wall --> TakeoffLine : quantity rule (rule card)
    Wall ..> IFC : translation
```

| Form | Lives in | Units | How many per real wall | Who makes it | Who may change it |
|---|---|---|---|---|---|
| wall candidate | Drawings (`bim/reader/`) | paper mm, the drawing's own frame | 0 to many (finders overlap; a cavity wall gives two leaves) | a finder (plug-in); never the AI. A wall the AI traces is no candidate: [a known exception to principle 3, waiting for Florin](bim-reader-job.md#known-exception) | nobody: immutable; the resolver makes new ones |
| wall | BIM model (`bim/bimmodel/`) | metres, the storey's plan frame | exactly 1 | the BIM model validator, from a resolved candidate | only the BIM model validator |
| take-off line | Take-off (`takeoff/`) | the rule card's unit | 1 per quantity rule | a quantity rule, from walls | nobody after the draft is written |

## Words

One name per thing. New and changed code uses the name in the last column.

| Term | Meaning | Context | In code |
|---|---|---|---|
| job | one tender: its drawings, specs and take-off | all | `job` |
| sheet | one drawing page | Drawings | `sheet`, page ref `P019` |
| scale | the scale of one drawing, not of a sheet, proved on its own lines where it can be; what is printed and the settings are voices ([the rule](reader-scale.md#page-scale)) | Drawings | `scale` |
| CAD drawing (DWG) | lines and layers drawn in a CAD program, no objects; a PDF may be printed from one | Drawings | `cad_drawing` |
| BIM model | the building we build from the drawings: objects that know what they are, their type and place | BIM model | `bim` |
| IFC file | the open file format (ISO 16739) a BIM model is saved in; only when the file or format is meant | BIM model | `.ifc`, `ifc_file` |
| drawing reader | code that finds and measures elements on a drawing and offers each one to the BIM model validator (Florin, 17 Dec) | Drawings | `bim/reader/` |
| BIM model validator | the only way into the BIM model: checks each add, accepts it with an id or refuses it with a reason (Florin, 17 Dec) | BIM model | `bim/bimmodel/` (`BimModel`) |
| element | one BIM object: wall, slab, roof, door, window, stair, covering | BIM model | `IfcWall` ... |
| wall candidate | a wall or a leaf as one finder saw it on a drawing: two face lines in paper mm, its kind (leaf, whole, unknown), the vector ids it used; many per wall, may overlap | Drawings | `WallCandidate` (`bim/reader/candidates.py`) |
| labeller | a plug-in that names candidates from a closed set; since W1.172 the drawing expert (the AI) labels every candidate (outside wall, inside wall, not a wall) on tile pairs; it never measures | Drawings | `bim/reader/labels.py` (checks), `bim/reader/expert.py` |
| wall | the one wall in the BIM model: faces and axis in metres, thickness, type, status, source, id | BIM model | `bim.bimmodel.Wall` |
| finder | a plug-in that turns a drawing's vectors into candidates of one kind; all finders run | Drawings | `WallFinder` (`bim/reader/candidates.py`); the four built are in `bim/reader/finders/` |
| resolver | pure code that merges, finds the outer ring and ranks candidates by evidence counts into walls to offer; pairing the leaves of a cavity wall is not built | Drawings | `bim/reader/core/resolver.py` |
| storey, space, opening | a level of the building; a room; a hole in a wall that a door or window fills | BIM model | `StoreyIn`, `Room`, `Opening` |
| evidence | why we believe an element: page, mark, crop, printed text, how it was measured | BIM model | `Source` (drawing, page, how); the rest not built |
| the AI | Claude reading drawings, one typed task per call | the AI | `ai.tasks.run_task` |
| quantity | one measured value, with its source, under a named rule | Quantities | `quantity` |
| rule card | our words for one NRM 1 code; cites the section number only | Quantities | `method/nrm1-rules.v1.json` |
| NRM group, element code | NRM 1 group (`2.8`) and element (`2.8.1`) | Quantities | `nrm_group`, `element` |
| line | one take-off row: words, unit, quantity, source | Take-off | `line` |
| review file | the take-off file, one version per round | Take-off | `review.vN.json` ([review file](review-file.md)) |
| question | what is missing: a scale, a dimension, a type; never a guess | all | `question` |
| new work, a new finish, stays as it is | on an altered house, what a person says their work is on a floor or a ceiling: all new; a finish on what is there; none ([old work](old-work.md)) | Take-off | `NEW`, `FINISH`, `STAYS` (`bim/joblist/old_work.py`) |
| assumption | a value taken without a printed figure, flagged on its line (rule 4) | Quantities, Take-off | `assumption` |
| firm line | one line of the firm's own take-off | Evaluation | `firm_line` |
| calibrated take-off | our approved reference for one work job, what we score against: the firm's drawn and implied lines rewritten in our terms, plus our own lines, each with its source. Retired names for it: answer key, static answer key, expected set, our full take-off, ruler. Where a page, a file or a login still says one of them, read this | Evaluation | `evals/expected_set.py`, `evals/answer_key.py`; S3 `calibrated/` ([data map](data-map.md)) |
| ideal set, drawings-only set | the firm's take-off cleaned; then only its drawn and implied lines. The firm's, never ours | Evaluation | [the golden set](golden-set.md) |
| node | one kind of item, the names the calibrated take-offs and the node judge use | Evaluation | `method/dictionary.v2.json` |
| band | how far our quantity is from the firm's: within 10, 25, 50%, >50%, unit mismatch, not found | Evaluation | `band_of` |
| run, rung | one eval run folder; one experiment: one change, two runs a side | Evaluation | `RUN`, rung |

Never "model" alone: say BIM model, the AI, or name the AI model.
