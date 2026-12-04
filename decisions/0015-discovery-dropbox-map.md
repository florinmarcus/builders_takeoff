# 0015. Discovery: a read-only map of a firm's Dropbox, kept by the firm

Date: 2026-12-02. Status: **accepted** 2026-12-02 by Florin: "Yeah, go for it, as long as we have an independent reviewer, probably a headless hook." Asked for by Florin for the pilot firm's discovery (W2.1). Builds on ADR 0001
(two environments) and AGENTS.md rules 1, 6 and 10.

## Context

The pilot firm keeps many gigabytes in Dropbox: drawings, take-offs, quotes, photos, maybe email exports. We need to
find past jobs that have both drawings and the firm's own take-off, to use as golden-set candidates (ADR 0007),
without reading or copying the whole Dropbox.

## Decision

```mermaid
flowchart LR
    key["Read-only Dropbox key<br/>(files.metadata.read only),<br/>made by the firm's admin"] --> tool["dropbox_map.py<br/>(one file, standard library)"]
    tool -->|"list names, folders,<br/>sizes, dates, content hash"| db[("registry.sqlite<br/>on the firm's machine")]
    db --> q["questions: jobs with drawings<br/>and a take-off, by type, by year"]
    q --> mark["Florin marks golden-set<br/>candidates (with consent)"]
```

1. **Where it runs:** on a laptop in the firm's office (Florin's or theirs), during discovery. The registry is
   written there, or into the firm's own Dropbox. Nothing goes to our servers or our repo. Florin tests it first on
   his own Dropbox.
2. **Metadata only.** The key has the `files.metadata.read` scope and nothing else. The tool has no download or
   write call at all (a test checks the code). It lists with Dropbox's recursive listing and a cursor.
3. **Safeguards for a huge Dropbox:** it saves its place (the cursor) after every page, so a stop or crash resumes
   where it left off; it backs off on rate limits; it prints progress; it can start with one folder as a trial run;
   it never stores the key (asked at the prompt, kept in memory only); it ends with a check: files listed, counts
   by type, the share it could not classify.
4. **Grouping by plain rules:** job (from folder names, reference numbers, postcodes), document type (drawing,
   take-off or bill, quote, spreadsheet, photo, email export, other), drawing number and revision when the name
   shows one. Rules are a small editable file, so the firm's naming can be added on the day.
5. **Reading content** (opening a take-off or a drawing) is a separate step, only for files Florin picks, only with
   the firm's written consent, and only into the firm's own storage. A new ADR is needed before any firm file comes
   into our environment.
6. **No personal data in git:** client names, addresses and firm names never leave the registry. Test data in git is
   made up.

## Options considered

1. Copy the Dropbox to our store and index it there. Rejected: firm files in our environment (rule 10).
2. Walk the synced Dropbox folder on disk. Rejected for the main path: online-only files may download, and there is
   no content hash. Kept as a fallback for a small folder.
3. Ask Claude to browse the Dropbox through a connector. Rejected for the map: slow and costly at this size, and not
   repeatable. Claude reads only the files picked afterwards.

## Consequences

- W2.5 (take-off builder) builds the tool, tested on a fake Dropbox listing, with a one-page how-to for Florin.
- Independent review (Florin's condition): every push of the tool gets the headless review in the push gate
  (verdict ship or fix first), and the principal engineer reviews it before it is merged or handed to Florin.
- The firm signs a short consent note before the key is made (W2.1).
