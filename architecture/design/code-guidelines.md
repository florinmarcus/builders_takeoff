# Code guidelines: layers, names, one job, early checks (14 Dec 2026)

> Where am I: [architecture](../ARCHITECTURE.md) → **this page**. Read before you design or write code. Florin, 14 Dec: "some common
> decent practices of layering an application", not a cathedral. [ADR 0067](../../decisions/0067-code-guidelines-and-early-validation.md).

```mermaid
flowchart LR
    new["new or changed code"] --> check["5. the check<br/>before you design"] --> layers["1. layers"] --> names["2. names"]
    names --> one["3. one job each"] --> early["4. validate early,<br/>one owner per state"] --> state["6. stored state:<br/>normal forms, diagrams"]
    early --> ddd["4b. domain model<br/>(domain-model.md)"]
```

**Scope: new and changed code.** Old code keeps its names until a change touches it anyway; then the touched part
follows this page. No mass renames, no rewrite for its own sake.

## 1. Layers

```mermaid
flowchart TB
    cli["Entry points<br/>CLI mains, runners<br/>parse args, read and write files, exit codes"]
    stage["Stages<br/>read, BIM model, quantities, draft, judge<br/>build one state from the one before"]
    model["AI tasks (ai/)<br/>one typed function per task (ADR 0064)<br/>prompt, parse, check, fix"]
    domain["Domain<br/>elements, storeys, quantities, lines, groups<br/>plain data and pure rules, no I/O"]
    cli --> stage --> model
    stage --> domain
    model --> domain
```

- A layer calls only the layers below it. Domain code reads no file, calls no model, prints nothing.
- File and model I/O sit at the edges: entry points read and write; model tasks ask.
- A stage's output is a state (the BIM model as an IFC file, a draft take-off) with a version in its schema field.

## 2. Names

- **Domain words**: what the thing is to an estimator or in NRM terms (`entry`, `quantity`, `group`, `storey`,
  `answered_groups`), not how it is coded (`data2`, `tmp_map`, `do_stuff`).
- **Versions live in files, not names.** A prompt version is `judge.v2.md`; a schema version is a field. Not
  `reader8.py`, not `check_v13()`, not `_rung5()`. A new version of a rule is a change to the function, or a new
  function named for what it does differently.
- Functions are verbs on domain nouns: `validate_house`, `route_of`, `groups_asked`. Booleans read as questions:
  `is_item_entry`, `has_source`.
- Modules are nouns, one per job: `bim/reader/walls.py`, not a 1,200-line module holding prompts, parsing,
  checks and settling.

## 3. One job each (single responsibility)

- A module or function has one reason to change. If the house rules change, only house code changes; the draft does
  not.
- A function that checks 12 different rules is 12 rules: write each as its own small function with its own test, and
  a validator that lists them.
- A stage builds its state; it does not judge another stage's state (the lost-group rule judged the house from inside
  the draft: wrong owner).

## 4. Validate early, one owner per state

```mermaid
flowchart LR
    build["stage builds a state"] --> v{"its owner's validator<br/>(a list of named rules)"}
    v -- "fails" --> stop["stop here, the error names<br/>the rule and the item"]
    v -- "passes" --> next["next stage trusts it"]
    test[("a test per rule<br/>with a known answer")] -.-> v
```

- **Where it is built:** each state has one validator, owned by the stage that builds it, run as soon as the data
  the rule needs exists.
- **Trust after that:** the next stage does not check the same state again in its own code. If it must, it calls
  the owner's validator, never a copy.
- **Every rule has a test** with a known right answer (a check can enforce a wrong rule on every job; only a test
  catches that).
- **No silent defaults:** a state the code does not know (a group with no route, an outcome off the list) raises.
  `x or "svc"` hides a gap; `route_of(x)` that raises shows it.

## 4a. Text files

Every read and write of a text file names its encoding, `encoding="utf-8"`, and so does a call that reads what `claude` prints (W1.487). With none, Windows takes its own: the pound
sign of `opening_words.json` is then misread, and a page that prints a price is not left out, with nothing said. A script of ours started by another prints as the machine does, and is read
so. `tests/test_text_encoding.py` finds a new one in `bim/` and in the prototypes that the single run starts.

## 4b. Domain model (DDD, ADR 0068 accepted)

The [domain model](domain-model.md) names the contexts (Drawings, BIM model, quantities, draft, review file,
evaluation; AI tasks as the wall to the AI), the glossary and each aggregate's rules.

- New code uses the glossary's name for a term; a word with two meanings gets two names (`type_source`, `rung`).
- A rule lives with the aggregate whose state it judges; the page says which, and where today's code is wrong.
- Code moves one context at a time, in the page's order, same output before and after.

## 5. Before you design: the check

Every design (a brief, a plan, a work item's step 1) answers, in a line each:

1. Which layer does the change sit in?
2. Which state does it build or change, and who owns that state's validator?
3. Which rules does it add, and where do they run first?
4. What are the new names, and are they domain words?
5. Does any module or function now have two jobs?

The push review checks new and changed code against this page (rule 7 of the
[code rubric](../../tools/review/code.md); `bim/`, `ai/`, `evals/`, `takeoff/`, `tools/` and `tests/` reviewed as code).

## 6. Stored state: normal forms, and diagrams of state

Florin, 16 Dec (the SQLite evidence store of ADR 0094). For a new or changed stored state
(a database table, or a new state file meant to be queried):

- **Every table is at least in second normal form**: first normal form (one value per cell; no lists in a cell;
  no packed ids: `P349:d12` is two columns, page and item; every number its own row with its own source), and
  every non-key column depends on the whole key, not on part of it.
- **Third normal form is the default**: no non-key column depends on another non-key column (a unit that follows
  from the node lives on the node only). Any exception is named in the design, with its reason and the rule that
  guards it.
- A packed form an old JSON state or a public API needs is built by code on export, never stored.
- **A diagram of state shows columns, keys and types**: every table, every column with its type, PK, FK and UK,
  and the cardinality of each link (Mermaid `erDiagram` with attribute blocks; a PNG in `architecture/img/` for
  the phone, with its `.src.sha256`).
