# 0096. ARCHITECTURE.md on top; designs in levels hold the how, ADRs hold the why

Date: 2026-12-17. Status: **accepted** (Florin, 17 Dec 2026, to the manager: "I approve everything", after reading the
summary; brief W1.161 part B). The setup Florin agreed on 17 Dec, relayed by the manager, W1.165. Design: [architecture/ARCHITECTURE.md](../architecture/ARCHITECTURE.md); the first page in the new section
order: [bim-model.md](../architecture/design/bim-model.md).

This shows the choice: one top page, then zoom levels; ADRs link to the design and hold only the why.

```mermaid
flowchart TD
    l0["Level 0: ARCHITECTURE.md<br/>what is the system"] --> l1["Level 1: how it runs,<br/>what it holds"] --> l2["Level 2: one part"] --> l3["Level 3: one algorithm,<br/>only where needed"]
    adr[("ADR: decision, why,<br/>options, cost")] -- "links to" --> l1
```

## Context

The clean slate ([ADR 0095](0095-clean-slate-for-the-bim-model-route.md)) removed `architecture/ARCHITECTURE.md`.
Since then no page maps one-to-one to the whole system; `architecture/README.md` was a list of docs. ADRs grew
diagrams and "how" (ADR 0094 has worked examples and check tables), while the design pages stayed thin. An agent
reading a design could not tell which code carries which box, or whether code follows the design.

## Decision

1. **ARCHITECTURE.md is the top** (in place of `architecture/README.md`, removed). AGENTS.md "Read first" points to it.
2. **Levels, zoom in top-down.** Light for a person, guidance for the AI. A box that has a zoom links to it; each
   zoom page links back up. Same file or a new file: by purpose and size.
   - **Level 0**, ARCHITECTURE.md, "what is the system", one-to-one with the whole system: C4 context (us, the
     firm, the estimator, what passes between), C4 containers (the parts and their links; built solid, not built
     dashed), the parts table (part, folder, design link, built or not), the doc map.
   - **Level 1**, "how it runs" and "what it holds": the runtime in lanes (code, the BIM model, the AI), PDF in to
     draft out; the data as an ER or class diagram (storey, wall, door, window, room, dimension string; IFC file,
     SQLite evidence, traces; not built ones marked). Today: [bim.md](../architecture/design/bim.md).
   - **Level 2**, one part zoomed in: state diagram of one element, sequence diagram, class diagram of the
     interface. Today: [bim-model.md](../architecture/design/bim-model.md).
   - **Level 3**, only where needed: a flowchart of one algorithm. One example today: check 1 in bim-model.md.
3. **Diagrams first.** All Mermaid, rendered on GitHub. C4 is a style, drawn as Mermaid flowcharts; no Structurizr
   or DSL file (nobody could see the old `workspace.dsl`). Every diagram has one caption line ("This shows ...").
   Prose only where a diagram cannot say it.
4. **Every design page has the same sections, in this order:** purpose (one line); where it sits (link up);
   interface; runtime flow; data; states; rules and tolerances; tests that prove each rule; code map (which files
   carry which box). A section that does not apply is left out; the order never changes. Pages already fine are
   put in this order when they are next changed, not rewritten now.
5. **The design names real code.** A box names its module or function; a rule id in a design exists in code and has
   a must-refuse test; every code file belongs to one design (the code map). A later gate checks this with plain
   code (parking lot P224).
6. **Design first.** A change edits the design, then the code. The push review asks "does the code follow the
   design?" (parking lot P225).
7. **ADRs hold the why, designs hold the how.** An ADR holds the decision, why, the options and their cost, at most
   one small diagram of the choice, and a link to its design. The design holds diagrams, interfaces, rules,
   tolerances and tests, and links back to its ADRs. Accepted ADRs are not edited.
8. **Engineering cost.** No design page for an unbuilt part: it is one dashed box and a work plan link.

## Options

| Option | Cost | Why not, or why |
|---|---|---|
| Keep `architecture/README.md` as a list of docs | none | no page is the system; agents read ADRs for the how |
| C4 in Structurizr DSL (the old `workspace.dsl`) | a tool to render; Florin could not see it | not on GitHub; drifts unseen |
| **Mermaid levels, ARCHITECTURE.md on top (chosen)** | one page and some diagrams now; the gate (P224) and review question (P225) later | renders on GitHub; one zoom path; designs checkable against code |

## Consequences

- New pages and changed pages follow the section order; `requirements/briefs/TEMPLATE.md` says so, and "design
  first".
- Until P224 and P225 are built, the section order and code maps are kept by review, not by a gate.
- `tools/where.py` names ARCHITECTURE.md for the topics "map" and "architecture".
