# 0037. Open source under MIT

Date: 2026-12-07. Status: **accepted** by Florin on 2026-12-07 ("Let's make our products open source"). Supersedes
[ADR 0003](0003-licence.md).

## Context

ADR 0003 kept the repo private, all rights reserved, because it is commercial work. Florin now wants the repo
public as an open-source portfolio project, alongside `building_regulations` (also MIT). The product has no
paying users yet, so the value of keeping the code closed is small next to the value of showing the work.

## Decision

- The repo is public and the code and docs are under the [MIT licence](../LICENSE), copyright Florin Marcus.
- Unchanged from ADR 0003: firms' files (drawings, take-offs, the golden set) stay theirs and are never stored in
  this repo; the word-for-word NRM copy stays in the private store, and our rules cite NRM by section number only.
- As the only copyright holder, Florin can license future work differently. Code already published stays MIT.

## Checked before going public (7 Dec 2026)

The full git history (466 commits, all branches) was scanned:

- **Firm files:** no PDF, spreadsheet, image or email file was ever committed. The only take-off fixture,
  `tests/fixtures/demo-pack/takeoff.csv`, is made up. The mock Dropbox uses `ZZ9 9ZZ` and `example.invalid`.
- **Secrets:** no AWS, Anthropic, GitHub or private keys; the only matches are the patterns in `tools/gates.py`
  and the fake key in `tests/test_gates.py`.
- **Personal data:** no client names, addresses or emails. Commit authors are Florin and Claude only.
- **NRM:** not in git (the 8-word-run hash list from W1.11 stays in the private store).

## Consequences

Anyone may copy, change and sell the code. Firms' data and NRM are protected by keeping them out of the repo,
not by the licence. AGENTS.md and README say "public, MIT".
