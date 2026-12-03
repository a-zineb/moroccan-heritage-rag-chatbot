"""GenAItext HTTP API (Phase 6): the workflow behind two routes, plus the static frontend.

    POST /chat   {"question": "...", "language": "fr"|"en"|"es"|"ar" (optional),
                  "session_id": 32 hex chars (optional, conversation memory)}
                 -> {"answer", "agent", "city", "sources": [{"id", "title", "url"}], "question_id",
                     "next": {"id", "name", "bridge"} | null, "legends": [Legend], "photo": Photo | null}
    POST /feedback {"question_id": "...", "rating": 1-5, "comment": "..." (optional, <= 1000 chars)}
                 -> {"status": "ok"} | 404 if question_id was never issued by /chat
    GET  /cards  -> [{"id", "name", "city", "lat", "lon", "preview", "leads_to",
                      "image", "image_credit", "image_license", "image_source", "legends": [Legend]}] for every card
    Legend = {"text": the card's Légendes bullet word for word (French, tags removed),
              "sources": [{"id", "title", "url"}]} (app/kb/legends.py)
    Photo = {"url", "alt" (card name), "credit", "license", "source" (Commons file page)}: the main card's photo
            after an answered Raconter story, else null. Image policy (2026-12-03): Wikimedia Commons, free
            licenses only (CC0, PD, CC BY, CC BY-SA), a photo is served only WITH its credit, license and source.
    GET  /images/<city>/<file> -> the licensed photos of data/images
    GET  /health -> {"status": "ok", "workflow_loaded": bool}
    GET  /       -> frontend/index.html (same origin as the API, so the page needs no CORS)

Design choices (to defend):
- create_app(workflow) builds the app around ANY object with .run(question, default_language): the
  real Workflow in production, a fake one in tests (tests/test_api.py: no Groq call, no index).
- The real Workflow is loaded on the first /chat call (it loads the embedding model and opens the
  Qdrant index), so /health answers immediately and tests never load it.
- /chat is a plain `def`: FastAPI runs it in a worker thread, so a slow LLM call does not block the
  server. A lock lets only ONE question run at a time, because Qdrant local mode allows one client.
- "language" is the UI language. The coordinator detects the question's language itself; the UI
  language is only used when the coordinator fails (Workflow.run default_language).
- CORS: only http://localhost:* and http://127.0.0.1:* (a dev frontend on another port). No auth: the
  API is meant to run on the student's own machine for the demo.
- Feedback: every /chat answer gets a random question_id (uuid4), recorded in data/logs/feedback.db
  with the agent and city only (no question text, no IP). /feedback stores the rating for that id
  (app/db/feedback.py). If recording the id fails, the user still gets the answer (rating then 404s).
- next ("continue the journey"): after an answered Raconter story, the workflow gives the main card's
  bridge (the guide's sentence, word for word) and its leads_to card; null otherwise and after the last
  card. The page shows the bridge and a button that PREFILLS the next question (never sends it).
- /cards reads the card files (front matter only is sent; no Groq, no index), once, then keeps them in
  memory. The map draws the journey by following leads_to, so the order of the list does not matter.
- Conversation memory v1 (docs/memory_design.md): the page sends a random session_id (uuid4 hex, kept in a
  JS variable only). The Workflow keeps, per session, the last answered turn's city / card / agent / language
  in process memory (30 min, 1000 sessions, lost on restart). The id is never stored in a file: the routing
  log keeps a hash, feedback.db nothing. Without a session_id nothing is remembered.
- Legends (2026-12-02): CARD TEXT ONLY, never model text. /cards gives every card's Légendes bullets (map,
  legends page); /chat gives the main card's legends only after an ANSWERED Raconter story (empty otherwise),
  so the page can show "the legend of this place" next to the story, labelled as a tradition, not a fact.
- Errors: an unexpected exception returns a generic 500 message; the raw error (which could contain a
  Groq body) is never sent to the browser, only its type is printed in the server console.

Run from genaitext\\backend:
    python -m uvicorn app.api.main:app --port 8000
then open http://localhost:8000/
"""
import threading
import uuid
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.db.feedback import DEFAULT_DB, FeedbackStore

FRONTEND = Path(__file__).resolve().parents[3] / "frontend"
IMAGES = Path(__file__).resolve().parents[3] / "data" / "images"
LOCALHOST_ORIGINS = r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    language: Literal["fr", "en", "es", "ar"] | None = None
    # memory: a uuid4 hex made by the page; anything else is a 422 (same pattern as question_id)
    session_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")


class Source(BaseModel):
    id: str
    title: str
    url: str


class NextStep(BaseModel):
    id: str
    name: str
    bridge: str       # French, the card's own sentence


class Legend(BaseModel):
    text: str             # French, the card's Légendes bullet word for word (source tags removed)
    sources: list[Source]


class Photo(BaseModel):
    url: str              # /images/<city>/<card-id>.jpg
    alt: str              # the card's name
    credit: str           # "Author, via Wikimedia Commons"
    license: str          # short name + link
    source: str           # the Commons file page


class ChatResponse(BaseModel):
    answer: str
    agent: str
    city: str | None
    sources: list[Source]
    question_id: str
    next: NextStep | None = None
    legends: list[Legend] = []   # the main card's legends after an answered Raconter story, else []
    photo: Photo | None = None   # the main card's photo after an answered Raconter story, else null


