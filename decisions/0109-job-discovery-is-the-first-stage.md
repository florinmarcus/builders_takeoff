# 0109. Job discovery is the first stage, run by its own team later

Date: 2026-12-22. Status: **proposed** (Florin asked for it, 22 Dec; not started). Brief W1.200.
Builds on ADR 0107 (NRM 1 for whole buildings, NRM 2 for trade packages) and 0108 (scope from the job card).

```mermaid
flowchart LR
    up[("the firm's upload<br/>every file")] --> code["code first:<br/>file fingerprints, title-block<br/>numbers and revisions,<br/>cross-references"]
    code --> ai["the AI: classify documents,<br/>read the scope<br/>(a lead + 2 independent readers)"]
    ai --> out[("job, register, missing drawings, scope")]
    out --> ask["estimator confirms:<br/>'I see X; is that right?'"]
    ask --> measure["measuring starts"]
```

## Context

Building the answer keys (W1.195 to W1.200), each job needed the same first work before any measuring: what kind of
job it is, which drawings are current, what is missing, and what the scope is. A session did it by hand each time.
B-004 came with 1,462 files and many older revisions; F-002 has no elevations; B-004's detail 03002 is referenced
but not in the set. Getting this wrong makes every quantity after it wrong.

## Decision

1. Before any measuring, a discovery stage reads the whole upload and gives:
   - (a) what the job is: whole building or trade package, new build or alteration, storeys and blocks, and so
     which standard measures it, NRM 1 or NRM 2;
   - (b) the drawing register: the latest revision of each drawing, with duplicates and superseded ones set aside;
   - (c) the drawings that are referenced but missing;
   - (d) the scope of work, from a scope document, specification or tender letter when one is in the upload, else
     asked of the estimator at intake.
2. It ends with a confirmation to the estimator, in plain words: "I see X; is that right?"
3. Code goes first: file fingerprints, title-block numbers and revisions, cross-references between sheets. The AI
   classifies documents and reads the scope. It works as the estimator team does: a lead plus 2 independent
   readers; where they disagree, the point becomes an intake question, never a guess.
4. The 10 job cards are its ruler: discovery on a job must reproduce that job's card.
5. A separate manager and team run it, later. It is not started now: measuring comes first.

## Consequences

- Measuring starts from a confirmed job, register and scope, not from a session's reading of folder names.
- The job cards gain a second use: the test set for discovery.
- Until it is built, each answer-key session keeps doing this step by hand, as for B-004 (the lead's pick of the
  latest revisions).
