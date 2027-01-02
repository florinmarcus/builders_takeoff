# 0270. A change that is meant to move numbers is taken by its overall gain

Date: 2027-01-01. Status: **accepted** (Florin, 1 Jan 2027, in the architect's session: "I don't want it to be that strict, because we're still playing with statistics here ... we shouldn't drop something that fixes something overall. We need to think if it's an overall gain or not. It might compromise."). The three stops are the architect's, told to Florin in the same talk. Changes the decision rule that came with [ADR 0262](0262-scores-are-net-and-gross-alone.md). Item W1.577.

## Context

"Better" asked that no house gets worse, and a change that helped ten houses and harmed one ended as "not proven". A good fix could stand still for one small loss.

## Decision

A change that is **meant to move numbers** is **better** where the gross of all known jobs together goes down by more than the noise, on two houses or more, also if some house goes up.

- **Told both ways:** all m2 together, and how many houses got better and how many worse, so that one huge job does not decide alone. Where the two disagree, the architect decides.
- **Each house that got worse is named**, with its m2 and why, as a ticket or a known limit. It does not stop the merge.
- **Three things still stop it:** the part that is wrong with no word goes up over all jobs; a house under 10% gross goes over 10%; a floor that ran does not run.

A change that is **meant to move nothing**, as moved code or a clean-up, stays as strict as it was: one difference is a fault.

All known jobs count, the spent blind sets among them.

## Price

Small losses can add up over many changes, each of them a gain. The named houses and the known houses beside each blind set ([ADR 0268](0268-two-scores-for-a-blind-set-and-known-houses-beside-it.md)) show it.
