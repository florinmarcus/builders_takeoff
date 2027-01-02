# 0274. A floor that we do not support is in no number, unless a person brings it back

Date: 2027-01-02. Status: **accepted** (Florin, 1 Jan 2027, ticket #597: "if we don't cover, we rather throw ... not supported"; the line and the points of the brief: the architect, 1 and 2 Jan 2027). Item W1.579.

## Context

A floor with a large part in no room was listed with a warning on the first sheet. Its numbers stood in the totals all the same, and they were mostly wrong: of 21 known readings over 10% gross, 10 had this warning; of 68 under 10%, 2 had it (the scorer's count, 1 Jan 2027; ten of the bad ones are one house).

## Decision

Such a floor is **not supported**: in no line and no total, and the draft says why and what was seen. The list of what we refuse is one (`bim/run/refusals.py`), a line for each kind.

- The second stop says it first. "Yes" to scale and outline does not bring the floor back.
- A person brings it back with one of two words: what is in no room is outside the house; or count the rest, and they add what is missing. Then it is listed as before, with the same warning, and the first sheet says that a person did it.
- No m2 is made out of a rough size.
- It can be read again first, once, as before.

## Price

It does not catch every bad floor: 11 of the 21 bad readings show no such sign, and stand in the draft as before; known among them are the first floor of P-022 and the second of P-025. So this alone is not "fail early". The next lines of the list come one at a time, each with its count of the good floors it loses.

A few good floors are refused, and a person has to bring them back. A refused floor counts as missed whole in the score, so by [ADR 0270](0270-a-change-is-taken-by-its-overall-gain.md) this change reads as worse. It is judged by what it refuses: how many bad floors, how many good ones, and how right the rest is. That rule is the architect's, and holds until Florin has agreed.
