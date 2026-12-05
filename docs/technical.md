# GenAItext: technical documentation

State on 2026-12-02 (after session 5: Comparer passed, conversation memory INCONCLUSIVE accepted, map polish). GenAItext is a multilingual, multi-agent RAG chatbot about Moroccan heritage for
tourists ("IA textuelle" module, EMSI). Every number in this document comes from `CLAUDE.md` (cited as
"CLAUDE.md §x"), from a committed run file under `data/eval/` (cited by path), or from a commit (cited by
id). "Not measured" means the number does not exist yet.

Contents: 1 Architecture · 2 Knowledge base · 3 Retrieval · 4 Agents · 5 Evaluation method ·
6 Results · 7 Security and privacy · 8 Known limitations · 9 Install and run

---

## 1. Architecture

```mermaid
graph TD
    U[Browser: index.html chat, map.html map] -->|POST /chat, POST /feedback, GET /cards| API[FastAPI app/api/main.py]
    API --> WF[Workflow app/graph/workflow.py]
    WF --> CO[Coordinator gpt-oss-20b: phase, city, activity, language, confidence]
    CO --> CL[city_lookup: card name in the question overrides the city]
    CL --> MEM[memory: a follow-up inherits the previous turn's city / card, code only]
    MEM --> R{choose_agent}
    R -->|raconter| RA[Raconter gpt-oss-120b]
    R -->|filtrer| FI[Filtrer gpt-oss-20b]
    R -->|verifier| VE[Vérifier gpt-oss-20b]
    R -->|planifier, decomposer via MVP redirect| PL[Planifier gpt-oss-20b]
    R -->|comparer| CP[Comparer gpt-oss-20b]
    R -->|hors_sujet| HS[fixed message, no LLM call]
    RA --> RET[Retriever: e5 dense + BM25 sparse, weighted RRF, Qdrant local]
    VE --> RET
    RET --> IDX[(data/index Qdrant local)]
    FI --> KB[(data/knowledge_base: 42 cards)]
    PL --> KB
    CP --> KB
    IDX -. built from .-> KB
    WF --> LOG[(data/logs: routing.jsonl + routing.db)]
    API --> FB[(data/logs/feedback.db)]
    WF --> SS[(SessionStore: process memory, 30 min, 1000 sessions)]
```

- **Request flow.** The page sends a question to `POST /chat`. The workflow calls the coordinator once,
  applies the city fix, chooses one agent, runs it, logs the result, and returns the answer with its sources.
- **Orchestration** is a plain Python router (`graph/workflow.py`). LangGraph was planned but its
  dependency `ormsgpack` is blocked by Windows Application Control on the development machine (CLAUDE.md §1.5).
- **Models.** Groq free tier, called with `httpx` directly (the OpenAI SDK is blocked by the same policy,
  CLAUDE.md §1.5): `openai/gpt-oss-20b` for the coordinator and the selection agents, `openai/gpt-oss-120b`
  for the storyteller (`app/llm/client.py`). HTTP 429 and 5xx are retried with backoff
  (`MAX_RETRIES = 4`, waits 2, 4, 8, 16 s, capped at 30 s; `app/llm/client.py`).
- **Choosing the agent** (`agents/coordinator.py` `choose_agent`): confidence < 0.6 → Raconter; then the MVP
  redirect decomposer → planifier (Décomposer is not built). An agent not in `BUILT_AGENTS` falls back to
  Raconter (fallback `agent_not_built`). A coordinator error falls back to Raconter (`coordinator_error`).
- **City fix** (`agents/city_lookup.py`, 29e0447): if every card named in the question belongs to one city,
  that city replaces the coordinator's (never for hors_sujet).
- **Conversation memory v1** (`docs/memory_design.md`; 8b0abbd, 6bcadb4, ad15810, ab5456b, 1479801): the page
  sends a random `session_id`; after the coordinator, CODE decides (no extra model call, coordinator prompt
  unchanged) that a turn is a follow-up when the coordinator's city is null, no card is named, the session has an
  answered turn and the phase is not hors_sujet. A follow-up takes the previous city; Raconter / Vérifier also
  take the previous card if it is in their top-5 hits (`pick_main_card`). Stored per session: city (the card's
  own city when there is a card), card, agent, language; no text; 30 min; at most 1000 sessions; lost on restart.