class CardOut(BaseModel):
    id: str
    name: str
    city: str
    lat: float
    lon: float
    preview: str          # French, as written in the card
    leads_to: str | None  # next card id on the journey (None for the last card)
    # photo: only when the card names an image AND its credit, license and source AND the file exists
    image: str | None = None           # URL path, e.g. /images/rabat-sale/chellah.jpg
    image_credit: str | None = None    # author + source, shown with the photo (CC BY-SA attribution)
    image_license: str | None = None
    image_source: str | None = None    # Wikimedia Commons file page of the photo
    legends: list[Legend] = []         # card text only (app/kb/legends.py); [] for a placeholder card


class FeedbackRequest(BaseModel):
    # pattern = a uuid4 hex as issued by /chat: anything else is a 422 before touching the database
    question_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)


def load_card_list() -> list[CardOut]:
    from app.kb.legends import card_legends
    from app.kb.loader import load_cards
    cards, errors = load_cards()
    if errors:                     # same rule as the loader: an invalid card is reported, not served
        print(f"[api] /cards: {len(errors)} card file(s) rejected by the loader")
    out = []
    for c in sorted(cards, key=lambda c: c.meta.id):
        m = c.meta
        photo = (m.image and m.image_credit and m.image_license and m.image_source
                 and "/" not in m.image and "\\" not in m.image
                 and (IMAGES / m.city / m.image).is_file())
        out.append(CardOut(id=m.id, name=m.name, city=m.city, lat=m.latitude, lon=m.longitude,
                           preview=m.preview, leads_to=m.leads_to,
                           image=f"/images/{m.city}/{m.image}" if photo else None,
                           image_credit=m.image_credit if photo else None,
                           image_license=m.image_license if photo else None,
                           image_source=str(m.image_source) if photo else None,
                           legends=[Legend(**lg) for lg in card_legends(c)]))
    return out


def create_app(workflow=None, serve_frontend: bool = True, feedback_db: Path = DEFAULT_DB) -> FastAPI:
    app = FastAPI(title="GenAItext", version="0.1")
    app.add_middleware(CORSMiddleware, allow_origin_regex=LOCALHOST_ORIGINS,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
    holder = {"workflow": workflow}
    lock = threading.Lock()
    store = FeedbackStore(feedback_db)

    def get_workflow():
        if holder["workflow"] is None:
            from app.graph.workflow import Workflow   # heavy: model + index, loaded on first use
            holder["workflow"] = Workflow()
        return holder["workflow"]

    card_cache: list[CardOut] = []

    @app.get("/cards", response_model=list[CardOut])
    def cards() -> list[CardOut]:
        if not card_cache:         # read the 42 files on the first call only
            card_cache.extend(load_card_list())
        return card_cache

    def story_legends(r: dict) -> list[Legend]:
        """The main card's legends, only after an ANSWERED Raconter story (the card the story is about)."""
        if r.get("agent") != "raconter" or not r.get("answered") or not r.get("card_id"):
            return []
        card = next((c for c in cards() if c.id == r["card_id"]), None)
        return list(card.legends) if card else []

    def story_photo(r: dict) -> Photo | None:
        """The main card's photo (with its credit, license, source), only after an ANSWERED Raconter story."""
        if r.get("agent") != "raconter" or not r.get("answered") or not r.get("card_id"):
            return None
        card = next((c for c in cards() if c.id == r["card_id"]), None)
        if not card or not card.image:
            return None
        return Photo(url=card.image, alt=card.name, credit=card.image_credit, license=card.image_license,
                     source=card.image_source)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "workflow_loaded": holder["workflow"] is not None}

    @app.post("/chat", response_model=ChatResponse)
    def chat(req: ChatRequest) -> ChatResponse:
        question = req.question.strip()
        if not question:
            raise HTTPException(status_code=422, detail="empty question")
        try:
            with lock:                     # one question at a time (Qdrant local: one client)
                r = get_workflow().run(question, default_language=req.language or "fr",
                                       session_id=req.session_id)
        except Exception as e:             # never send the raw error to the browser
            print(f"[api] /chat failed: {type(e).__name__}")
            raise HTTPException(status_code=500, detail="The guide is temporarily unavailable.") from None
        routing = r.get("routing")
        city = routing.city if routing else None
        question_id = uuid.uuid4().hex
        try:
            store.record_answer(question_id, r["agent"], city)
        except Exception as e:             # a feedback-db problem must never cost the user the answer
            print(f"[api] feedback record failed: {type(e).__name__}")
        return ChatResponse(answer=r["text"], agent=r["agent"], city=city,
                            sources=[Source(id=s["id"], title=s["title"], url=s["url"])
                                     for s in r.get("sources", [])],
                            question_id=question_id,
                            next=(NextStep(id=r["next"]["id"], name=r["next"]["name"], bridge=r["bridge"])
                                  if r.get("next") and r.get("bridge") else None),
                            legends=story_legends(r), photo=story_photo(r))

    @app.post("/feedback")
    def feedback(req: FeedbackRequest) -> dict:
        comment = (req.comment or "").strip() or None      # "   " is stored as no comment
        try:
            known = store.add_feedback(req.question_id, req.rating, comment)
        except Exception as e:
            print(f"[api] /feedback failed: {type(e).__name__}")
            raise HTTPException(status_code=500, detail="Feedback could not be saved.") from None
        if not known:
            raise HTTPException(status_code=404, detail="unknown question_id")
        return {"status": "ok"}

    if serve_frontend and IMAGES.is_dir():
        app.mount("/images", StaticFiles(directory=IMAGES), name="images")   # before "/" (mounted last)
    if serve_frontend and FRONTEND.is_dir():
        # mounted LAST so /chat and /health win; html=True serves index.html at "/"
        app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
    return app


app = create_app()   # what uvicorn imports: app.api.main:app
