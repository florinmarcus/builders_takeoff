# 0273. An answer may serve other places, and the session says which

Date: 2027-01-02. Status: **proposed** (the architect's shape, 1 Jan 2027, on #501, after Florin's two words there; accepted once the count with sessions holds). Item W1.523.

## Context

The third stop asks ten questions a job at most. On one house eight of the ten said the same of one wall each, and 63 more doubts reached nobody. A person who answers one place often means the next ones too, and there was no way to write that down.

## Decision

- Beside the question, the file lists every other big and medium one that is open, each with an id and its own answers.
- The session that talks with the person names, by id, those that the same answer serves, each with a reason in one sentence.
- Where such an answer takes off, adds or changes a thing, or the question is a big one, the person says yes first, with all of them shown: on a picture a floor where they have a place on the plan, in words where they do not.
- Code checks each and refuses in words what does not fit; nothing of such an answer is kept. It carries nothing by itself.
- The draft says at every such place where its answer came from, and why.

How it is done: [run-also.md](../architecture/design/run-also.md).

## Weighed, and not taken

- **A table of like causes in the code**: nobody can write it whole, and a wrong row is a wrong number in silence.
- **One question for a whole kind on a floor**: ADR 0183 holds, an answer that takes something off takes off one thing. Looked at again after the count.

## Price

A session can carry an answer to where it is not true. So a fresh one is tried twice on the saved answers of known jobs before this is merged, and a kind where it goes wrong on a thing taken off, added or changed, or a big kind that it gets wrong, is never carried.
