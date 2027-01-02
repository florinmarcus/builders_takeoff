# 0283. One session makes a page of what the firm's part was, from the firm's own sheet

Date: 2027-01-02. Status: **accepted** (Florin, 2 Jan 2027, in the product owner's chat: "Yes to both.", to the two points under "Decision"). How it is done, below them, is the team's. Ticket [#653](https://github.com/florinmarcus/builders_takeoff/issues/653). One narrow exception to [ADR 0104](0104-firm-take-offs-read-only-by-the-answer-key-builder.md); all else of it stands. Design: [evals, "Who reads what"](../architecture/design/evals.md#who-reads-what-two-access-levels-w1196-adr-0104).

## Context

An estimator knows which part of a job is theirs before they measure: a letter or a scope of works says so. Our tool takes the drawings alone and asks. We hold no such letter for the second firm's jobs, so Florin proposed to make one from what the firm priced. But ADR 0104 shuts the firm's sheets, and what is made from them, to every session that builds, runs or scores.

## Decision

| Job | What may be opened, and by whom |
|---|---|
| B-002 | the firm's own sheet, by one session made for this alone, with the builder's login, which Florin gives. It writes the page: no amounts, no prices |
| B-004 | the papers on the scope of work, and nothing with prices. The runner lists the file names only; a session apart opens them (step 6). The firm's sheet of it is not opened |

Neither before the scores of 2 January for both jobs are told. B-001 and B-003 are not in this.

## How

```mermaid
flowchart LR
    s["one named sheet"] --> c["a small command:<br/>picks from our fixed list"] --> k{"only kinds of work<br/>and floors?"}
    k -- no --> x["refused"]
    k -- yes --> e["second look by<br/>another session"] --> p["the scope page"] --> t["the tool's input,<br/>as an estimator's answer"]
```

1. **Picked, not written.** A line of the page is one kind of work from a fixed list of ours and one floor of the job. Code refuses any other word, and any number but a floor's name.
2. **It says only what is theirs.** What the firm did not price is "not said", and the tool asks. It is never "not yours": a firm leaves things out by mistake, by choice, or under another name.
3. **One file, then it ends.** The builder's login opens every guarded folder, so the session is given one file by name, lists no folder, and is closed after the page. It builds, runs and scores nothing, before or after.
   **The checked page is all that leaves it.** Its report says "done" or "refused" and no more: not a word, line or number off the sheet in a message, a commit, a ticket or any other file. Its own copy of the sheet is deleted before it is closed.
4. **The page says at its top that we made it, for testing.** It stays with the job's private files, never in git.
5. **B-004 first from what we hold.** Its approved key has the scope off the job card ([ADR 0108](0108-no-firm-quantities-scored-on-our-full-take-off.md)). If that is enough, its papers only show us what a real one looks like.
6. **B-004's papers are opened by a session apart.** A paper named "scope" can hold prices, and that is seen only once it is open. Florin allowed the runner; this is narrower, as the runner also runs the job. The runner gives the names. A session that builds, runs and scores nothing opens those that seem to be on scope, closes one with a price at once and tells its name alone. It gives back the same kind of page, and in our own words what kind of paper says whose work it is, and where in the paper. Limits as in step 3, with the everyday login; a paper that this login does not open stays shut.

## What its score may say

The same drawings and the same truth, cut to the same scope, with the page and without it, each marked. The gap is what knowing the scope is worth. It is no proof that the tool can read a real letter: this one is in our words, and from hindsight. That waits for real papers.

## Price

- People who build may learn from the page which kinds of work the firm priced on B-002. No amount goes with it, and B-002 is a known job.
- Until the small command exists, nothing is opened. It needs a brief of its own, after the release.