- **Logs.** One record per question in `data/logs/routing.jsonl` and `routing.db` (SQLite, stdlib `sqlite3`;
  SQLAlchemy is blocked, CLAUDE.md §1.5), with the prompt SHAs of every agent.
- **API** (`app/api/main.py`): `POST /chat`, `POST /feedback`, `GET /cards`, `GET /health`; `/cards` and `/chat`
  also return `legends` (the cards' Légendes bullets word for word, `app/kb/legends.py`; `/chat` only after an
  answered Raconter story: card text, never model text). It also serves
  the static frontend. One question runs at a time (a lock), because Qdrant local mode allows one client.
- **Frontend** (`frontend/`): plain HTML/JS/CSS, no framework and no build step (reviewer decision
  2026-12-01, CLAUDE.md §2.1). Leaflet 1.9.4 from a CDN with an SRI hash; OpenStreetMap tiles. Pages: chat
  (`index.html`), map (`map.html`, city pages, legend layers), "La route des légendes" (`legends.html`, from
  `/cards` only). Session 7 redesign (0c83708): heritage colours, CSS-only zellige band, system serif font (no
  font download), route chips, welcome examples that prefill, answer cards with an agent badge; every text pair
  ≥ 4.5:1 (WCAG AA, computed); all text through `textContent`; `dir="auto"` keeps French answers LTR in the
  Arabic page. Session 8 (2026-12-03): tab bar Chat | Map | Route of legends + Back (`nav.js`, 20ed1bc); the
  chat keeps this tab's conversations in **sessionStorage** (`conversations.js`, reviewer decision 2026-12-03:
  data not HTML, validated on read, max 20, no localStorage, no cookie, 9a0f713); history sidebar (phone: drawer,
  Escape closes, focus managed; switching reuses the conversation's own session_id, 5482f9f); an inline SVG
  emblem drawn for the project (8-pointed star, DOM calls, no image file), horseshoe-arch tops in CSS only, 6
  welcome city cards (first card's preview from `/cards`, link to the city map), fade-in of new messages (none
  with reduced motion), 6a2601c.

## 2. Knowledge base

- **Size:** 42 cards (7 per city), 559 chunks, 18 legends on 13 cards (CLAUDE.md §3.2; reviewer legends batch
  9f2fa3e: retrieval totals unchanged, `e_legends` vs `e_fes_kbfix`: 0 hit@1 changes, 0 main cards lost). Cities: Tangier, Chefchaouen, Fès,
  Rabat-Salé, El Jadida, Marrakech.
- **Photos (image policy, 2026-12-03):** 35 of 42 cards have a photo from **Wikimedia Commons**, free licenses only
  (CC0, Public domain, CC BY, CC BY-SA; read from the Commons API's `extmetadata`, never NC / ND), 800 px wide, in
  `data/images/<city>/<card-id>.jpg`. Front matter: `image`, `image_credit` ("Author, via Wikimedia Commons"),
  `image_license` (short name + link), `image_source` (Commons file page); the schema rejects an image without all
  three, and the API serves a photo only with them, so attribution is always shown. 37 were found by
  `scripts/fetch_commons_images.py` (search by name + city; the file must name the city or every key word of the
  monument; titles suggesting people or close-ups skipped). A search can still return the wrong place, so every
  photo was checked BY HAND (Zineb, 2026-12-03, `docs/figures/image_review.html`): of the 40 found, **6 were removed**
  (wrong or unclear place: kasbah-tanger, pont-de-dieu, azemmour, kasbah-chefchaouen, grande-mosquee-chefchaouen, jardin-essais-botaniques; 5137c1b) and 34 kept (tombeaux-saadiens, a 1931 print,
  kept on purpose: right place, valid license). In a second review (same rules, at most 3 candidates per place, chosen
  by hand) kasbah-tanger got a new photo (crenellated walls, David Jones, CC BY 2.0, e9fb56d) and tombeaux-pheniciens
  none: **35/42**. 2 cards never had one: ras-el-maa, tombeaux-pheniciens.
  Front matter is not chunked: 559 chunks = 559 points, no index rebuild.
- **Card format** (`docs/card_template.md`, `app/kb/schema.py`): Markdown with YAML front matter
  (`id`, `name`, `city`, `activities`, `profiles`, `latitude`, `longitude`, `preview` ≤ 160 characters,
  `leads_to` + `bridge`, `image` fields, `sources` list `{id: S1, title, url}`, `last_verified`). Body
  sections `## Faits`, `## Légendes`, `## Infos pratiques`, one bullet per fact. Cards are written in French.
- **Facts vs legends.** Legends are kept in their own section. The Vérifier agent uses this split: a
  "legend" verdict must be backed by a Légendes bullet, "true" / "false" by Faits or Infos pratiques
  (CLAUDE.md §3.6).
- **Sources.** Every bullet ends with source tags (`[S1, S4]`) that must belong to the card's `sources`;
  `python -m app.kb.loader` warns otherwise. Current state: 0 untagged bullets, 0 invalid tags
  (CLAUDE.md §3.3). Open item: one History fact still has a single source (CLAUDE.md §3.8).
- **The journey (`leads_to` chain).** Each card points to the next one; the last card of a city points to the
  first card of the next city. The chain is one path through all 42 cards, from medina-tanger to
  jardin-majorelle (checked by `tests/test_api.py`, CLAUDE.md §3.3). The `bridge` sentence tells the story link.
- **Chunking** (`rag/chunker.py`): one chunk per bullet, text = "{name} ({city}) — {section} : {bullet}";
  source tags are kept as metadata; placeholder bullets starting with "(" are skipped.

## 3. Retrieval

- **Dense:** FastEmbed `intfloat/multilingual-e5-large` (ONNX, 1024 dimensions, `query:` / `passage:`
  prefixes) (CLAUDE.md §2.1).
- **Sparse:** `Qdrant/bm25` (CLAUDE.md §2.1).
- **Fusion:** Reciprocal Rank Fusion in Qdrant. **Variant (e)** in production: BM25 weight 1.0 for
  French questions and when the language is unknown, 0.5 for other languages (`NON_FR_BM25_WEIGHT`,
  `rag/retriever.py`). Reason: the BM25 stemmer is English and the cards are French, so an English or Spanish
  question shares almost no BM25 tokens with its chunk (CLAUDE.md §3.4). Zero extra API calls.
- **City filter:** the routed city filters the search.
- **Main card (rule V1):** the card of the #1 hit (`Raconter._main_card`, ead4ef9). Adopted 2026-11-24 after a
  pre-registered re-test on the Chefchaouen questions (CLAUDE.md §3.4). A guard re-checks V1 against the old
  majority vote after each new city (`scripts/eval_main_card.py`).
- No reranker (CLAUDE.md §2.1).

## 4. Agents

Common rule: the model decides as little as possible; code checks every id and builds what it can. A
model failure (`LLMError`) gives a fixed "unavailable" message and the fallback `agent_error`.

| Agent | Model | What the MODEL decides | What the CODE decides | Refusals |
|---|---|---|---|---|
| Coordinator | 20b, temp 0, strict json_schema | phase, city, activity, language, confidence | confidence < 0.6 → Raconter; MVP redirect; city override by card names | — |
| Raconter | 120b, temp 0.5 | the story text (6 parts: hook, setting, character or legend, sensory detail, practical info, call to visit), from the whole main card | retrieval, main card (V1), context, citation checks | NO_ANSWER when the card does not answer |
| Filtrer | 20b, temp 0 | which cards of the city match (enum of the city's card ids), a reason, tags | candidates = the city's cards; ids, duplicates, tags; intro + list; S1..Sn | R1 no city, R2 city without cards (no API call), R3 nothing matches |
| Vérifier (v2) | 20b, temp 0 | verdict (true / false / legend / debated / not_in_sources) + evidence (enum of the main card's bullet ids) | `check_verdict`: wrong section → not_in_sources; the answer = fixed sentence + bullets quoted word for word; no model text | not_in_sources |
| Planifier | 20b, temp 0 | duration, profile, multi_city, stops (enum of the city's card ids) | profile filter, max stops per duration, `leads_to` order, day split, text = card text quoted | P1 no city, P2 no cards, P3 no valid stop, no_profile, multi_city |
| Comparer | 20b, temp 0 | cards (enum of all 42 ids), aspect, profile, cities_only | C3 / C1 / C2, label rule, bullets quoted word for word, "no <aspect>" sentence, profile sentence from the front matter, no verdict | C1 fewer than 2 known places, C2 more than 2, C3 cities |
| Hors sujet | none | — | fixed message | — |

Sources: CLAUDE.md §2, §3.5-§3.9; `docs/comparer_design.md`. Décomposer is **cut** (reviewer decision
2026-12-02, future work; its phase goes to Planifier).

**Continue the journey** (db0cf48): after an answered Raconter story, the workflow adds the main card's
`bridge` (word for word) and the next card (`leads_to`). It is added outside `Raconter.run`, so the story text
and the faithfulness eval are unchanged. The chat button prefills the next question; it never sends it.

## 5. Evaluation method

- **Questions written before code.** Eval questions are written by a reviewer before the code they test and
  committed first (e.g. Planifier b73e080, Comparer 40c0876, Vérifier v2 questions before any v2 code).
  Retrieval questions for a new card are written before any run (CLAUDE.md §3.2).
- **Rules fixed before runs.** Each pass rule is written in the eval script's docstring before the first scored
  run; no prompt or code tuning after a result. One prompt revision was allowed for Filtrer (f2) and for
  Vérifier (v2), each measured on new or full questions (CLAUDE.md §3.5, §3.6).
- **Routing scored separately.** A question routed to the wrong agent is a routing miss: reported, not scored
  for the agent.
- **INCOMPLETE / INCONCLUSIVE.** A run with an HTTP 429 (quota) is INCOMPLETE and completed with
  `--rerun-quota`; a run with too few scored questions is INCONCLUSIVE, never a pass.
- **Latency** < 5 s is judged on questions without a retry wait.
- **Hand checks.** For every agent that produces text, a person checks that every claim is supported by the card
  (`*_handcheck.md` files).
- **Two runs** at temperature 0, because the same question can change verdict between runs (w10, CLAUDE.md §3.6).
- **Offline tests** use fake model outputs and no API (they test the code, not the model). Since session 3 they
  run behind a dead proxy (`HTTPS_PROXY=http://127.0.0.1:9`), so an accidental API call fails locally (CLAUDE.md §3.9).
- **Reproducibility.** Saved runs record the SHA of the question file and of every prompt; prompt and question
  files are kept with LF line endings (`.gitattributes`) so the SHA is the same on every machine.

## 6. Results

Status exactly as in CLAUDE.md §3.3 and the agent sections; "—" = CLAUDE.md gives no status. Spec targets
(CLAUDE.md §2) are shown next to the number so the reader can compare.

### 6.1 Retrieval and routing

| What | Result | Status | Source |
|---|---|---|---|
| Retrieval, variant e + V1, 135 questions | hit@1 81% (80.7%, recomputed from the file), hit@5 100%, MRR 0.90, main card 97% (131/135); main card EN 98%, ES 97%, FR 96% | baseline before the legends batch; `e_legends` (559 chunks) has the same totals, 0 main cards lost | `retrieval_runs/e_fes_kbfix.json`, `e_legends.json`, CLAUDE.md §3.3 |
| Variant experiment a → e, 51 questions | hit@1 73% → 80% (EN 70 → 80, ES 43 → 71, FR 83 unchanged), hit@5 100%, 0 losses; dense-only (d) rejected | variant e adopted | `retrieval_runs/a.json`, `d.json`, `e.json`, CLAUDE.md §3.3 |
| Main-card guard (after Fès) | V1 131 vs majority 123 | keep V1 | CLAUDE.md §3.4 |
| Routing, 100 questions, 2 runs | phase accuracy 94.8% (91/96) and 93.8% (90/96), mean 94.3%: the 4 questions tagged `ambiguous` are excluded from accuracy by `eval_routing.py`; language 100% | — (spec target ≥ 85%) | `routing_runs/r1_a.json`, `r1_b.json`, CLAUDE.md §3.3 |
| query_fr in the coordinator (rejected) | 92.2% (r2), 89.6% (r3) | reverted | `routing_runs/r2_*.json`, `r3_*.json`, CLAUDE.md §3.4 |
| Label agreement, 20 questions, LLM annotator | 95%, Cohen's kappa 0.94 | — | `agreement_*.json`, CLAUDE.md §3.3 |

### 6.2 Agents

| Agent | Result | Status | Source |
|---|---|---|---|
| Raconter faithfulness (judge v3, temp 0.5) | factual ~87%, embellishment ~25% | — (spec target ≥ 90% factual accuracy) | CLAUDE.md §3.3 (run file: see `data/eval/runs/`) |
| Raconter refusal test | 9/9 | — | CLAUDE.md §3.3 (no saved file) |
| Filtrer f1 (f01-f10, 2 runs) | 8/10 both runs (fails f02, f08), max 2.25 s | **not passed** (rule 10/10) | `filter_runs/f1_a.json`, `f1_b.json` |
| Filtrer f2 (15 q) | f2_a 11/14 scored (fails f02, f04, f12; f14 routing miss); f2_b incomplete (daily limit) | **not passed**, prompt reverted to f1 | `filter_runs/f2_a.json`, CLAUDE.md §3.5 |
| Vérifier v1 (18 q) | v1_a 15/16 scored, 2 unsupported claims, max 12.46 s | **FAIL**; v1_b skipped | `verifier_runs/v1_a.json`, `v1_a_notes.md` |
| Vérifier v2 (13 new q) | v2_a 10/13 (FAIL), v2_b 11/13; 0 SEVERE | **not passed** (v2 kept, no v3) | `verifier_runs/v2_a.json`, `v2_b.json`, handchecks |
| Planifier (12 q, 2 runs) | 11/11 scored each (p09 routing miss), max 2.20 s, hand check ok | **PASSED** | `planifier_runs/p1_a.json`, `p1_b.json`, handchecks |
| Comparer (12 q, 2 runs, 2026-12-02) | c1_a 11/11 scored, max 3.90 s; c1_b 11/11 scored, max 4.23 s; c04 routing miss in both (phase raconter); no quota row, no retry; hand checks c1_a / c1_b: 0 unsupported claims (a0e80aa) | **PASSED** | `comparer_runs/c1_a.json`, `c1_b.json`, `*_handcheck.md` |
| Conversation memory (12 two-turn conversations, 2 runs, 2026-12-02) | m1_a 7/7 scored, 0 SEVERE, turn-2 routing misses m02, m03, m07, m11, m12, slow turn m09.t1 24.63 s (no retry); m1_b 8/8 scored, 0 SEVERE, misses m02, m03, m07, m11, slow turns m01.t2 23.14 s and m02.t1 11.19 s (no retry) | **not passed: INCONCLUSIVE in both runs** (7 and 8 scored, rule needs 11); reviewer decision 2026-12-02: no rerun, INCONCLUSIVE accepted as the documented result (rule not changed after the results); hand checks pending | `memory_runs/m1_a.json`, `m1_b.json`, `*_handcheck.md` |
| Décomposer | — | **cut** (2026-12-02, future work) | — |

### 6.3 System

| What | Result | Status | Source |
|---|---|---|---|
| Latency, 172 log records (2026-11-22 → 12-01) | median 2.21 s; 15 ≥ 5 s, 12 of them 429 retry waits | — (spec target < 5 s) | CLAUDE.md §3.3 (`scripts/latency_report.py`) |
| Latency since 2026-11-30 (64 records) | p95 3.26 s, 1 ≥ 5 s (verifier, 12.46 s) | — | CLAUDE.md §3.3 |
| API offline tests, session 9 | 89/89 (2026-12-03: + photo only with credit + license + source, free licenses only, 3 path-traversal forms, /chat photo only after a Raconter story, schema rejects an incomplete image) | — | `tests/test_api.py` |
| UI photo checks (headless Edge, 2026-12-03) | welcome 6 city photos + 6 credits (fr, ar, 375 px); story header photo with credit + Commons link (fr, ar, 375), kept after reload; legends 12/13 thumbnails; map 40 photo markers, popup with credit + link; no horizontal scroll; 0 console errors | before the hand check | session 9 report |
| Photos after the hand check (2026-12-03) | 34/42 with photo (6 removed: kasbah-tanger, pont-de-dieu, azemmour, kasbah-chefchaouen, grande-mosquee-chefchaouen, jardin-essais-botaniques); loader 0 errors, 559 chunks; API 89/89; headless: 34 map photo markers, legends 11/13 thumbnails, the 6 cards shown like ras-el-maa (circle marker, no photo), no broken image, 0 console errors | hand check by Zineb | 5137c1b |
| Photos, second review (2026-12-03) | kasbah-tanger: new photo chosen by hand among 3 candidates (David Jones, CC BY 2.0); tombeaux-pheniciens: 3 candidates, none chosen → **35/42 with photo**; loader 0 errors, 559 chunks; API 93/93 | hand choice by Zineb | e9fb56d |
| API offline tests | 78/78 (2026-12-03, session 8: + tab bar, sessionStorage rule, history, emblem / city cards / arch); session 7: 76/76 | — | `tests/test_api.py` |
| UI checks session 8 (headless Edge, 2026-12-03) | tab bar 3 pages × fr/ar × 375/1440 + Back (direct and after navigation); chat kept across map and Back, reload, New conversation = new id, tampered storage ignored, 0 localStorage / cookie; history: 2 conversations, switch reuses the first id for the next /chat, delete; phone drawer full height, focus on ✕, Escape returns focus; 4 pages fr/ar 375/1440 no horizontal scroll; 0 console errors | not yet checked by hand in a real browser or with a live Groq answer | session 8 report |
| UI checks (headless Edge, 2026-12-03) | replay with reduced motion forced on (click animates), legends section/popup/layer, legends page, 4 pages × fr/ar × 375/1440 px: no horizontal scroll, keyboard focus ring on every Tab stop, 0 console errors | not yet checked by hand in a real browser or with a live Groq answer | session 7 report |
| Memory offline tests | workflow 15/15 cases, `eval_memory --offline` 45/45, session store 12/12 (fake model outputs: test the code, not the model) | — | `app/graph/workflow.py --offline`, `scripts/eval_memory.py --offline`, `app/memory/session_store.py` |
| Layout (headless Edge, 2026-12-02) | chat (fr, ar) and map (overview fr, Rabat-Salé ar) at 375 and 1440 px: no horizontal scroll, 43 map layers (39 circles + 3 photo markers + journey line), photo markers 40×40 | not yet checked by hand; the journey animation itself could not be observed headless | session 5 report |
| Factual accuracy on 100 questions (spec ≥ 90%) | — | **not measured** (`eval_factual.py` not written) | CLAUDE.md §4 Phase 7 |
| Story rating (spec ≥ 4/5) | — | **not measured** (rating collected since session 2; no user test yet) | — |
| Testers who want to visit (spec ≥ 70%) | — | **not measured** | — |

## 7. Security and privacy

- **API key** only in `.env` (gitignored), never logged or printed (CLAUDE.md §1.4).
- **Photos:** only our own files under `/images/` are shown (the page checks the path); the Commons contact used by
  the fetch script's User-Agent is given in an environment variable, never stored in the repo.
- **No raw API error saved.** `safe_error()` keeps only a short form ("HTTP 429 (daily limit)"); eval saves
  containing "org_" are refused. Old log lines with raw bodies were redacted on 2026-12-01 (CLAUDE.md §4 Phase 6).
- **What is stored.** `routing.jsonl` / `routing.db` store the question text and the routing (local,
  gitignored, never the answer text). `feedback.db` stores a random question id, agent, city, rating and
  optional comment: no question text, no IP (app/db/feedback.py).
- **Gitignored:** `.env`, `venv/`, `data/index/`, `data/models/`, `data/logs/` (CLAUDE.md §1.4).
- **Web page:** every text from the API is inserted with `textContent` (no HTML injection); only http(s) links
  are clickable; Leaflet is pinned with an SRI hash; CORS allows only localhost; errors return a generic message.
- **No surprise API calls:** map and journey links PREFILL a question, they never send it.
- **Conversation memory:** the page keeps the session id and this tab's conversations in **sessionStorage** (reviewer
  decision 2026-12-03, 9a0f713): data only (question text and the API's answer fields), never HTML, checked when read
  back, at most 20 conversations, deleted when the tab closes; no localStorage, no cookie. The server keeps city /
  card / agent / language in process memory (30 min); the routing log keeps a 12-character hash of
  the id, never the id; `feedback.db` stores nothing about the session.
- **Photos:** 35 cards, Wikimedia Commons, free licenses only, each checked by hand; the credit, license and Commons
  link are always shown with the photo (§2).
- **Prompt injection:** the coordinator and the selection agents have an anti-injection rule; Raconter does not
  (limitation, §8). Agents with an enum output cannot return an invented place id.
- **No authentication:** the API is meant to run on the student's machine for the demo.

## 8. Known limitations

From CLAUDE.md §3.4-§3.9:
- Cross-lingual BM25 (English stemmer, French cards); Darija in Latin letters untested on retrieval.
- The faithfulness eval does not use variant (e), so its non-French numbers differ from production.
- Main card V1: 4/114 wrong (q15, q42 accepted losses; q33, q38 wrong under both rules).
- City fix: two accepted alias collisions ("tour hassan" in koutoubia, "jemaa el fna" in
  grande-mosquee-chefchaouen).
- The confidence fallback never fired in 200 routings (minimum confidence 0.8): misroutes happen at high confidence.
- Raconter has no injection rule and embellishes about 25% of sentences.
- Filtrer can claim a famous place's property without a bullet (f02).
- Vérifier v2: the "debated" range rule is not applied (w04); w10 unstable at temperature 0.
- Groq free tier: 200,000 tokens per day for gpt-oss-20b; evals must run first in the day.
- Two cards hold statuses to re-check before the demo (citerne-portugaise, Salé Grande Mosquée).
- 9 cards' coordinates were never checked on a map (CLAUDE.md §4 Phase 6).
- The map needs internet (CDN + tiles).
- Décomposer cut (future work).
- Conversation memory: the coordinator classifies place-less follow-ups ("What are the opening hours?",
  "¿Y cuánto cuesta?") as hors_sujet or decomposer, and the design never inherits into hors_sujet, so these
  follow-ups get no memory (m1_a / m1_b routing misses). After a low-confidence fallback (hors_sujet, 0.4 →
  Raconter) the story is about an unrelated card. Only one turn is remembered; "the other one" is not resolved.
  Finding: the coordinator classifies the follow-up turn alone, without the previous turn (turn-2 routing misses
  m02, m03, m07, m11 in both runs, m12 too in m1_a). Future work (memory v2): give the coordinator the previous
  turn's context, measured on new questions.
- city_lookup does not match English names that differ from the French card name ("Ben Youssef madrasa" vs
  "Médersa Ben Youssef"); m09 passed only because the coordinator gave the city itself.
- Single slow turns without a retry (11-25 s) appeared in the memory runs; cause not diagnosed.

## 9. Install and run

Windows, Python 3.12. From `genaitext`:

```powershell
python -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.lock.txt
```

Use the **lock file**, not `requirements.txt`. `requirements.txt` lists the direct dependencies without versions;
on 2026-12-02 a fresh install from it pulled grpcio 1.86.0 (a dependency of qdrant-client), whose `cygrpc` DLL
is blocked by Windows Application Control on the development machine, so the retriever (and `/chat`) could not
start. `requirements.lock.txt` (reviewer decision 2026-12-02) pins the 46 packages of the working project venv
(`pip freeze`, filtered to the dependency closure of `requirements.txt`), including grpcio 1.85.1. Proof: a new
venv outside the repo, installed from the lock in 23 s, passed every offline suite listed below (comparer 46/46,
planifier 29/29, eval_memory 45/45, API 61/61, …). Whether the block depends on the version or on the folder is not
proven.

Create `genaitext\.env` with `GROQ_API_KEY=...` (never commit it). Then, from `genaitext\backend`:

```powershell
python -m app.kb.loader              # check the cards (0 errors expected)
python -m scripts.build_index        # build data/index (Qdrant local)
python -m uvicorn app.api.main:app --port 8000
```

Open http://localhost:8000/ (chat) or http://localhost:8000/map.html (map). Only one process may open
`data/index/` at a time. Offline tests (no API): `python -m tests.test_api`,
`python -m app.graph.workflow --offline`, `python -m app.agents.comparer --offline`,
`python -m app.memory.session_store`, `python -m scripts.eval_memory --offline`
(offline tests behind the dead proxy: `$env:HTTPS_PROXY = "http://127.0.0.1:9"` first).
Full offline list run for the clean-install proof: `app.kb.loader`, `app.agents.city_lookup`,
`app.memory.session_store`, `app.graph.workflow --offline`, `app.agents.comparer --offline`,
`app.agents.planifier --offline`, `app.agents.verifier --offline`, `scripts.eval_comparer --offline`,
`scripts.eval_planifier --offline`, `scripts.eval_memory --offline`, `tests.test_api` (all pass, 2026-12-02).
Not run from the clean venv: `build_index` (it rewrites `data/index/`) and the workflow with Groq.
