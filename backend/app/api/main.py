"""GenAItext HTTP API (Phase 6): the workflow behind two routes, plus the static frontend.

    POST /chat   {"question": "...", "language": "fr"|"en"|"es"|"ar" (optional)}
                 -> {"answer", "agent", "city", "sources": [{"id", "title", "url"}]}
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
- Errors: an unexpected exception returns a generic 500 message; the raw error (which could contain a
  Groq body) is never sent to the browser, only its type is printed in the server console.

Run from genaitext\\backend:
    python -m uvicorn app.api.main:app --port 8000
then open http://localhost:8000/
"""
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

FRONTEND = Path(__file__).resolve().parents[3] / "frontend"
LOCALHOST_ORIGINS = r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    language: Literal["fr", "en", "es", "ar"] | None = None


class Source(BaseModel):
    id: str
    title: str
    url: str


class ChatResponse(BaseModel):
    answer: str
    agent: str
    city: str | None
    sources: list[Source]


def create_app(workflow=None, serve_frontend: bool = True) -> FastAPI:
    app = FastAPI(title="GenAItext", version="0.1")
    app.add_middleware(CORSMiddleware, allow_origin_regex=LOCALHOST_ORIGINS,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
    holder = {"workflow": workflow}
    lock = threading.Lock()

    def get_workflow():
        if holder["workflow"] is None:
            from app.graph.workflow import Workflow   # heavy: model + index, loaded on first use
            holder["workflow"] = Workflow()
        return holder["workflow"]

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
                r = get_workflow().run(question, default_language=req.language or "fr")
        except Exception as e:             # never send the raw error to the browser
            print(f"[api] /chat failed: {type(e).__name__}")
            raise HTTPException(status_code=500, detail="The guide is temporarily unavailable.") from None
        routing = r.get("routing")
        return ChatResponse(answer=r["text"], agent=r["agent"],
                            city=routing.city if routing else None,
                            sources=[Source(id=s["id"], title=s["title"], url=s["url"])
                                     for s in r.get("sources", [])])

    if serve_frontend and FRONTEND.is_dir():
        # mounted LAST so /chat and /health win; html=True serves index.html at "/"
        app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
    return app


app = create_app()   # what uvicorn imports: app.api.main:app
