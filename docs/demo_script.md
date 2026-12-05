# GenAItext: 10-minute demo script

Every question below either worked in a committed run (the run file is named) or is not an eval question.
"Worked" means scored OK by the eval script in BOTH runs; the hand-check status is given too. No question was
written for this page: they are copied from the run files.

## Before the demo (checklist)

1. **Close every Python process** (Qdrant local mode allows ONE process on `data/index/`):
   in PowerShell `Get-Process python -ErrorAction SilentlyContinue` → close the evals / old servers
   (or `Stop-Process -Name python` if you are sure none is needed).
2. **New PowerShell window** with NO dead proxy (`$env:HTTPS_PROXY` must be empty; the offline tests set it to
   `http://127.0.0.1:9`, which blocks Groq).
3. **Internet:** Groq (answers), unpkg.com (Leaflet) and tile.openstreetmap.org (map tiles) must be reachable.
   Open https://tile.openstreetmap.org/ once in the browser to check.
4. **Quota check** (one small call, run from `genaitext\backend`):
   ```powershell
   ..\venv\Scripts\activate
   python -m scripts.test_groq
   ```
   It must print a short answer and a `usage` line. An HTTP 429 means the daily limit is reached → use the
   "If Groq is down" plan below. Do not run any eval on demo day before the demo (200,000 tokens/day for 20b).
5. **Start the server** (from `genaitext\backend`):
   ```powershell
   python -m uvicorn app.api.main:app --port 8000
   ```
   Open http://localhost:8000/ (chat) and, in a second tab, http://localhost:8000/map.html (map).
6. Browser zoom 100-125 %, window wide (≥ 1280 px). Have `docs/results.md` open in a third tab.

## The demo (about 10 minutes)

| Time | Step | What to type / click | What to point out | Where it worked |
|---|---|---|---|---|
| 0:00-0:30 | Intro | — | "A guide for tourists: stories, checks, plans and comparisons, answered only from 42 cards, with sources." | — |
| 0:30-2:00 | 1. Story (Raconter, FR) | `Raconte-moi l'histoire du Chellah.` | 6-part story, source tags `[S1]…` and the source list; the bridge sentence and the **"Continuer le voyage →"** button: it PREFILLS "Raconte-moi Médina de Rabat" and never sends it (no surprise token use). Do not send it (saves 120b tokens). | `memory_runs/m1_a.json` and `m1_b.json`, m01 turn 1 (answered, card chellah, 3.58 s / 4.92 s). Story text not hand-checked yet (m1 hand checks pending). |
| 2:00-3:00 | 2. Check a legend (Vérifier, ES) | `¿Es verdad que Hércules se alojó en las grutas de Tánger antes de recoger las manzanas de oro de las Hespérides?` | Verdict "legend"; the answer is a FIXED sentence + the card's bullet quoted word for word (French): the model chooses only the verdict and the bullet id. Also shows Spanish. | `verifier_runs/v2_a.json`, `v2_b.json`, w08 (OK both, 2.28 s / 2.39 s); hand check "supported" (`v2_a_handcheck.md`). |
| 3:00-4:00 | 3. One day in a city (Planifier, FR) | `Que faire en une journée à Fès ?` | 5 stops in the order of the journey (`leads_to`), practical bullets quoted; the model picks ids from a closed list, the code orders and splits the day. | `planifier_runs/p1_a.json`, `p1_b.json`, p01 (OK both, 1.49 s / 1.55 s); hand check ok (`p1_a_handcheck.md`). |
| 4:00-5:00 | 4. Two places (Comparer, FR) | `Médersa Bou Inania ou médersa Ben Youssef : laquelle visiter ?` | Two cities' cards side by side, word for word, "À vous de choisir": no verdict invented. | `comparer_runs/c1_a.json`, `c1_b.json`, c01 (OK both, 1.59 s / 1.44 s); hand check ok (`c1_a_handcheck.md`). |
| 5:00-6:00 | 5. Memory follow-up (EN) | Click **"Nouvelle conversation"**, then `Tell me the story of the Koutoubia.` then `Is that legend about the golden balls true?` | Turn 2 names no place: the code inherits the Koutoubia from the previous turn (no extra model call) and Vérifier answers "legend". | `memory_runs/m1_a.json`, `m1_b.json`, m05 (OK both; t1 2.93 s / 3.47 s, t2 2.36 s / 1.94 s). Hand check pending. |
| 6:00-6:30 | 6. Off-topic | `Quel temps fera-t-il demain à Paris ?` | Fixed off-topic message, no agent runs (0.59 s / 0.88 s). | `memory_runs/m1_a.json`, `m1_b.json`, m10 turn 2 (hors_sujet both runs). |
| 6:30-8:30 | 7. Map | Map tab: wait for the journey line (≈ 7 s, city by city); click **"Revoir le voyage"**; open http://localhost:8000/map.html?city=fes (city page, cards in journey order); go back, zoom on Rabat-Salé, click the **Chellah** photo marker | Journey Tangier → Marrakech drawn from `leads_to`; the city page; the photo popup with its credit and license (Wikimedia Commons, CC BY-SA 3.0); "Poser une question" PREFILLS the chat. No API call on the map. | No API (map polish 95d08d7; layout checked headless). |
| 8:30-9:30 | 8. Rating | Back to the chat, under an answer: click 4 or 5 stars, type a short comment, send | "Merci" message; stored with agent + city only, no question text, no IP (`feedback.db`). | API offline tests 61/61 (no API call). |
| 9:30-10:00 | Close | `docs/results.md` | Two agents passed (Planifier, Comparer); what did not pass and why (rules fixed before the runs). | — |

