# 0006. One take-off core, two hosts

Date: 2026-12-01. Status: **accepted** by Florin on 2026-12-01. Product rule from Florin, passed on by Victor (director) on 2026-12-01.

## Context

A draft take-off will be asked for in two places:

1. **The plugin**, on a firm's laptop, reading the firm's own drawings.
2. **planning-harvest's council connector** (our MCP server): a builder asks for a draft take-off of a council job.
   The server serves the stored drawings and runs the plain-code checks. Claude does the measuring, on the
   builder's own plan. No model on our server (AGENTS.md rule 5).

## Decision

```mermaid
flowchart TB
    core["takeoff core<br/>schema, checks, views,<br/>measurement rules<br/>(standard library only)"]
    core --> pl["Plugin skill<br/>(firm's laptop, Claude app)"]
    core --> mcp["Council connector<br/>(planning-harvest server)"]
    pl --> fd[("Firm's drawings")]
    mcp --> cd[("Council drawings,<br/>stored by planning-harvest")]
```

1. The schema, the checks, the Markdown and spreadsheet views, and the measurement rules live in one core package,
   `takeoff/`. Both hosts import it or ship a copy of it.
2. **Dependency-light:** the standard library only, so it runs in the Claude app's sandbox and on our server alike.
   This replaces `jsonschema` (parking lot P9): the schema file stays as the contract, and a test checks that the
   standard-library check and the schema agree on the examples.
3. **No host assumptions** in the core: no file paths, no plugin folders, no connector calls, no network. It takes a
   dict or a JSON string and returns problems or text. Each host does its own reading and saving.
4. The measurement rules are data and text (Markdown and JSON) in the core, so the skill and the connector's
   instructions give Claude the same rules.
5. Victor owns the planning-harvest side. Andrei keeps the core and the plugin side.

## Options considered

1. Separate code in each host. Rejected: two take-offs would drift apart.
2. Keep `jsonschema`. Rejected: not known to exist in the Claude app; an extra install on the server.

## Consequences

- W1.5a changes: the tester proves the standard-library check runs in the Claude app, rather than asking whether
  `jsonschema` is there.
- W1.5 is designed for both hosts from the start: the skill reads drawings, the core checks and renders.
- A change to the core affects both hosts. Its version is part of every review file (`schema` field) so the two
  sides can tell.
