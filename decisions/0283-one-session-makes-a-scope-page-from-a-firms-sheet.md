# 0283. One session makes a page of what the firm's part was, from the firm's own sheet

Date: 2027-01-02. Status: **accepted** (Florin, 2 Jan 2027, in the product owner's chat: "Yes to both.", to the two points under "Decision"). How it is done, below them, is the team's. Ticket [#653](https://github.com/florinmarcus/builders_takeoff/issues/653). One narrow exception to [ADR 0104](0104-firm-take-offs-read-only-by-the-answer-key-builder.md); all else of it stands. Design: [evals, "Who reads what"](../architecture/design/evals.md#who-reads-what-two-access-levels-w1196-adr-0104).

## Context

An estimator knows which part of a job is theirs before they measure: a letter or a scope of works says so. Our tool takes the drawings alone and asks. We hold no such letter for the second firm's jobs, so Florin proposed to make one from what the firm priced. But ADR 0104 shuts the firm's sheets, and what is made from them, to every session that builds, runs or scores.

## Decision

| Job | What may be opened, and by whom |
|---|---|
| B-002 | the firm's own sheet, by one session made for this alone, with the builder's login, which Florin gives. It writes the page: no amounts, no prices |
| B-004 | the papers on the scope of work, by the runner: by file name first, and a paper with prices is skipped. The firm's sheet of it is not opened |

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
4. **The page says at its top that we made it, for testing.** It stays with the job's private files, never in git.
5. **B-004 first from what we hold.** Its approved key has the scope off the job card ([ADR 0108](0108-no-firm-quantities-scored-on-our-full-take-off.md)). If that is enough, its papers only show us what a real one looks like.

## What its score may say

The same drawings and the same truth, cut to the same scope, with the page and without it, each marked. The gap is what knowing the scope is worth. It is no proof that the tool can read a real letter: this one is in our words, and from hindsight. That waits for real papers.

## Price

- People who build may learn from the page which kinds of work the firm priced on B-002. No amount goes with it, and B-002 is a known job.
- Until the small command exists, nothing is opened. It needs a brief of its own, after the release.
