# 0042: Cloud Claude sessions may read firm files from S3; no model code on our servers

Date: 9 Dec 2026. Status: accepted (Florin, 9 Dec 2026: "consent and agree"). Firm consent for the drawings copy is still
open (see Open). Narrows AGENTS.md rule 5 for the cloud. Does not
change ADR 0001 or ADR 0041. Does not allow any firm file to enter our environment without the firm's written consent
(ADR 0001, bullet 3).

## Context

AGENTS.md rule 5 says "No model on our server. Plain code only on any server. Claude does the reading, on the firm's
plan." It was written to keep model calls on the firm's side. Florin wants the evals (draft, judge, totals, compare) to
run in the cloud, not on the laptop.

Rule 5 as written could be read to forbid any Claude session that touches firm files on our side. That reading blocks
the cloud for all model steps. The concern behind the rule is narrower: no server of ours should call a model API
with firm content on its own, outside a session a person or the manager starts.

ADR 0001 forbids firm files in git and says firm files come into our environment only with written consent, for a
named purpose. It does not mention Bedrock or any other model service.

## Decision

1. **Plain code** may run on any server, cloud or laptop: evals.totals, evals.compare, the ledger, the gap table, the
   CAD measurement (`extract/vectors.py`).
2. **Claude sessions** (cloud Claude Code sessions, or the Claude app on the firm's side) may read firm files from the
   S3 prefix `takeoff/` (ADR 0041) and write drafts, scores and logs back there. A session is started by a person or
   by the manager, never by a timer or script of ours that calls a model API directly.
3. **No model API calls from our own code.** No script, service, or function of ours calls a model API with firm
   content. Claude runs as a session, not as code in our infrastructure.
4. **Consent first.** Firm files reach S3 only with the firm's written consent for a named purpose (ADR 0001). A
   consent note goes in the parking lot or in a new ADR before the copy. Drawings copied to `takeoff/` are firm files.
5. **Git stays clean.** Git keeps ids, numbers and hashes only (rule 1, ADR 0034).

## Options considered

1. **Keep rule 5 as written.** All model steps stay on the laptop. Blocks the cloud move Florin asked for.
2. **Allow our own code to call a model API in the cloud.** Rejected: unattended model calls with firm content on our
   servers. Needs a stronger review than this record gives.
3. **This decision.** Sessions may read S3 copies. Our code calls no model.

## Consequences

- AGENTS.md rule 5 is updated to the wording above when this ADR is accepted. Until then rule 5 stands and no model
  step moves.
- The night manager's sessions can run in the cloud, started by a person or the manager, not by a loop script.
- Drawings for the golden set must be copied to `takeoff/` before a cloud session can read them. That copy needs the
  firm's written consent (consent item open).
- Each cloud session writes its outputs and logs to `takeoff/` (ADR 0041) and says in its brief what it read.

## Open

- Florin: sign-off of this ADR, and the wording of rule 5.
- Firm consent for copying the golden-set drawings to S3: who signs, and the named purpose.
