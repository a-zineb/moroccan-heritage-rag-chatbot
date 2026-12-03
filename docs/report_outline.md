# Final report: outline only

An outline for Zineb's final report. Each section lists what to cover, which results or figures to use,
and where they are in the repo. The report text itself is to be written by Zineb.

## 0. Front matter
- Title, authors, module ("IA textuelle", EMSI), supervisor, date.
- Abstract (write last): problem, approach, 3-4 key results with their status.

## 1. Introduction
- Context: tourists, Moroccan heritage, why a story-driven guide.
- Goal: multilingual multi-agent RAG chatbot, answers only from the knowledge base, with sources.
- Spec targets to restate (factual ≥ 90%, routing ≥ 85%, story ≥ 4/5, ≥ 70% want to visit, < 5 s).
  → `CDC_GenAItext.docx` (not in the repo), CLAUDE.md §2.
- Contributions (bullets): linked journey, C2PCT coordinator, agents with code-built answers, eval method.

## 2. Background and related work
- RAG basics; hybrid retrieval (dense + BM25, RRF).
- Multi-agent orchestration (and why a plain router here).
- C2PCT: Chaabi, Huerta, Dodero (2024), DOI 10.1007/978-981-97-1814-6_42. → CLAUDE.md §2, `docs/routing_spec.md`.
- Hallucination / faithfulness evaluation, LLM-as-judge, label agreement (Cohen's kappa).

## 3. Requirements and constraints
- Functional: 6 phases + hors sujet, 4 languages, 6 cities, sources.
- Constraints that shaped the design (each one a design decision to explain):
  - Groq free tier (tokens per minute, 200,000 tokens per day for 20b) → CLAUDE.md §2.1, §3.5;
  - Windows Application Control (OpenAI SDK, SQLAlchemy, LangGraph blocked) → CLAUDE.md §1.5;
  - Qdrant local mode (one process; delete bug on Windows) → CLAUDE.md §1.5.

## 4. Architecture
- Figure: architecture diagram → `docs/technical.md` §1 (Mermaid; export as an image).
- Figure: workflow graph → `MERMAID` in `backend/app/graph/workflow.py`.
- Request flow, fallbacks (low_confidence, coordinator_error, agent_not_built, agent_error).
- City fix (city_lookup) and its accepted collisions → CLAUDE.md §3.4.
- Stack table → CLAUDE.md §2.1.

## 5. Knowledge base
- Card format, facts vs legends, source tags → `docs/card_template.md`, one example card.
- Figure: the journey (`leads_to` chain) → map screenshot (`frontend/map.html`) or the chain in CLAUDE.md §3.2.
- Numbers: 42 cards, 559 chunks, 6 cities, 18 legends on 13 cards → CLAUDE.md §3.2.
- Legends batch (reviewer-sourced, one duplicate skipped) and its retrieval check (`e_legends`: same totals,
  0 main cards lost) → CLAUDE.md §3.3, `docs/legends_batch.md`.
- Card workflow (questions written before indexing) → CLAUDE.md §3.2.
- Open item: single-source fact → CLAUDE.md §3.8.

## 6. Retrieval
- e5 + BM25, RRF, city filter → `docs/technical.md` §3.
- Problem found: cross-lingual BM25 (example question with ranks dense 3 / BM25 24 / RRF 7) → CLAUDE.md §3.4.
- Experiment: variants a / d / e on 51 questions → table from `data/eval/retrieval_runs/a.json`, `d.json`, `e.json`.
- Rejected attempt: query_fr (r2, r3) → `data/eval/routing_runs/r2_*.json`, `r3_*.json`.
- Main-card rule: majority → V1, the pre-registered re-test, accepted losses, the guard → CLAUDE.md §3.4,
  `data/eval/retrieval_runs/e_chefchaouen.json`, `e_chefchaouen_v1.json`.
- Current baseline table → `data/eval/retrieval_runs/e_fes_kbfix.json` (hit@1 81%, hit@5 100%, MRR 0.90, main card 131/135).

## 7. Coordinator (C2PCT routing)
- Phases, signals, difficult pairs → `docs/routing_spec.md`.
- Strict json_schema, confidence fallback, MVP redirects (and their removal for Comparer).
- Results: phase accuracy 94.8% / 93.8% (4 ambiguous excluded), language 100% → `data/eval/routing_runs/r1_a.json`, `r1_b.json`.
- Label agreement 95%, kappa 0.94 → `data/eval/agreement_*.json`.
- Limitation: confidence fallback never fired (min 0.8) → CLAUDE.md §3.4.
- Possible figure: per-phase confusion matrix (from `eval_routing.py` output on r1_a / r1_b).

## 8. Agents
One subsection per agent, same structure: role → what the model decides vs what the code decides →
refusals → eval rule → result → limitations. Source: `docs/technical.md` §4 table.
- 8.1 Raconter: 6-part story; faithfulness ~87%, embellishment ~25%; refusal 9/9 → CLAUDE.md §3.3, `data/eval/runs/`.
- 8.2 Filtrer: f1 / f2 not passed, f02 / f08 analysis, revert → CLAUDE.md §3.5, `data/eval/filter_runs/`.
- 8.3 Vérifier: v1 FAIL (unsupported claims) → v2 design (no free text) → v2 not passed; hand checks →
  CLAUDE.md §3.6, `data/eval/verifier_runs/` (incl. `v1_a_notes.md`, `v2_*_handcheck.md`).
- 8.4 Planifier: PASSED, fixes after the runs (kept separate) → CLAUDE.md §3.7, `data/eval/planifier_runs/`.
- 8.5 Comparer: design written before code (`docs/comparer_design.md`), label rule found by a read-only
  check (c02), offline tests; runs c1_a 11/11 scored (max 3.90 s) and c1_b 11/11 scored (max 4.23 s), c04 a
  routing miss in both (coordinator phase raconter); hand checks 0 unsupported claims (b25b812) → **PASSED**
  (`data/eval/comparer_runs/c1_*.json`, `c1_*_handcheck.md`).
- 8.6 Conversation memory v1: design before code (`docs/memory_design.md`, questions m01-m12 committed in
  faeca97 before any code); memory decided by code after the coordinator, coordinator prompt unchanged (lesson
  from query_fr); what is stored and for how long; results m1_a 7/7 scored and m1_b 8/8 scored, 0 SEVERE, but
  INCONCLUSIVE in both runs (rule needs 11 scored) because the coordinator routes place-less follow-ups to
  hors_sujet / decomposer → `data/eval/memory_runs/`, session 5 report (`data/logs/session5_report.md`).
  Reviewer decision 2026-12-02: no rerun, INCONCLUSIVE accepted as a documented result; the rule was not changed
  after the results. Finding to explain: the coordinator classifies the follow-up without the previous turn
  (turn-2 routing misses m02, m03, m07, m11 in both runs). Hand checks m1_a / m1_b: state the result once done.
  Discuss: the m09 risk found offline before any run (city_lookup misses "Ben Youssef madrasa"), and the
  falsy-store bug caught by the offline expiry test.
- 8.7 Décomposer: cut on 2026-12-02 (deadline), future work.
- Suggested figure: a table "model decides / code decides" across agents (the trend: less free text over time).

## 9. Evaluation method
- Questions written by a reviewer before code; rules fixed before runs; one revision per agent.
- Routing misses separate; INCOMPLETE / INCONCLUSIVE; latency without retry; two runs; hand checks.
- Reproducibility: question and prompt SHAs, LF line endings, `--save` guard.
- Offline tests with fake outputs and the dead proxy.
→ `docs/technical.md` §5, eval script docstrings (`backend/scripts/eval_*.py`).
- Discuss: pre-registration and its one relaxation (main-card re-test decided after seeing results) → CLAUDE.md §3.4.

## 10. Results summary
- One table with every result and its status (passed / not passed / not measured) → `docs/technical.md` §6.
- Spec targets vs results; say clearly which targets are not measured yet (factual 100 q, story rating,
  want-to-visit).
- Latency → `scripts/latency_report.py` output, CLAUDE.md §3.3.

## 11. Application (API and interface)
- Endpoints → `backend/app/api/main.py` docstring.
- Screenshots: chat with sources + rating; map with journey line; city page; Arabic RTL; phone width →
  `docs/figures/chat_welcome_fr.png`, `chat_welcome_ar.png`, `chat_welcome_fr_375.png`, `chat_answers_fr.png`,
  `chat_answers_ar.png` (saved answers replayed, not live), `map_redesign.png`, `legends_page.png`.
- Legends shown from the card text only (never model text): chat section "La légende de ce lieu" with the label
  "tradition, pas un fait établi", map popup section + badge + layers, page "La route des légendes".
- Visual design (session 7): heritage theme, CSS-only zellige, system fonts, AA contrast, keyboard focus, RTL
  bidi (`dir="auto"`); why no framework and no font CDN.
- "Continue the journey"; feedback storage; "New conversation" button (memory).
- Map: journey line drawn city by city (about 7 s, none with reduced motion on load) + "Revoir le voyage" (an
  explicit click always animates, fixed in session 7); hover
  tooltip with the preview; photo markers for the 35 cards with a free-licensed Commons photo (credit, license and
  Commons link shown; photos hand-checked, 6 removed, 1 replaced in a second review); emblem marker for the 7 without.
- Frontend decision (plain HTML/JS, CDN + SRI) and why.

## 12. Security, privacy, ethics
- Key handling, error redaction (the session-2 redaction), what is stored → `docs/technical.md` §7.
- Hallucination risk and the "answers only from the KB" rule; legends vs facts.
- Tile and data licences (OSM, Wikimedia CC BY-SA).

## 13. User tests (Phase 7, to do)
- Protocol (10+ testers), questions asked, rating, want-to-visit question.
- Results → add when done (`data/logs/feedback.db`, `python -m app.db.feedback`).

## 14. Limitations and future work
- Limitations: from `docs/technical.md` §8 / CLAUDE.md §3.4-§3.9 (cross-lingual BM25, Raconter
  embellishment, Filtrer f02, Vérifier v2, memory follow-ups routed to hors_sujet, Groq daily limit).
- Future work:
  - Décomposer (cut for the deadline);
  - the 100-question factual eval (`eval_factual.py`, spec ≥ 90%);
  - user tests with 10+ testers (story rating, want-to-visit);
  - a second source for every fact;
  - an Arabic evaluation (routing, retrieval, answers);
  - a 3D map and 3D monument images;
  - an offline map (Leaflet and tiles without internet);
  - memory v2: give the coordinator the previous turn's context (follow-ups it now calls hors_sujet /
    decomposer), more than one turn; measured on new questions;
  - a code-level check for Filtrer claims; translation for BM25.

## 15. Conclusion
- Answer the goal; key numbers with status; lessons learned (e.g. structured outputs + code-built answers
  reduced unsupported claims; measuring before tuning).

## Appendices
- A: card template + one full card.
- B: prompts (`backend/app/prompts/*.yaml`) with their SHAs.
- C: eval question files (`data/eval/*_questions.json`).
- D: hand-check files.
- E: install and run → `docs/technical.md` §9; user manuals → `docs/user_manual_fr.md`, `docs/user_manual_en.md`.
