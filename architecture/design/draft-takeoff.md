# Draft take-off skill, step 1 (W1.5)

> Where am I: [map](../README.md) → plugin side → **this page**.

Step 1 of [ADR 0004](../../decisions/0004-review-file-and-two-steps.md): Claude reads a job's drawings and
specification, measures on its own, and writes a review file that the core checks. Skill: [plugin/skills/draft-takeoff/SKILL.md](../../plugin/skills/draft-takeoff/SKILL.md).

```mermaid
flowchart LR
    dr[("opened folder, a sub-folder,<br/>another folder or attached files<br/>(PDF)")] --> fd["1. find the documents<br/>sort by title block: drawings,<br/>specs, other (skipped)<br/>flag old revisions, duplicates<br/>(find-documents.md)"]
    fd --> ok1{"builder:<br/>is that everything?"}
    ok1 -- corrections --> fd
    ok1 -- yes --> l["2. list drawings D1.. and<br/>specifications S1..<br/>file, sha256, pages"]
    l --> rs["3. read the specifications<br/>short list per section<br/>(specs.md)"]
    rs --> sc["4. check each scale<br/>checked / not checked /<br/>no scale / do not scale"]
    sc --> op["5. compare every opening<br/>plan vs elevation table"]
    op --> nrm["6. read the method per section<br/>method/nrm1-map.v1.json -> codes<br/>method/nrm1-rules.v1.json -> card<br/>(nrm1-v2.md optional)"]
    nrm --> det["6. walk the checklist<br/>detail/items.v1.json<br/>one line per kind shown"]
    det --> m["6-7. measure in the<br/>15 fixed sections<br/>quantity from drawings,<br/>description from the spec (spec_ref)<br/>source + basis + nrm1_code"]
    rs -. "spec and drawings disagree,<br/>or spec silent" .-> q
    det -. "likely but not shown" .-> q
    nrm -. "no card fits" .-> q
    m --> q["8. every gap<br/>becomes a question"]
    q --> c["9. confidence<br/>4 dimensions per section"]
    c --> j[("review.v1.json")]
    j --> chk{"11. core check<br/>run_check.py"}
    chk -- problems --> m
    chk -- ok --> rv["12. takeoff-reviewer agent<br/>file paths only, read only<br/>(review-loop.md, ADR 0026)"]
    rv -- "fix_first, round 1 or 2:<br/>fix from the drawings" --> m
    rv -- "ship, or round 3:<br/>open findings = questions" --> v["13. --views"]
    rv --> lg[("loop.log.json")]
    v --> xl[("review.xlsx<br/>estimator's file, tabs")]
    v --> md[("review.md")]
    v --> csv[("review.csv<br/>rate blank")]
```

## Where it runs (C4, containers)

```mermaid
flowchart TB
    subgraph firm["Firm's environment"]
        app["Claude app<br/>(firm's plan)"] --> sk["draft-takeoff skill<br/>(instructions only)"]
        sk -- "file paths only" --> ag["takeoff-reviewer agent<br/>(plugin subagent, read only)"]
        sk --> kit["in the skill's own folder:<br/>run_check.py + copy of takeoff/ + example<br/>(standard library)"]
        app --> st[("firm's storage<br/>drawings, review files")]
    end
    core["takeoff/ core in our repo"] -. "copied by --sync,<br/>kept the same by a test" .-> kit
```

- The skill is text. Claude does the reading and measuring. The check and the views are plain code
  ([ADR 0006](../../decisions/0006-one-core-two-hosts.md)). Since W1.19 the skill carries its own copy of the
  core, so it runs when uploaded alone; `run_check.py --sync` keeps every copy the same as `takeoff/`. Its
  `BUNDLES` list also names `planning-takeoff` (W1.27), which carries the same copy and runner.
- Two rules from the first source check (W1.19): cite every drawing a figure comes from (`also` beside the main
  drawing); and when two drawings show the same thing differently, even by eye on a do-not-scale sheet, rate
  consistency `partial` or `missing` and ask a question. The scaled figure is never a quantity.
- W1.20: when written figures give an area or length but the build-up or finish is not stated, the line is still
  written, basis `dimensioned`, "build-up not shown", with a question for the specification. Only a quantity
  that needs a missing dimension is `assumed`. A section that applies gets every line the figures support.
- W1.21: before any line, a table of every door, window and rooflight, one row each, as it shows on each plan
  and each elevation (label, leaves, width by eye against a written dimension). A row that differs makes
  windows-and-doors consistency `partial` and a question naming both drawings. The by-eye width is never a
  quantity. Reason: the general rule above missed a patio door drawn narrower on the plan than the elevation in
  3 of 3 runs.
