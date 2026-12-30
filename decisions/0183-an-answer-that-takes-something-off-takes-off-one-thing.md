# 0183. An answer that takes something off takes off one thing

Date: 2026-12-29. Status: **proposed** (the manager set the rule; Florin has not been asked).
Brief: [W1.388](../requirements/briefs/W1.388.md). Design: [one thing an answer](../architecture/design/questions.md#one-thing).

## Context

An answer can take a door, an open way or a wall off the list, shorten a room's skirting, or name a room. Two outside doors that print one tag had one id, made of the tag, so one "No door there" took both off, in silence.
In W1.368 two doors with one cause ("no tag stands at it") shared one question, with the same result. The page can also give one answer to many places at once.

## Decision

1. An answer that takes off or changes a held thing is given for one thing. The code splits a doubt over several into one a thing, whatever its cause. An answer that only settles may still serve many.
2. A tag is no id where it stands at two places. There the place is part of the id.
3. A saved answer that fits two is used for neither. The run says so and asks both again; it does not stop.
4. The page's "same answer in the next places" does not carry such an answer.

## Consequences

- More places to answer where one cause stands on many doors; each is one press.
- An id changes only where a tag stands twice, so other saved answers still fit.
