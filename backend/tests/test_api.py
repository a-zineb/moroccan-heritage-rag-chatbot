"""Offline tests of the API: a FAKE workflow (no Groq call, no index, no embedding model).

Run from genaitext\\backend:   python -m tests.test_api
"""
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.main import create_app


class FakeWorkflow:
    """Records what the API passed, returns a fixed workflow result."""
    def __init__(self, fail: bool = False, routing=True):
        self.calls, self.fail, self.routing = [], fail, routing

    def run(self, question, default_language="fr"):
        self.calls.append((question, default_language))
        if self.fail:
            raise RuntimeError("Groq HTTP 500 org_SECRET raw body")   # must never reach the client
        return {"text": "Réponse de test", "agent": "raconter",
                "routing": SimpleNamespace(city="rabat-sale") if self.routing else None,
                "sources": [{"id": "S1", "title": "Source", "url": "https://example.org/a"}]}


def check(label: str, ok: bool, detail="") -> bool:
    print(f"{'OK  ' if ok else 'FAIL'} {label} {detail}")
    return ok


def main() -> None:
    results = []
    wf = FakeWorkflow()
    client = TestClient(create_app(wf, serve_frontend=False))

    r = client.get("/health")
    results.append(check("GET /health", r.status_code == 200 and r.json()["status"] == "ok", r.json()))

    r = client.post("/chat", json={"question": "Raconte-moi le Chellah", "language": "es"})
    body = r.json()
    results.append(check("POST /chat 200 + fields", r.status_code == 200 and
                         set(body) == {"answer", "agent", "city", "sources"}, body))
    results.append(check("answer/agent/city", (body["answer"], body["agent"], body["city"]) ==
                         ("Réponse de test", "raconter", "rabat-sale")))
    results.append(check("sources as links", body["sources"] == [
        {"id": "S1", "title": "Source", "url": "https://example.org/a"}]))
    results.append(check("UI language passed as default_language", wf.calls[-1] == ("Raconte-moi le Chellah", "es"),
                         wf.calls[-1]))

    r = client.post("/chat", json={"question": "Bonjour"})
    results.append(check("no language -> fr", wf.calls[-1] == ("Bonjour", "fr")))

    for label, payload in [("empty question", {"question": ""}), ("spaces only", {"question": "   "}),
                           ("missing question", {}), ("unknown language", {"question": "x", "language": "de"}),
                           ("too long", {"question": "x" * 1001})]:
        r = client.post("/chat", json=payload)
        results.append(check(f"422 {label}", r.status_code == 422, r.status_code))

    no_city = TestClient(create_app(FakeWorkflow(routing=False), serve_frontend=False))
    r = no_city.post("/chat", json={"question": "x"})
    results.append(check("coordinator failed -> city null", r.status_code == 200 and r.json()["city"] is None))

    broken = TestClient(create_app(FakeWorkflow(fail=True), serve_frontend=False))
    r = broken.post("/chat", json={"question": "x"})
    results.append(check("workflow error -> 500, generic message, no raw error",
                         r.status_code == 500 and "org_" not in r.text and "Groq" not in r.text, r.text))

    r = client.options("/chat", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"})
    results.append(check("CORS localhost allowed",
                         r.headers.get("access-control-allow-origin") == "http://localhost:5173"))
    r = client.options("/chat", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    results.append(check("CORS other origin refused", "access-control-allow-origin" not in r.headers))

    with_ui = TestClient(create_app(FakeWorkflow()))
    r = with_ui.get("/")
    results.append(check("GET / serves the frontend", r.status_code == 200 and "<html" in r.text.lower(),
                         r.status_code))
    r = with_ui.post("/chat", json={"question": "x"})
    results.append(check("/chat still works with the frontend mounted", r.status_code == 200))

    print(f"\n{sum(results)}/{len(results)} OK")


if __name__ == "__main__":
    main()
