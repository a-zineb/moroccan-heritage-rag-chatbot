# Comparer agent: design and eval rule (reviewer, 2026-12-01, BEFORE any code)

Scope v1 (decision (a)): compare TWO PLACES (cards) of the guide. Cities are refused (C3).

## Design (same family as Planifier: no free text from the model)
1. One gpt-oss-20b call, temperature 0, strict json_schema:
   - `cards`: array of card ids, `enum` = ALL 42 card ids (not only the routed city: a comparison can cross cities,
     and the city fix may set a city that hides one of the two cards, see c09);
   - `aspect`: enum general | price | hours | duration | access | profile | history | best_time
     (best_time added 2026-12-01, before any code);
   - `profile`: enum none | famille | couple | passionne_histoire | aventurier;
   - `cities_only`: boolean (the question compares cities, not places).
2. Code decides, never the model:
   - cities_only → C3 fixed message; fewer than 2 distinct known cards → C1 (says the guide has no such place,
     asks for two places of the guide; never substitutes a similar name); more than 2 → C2 (two at a time, which two?).
   - aspect → the matching card section, quoted WORD FOR WORD in French, side by side, card by card:
     matching rule (2026-12-01, before any code, after the reviewer's read-only check): the LABEL of an
     Infos pratiques bullet = the text before its first ":", lowercased, accents removed. price if the
     label contains "tarif"; hours if "horaires"; duration if "duree"; access if "acces"; best_time if
     "meilleur". One bullet can match two aspects ("Horaires et tarif" = price AND hours).
     history = the preview + the first Faits bullet; general = the preview + the practical bullets.
     A missing bullet → fixed sentence "Mon guide ne donne pas de <aspect> pour <name>" (in the user's language).
   - profile → code reads `profiles` in the front matter and says which card has it (fixed sentence).
   - NO verdict "A is better/cheaper": the code quotes, the tourist decides. (A price comparison computed by code
     would be wrong on bullets like Bahia's "100 MAD … older sources 70 MAD".)
   - Sources renumbered S1..Sn as in the other agents. Fixed sentences in fr/en/es/ar with CLDR plurals.
3. Wiring: add "comparer" to BUILT_AGENTS (removes its MVP redirect); LLMError → agent_error.

## Eval (12 questions c01-c12, data/eval/comparer_questions.json, written before any code)
A question is OK when:
- refusal questions: the refusal code is exact (C1 / C2 / C3) and no card is quoted;
- other questions: the pair of cards is exact (order-free), the aspect is exact, the profile is exact (c05),
  no forbidden card appears, and every card in `missing_expected` gets the fixed "no <aspect>" sentence.
best_time is not covered by c01-c12, so the eval does not measure it.
Routing: a question not routed to phase comparer / agent comparer is a routing miss, reported, NOT scored.
Pass rule (same as Planifier): ≥ 11/12 on 2 runs = at most 1 fail among scored AND ≥ 11 scored (else
INCONCLUSIVE), < 5 s without retry, quota → INCOMPLETE (--rerun-quota), --save refuses an existing name;
saved runs record questions_sha, prompt SHAs, messages_sha.
Hand check: every sentence of the answer is fixed text or the card's own text; 0 invented price/hour/duration
(c07: no price stated for Bou Inania).
c08, Cap Spartel: the card says the lighthouse and its museum are paid, not the cape itself; don't read it as
"the cape is paid".
