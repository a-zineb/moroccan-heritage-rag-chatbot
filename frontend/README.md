# GenAItext frontend (minimal, Phase 6)

A plain chat page: `index.html` + `app.js` + `style.css`. No framework, no build step.
(The full React + Vite + Leaflet frontend from the plan is still to do; this page is for testing the API.)

## Run it

1. Start the API, **from `genaitext\backend`**, with the venv active:

   ```powershell
   python -m uvicorn app.api.main:app --port 8000
   ```

   The first question takes a few seconds longer: the workflow loads the embedding model and the
   Qdrant index on first use. Only one process may open `data/index/` (Qdrant local mode), so stop
   any other script that uses the index first.

2. Open **http://localhost:8000/** in the browser. The API serves this page itself.

Opening `index.html` by double-click (a `file://` page) does **not** work: the browser sends
`Origin: null`, and the API only accepts pages from `localhost`. If you want to serve the page from
another port (e.g. while editing it), run `python -m http.server 5173` from `genaitext\frontend` and
open http://localhost:5173/ — CORS allows any `localhost` port.

## What the page does

- Sends `POST /chat` with `{"question": ..., "language": ...}` to `http://localhost:8000`.
- Shows the answer, the agent that answered (raconter, filtrer, verifier, planifier, hors_sujet) and
  the city, and lists the sources as links (`[S1] title`), opened in a new tab.
- Language selector fr / en / es / ar: changes the interface labels; Arabic turns the page
  right-to-left. The question's own language is detected by the coordinator; the selected language
  is used only if the coordinator fails.
- Every text from the API is inserted with `textContent` (never `innerHTML`), and only `http(s)`
  links are clickable.

## Check that the API runs (without the browser)

```powershell
Invoke-RestMethod http://localhost:8000/health
```

Offline API tests (fake workflow, no Groq call): from `genaitext\backend`, `python -m tests.test_api`.
