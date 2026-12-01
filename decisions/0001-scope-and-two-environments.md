# 0001. Scope, and two environments kept apart

Date: 2026-12-01. Status: accepted.

## Context

We want draft take-offs for small building firms. The first pilot firm will share drawings and past take-offs. We
build with cloud Claude Code sessions (manager, workers, hooks). The firm works on laptops with the Claude app.

## Decision

- The repo is generic: any small UK firm. No firm names, files or prices in it.
- Two environments. **Ours** builds: this repo, cloud sessions, tests, our private store. **The firm's** uses: their
  laptops, the Claude app, the plugin, their own cloud folder.
- The plugin is the only thing that crosses from ours to theirs (as a released version).
- Firm files cross into ours only with the firm's written consent, for a named purpose (for example, testing), into
  the private store, never git. Each such use gets a note in the parking lot or an ADR.
- Test inputs by default are public council planning documents.

## Options considered

1. One repo per firm. Rejected for now: the product is the same for all firms; per-firm set-up is configuration.
2. Firm files in a private part of this repo. Rejected: git keeps everything forever, and the repo is shared with
   developers.

## Consequences

- A per-firm repo may come later for configuration only (alerts, layout preferences).
- Quality testing on real firm take-offs needs their consent first.