**Risks to know before you start**
- The Chellah story took 4.92 s in m1_b, close to 5 s; single slow turns (11-25 s) without a retry happened in
  the memory runs (not diagnosed). If a turn hangs, say so and wait; do not resend (one question at a time).
- Avoid place-less follow-ups such as "What are the opening hours?" or "¿Y cuánto cuesta?": the coordinator
  sends them to hors_sujet (m02, m11). Step 5 uses a follow-up that worked in both runs.
- Do not ask "Raconte-moi la cité portugaise d'El Jadida": in m10 the main card was citerne-portugaise.
- The journey animation itself was never observed headless: check it by hand on Thursday.

## If Groq is down (429, network, quota)

The map and the rating still work (no API). For the answers, open the committed hand-check files in VS Code and
show the saved answer of each step (same question, real answer from a real run):
- step 2 → `data/eval/verifier_runs/v2_a_handcheck.md`, section **w08**;
- step 3 → `data/eval/planifier_runs/p1_a_handcheck.md`, section **p01**;
- step 4 → `data/eval/comparer_runs/c1_a_handcheck.md`, section **c01**;
- steps 1, 5, 6 → `data/eval/memory_runs/m1_a_handcheck.md`, sections **m01**, **m05**, **m10** for the turn-2 answers;
  the turn-1 texts (the Chellah and Koutoubia stories) are only in `m1_a.json`, rows m01 / m05, field `t1.text`.
Say clearly: "these are saved answers from the evaluation run of 2026-12-01/02, not live".

## 10 likely jury questions (where the answer is)

| # | Question | Answer in `docs/technical.md` |
|---|---|---|
| 1 | How do you stop the model from inventing facts? | §4 (model decides vs code decides; enums, quoted bullets), §7 (answers only from the KB) |
| 2 | Why a plain Python router and not LangGraph? | §1 (Orchestration: `ormsgpack` blocked by Application Control) |
| 3 | What is C2PCT and how is a question routed? | §1 (Choosing the agent), §4 (Coordinator row); `docs/routing_spec.md` |
| 4 | Why hybrid retrieval, and why BM25 weight 0.5 for non-French questions? | §3 (Fusion, variant e), §8 (cross-lingual BM25) |
| 5 | How do you know your results are not tuned on the test set? | §5 (questions written before code, rules fixed before runs, one revision only) |
| 6 | What is the "main card" and why V1? | §3 (Main card rule V1 and the guard) |
| 7 | Why did Filtrer and Vérifier not pass, and what did you learn? | §6.2 (rows Filtrer, Vérifier), §8 |
| 8 | How does the conversation memory work, and why is its eval inconclusive? | §1 (Conversation memory v1), §6.2 (memory row), §8 (finding + v2) |
| 9 | Is the user's data safe? What do you store? | §7 (Security and privacy) |
| 10 | Does it answer fast enough (< 5 s)? Which spec targets are not measured? | §6.3 (latency, not measured rows); `docs/results.md` rows 18-23 |
