# 0017. The first evals run on Florin's laptop; the firm's golden jobs stay there

Date: 2026-12-03. Status: **accepted** 2026-12-03 by Florin: "all accepted, proceed." Asked for by Florin on discovery day: "We need the evals that run on my
machine first." The plugin for the firm comes later. Changes where ADR 0007's golden set lives; the scoring in ADR
0007 stays.

## Context

ADR 0007 put the golden set (the firm's drawings and take-offs) in our private store. Discovery gives us about
20 jobs with the firm's consent. Moving them into our cloud environment needs a decision under ADR 0001. Running
the evals where the jobs already are avoids that move.

## Decision

```mermaid
flowchart LR
    subgraph laptop["Florin's laptop (firm's consent)"]
        g[("golden folder<br/>drawings + firm take-off per job<br/>holdout list")]
        run["eval runner<br/>(plain code + Claude Code headless<br/>on Florin's plan)"]
        g --> run --> rep["scores report"]
    end
    repo["our repo: runner, scorer,<br/>importer, tests on public jobs"] -->|"git clone"| run
    rep -->|"numbers only:<br/>opaque job ids F-001, scores"| git[("git")]
```

1. **The golden folder lives on Florin's laptop**, outside the repo folder, never in git or our cloud sessions.
   One subfolder per job (opaque id `F-001`). The map from id to real job stays on the laptop.
2. **The runner, scorer and importer are plain code in our repo**, built and tested on public council jobs and
   made-up take-offs. Florin clones the repo and points the runner at the golden folder.
3. **Drafting uses Claude Code headless on Florin's plan**, on the laptop, with the draft-takeoff skill from the
   repo.
4. **Only numbers leave the laptop:** opaque ids, line counts and scores. No names, addresses, drawings or
   quantities from firm jobs.
5. **Holdout:** the runner splits the jobs once with a fixed seed. Builders never see the holdout list.
6. **Plain code first, including the source check:** line matching by section, unit and a kept word list;
   quantity within tolerance; missed and added items; asked versus guessed; sums. Source confirmed is checked by
   retrieval in code: open the cited drawing page, extract its text, look for the cited figure (found or not
   found). The judge only covers the leftovers: pairs the word list can't match, scanned pages with no text, and
   whether a question was needed.
7. Everything else is as ADR 0007: plain-code scores first, the judge as an add-on, source confirmed at or above
   95%, and the estimator's corrections as labels.

## Consequences

- The scorer work starts now, on public jobs, so the firm's jobs only need plugging in.
- The firm's take-off format is unknown: the importer starts with CSV/Excel and a column mapping file.
- Our private store is not used for the firm's jobs until a new decision.
