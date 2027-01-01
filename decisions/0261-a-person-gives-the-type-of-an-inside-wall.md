# 0261. A person gives the type of an inside wall, and it belongs to its floor

Date: 2027-01-01. Status: **proposed**; accepted when its pull request is merged. Brief: [W1.546](../requirements/briefs/W1.546.md). Design: [the type a person gave](../architecture/design/bim-model-inside.md#the-type-a-person-gave).

## Context

A dry lining firm prices each kind of partition by itself (NRM 2, section 20), and the draft lists inside walls by thickness alone. Of 11 practice jobs 9 show no type on the plan, so there is mostly nothing to read. On the one set made for building work, one tag means two build-ups on two floors (ticket 399, the count of 1 Jan 2027).

## Decision

1. A person gives the types, by the numbers of the walls on a picture. Nothing is read, and nothing is taken from a wall's thickness or from another floor.
2. It is asked once, at the first stop, whether inside walls are priced by type. Without a yes nothing more is asked, as only some firms do it.
3. The BIM model holds the type beside the wall, through the validator. A name belongs to its floor, so there is no total by type over the house.
4. The person may say what a type is made of: that alone settles the section, 20 for framed, 14 for brick or block.
5. A wall with no type stands in a line that says so, and the lines add up to those of before.

## Not chosen

- **`Wall.type` and the wall types of a drawing**: the BIM model refuses one mark twice in a building, which is the very case above, and would refuse a wall whose thickness does not fit a word that a person said.
- **Splitting the finished lines** in the draft: the BIM model would not know the type, and later pieces need it there.
- **Asking at every second stop**: that stop asks six things already.

## Consequences

- With no answer every draft is as it was.
- Two types in one straight run of wall can not be given.
