# 0221. The board follows the labels, and nobody moves a card

Date: 2026-12-31. Status: **proposed**; accepted when Florin merges its pull request.
Design: [epics, the board](../requirements/epics.md#the-board).

```mermaid
flowchart LR
    po["product owner<br/>sets a label"] --> i[("the ticket:<br/>the one state")] --> s["a script"] --> b["the board:<br/>Florin looks"]
```

## Context

Florin reviews on a project board and does not want to manage it (31 Dec 2026). The board has a Status column of its own, so every ticket stood in "Todo" while five were being built. Sessions cannot reach the board: it belongs to the account, not to the repository.

## Decision

1. A ticket's state is its labels, and open or closed. The board shows it and is never read back.
2. A GitHub job runs at each change of a ticket. It compares all tickets with their cards, so a missed run is made good by the next.
3. Its key is a classic token with the scope `project` alone, kept as a secret of the GitHub environment `board`, which gives it to jobs on `main` alone. The job's own token cannot reach an account's board, and to our knowledge a fine-grained token cannot either.
4. It guesses nothing: no key, two boards or a missing column is said, and no card moves.

## Not chosen

- Cards moved by hand: they were wrong on the first day.
- GitHub's built-in board rules: they know closed and merged, not our labels.
- Moving only the ticket that changed: an epic's state hangs on its tickets, and a lost run would stay lost.
- The key as a secret of the whole repository: a workflow on any pushed branch could read it.

## Consequences

- The key can change all of Florin's boards. Only code on `main` gets it, as long as the environment is set to `main`; no words of an issue reach a shell.
- The key runs out on the day set for it; the run is then red.
