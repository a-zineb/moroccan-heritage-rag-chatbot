# GenAItext frontend (minimal, Phase 6)

A plain chat page: `index.html` + `app.js` + `style.css`. No framework, no build step.
Decision (reviewer, 2026-12-01): we keep this plain page, no React, no npm, no build step;
libraries only from a CDN with a pinned version and an SRI hash.

## Run it

1. Start the API, **from `genaitext\backend`**, with the venv active:

   ```powershell
   python -m uvicorn app.api.main:app --port 8000
   ```

   The first question takes a few seconds longer: the workflow loads the embedding model and the
   Qdrant index on first use. Only one process may open `data/index/` (Qdrant local mode), so stop
   any other script that uses the index first.

2. Open **http://localhost:8000/** in the browser. The API serves this page itself.

The pages call the API with **relative URLs** (`/chat`, `/feedback`, `/cards`: same origin), so they work
on whatever port uvicorn uses (e.g. `--port 8001` → http://localhost:8001/), but **only when the API
serves them**: opening `index.html` by double-click (`file://`) or from another server (e.g.
`python -m http.server`) sends the requests to the wrong place. Edit the files and reload: the API
serves them from disk, no restart needed.

## What the page does

- Sends `POST /chat` with `{"question": ..., "language": ...}` to the same server (relative URL).
- Shows the answer, the agent that answered (raconter, filtrer, verifier, planifier, hors_sujet) and
  the city, and lists the sources as links (`[S1] title`), opened in a new tab.
- Language selector fr / en / es / ar: changes the interface labels; Arabic turns the page
  right-to-left. The question's own language is detected by the coordinator; the selected language
  is used only if the coordinator fails.
- Every text from the API is inserted with `textContent` (never `innerHTML`), and only `http(s)`
  links are clickable.

## Rating (POST /feedback)

Under each answer: 1-5 stars, an optional comment, a "send" button, then a "thanks" line. The page
sends `{"question_id", "rating", "comment"}`; `question_id` comes from the `/chat` answer. Ratings are
stored in `data/logs/feedback.db` (ignored by git). Mean rating per agent, from `genaitextackend`:
`python -m app.db.feedback`.

## Map page (`map.html`)

- http://localhost:8000/map.html: the 42 monuments (one colour per city, a layer control to show/hide
  a city) and the journey line Tangier → Marrakech, drawn by following `leads_to`.
- http://localhost:8000/map.html?city=fes: city page, zoomed on the city, cards listed in `leads_to` order
  (city ids: tangier, chefchaouen, fes, rabat-sale, el-jadida, marrakech). `&lang=en|es|ar` sets the language.
- A popup shows the name + the French preview + an "Ask about it" link: it opens the chat page with
  the question **prefilled, not sent** (`index.html?q=...`).
- Leaflet 1.9.4 from unpkg with an SRI hash; tiles from OpenStreetMap (attribution bottom right).
  The map needs internet access (CDN + tiles); the API data (`GET /cards`) is local.

## Check that the API runs (without the browser)

```powershell
Invoke-RestMethod http://localhost:8000/health
```

Offline API tests (fake workflow, no Groq call): from `genaitext\backend`, `python -m tests.test_api`.