- P71 (ADR 0021): before each section the skill reads `method/nrm1-map.v1.json` (in its own folder, in git: our
  15 sections to NRM 1 element codes, line ranges, unit, a one-line rule in our words), then only that line range
  of `nrm1-v2.md` (the job folder's `method/`, or `BT_NRM_DIR`). Each line gets `nrm1_code` and states the rule in
  how measured with the NRM section. No rule found: a question, never a guess. The NRM text never goes in git.
- P98 (ADR 0025): the method ships in the plugin. `method/nrm1-rules.v1.json` (in git) has one rule card per NRM
  code, in our own words: unit, what to measure and how, deductions, what is in, what is out and where it goes
  instead, how to split, the NRM reference and `lines` in the private extraction. The skill reads the card first
  and measures to it; the full text is an optional deeper check on the laptop. A test keeps the cards free of any
  7-word run from the NRM text. Gaps: P98, P99.
- `method/qty-map.v*.json` sits in the same folder but is read by the house route (`extract/draft.py`), not by
  this skill: which house measures make each take-off quantity. From v5 (ADR 0052) each measure also names its
  faces, split and layer, and the CSV carries `line_id`, `measures`, `layer`. Flow: [measures](measures.md).
- `method/implies.v2.json` (W1.97; v2 W1.130, v1 kept) sits there too, read by the inventory rebuild rule `implies`
  (`extract/keyset_implies.py`), not by this skill: which companion a listed item plainly needs (a site wall its
  footing, a buried pipe its trench; since W1.105 a shower tray its screen, a bath frame its bath, a boarded wet
  room its moisture-resistant board, rows I13 to I16). Rows and evidence: [rules register](rules-register.md),
  "Implied companions".
- P81 (ADR 0022): after the method, the skill walks `detail/items.v1.json` (in its folder, in git): per section
  the item kinds a builder prices, unit, how to split (per storey, wall type, window) and how common in 8 work
  jobs. One line per kind the drawings show; not shown is skipped; likely but not shown is a question. Built from
  one firm's work jobs only, never the holdout, in our words with no ids, names, brands or prices.
- P94 (ADR 0024): the job specification is an input at every step. Step 1 registers specification documents (a
  spec, construction notes, a schedule of finishes, doors or windows, a notes-only sheet) as `S1`, `S2` ... beside
  the drawings. Step 2 reads them before any measuring and keeps a short list per section. Each line's quantity
  still comes only from the drawings; its description takes the specification from the spec, cited in `spec_ref`
  (spec, page, clause or note). Spec and drawings disagree, or the spec is silent where one is needed: a question.
  Detail in the skill's `specs.md`, so `SKILL.md` stays under its size test.
- P100 (ADR 0026): the plugin is the product, version 1 alpha (1.0.0-alpha.2). Step 1 finds the documents (`find-documents.md`): the
  opened folder first, then asks; never the whole disk. PDFs are sorted by title block and content into drawings,
  specifications and other papers (skipped); old revisions and duplicates are flagged; missing kinds are questions.
  The builder says yes to the list before any measuring. Outputs go in the folder Claude was opened in. After the
  check passes, step 12 (`review-loop.md`) calls the plugin's `takeoff-reviewer` agent with file paths only, up to
  3 rounds, fixing by the fixer v3 rules; open findings become questions; rounds go to `loop.log.json` (log schema
  v1, `"route": "plugin"`). `takeoff/loop.py` stays the headless route for evals. Gaps: P100 to P103.
- `run_check.py FOLDER --views` writes `review.xlsx` (one tab per section, ADR 0023), `review.md` and `review.csv`
  only when the check passes.

## The live page (ADR 0071)

A job with clarifying questions runs in `~/Take-offs/<job>/`. On the first job the skill publishes the firm's own
copy of `plugin/live-view/index.html` (`live-page.md`); installed as an app, the page reads the job folder and writes
the answers there. The skill copies nothing to the page and never writes an answer. Design: [live view](live-view.md).

## Basis, and what it allows

| Basis | Meaning | Needs |
|---|---|---|
| `dimensioned` | worked out from written figures | drawing, page, the sum |
| `scaled` | measured off the sheet | a drawing whose scale is `checked` (or a question if `not_checked`); never `no_scale` or `do_not_scale` |
| `counted` | counted on the drawing | drawing, page |
| `assumed` | a guess | drawing, page, and a question on the line |
| `provisional` | provisional sum | nothing |

## First run (Hertsmere 26/1654/HSE)

Run in the take-off builder's session on 2026-12-01. The output stays out of git (AGENTS.md rule 1) and went to
the manager. It showed two gaps for the measurement rules: wall thickness not written (parking lot P23) and
window and door sizes not written (P24).
