# 0271. A file that somebody else wrote is known by its hash, and the push review does not read it

Date: 2027-01-02. Status: **proposed** (the architect's form, the manager's order; Florin accepts it by merging its PR, and nobody else can). Item W1.582.

## Context

The page of the BIM model viewer needs a drawing library, three.js: 609 KB even when cut down to what we use. The push review refuses a change over 400 KB, rightly: a change that big is read badly. Nobody can split a library, and a
review of it would tell us nothing.

## Decision

One short list in `tools/review.py` names such files: path, what it is, version, licence, where it is from, the recipe that makes it, and its sha256. Where a file's bytes give that hash, the reviewer is told all this in place of the text, and the
record says that the text was not read.

- One other byte, and the file counts in full. The cap of 400 KB stays.
- Only the list on `main` counts. So no branch lets itself through: first the list, in a PR that Florin merges, then the file, in another.
- The checks for firm files, keys and passwords read the file as before.

## Not taken

- **A higher cap**: every big change would go through half read.
- **The library from the internet when the page opens**: the page must work with no network, and would run what somebody else can change.
- **A folder that nobody reads**: anything could be put in it.

## Price

The text of a listed file is read by nobody at the push. If the library itself has something bad in it, the review does not see it. We trust its maker, the address it came from, and the hash.
