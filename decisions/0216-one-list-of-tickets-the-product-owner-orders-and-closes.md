# 0216. One list of tickets; the product owner orders them and closes them

Date: 2026-12-30. Status: **accepted** by Florin, 30 Dec 2026, in the product owner's chat: "Tickets should sit in the epics", and the product owner is "responsible" for "prioritising the tickets as well as closing the tickets when reported done, after you verify them".
How it works today: [epics and tickets](../requirements/epics.md), [who does what](../architecture/design/loop.md#who-does-what).

## Context

Tickets stood in two places: the manager's work plan and the product owner's epics. Both were kept by hand and could drift apart. A ticket ended when its PR was merged, so nobody but the manager looked at whether it did what was asked. Rows stayed "started" after their merge.

## Decision

1. **[GitHub issues](https://github.com/florinmarcus/builders_takeoff/issues) are the one list of tickets**, each under its epic (Florin, 30 Dec, asked for them "In GitHub tickets"). `requirements/epics.md` keeps the rules and an index of the numbers. The work plan keeps the roadmap, the grid and the old rows as history.
2. **A fourth role, the product owner.** It decides what is a ticket and the order, within Florin's priority. Only Florin makes a session the product owner.
3. **Merged is not closed.** The manager reports a ticket done, with proof. The product owner checks it on `main` and closes it, or sends it back with the reason.
4. **The check comes after the merge, in groups, at least once a day**, and ticket by ticket. Florin, 30 Dec: "It makes no sense for you to do the whole tests every time there is a merge"; "You don't close the ticket until you prove the done".
5. The rest stands: the manager gives the number and the brief, runs the developers, verifies and merges. Florin decides scope. This adds to [ADR 0117](0117-three-roles-developers-are-separate-sessions.md), and changes who sets the order.

## Consequences

- One more step before a ticket ends. It costs a little time and catches what a merge does not show.
- Written rules only: no gate knows who closed a ticket.
