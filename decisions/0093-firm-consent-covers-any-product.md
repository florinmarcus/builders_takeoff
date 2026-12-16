# 0093. The firms' consent covers any market product; a product's terms are logged, not a block

Date: 2026-12-16. Status: **accepted** (Florin, 16 Dec 2026). Amends [ADR 0092](0092-firm-files-to-test-market-products.md).

## Context

The evaluation kit (W1.149, S3 `takeoff/bt-cloud/market/eval-kit/`) found that some products train on uploads with
no opt-out (Kreo, Togal), one claims the output (Kreo), and one shows no terms or company (takeoff.direct). Under ADR
0092 those would get synthetic drawings only. Florin, 16 Dec: the firms gave full rights to use their files to evaluate
the market, as long as he reports the results to them.

## Decision

- Consent: both pilot firms, given to Florin, who keeps it in writing. It covers uploading their drawings and
  take-offs to any market product, for evaluation, with a report back to the firms.
- Before each upload, still: read the product's terms (training on uploads, ownership of output, storage, deletion)
  and name the product and those answers in the parking lot and the S3 upload log. This is a record, not a block:
  a product whose terms are poor may still be tested.
- Order: synthetic houses first, then public drawings where we have them, then firm jobs. This is for cost and
  speed (a product that fails the synthetic house is not worth a firm job), not a consent gate.
- The holdout (F-003, F-006, F-010) is never uploaded: a method rule (never tune or test on the holdout), not a
  consent one.
- No firm name, file or result text in git; ids and numbers only (ADR 0034).

## Consequences

Firm files may reach third-party servers that train on them. The firms know this through Florin. Each upload is
logged on S3 (product, job id, date, terms in one line).
