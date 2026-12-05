# GenAItext: every evaluation in one table

State on 2026-12-02. No new run was made for this page. Every number comes from `CLAUDE.md` (cited as
"CL §x") or from a committed run file under `data/eval/` (cited by path) or a commit id. "Not measured" means no
number exists. Status words: **passed**, **not passed**, **inconclusive**; "no rule" means no pass rule was
fixed for that measurement (the number is reported, not judged), and the spec target is shown for comparison.

Spec targets (CL §2): factual accuracy ≥ 90%, routing accuracy ≥ 85%, story rating ≥ 4/5, ≥ 70% of testers
want to visit, answers in < 5 s.

| # | Evaluation | What was measured | Pass rule (fixed before the run) | Exact numbers | Status | Source |
|---|---|---|---|---|---|---|
| 1 | Retrieval (variant e + main card V1), current baseline | 135 questions with expected chunk ids; hit@1, hit@5, MRR, main card; by language | per new batch: no hit@5 drop on the old questions; no retrieval tuning unless hit@5 < ~90% (CL §3.2, §3.4) | hit@1 81%, hit@5 100%, MRR 0.90, main card 97% (131/135); main card EN 98%, ES 97%, FR 96%; vs `e_fes`: 0 hit@1 wins or losses, 0 main cards lost | **passed** | `retrieval_runs/e_fes_kbfix.json`, CL §3.3 |
| 2 | Retrieval, Fès batch | 21 new Fès questions + the 114 old ones | no hit@5 drop on the old questions, main cards reported | Fès: hit@5 21/21, main card 21/21; old 114: hit@5 114/114, main card 110/114 (unchanged) | **passed** | `retrieval_runs/e_fes.json`, CL §3.3 |
| 3 | Retrieval variants a → e | 51 questions, BM25 weight variants | no written rule | hit@1 73% → 80% (EN 70 → 80, ES 43 → 71, FR 83 unchanged), hit@5 100%, 0 losses; dense-only (d) lost q33's main card | no rule (e adopted, d rejected) | `retrieval_runs/a.json`, `d.json`, `e.json` |
| 4 | Main card rule V1 (re-test) | 21 Chefchaouen questions, V1 vs majority vote | pre-registered: ≥ 1 gain, 0 losses, FR not down, hit@5 100% (decided after seeing earlier V1/V2 results: a relaxation, CL §3.4) | 2 gains (q104, q107), 0 losses, FR 7/7, hit@5 21/21; all 114: V1 110 vs majority 105 | **passed** (V1 adopted, ead4ef9) | `retrieval_runs/e_chefchaouen.json`, `e_chefchaouen_v1.json` |
| 5 | Main card guard (after each city) | V1 vs majority on all questions | keep V1 only if V1 total > majority total | V1 131 vs majority 123 (135 questions) | **passed** (keep V1) | CL §3.4, `scripts/eval_main_card.py` |
| 6 | Routing (coordinator phase + language) | 100 questions (v3, frozen), 2 runs; 4 `ambiguous` questions excluded from phase accuracy | spec target ≥ 85% | phase r1_a 94.8% (91/96), r1_b 93.8% (90/96), mean 94.3% (plain 100-question counts 93 and 91); language 100% | **passed** (vs spec ≥ 85%) | `routing_runs/r1_a.json`, `r1_b.json` |
| 7 | Routing with query_fr (rejected change) | same 100 questions | no written rule | r2 92.2%, r3 89.6% | no rule (reverted: routing went down) | `routing_runs/r2_*.json`, `r3_*.json`, CL §3.4 |
| 8 | Label agreement | 20 questions, LLM annotator vs labels | no rule | 95%, Cohen's kappa 0.94 | no rule | `data/eval/agreement_*.json`, CL §3.3 |
| 9 | Raconter faithfulness (LLM judge v3, temperature 0.5) | share of story sentences supported by the card; embellishment | no rule (spec factual target ≥ 90% is for the 100-question factual eval, not this judge) | factual ~87%, embellishment ~25% (approximate values as recorded in CL §3.3) | no rule (below 90% if read against the spec target) | CL §3.3; run files `data/eval/runs/` (the run behind the ~87% is not named in CL) |
| 10 | Raconter refusal test | 9 cases: 5 must be refused (not in the KB), 4 must be answered (named differently) | every case answered/refused as expected (the script's check) | 9/9 | **passed** | `backend/scripts/test_refusal.py`, CL §3.3 (no saved run file) |
| 11 | Filtrer f1 | f01-f10, 2 runs | every scored question OK in both runs (10/10), < 5 s without retry, claims consistent by hand | 8/10 both runs (fails f02, f08), 0 routing misses, max 2.25 s | **not passed** | `filter_runs/f1_a.json`, `f1_b.json` |
| 12 | Filtrer f2 (one allowed prompt revision) | 15 questions, 2 runs | all 15, 2 runs, 100% of scored, 0 unsupported claims, < 5 s | f2_a 11/14 scored (fails f02, f04, f12; f14 routing miss), max 2.65 s; f2_b valid only for f01-f07 + f09 (daily limit), fails f02, f04 | **not passed** (prompt reverted to f1, b8dd7c0) | `filter_runs/f2_a.json`, CL §3.5 (f2_b not kept) |
| 13 | Vérifier v1 | v01-v18, verdict + evidence | ≥ 16/18 on 2 runs, 0 SEVERE, 0 unsupported claims by hand, < 5 s without retry | v1_a 15/16 scored (fail v04), 0 SEVERE, routing misses v02 + v13, 2 unsupported claims (v08, v11), max 12.46 s (v13); v1_b skipped | **not passed** (FAIL) | `verifier_runs/v1_a.json`, `v1_a_notes.md` |
| 14 | Vérifier v2 (one allowed revision) | 13 new questions w01-w13, 2 runs | ≤ 2 fails among scored, ≥ 11/13 scored, 0 SEVERE, < 5 s without retry, 2 runs; 0 unsupported claims | v2_a 10/13 (fails w04, w09, w10); v2_b 11/13 (fails w04, w09); 0 SEVERE, 0 routing misses, max 3.75 s; hand check: unsupported w04 (both), w10 (v2_a) | **not passed** (v2 kept, no v3) | `verifier_runs/v2_a.json`, `v2_b.json`, `v2_*_handcheck.md` |
| 15 | Planifier | p01-p12, 2 runs | ≥ 11/12 on both runs (≤ 1 fail AND ≥ 11 scored, else inconclusive), < 5 s, hand check | p1_a 11/11 scored, p1_b 11/11 scored (p09 routing miss both: phase decomposer), max 2.20 s; hand check ok | **passed** | `planifier_runs/p1_a.json`, `p1_b.json`, `p1_*_handcheck.md` |
| 16 | Comparer | c01-c12, 2 runs | same as Planifier (≤ 1 fail AND ≥ 11 scored), < 5 s without retry, hand check | c1_a 11/11 scored (max 3.90 s), c1_b 11/11 scored (max 4.23 s); c04 routing miss both (phase raconter); 0 quota, 0 retry; hand checks 0 unsupported (a0e80aa) | **passed** | `comparer_runs/c1_a.json`, `c1_b.json`, `c1_*_handcheck.md` |
| 17 | Conversation memory v1 | 12 two-turn conversations m01-m12, 2 runs | ≤ 1 fail AND ≥ 11 scored (else inconclusive), 0 SEVERE (m12 leak), < 5 s per turn without retry | m1_a 7/7 scored OK, m1_b 8/8 scored OK, 0 SEVERE; turn-2 routing misses m02, m03, m07, m11 (both) + m12 (m1_a); slow turns without retry m09.t1 24.63 s (m1_a), m01.t2 23.14 s and m02.t1 11.19 s (m1_b) | **inconclusive** (both runs; no rerun, accepted as documented, reviewer 2026-12-02); hand checks pending | `memory_runs/m1_a.json`, `m1_b.json` |
| 18 | Latency (all logged answers) | 172 routing-log records 2026-11-22 → 12-01 | no rule (spec target < 5 s) | median 2.21 s; 15 ≥ 5 s, 12 of them 429 retry waits | no rule | CL §3.3, `scripts/latency_report.py` |
| 19 | Latency (recent) | 64 records since 2026-11-30 | no rule (spec target < 5 s) | p95 3.26 s; 1 ≥ 5 s (Vérifier v13, 12.46 s) | no rule | CL §3.3 |
| 20 | API offline tests | `tests/test_api.py` with a fake workflow | all checks pass | 61/61 | **passed** | CL §3.3 |
| 21 | Factual accuracy, 100 questions | — | spec ≥ 90% | not measured (`eval_factual.py` not written) | not measured | CL §4 Phase 7 |
| 22 | Story rating by users | — | spec ≥ 4/5 | not measured (rating collected by the page, no user test yet) | not measured | CL §3.3 |
| 23 | Testers who want to visit | — | spec ≥ 70% | not measured | not measured | CL §2 |

Notes
- Routing misses are reported and never scored for the agent (rows 11-17), so routing and agent quality are
  measured separately.
- Rows 15-17 count a question as a routing miss when the coordinator's PHASE is not the expected one, even if the
  right agent ran in the end (p09, m07: phase decomposer → Planifier).
- The latency rows come from the routing log (`data/logs/`, not committed); the numbers are the ones recorded in
  CL §3.3.
