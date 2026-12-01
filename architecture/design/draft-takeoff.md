# Draft take-off skill, step 1 (W1.5)

Step 1 of [ADR 0004](../../decisions/0004-review-file-and-two-steps.md): Claude reads a job's drawings, measures on
its own, and writes a review file that the core checks. Skill: [plugin/skills/draft-takeoff/SKILL.md](../../plugin/skills/draft-takeoff/SKILL.md).

```mermaid
flowchart LR
    dr[("job folder<br/>drawings (PDF)")] --> l["1. list drawings<br/>file, sha256, pages"]
    l --> sc["2. check each scale<br/>checked / not checked /<br/>no scale / do not scale"]
    sc --> m["3-4. measure in the<br/>15 fixed sections<br/>source + basis per line"]
    m --> q["5. every gap<br/>becomes a question"]
    q --> c["6. confidence<br/>4 dimensions per section"]
    c --> j[("review.v1.json")]
    j --> chk{"8. core check<br/>run_check.py"}
    chk -- problems --> m
    chk -- ok --> v["9. --views"]
    v --> md[("review.md")]
    v --> csv[("review.csv<br/>rate blank")]
```

## Where it runs (C4, containers)

```mermaid
flowchart TB
    subgraph firm["Firm's environment"]
        app["Claude app<br/>(firm's plan)"] --> sk["draft-takeoff skill<br/>(instructions only)"]
        sk --> kit["review-check kit<br/>run_check.py + copy of takeoff/<br/>(standard library)"]
        app --> st[("firm's storage<br/>drawings, review files")]
    end
    core["takeoff/ core in our repo"] -. "copied by --sync,<br/>kept the same by a test" .-> kit
```

- The skill is text. Claude does the reading and measuring. The check and the views are plain code
  ([ADR 0006](../../decisions/0006-one-core-two-hosts.md)): the skill calls the review-check kit's copy of the core,
  so the plugin ships one copy.
- `run_check.py FOLDER --views` writes `review.md` and `review.csv` only when the check passes.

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
the manager. All three drawings say do not scale, so the draft uses written figures, counts and guesses with
questions only. What we learned is in the parking lot.
