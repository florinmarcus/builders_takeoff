# 0067. Code guidelines: layers, domain names, one job, one validator per state, validate early

Date: 2026-12-14. Status: **accepted** (Florin, 14 Dec: validate as early as possible; single responsibility; "some
common decent practices of layering an application", not a cathedral; a check before any design). Guide:
[code guidelines](../architecture/design/code-guidelines.md).

## Context

The repo has no guideline on names, layers or responsibilities. Names carry versions and rungs (`house8.py`,
`check_v13`, `_rung5`), not domain meaning. `check_v13` holds about 12 rules. The draft judged the house's state (the
lost-group rule), and that rule was wrong: rung 6 refused 4 of 8 houses. The push review's code rubric says naming is
"not a reason for fix first", and it reviews `extract/` and `evals/`, where the domain code lives, with the docs
rubric.

## Decision

```mermaid
flowchart LR
    design["a design:<br/>5 questions answered"] --> code["new or changed code<br/>follows the guidelines"]
    code --> review["push review:<br/>code rubric checks them<br/>(extract/, evals/ included)"]
    state["each state"] --> owner["one validator,<br/>owned by its stage,<br/>run where it is built"]
    owner --> tests["a test per rule"]
```

1. **Layers:** entry points, stages, model tasks, domain. A layer calls only those below; domain code has no I/O.
2. **Names:** domain words; versions in files and schema fields, never in module or function names.
3. **One job each:** one reason to change per module and function; a validator is a list of named rules.
4. **Validate early, one owner per state:** the stage that builds a state validates it, as soon as the data the rule
   needs exists; the next stage trusts it or calls that validator, never a copy; every rule has a test; no silent
   defaults.
5. **A design answers five questions** (layer; state and its validator; rules and where they run first; names; one
   job) before code. AGENTS.md "How to do a work item" step 1 says so.
6. **The push review checks it** in new and changed code, and reviews `extract/` and `evals/` as code (a gate change,
   on a `claude/gates-*` branch).
7. **New and changed code only.** Old names stay until a change touches that code. Known debt is listed in the guide;
   the first step is moving the lost-group rule from the draft into the house's validator.

## Options considered

1. **Rename and split everything now.** Rejected: weeks of churn with no score gain, and risk in every stage.
2. **Guidelines with no check.** Rejected: unread guides drift; the review must hold them.
3. **This decision.**

## Consequences

The review check is live with `claude/gates-guidelines` (rule 7 of the code rubric; `extract/` and `evals/` reviewed
as code): reviews can send code back for a version in a name, a second job, a check in the wrong owner or a silent
default.
The debt list shrinks as code is touched.
