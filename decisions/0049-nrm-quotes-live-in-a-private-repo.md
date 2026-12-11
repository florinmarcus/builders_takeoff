# 0049. NRM quotes live in a private repo

Date: 2026-12-11. Status: **accepted** by Florin on 2026-12-11 ("The only point I have a private Git is to cover
your RICS comment, nothing more").

## Context

A measuring rule must be grounded in the method: each rule shows the NRM text it comes from, so anyone can check that
the rule says what NRM says. NRM is RICS copyright and this repo is public (ADR 0037), so the text cannot live here.
The customer's firm owns NRM, and the software goes to them.

## Decision

- A rule in this repo cites NRM by section and rule number, in our own words, as before (AGENTS.md rule 2).
- The quote for that rule lives in the private repo `builders_takeoff_nrm`, one entry per section number.
- Only NRM quotes go there. Code, evals and rules stay here; firm data stays where it is (ADR 0034).
- The customer's plugin zip bundles the quotes, so the customer sees each rule next to its NRM text.

## Consequences

- No source, no rule: a measuring rule without an NRM reference is parked or becomes a question for the customer.
- If the product goes to another firm, that firm needs its own NRM copy before its zip carries the quotes.
