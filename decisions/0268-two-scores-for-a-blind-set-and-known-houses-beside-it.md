# 0268. A blind set gets two scores, and known houses are read beside it

Date: 2027-01-01. Status: **accepted** (Florin, 1 Jan 2027, in the architect's session. Asked whether the tool is also scored with a person's answers: "Yes, 100%. But ... I'm just afraid we're just going to stomp too much runtime." On known houses: "every time we run the blind test ... do we also run the existing jobs? ... How do we make sure we're not creating regression?"). Builds on [ADR 0263](0263-a-blind-set-is-told-in-two-parts.md). Items W1.576 and ticket 598.

## Context

A blind set was scored with nobody at the stops. An estimator does answer, and the draft gets better by it: by how much, nobody knew. And the third blind set had no known houses read beside it, though the second had eight, so a worse AI or a worse version could not be told from harder houses.

## Decision

**1. Two scores, beside each other:** the tool alone, and the tool with a person's answers.

```mermaid
flowchart LR
    ai["the AI reads the drawings, once"] --> saved["saved reading"]
    saved -- "no answers" --> one["score 1: the tool alone,<br/>the blind score"]
    saved -- "answers added, plain code" --> two["score 2: with a person's answers,<br/>how many questions, how many minutes"]
```

- **One reading, never two.** The answers are laid on the saved reading, and plain code makes the list and the draft again. Only a stop that asks for another reading, as a new scale does, costs one; it is counted.
- **Who answers:** a session that has not seen our measure and did not write the code. From the sheets alone, the biggest money first, and "I do not know" where the sheet does not say.
- **Only for blind sets and before a pilot**, not for each change.
- **The tool alone stays the blind score.**

**2. Known houses are read anew beside every blind set:** the same version, the same way, the same day, and told in a row of their own.

## Not changed

Each blind set is still told in two parts, did it run and how right is it where it ran: both scores have both parts. A change of the code is still judged by the replay of saved readings.

## Price

A session that answers is no estimator, and comes from the same family of AI as the reader, so the two may be wrong together. Florin's own run and the first pilot tell how near it comes. The known houses cost a reading each.
