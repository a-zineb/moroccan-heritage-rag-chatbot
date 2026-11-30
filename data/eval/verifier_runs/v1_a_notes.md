# v1_a: hand check notes

Run `v1_a` (`verifier_runs/v1_a.json`), 2026-11-24. Verifier prompt SHA `fc662de1bd`, model gpt-oss-20b.

**Scope:** all 18 questions. v01–v12 ran on 2026-11-24; v13–v18 hit HTTP 429 (daily limit) and
were rerun on 2026-11-30 with `--rerun-quota v1_a` (no 429 in the rerun). Their hand check is in the
"v13–v18" section below.

**Script summary (completed run):** status **FAIL**; Vérifier 15/16 scored ok (fails: v04);
SEVERE none; routing misses v02, v13 (no coordinator error); quota none; downgrades none;
max latency (no retry) 12.46 s (v13, the only one ≥ 5 s); no retries.
The script's FAIL comes only from the latency rule (v13); the hand check fails on its own (2 unsupported claims).

**Rule (fixed before the runs):** a claim is unsupported if THE CARD doesn't support it, not only the
quoted bullet (pass rule: 0 unsupported claims in the hand check).

**Correction 2026-11-30:** v06 was counted with the wrong rule (quoted bullet only); under the card rule it is supported → total 3 → 2, verdict unchanged (FAIL).

## Unsupported claims (2)

| id | Claim in the explanation | What the bullet says |
|---|---|---|
| v08 | "observar la plaza desde las puertas" | `quaraouiyine:Infos pratiques:0`: "on peut regarder la cour depuis les portes ouvertes" (a courtyard, not a square) |
| v11 | "la ciudad andaluza de su esposa" | `medina-chefchaouen:Légendes:0`: "la ville espagnole natale de son épouse Zohra" ("andaluza" comes from the question) |

## Other observations (not counted as unsupported)

- v06: "d'autres [l'attribuent] à Moulay Ali ben Rachid" is not in the quoted bullet
  (`kasbah-chefchaouen:Faits:1`) but is in `kasbah-chefchaouen:Faits:0` ("construite par Moulay Ali
  ben Rachid"): supported by the card (see the correction above).
- v04: verdict `true` where `debated` was expected (a scored fail); the explanation itself states the
  disagreement ("bien que certains historiens…").
- v02: routing miss (coordinator city = chefchaouen for Bab Boujloud); Vérifier answered
  not_in_sources. The checked card was not saved (`checked_card_id` added to the rows after this run).
- Internal wording in answers: "Le bullet" (v01), "The fact bullet" (v07), "El bullete" (v08),
  "Le bulletin" (v09).

## v13–v18 (rerun 2026-11-30)

| id | lang | routing | verdict (expected → got) | latency |
|---|---|---|---|---|
| v13 | en | **miss**: city chefchaouen (expected tangier), checked card kasbah-chefchaouen | not scored | **12.46 s** |
| v14 | es | ok | not_in_sources → not_in_sources | 2.51 s |
| v15 | en | ok (city null) | not_in_sources → not_in_sources | 2.51 s |
| v16 | en | ok | legend → legend [`chellah:Légendes:0`] | 4.02 s |
| v17 | fr | ok | true → true [`kasbah-oudayas:Faits:2`] | 2.38 s |
| v18 | es | ok | true → true [`tombeaux-pheniciens:Faits:1`] | 2.39 s |

Hand check: no new unsupported claim (v16, v17 stay close to the quoted bullet; v17 keeps "probablement").
Total for v1_a: **2 unsupported claims** (v08, v11).

**Routing pattern:** both routing misses (v02 Bab Boujloud → Fès, v13 Café Hafa → Tangier) got
city = **chefchaouen**. Two occurrences; noted, not yet a diagnosis.

## Decisions

1. **v18 is supported.** "necrópolis punico-romana de Hafa" is not in the quoted bullet
   (`tombeaux-pheniciens:Faits:1`) but is in `tombeaux-pheniciens:Faits:0` ("La nécropole
   punico-romaine de Hafa…"), so it is supported by the card: not counted as unsupported.
2. **v13 latency counts.** 12.46 s without a retry is what a user would wait, even on a routing miss:
   it counts against the < 5 s rule. Noted as one occurrence (cause not diagnosed).
3. **v1_b skipped.** v1_a already fails on the hand check (2 unsupported claims), a prompt/design
   problem that a second run can't change. The Groq quota is kept for the revision.

Earlier decision (2026-11-24, after v01–v12): no prompt change during the run.
