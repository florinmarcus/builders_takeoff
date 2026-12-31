# 0239. Which kind of new house it is, is no question

Date: 2026-12-31. Status: **proposed**; accepted when its pull request is merged. Changes two points of [ADR 0223](0223-the-run-says-what-the-job-is-first.md); the rest of it stands.
Shape: the architect's comment of 17:14 on [issue 340](https://github.com/florinmarcus/builders_takeoff/issues/340). Brief: [W1.503](../requirements/briefs/W1.503.md). Design: [what the job is](../architecture/design/run.md#what-the-job-is-w1479).

## Context

On 18 known houses, all of them all new work, the first stop asked "What is the job?" on 12 and was wrong with confidence on 1: a sentence about an earlier scheme on the same land made a new house "a mix".

## Decision

1. **A new house whose kind is not clear is offered as "a new house"**, for a yes like any other kind. The draft says what is not known. ADR 0223 had it asked. A clear plot, in place of an old house, or beside one that stays: the numbers are the same.
2. **A line about another scheme or an earlier permission on the land counts for nothing.** The AI labels it, by one more fact of its closed list.
3. **New or not new is still asked**: any look or drawing that says a house is made larger or altered stops "a new house" from being offered.
4. **The AI's raw answers are kept without the papers' words.** ADR 0223's rule, that no word of a paper is kept, stands.

## Not chosen

- **No stop at all for a new house**: a person confirms what the job is, that is the point of the first stop.
- **Leaving the lines about another scheme to code**: it cannot tell which scheme a sentence speaks of.

## Consequences

- Papers that contradict each other on whether the old house goes or stays are no longer asked about: the draft says that it is not known.
- A floor on a page that a look of the AI doubts, with no title of a new floor plan, now stops at the sheets question. With no answer of the AI nobody has judged a page: a CHECK in the draft, and no stop, as before.
- An extension that the papers call "a new house" alone, with no word of a house made larger, would be offered as a new house. A person still says yes to it.
