# 0043: The firm consents to golden-set drawings in S3 for the cloud evals

Date: 9 Dec 2026. Status: accepted by the firm (Florin, 9 Dec 2026: "I am the firm"). Amends the consent part of
ADR 0001 for this firm and this purpose only. Does not change ADR 0041 (storage) or ADR 0042 (cloud sessions).

## Context

ADR 0001 says firm files come into our environment only with the firm's written consent, for a named purpose. ADR 0042
lets cloud Claude sessions read firm files from `takeoff/` in S3, and that needs the drawings copied there first.

Florin is the firm. Consent was also given by Edi (a contact at the firm); this record does not depend on that message.

## Decision

1. The firm consents to copying the golden-set drawings for the 10 jobs below into the S3 bucket
   `builders-estimate-jobs-090536882862`, under `takeoff/drawings/<F-id>/`.
2. Named purpose: test take-off drafts and scores on the golden-set drawings, in the cloud (ADR 0042).
3. Jobs: F-002, F-005, F-007, F-008, F-009, F-010 (holdout), F-011, F-012, F-013. (F-003 and F-006 have no local
   drawings. F-010 is the holdout: copied for scoring only, never tuned on, ADR 0043 does not change the holdout rule.)
4. Git gets ids only. No firm names, addresses or file names in git.
5. Copies are for the named purpose. The firm may ask for them to be removed; removal is a delete of the `takeoff/drawings/`
   prefix and its log line.

## Consequences

- The copy is a one-way upload from the laptop. The laptop copies stay where they are.
- Drawings in S3 are firm content (ADR 0041 rules apply).
- A cloud session may read them under ADR 0042.

## Open

- Edi's written message, if the firm wants it on file. Not needed for this decision.
