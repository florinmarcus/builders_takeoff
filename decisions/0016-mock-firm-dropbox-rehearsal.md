# 0016. A mock firm Dropbox for rehearsal, with write access on our own test Dropbox only

Date: 2026-12-02. Status: **accepted** 2026-12-02 by Florin: "Simulate something that's a structure of folder that we
parse, and then stages of parsing ... But use Dropbox for that. We'll recalibrate this once we have the real Dropbox
tomorrow." Builds on ADR 0015 (read-only map at the firm).

## Context

To rehearse discovery we need a Dropbox that looks like a small firm's: job folders, drawings, take-offs, quotes,
emails, photos, mess. The test Dropbox belongs to our own team (not a firm) and was full, so building the mock needs
write and delete there.

## Decision

```mermaid
flowchart LR
    seed["mock_dropbox.py<br/>writes only under /Discovery-Mock/"] --> dbx[("our test Dropbox")]
    dbx --> map["dropbox_map.py<br/>(read-only, unchanged)"]
    map --> score["score against the answer key<br/>(made-up, so it can live in git)"]
    score --> read["read step: open picked files<br/>(mock only)"]
```

1. **Write access only on our own test Dropbox.** Its token has metadata and content read and write, no permanent
   delete. A firm's key stays read-only (ADR 0015); the firm never gets a write-capable tool from us.
2. **Fenced.** The seeding tool writes and deletes only under `/Discovery-Mock/`, and refuses any other path. A test
   checks it.
3. **Made-up content only.** Every job, name, address and number is invented, so the mock and its answer key may live
   in git (generated files are built at run time; no PDFs or images in git, rule 1).
4. **Making room.** Space was freed by copying the oldest photos to the owner's Google Drive, checking each one, then
   deleting them from Dropbox (recoverable for 30 days), with the owner's yes.
5. **Reading files** is a separate tool from the map. `dropbox_map.py` keeps no download call.

## Consequences

- W2.6 (take-off builder) builds the mock, the scoring and the read step, and reports a score per stage.
- Tomorrow's real Dropbox recalibrates the rules; the mock scores are a rehearsal, not a result.
