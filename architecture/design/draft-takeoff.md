# Draft take-off skill, step 1 (W1.5)

Step 1 of [ADR 0004](../../decisions/0004-review-file-and-two-steps.md): Claude reads a job's drawings, measures on
its own, and writes a review file that the core checks. Skill: [plugin/skills/draft-takeoff/SKILL.md](../../plugin/skills/draft-takeoff/SKILL.md).

```mermaid
flowchart LR
    dr[("job folder<br/>drawings (PDF)")] --> l["1. list drawings<br/>file, sha256, pages"]
    l --> sc["2. check each scale<br/>checked / not checked /<br/>no scale / do not scale"]
    sc --> op["3. compare every opening<br/>plan vs elevation table"]
    op --> nrm["4. read the method per section<br/>method/nrm1-map.v1.json<br/>-> line range of nrm1-v2.md"]
    nrm --> det["4. walk the checklist<br/>detail/items.v1.json<br/>one line per kind shown"]
    det --> m["4-5. measure in the<br/>15 fixed sections<br/>source + basis + nrm1_code"]
    det -. "likely but not shown" .-> q
    nrm -. "no rule found" .-> q
    m --> q["6. every gap<br/>becomes a question"]
    q --> c["7. confidence<br/>4 dimensions per section"]
    c --> j[("review.v1.json")]
    j --> chk{"9. core check<br/>run_check.py"}
    chk -- problems --> m
    chk -- ok --> v["10. --views"]
    v --> xl[("review.xlsx<br/>estimator's file, tabs")]
    v --> md[("review.md")]
    v --> csv[("review.csv<br/>rate blank")]
```

## Where it runs (C4, containers)

```mermaid
flowchart TB
    subgraph firm["Firm's environment"]
        app["Claude app<br/>(firm's plan)"] --> sk["draft-takeoff skill<br/>(instructions only)"]
        sk --> kit["in the skill's own folder:<br/>run_check.py + copy of takeoff/ + example<br/>(standard library)"]
        app --> st[("firm's storage<br/>drawings, review files")]
    end
    core["takeoff/ core in our repo"] -. "copied by --sync,<br/>kept the same by a test" .-> kit
```

- The skill is text. Claude does the reading and measuring. The check and the views are plain code
  ([ADR 0006](../../decisions/0006-one-core-two-hosts.md)). Since W1.19 the skill carries its own copy of the
  core, so it runs when uploaded alone; `run_check.py --sync` keeps every copy the same as `takeoff/`.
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
- P81 (ADR 0022): after the method, the skill walks `detail/items.v1.json` (in its folder, in git): per section
  the item kinds a builder prices, unit, how to split (per storey, wall type, window) and how common in 8 work
  jobs. One line per kind the drawings show; not shown is skipped; likely but not shown is a question. Built from
  one firm's work jobs only, never the holdout, in our words with no ids, names, brands or prices.
- `run_check.py FOLDER --views` writes `review.xlsx` (one tab per section, ADR 0023), `review.md` and `review.csv`
  only when the check passes.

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
