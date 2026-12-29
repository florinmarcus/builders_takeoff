# 0136. The reader stops with "not supported"

Date: 2026-12-29. Status: **accepted** (Florin, 29 Dec 2026: "if it's code and we got to something that's not yet supported, you should throw an exception").
Brief: [W1.312](../requirements/briefs/W1.312.md). Design: [built, and not supported](../architecture/design/bim-reader.md#not-supported).

## Context

One job has its plans as pictures. Code found next to nothing on them, said nothing, and the AI was asked all the same: no room was held on two floors. Florin: "If we don't throw an exception, we don't mark it as
not supported, and then prompts will just force themselves into coming with a solution. We don't know what we build and what we don't build."

## Decision

1. What the reader does not support is an exception, `NotSupported`, raised by plain code before any AI call. It says what, the file and page, why, and the parking row.
2. There is one list of what is not supported. Nothing can be raised that is not on it, and a test holds it equal to the design page's table.
3. The first entries are about pictures: walls in a picture, a page that is a picture, no readable words.
4. One general rule says where the walls are: where the plan's marks are, in its pictures or in its lines. No list of exceptions (the manager asked for one rule; the rule is the developer's).
5. A storey that is not supported means no list for the house.

## Consequences

- We see from one table what is built and what is not.
- One storey as a picture stops a whole house, until picture pages are read (P219).
- The prompts cannot say "not supported" yet: P376.
