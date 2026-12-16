# 0092. The pilot firms' files may be used to test market products

Date: 2026-12-16. Status: **accepted** (Florin, 16 Dec 2026); amended by [ADR 0093](0093-firm-consent-covers-any-product.md). Builds on [ADR 0001](0001-scope-and-two-environments.md)
(firm files cross only with consent, for a named purpose) and [ADR 0042](0042-cloud-sessions-may-read-firm-files-in-s3.md).

## Context

Florin's aim is to advise the pilot firms on the market, and to build only where there is a gap. Market research
(W1.147, S3 `takeoff/bt-cloud/market/`) found new UK products that claim automatic take-offs from PDF packs, with no
independent test. Only a test on the firms' real jobs, against their own take-offs, says whether they are good.

## Decision

- Both pilot firms (first firm F-0xx, second firm B-0xx) agreed, through Florin, that their drawings and take-offs may
  be used to evaluate market products, so the firms can see the market. Florin keeps the written consent.
- Purpose: evaluation only. Each product is scored like our own route, against the same answer sheets, bands by number.
- Before any upload: the product's terms are read (who may use uploaded files, for training or not, where stored) and
  the product is named in the parking lot with that answer. Public planning drawings first; firm files only after.
- No firm name, file or result text in git; ids and numbers only (ADR 0034). Results on S3 under
  `takeoff/bt-cloud/market/`.
- The holdout (F-003, F-006, F-010) is never uploaded.

## Consequences

Products can be compared head to head with our route on the same jobs. Firm files reach third-party servers for this
named purpose only; each upload is logged on S3 (product, job id, date, terms read).
