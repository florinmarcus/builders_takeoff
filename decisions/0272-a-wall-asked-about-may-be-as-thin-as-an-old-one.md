# 0272. A wall whose status is asked about may be as thin as an old one, and is asked about by itself

Date: 2027-01-02. Status: **proposed** (the architect's word on the piece, 1 Jan 2027; the count on the known houses decides, by [ADR 0270](0270-a-change-is-taken-by-its-overall-gain.md)). Takes the place of point 2, and changes the upper limit in point 1, of [ADR 0135](0135-a-wall-whose-status-is-asked-about-may-be-as-thick-as-an-old-one.md).
Brief: [W1.578](../requirements/briefs/W1.578.md). Design: [check 2](../architecture/design/bim-model.md).

## Context

The reader offers every wall as existing, 50 mm or more: a constant, nobody reads it off a sheet. The list offers the same walls with no status, only a question, and an outside one under 100 mm is refused there. So a floor holds a wall, and the list loses it: 15 places on 5 houses.

ADR 0135 tried 50 mm and left it: it let in a door's threshold, and two edges of a garage roof, and nothing said so.

## Decision

1. While its status is asked about, a wall may be as thin as an existing one: 50 mm, outside too.
   One under 100 mm by no more than its sheet's grid was held before, as assumed: it stays so, and counts as no thin one; the same over 1 m (the architect, 2 Jan 2027, after P-010's loft lost a space by it).
2. An outside one thinner than that is asked about, as a thick one is: "is it a wall?". So a threshold is no longer silent, and "no" takes it out. All thin ones of a floor are one question with a number on each, by the architect's word: a person may give one answer for all, or one for each. That is an exception to [ADR 0183](0183-an-answer-that-takes-something-off-takes-off-one-thing.md): the question shows every place the answer takes off.
3. A wall of 1.0 to 1.5 m, existing or asked about, is held where both its faces are measured on drawn lines, and is asked about too. By its hatch alone, or thicker, it is refused and its thickness told. 1.5 m is a guess.
4. The reader's "existing" is not carried into the list: it would say of a new house that it is there already.

## Price

More questions: one for each thick wall, and one for each floor with thin outside walls. A strip that is none still stands in the numbers until a person says so.
