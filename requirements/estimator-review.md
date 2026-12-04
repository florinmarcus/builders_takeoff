# Estimator review (grill sessions with the pilot estimator)

Two sessions. Florin is not a builder, so trade questions wait for the estimator. Answers go into a new ADR that
replaces or amends [ADR 0004](../decisions/0004-review-file-and-two-steps.md).

## Session 1: before discovery (short, at the office)

Goal: know how they work, so discovery looks in the right places.

1. Walk us through your last take-off, from drawings to the price you sent.
2. Where in your storage are drawings, take-offs and quotes kept? One folder per job? Naming?
3. What tools do you measure with (paper, PDF tool, software)? How long does one extension take?
4. What does a good take-off look like to you? Which of your past ones would you show us as an example?
5. Which past jobs (1-3 years) can we use, with your consent, and which must we never open?

## Session 2: after discovery

Goal: check ADR 0004 against their real files and their judgement.

1. **Sections.** Are our 15 build-stage sections the right ones, in the right order? What is missing or merged?
2. **Units.** Which unit for each kind of item (m, m2, m3, nr, item, tonnes)? Anything you price by day or lump sum?
3. **How each section is measured.** Walls gross or net of openings? Roof on plan or on slope? Waste allowances?
4. **"Do not scale" drawings.** Do you still measure from them? When do you trust a scaled measurement?
5. **Confidence.** Are our four dimensions (drawings, dimensions, specification, consistency) the right ones?
   Is good / partial / missing enough?
6. **Step 2 pace.** How many questions per job are acceptable? Batch the clear lines, or show every line?
7. **NRM.** Do you use NRM codes at all? NRM 1 or NRM 2? Is our build-stage grouping fine?
8. **Spreadsheet.** Can it match your own layout? What columns do you need?
9. **Register.** What status steps matter to you? Who needs to see it?
10. **Outer loop.** May we keep your corrections (not your drawings) to improve step 1? On what terms?

## Open questions from the evals (2026-12-04, ADR 0030)

Florin: "We can check with the customer. We just need to have an open set of open questions." Job ids only; the
estimator sees the lines on the laptop. Answers change an ideal set or a rule as a new, logged version.

| # | Question | Why we ask | Now |
|---|---|---|---|
| E1 | Are the quantity tolerances right: 5% for m and m2, 10% for m3 and t, exact for nr and item? | "Quantities right" score (P57) | assumed |
| E2 | Under NRM 1, are fixings bought by the box, mortar ingredients (sand, cement, plasticiser) and notes inside the element's rate, so not lines of their own? | We removed 23 F-013 and 12 F-011 lines on that basis | removed, logged |
| E3 | Kept as lines for now: "Fixings, adhesives and sealants" (one item), "Self adhesive fibre tape", "Sundries, decorators caulk". Lines of their own, or inside rates? | Borderline items | kept |
| E4 | F-007 has 3 lines with quantity 0 (cladding, internal doors, cloakroom basin). Nil items, or not measured yet? | We removed them | removed, logged |
| E5 | Same item listed twice with the same quantity (F-005: 8, F-009: 3, F-011: 9). Two places, or a slip? | Kept as written | kept |
| E6 | Is one line per build-up (for example "roof covering: tiles on battens and membrane") enough to price from, or must layers be separate lines? | The judge counts a build-up line as covering its layers | covers counts |
| E7 | Which items cost the most on a typical job? | To weight coverage by money (P53) | not weighted |
| E8 | NRM 1 is the procedure (Florin). Does the firm measure detailed take-offs to NRM 1, or to NRM 2 for bills of quantities? | ADR 0021 consequence, P70 | NRM 1 |
| E9 | The house step lists questions for the designer (missing dimensions, unclear build-ups): about 50 per job. Useful as an RFI list after the draft? | Gaps go to the human after the draft | not shown |
