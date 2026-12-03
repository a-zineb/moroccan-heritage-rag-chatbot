"""Offline tests of the API: a FAKE workflow (no Groq call, no index, no embedding model).

Run from genaitext\\backend:   python -m tests.test_api
"""
import re
import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.main import create_app as _create_app

TMP = Path(tempfile.mkdtemp(prefix="test_api_"))


def create_app(workflow, serve_frontend=True, db_name="feedback.db"):
    """Every test app writes its feedback to a temp folder, never to data/logs/feedback.db."""
    return _create_app(workflow, serve_frontend=serve_frontend, feedback_db=TMP / db_name)


class FakeWorkflow:
    """Records what the API passed, returns a fixed workflow result."""
    def __init__(self, fail: bool = False, routing=True, journey=None):
        self.calls, self.fail, self.routing = [], fail, routing
        self.sessions = []                # session_id passed by the API (memory)
        self.journey = journey or {}      # {"bridge": ..., "next": {...}} as the real workflow adds them

    def run(self, question, default_language="fr", session_id=None):
        self.calls.append((question, default_language))
        self.sessions.append(session_id)
        if self.fail:
            raise RuntimeError("Groq HTTP 500 org_SECRET raw body")   # must never reach the client
        return {"text": "Réponse de test", "agent": "raconter",
                "routing": SimpleNamespace(city="rabat-sale") if self.routing else None,
                "sources": [{"id": "S1", "title": "Source", "url": "https://example.org/a"}],
                "bridge": None, "next": None, **self.journey}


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
                         set(body) == {"answer", "agent", "city", "sources", "question_id", "next", "legends", "photo"}, body))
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

    results += session_tests()
    results += feedback_tests()
    results += cards_tests()
    results += journey_tests()
    results += legends_tests()
    results += photo_tests()
    results += map_fix_tests()
    print(f"\n{sum(results)}/{len(results)} OK")


def session_tests() -> list[bool]:
    """Conversation memory: /chat passes the page's session_id to the workflow, never echoes or stores it."""
    results = []
    wf = FakeWorkflow()
    db_name = "feedback_session.db"
    client = TestClient(create_app(wf, serve_frontend=False, db_name=db_name))
    sid = "0123456789abcdef0123456789abcdef"
    r = client.post("/chat", json={"question": "Et l'entrée ?", "session_id": sid})
    results.append(check("session_id passed to the workflow", r.status_code == 200 and wf.sessions[-1] == sid,
                         wf.sessions[-1:]))
    results.append(check("session_id not echoed in the response", sid not in r.text))
    client.post("/chat", json={"question": "x"})
    results.append(check("no session_id -> None", wf.sessions[-1] is None))
    for label, bad in [("too short", "abc"), ("uppercase", sid.upper()), ("with dashes", "0123-" + sid[5:]),
                       ("not a string", 123)]:
        r = client.post("/chat", json={"question": "x", "session_id": bad})
        results.append(check(f"422 session_id {label}", r.status_code == 422, r.status_code))
    results.append(check("session_id not stored in feedback.db", sid.encode() not in (TMP / db_name).read_bytes()))
    return results


def journey_tests() -> list[bool]:
    """'Continue the journey': /chat returns next = {id, name, bridge} when the workflow gives one."""
    results = []
    bridge = "Au bout de la médina, une porte ouvre sur l'océan."
    with_next = TestClient(create_app(FakeWorkflow(journey={
        "bridge": bridge, "next": {"id": "medina-rabat", "name": "Médina de Rabat"}}), serve_frontend=False))
    body = with_next.post("/chat", json={"question": "Raconte-moi le Chellah"}).json()
    results.append(check("next = {id, name, bridge} word for word",
                         body["next"] == {"id": "medina-rabat", "name": "Médina de Rabat", "bridge": bridge},
                         body["next"]))
    results.append(check("answer text unchanged by the journey", body["answer"] == "Réponse de test"))
    last = TestClient(create_app(FakeWorkflow(journey={"bridge": None, "next": None}), serve_frontend=False))
    body = last.post("/chat", json={"question": "Raconte-moi le jardin Majorelle"}).json()
    results.append(check("last card (no next) -> next null", "next" in body and body["next"] is None, body["next"]))
    half = TestClient(create_app(FakeWorkflow(journey={"bridge": None,
                                                       "next": {"id": "x", "name": "X"}}), serve_frontend=False))
    body = half.post("/chat", json={"question": "x"}).json()
    results.append(check("next without a bridge -> null (never half a step)", body["next"] is None))
    with_ui = TestClient(create_app(FakeWorkflow()))
    js = with_ui.get("/app.js").text + with_ui.get("/map.js").text
    results.append(check("frontend: journey button + next-stop popup, no innerHTML",
                         "addJourney" in js and "nextStop" in js and "innerHTML =" not in js))
    app_js, page = with_ui.get("/app.js").text, with_ui.get("/").text
    conv_js = with_ui.get("/conversations.js").text
    all_js = "".join(with_ui.get(f).text for f in ("/app.js", "/conversations.js", "/nav.js", "/map.js", "/legends.js"))
    # reviewer decision 2026-12-03: sessionStorage ALLOWED (this tab's conversations + session_id, data not HTML,
    # max 20); localStorage and cookies still forbidden everywhere
    results.append(check("frontend: session_id sent, conversations in sessionStorage only (max 20, data not HTML), "
                         "no localStorage / cookie, New conversation button (4 languages)",
                         "session_id: conversation" in app_js and "sessionStorage" in conv_js
                         and "sessionStorage." not in app_js and "MAX_CONVERSATIONS = 20" in conv_js
                         and "localStorage." not in all_js and "document.cookie" not in all_js
                         and "innerHTML" not in conv_js and "cleanData" in app_js
                         and 'src="conversations.js"' in page
                         and 'id="new-chat"' in page and app_js.count("newChat:") == 4))
    results.append(check("history sidebar: list, switch, delete, phone drawer (4 languages), textContent only",
                         'id="history"' in page and 'id="history-list"' in page and 'id="history-toggle"' in page
                         and 'aria-expanded="false"' in page and app_js.count("deleteConv:") == 4
                         and app_js.count("history:") == 4 and "function switchTo(id)" in app_js
                         and "function deleteConversation(id)" in app_js and "Escape" in app_js
                         and "innerHTML =" not in app_js))
    map_js = with_ui.get("/map.js").text
    results.append(check("map: replay button (4 languages), reduced motion respected, photo credit, no innerHTML",
                         map_js.count("replay:") == 4 and "prefers-reduced-motion: reduce" in map_js
                         and "image_credit" in map_js and "image_license" in map_js and "innerHTML" not in map_js
                         and "tooltipContent(card)" in map_js))
    return results


# Morocco's bounding box (Western Sahara included): lon -17.1..-1.0, lat 21.4..35.95.
MOROCCO = {"lat": (21.4, 35.95), "lon": (-17.1, -1.0)}


def cards_tests() -> list[bool]:
    """GET /cards on the REAL knowledge base (files only: no index, no Groq)."""
    results = []
    client = TestClient(create_app(FakeWorkflow(), serve_frontend=False))
    r = client.get("/cards")
    cards = r.json()
    results.append(check("GET /cards 200, 42 cards", r.status_code == 200 and len(cards) == 42, len(cards)))
    results.append(check("fields exactly id/name/city/lat/lon/preview/leads_to/image/image_credit/image_license/image_source",
                         all(set(c) == {"id", "name", "city", "lat", "lon", "preview", "leads_to", "image",
                                        "image_credit", "image_license", "image_source", "legends"} for c in cards)))
    photos = sorted(c["id"] for c in cards if c["image"])
    no_photo = sorted(c["id"] for c in cards if not c["image"])
    # 34 after the hand check (Zineb, 2026-12-03): 6 photos removed, 2 cards never had one
    results.append(check("photo only with credit + license + Commons source (34 cards; 8 without, incl. the 6 removed)",
                         len(photos) == 34 and no_photo == ["azemmour", "grande-mosquee-chefchaouen",
                                                            "jardin-essais-botaniques", "kasbah-chefchaouen",
                                                            "kasbah-tanger", "pont-de-dieu", "ras-el-maa",
                                                            "tombeaux-pheniciens"]
                         and all(c["image_credit"] and c["image_license"]
                                 and c["image_source"].startswith("https://commons.wikimedia.org/wiki/File:")
                                 and c["image"] == f"/images/{c['city']}/{c['id']}.jpg" for c in cards if c["image"])
                         and all(c["image_credit"] is None and c["image_source"] is None for c in cards if not c["image"]),
                         (len(photos), no_photo)))
    results.append(check("only free licenses: CC0, Public domain, CC BY, CC BY-SA (never NC / ND)",
                         all(re.match(r"^(CC0|Public domain|CC BY(-SA)? \d(\.\d)?)\b", c["image_license"])
                             and not re.search(r"\b(NC|ND)\b", c["image_license"]) for c in cards if c["image"]),
                         [c["image_license"] for c in cards if c["image"]][:3]))
    with_ui = TestClient(create_app(FakeWorkflow()))
    img = with_ui.get("/images/rabat-sale/chellah.jpg")
    results.append(check("GET /images/... serves the photo",
                         img.status_code == 200 and img.headers["content-type"] == "image/jpeg", img.status_code))
    results.append(check("GET /images/../ path traversal refused (3 forms)",
                         with_ui.get("/images/..%2F..%2F.env").status_code == 404
                         and with_ui.get("/images/%2e%2e/%2e%2e/backend/app/api/main.py").status_code == 404
                         and with_ui.get("/images/../../.env").status_code == 404))
    results.append(check("every card has numeric lat/lon",
                         all(isinstance(c["lat"], float) and isinstance(c["lon"], float) for c in cards)))
    outside = [c["id"] for c in cards if not (MOROCCO["lat"][0] <= c["lat"] <= MOROCCO["lat"][1]
                                              and MOROCCO["lon"][0] <= c["lon"] <= MOROCCO["lon"][1])]
    results.append(check("all cards inside Morocco's bounding box", outside == [], outside))
    cities = {c["city"] for c in cards}
    results.append(check("6 cities, 7 cards each", len(cities) == 6 and
                         all(sum(c["city"] == city for c in cards) == 7 for city in cities)))

    # the map draws the journey by following leads_to: it must be ONE chain through all 42 cards
    by_id = {c["id"]: c for c in cards}
    targets = {c["leads_to"] for c in cards if c["leads_to"]}
    starts = [i for i in by_id if i not in targets]
    chain, seen = [], set()
    current = starts[0] if len(starts) == 1 else None
    while current and current not in seen:
        seen.add(current)
        chain.append(current)
        current = by_id[current]["leads_to"]
    results.append(check("leads_to = one chain medina-tanger -> jardin-majorelle covering 42 cards",
                         starts == ["medina-tanger"] and len(chain) == 42 and chain[-1] == "jardin-majorelle",
                         (starts, len(chain))))
    results.append(check("every leads_to points to an existing card", targets <= set(by_id), targets - set(by_id)))

    with_ui = TestClient(create_app(FakeWorkflow()))
    r = with_ui.get("/map.html")
    results.append(check("GET /map.html served", r.status_code == 200 and "leaflet" in r.text.lower(), r.status_code))
    results.append(check("Leaflet pinned + SRI", "leaflet@1.9.4" in r.text and r.text.count('integrity="sha256-') == 2
                         and r.text.count('crossorigin=""') == 2))
    r = with_ui.get("/cards")
    results.append(check("/cards still works with the frontend mounted", r.status_code == 200 and len(r.json()) == 42))
    return results


class StoryWorkflow(FakeWorkflow):
    """A fake Raconter answer about a REAL card (legends come from the card files, never from the model)."""
    def __init__(self, agent="raconter", answered=True, card_id="chellah"):
        super().__init__()
        self.extra = {"agent": agent, "answered": answered, "card_id": card_id}

    def run(self, question, default_language="fr", session_id=None):
        return {**super().run(question, default_language, session_id), **self.extra}


def map_fix_tests() -> list[bool]:
    """Browser-test fixes (Zineb, 2026-12-03). Static checks; the real check is the headless one in the session report."""
    results = []
    ui = TestClient(create_app(FakeWorkflow()))
    map_js, css, html = ui.get("/map.js").text, ui.get("/style.css").text, ui.get("/map.html").text
    results.append(check("replay on a city page animates THAT city (drawJourney gets the city, on load and on click)",
                         "drawJourney(journey, order, false, cityParam)" in map_js
                         and "drawJourney(journey, order, true, cityParam)" in map_js and "function animateStretch" in map_js
                         and "Math.max(0, (now - start) / CITY_MS)" in map_js))
    results.append(check("arch panel: frame never scrolls (overflow: clip), only #panel-scroll scrolls, replay outside it",
                         'id="panel-scroll"' in html and "overflow: clip" in css and ".panel-scroll {" in css
                         and 'document.getElementById("panel").appendChild(replay)' in map_js))
    results.append(check("no-photo card: emblem marker (same 40 px frame), no plain circle marker",
                         "function emblemIcon" in map_js and "GenNav.emblem(" in map_js and "circleMarker" not in map_js
                         and "innerHTML" not in map_js))
    results.append(check("map page: compact header scoped to .map-page (chat / legends unchanged), map >= 60dvh on a phone, "
                         "ResizeObserver -> invalidateSize (no grey tiles)",
                         'class="map-page"' in html and ".map-page .header-inner { display: contents; }" in css
                         and "flex-basis: 60dvh" in css and "new ResizeObserver(() => map.invalidateSize())" in map_js
                         and "map-page" not in ui.get("/").text and "map-page" not in ui.get("/legends.html").text))
    return results


def photo_tests() -> list[bool]:
    """Image policy (2026-12-03): a photo only with credit + license + source, in /cards and in /chat (Raconter)."""
    from pydantic import ValidationError
    from app.kb.schema import CardMeta
    results = []
    base = dict(id="x", name="X", city="fes", activities=["artisanat"], profiles=["famille"], latitude=34.0,
                longitude=-5.0, preview="Un aperçu assez long.", sources=[{"id": "S1", "title": "t",
                "url": "https://example.org"}], last_verified="2026-12-03", image="x.jpg", image_credit="A",
                image_license="CC BY-SA 4.0")
    for missing in ("image_credit", "image_license", "image_source"):
        meta = {**base, "image_source": "https://commons.wikimedia.org/wiki/File:X.jpg"}
        meta.pop(missing)
        try:
            CardMeta(**meta)
            ok = False
        except ValidationError:
            ok = True
        results.append(check(f"schema: an image without {missing} is rejected", ok))
    results.append(check("schema: image_source must be a URL",
                         _raises(lambda: CardMeta(**{**base, "image_source": "not a url"}))))
    body = TestClient(create_app(StoryWorkflow(), serve_frontend=False)).post("/chat", json={"question": "x"}).json()
    p = body["photo"]
    results.append(check("/chat after a Raconter story: the main card's photo with alt, credit, license, source",
                         p and p["url"] == "/images/rabat-sale/chellah.jpg" and p["alt"] == "Chellah"
                         and p["credit"] and p["license"] and p["source"].startswith("https://commons.wikimedia.org/"), p))
    for label, wf in (("other agent", StoryWorkflow(agent="verifier")), ("refusal", StoryWorkflow(answered=False)),
                      ("card without photo", StoryWorkflow(card_id="ras-el-maa")), ("no card", StoryWorkflow(card_id=None))):
        body = TestClient(create_app(wf, serve_frontend=False)).post("/chat", json={"question": "x"}).json()
        results.append(check(f"/chat {label} -> photo null", body["photo"] is None, body["photo"]))
    ui = TestClient(create_app(FakeWorkflow()))
    app_js, leg_js, map_js, conv_js = (ui.get(f).text for f in ("/app.js", "/legends.js", "/map.js", "/conversations.js"))
    results.append(check("frontend photos: answer header, welcome city cards + credits, legends thumbnails, map popups; "
                         "own /images paths only, alt = card name, lazy",
                         "addPhoto(bubble, data.photo)" in app_js and "city-photo" in app_js
                         and 'id="photo-credits"' in ui.get("/").text and "photoFigure(card, \"legend-photo\"" in leg_js
                         and "photoFigure(card, \"popup-photo\"" in map_js and "IMAGE.test(p.url)" in conv_js
                         and all('loading = "lazy"' in js and "img.alt = " in js for js in (app_js, leg_js, map_js))
                         and all("innerHTML" not in js for js in (leg_js, map_js, conv_js))))
    return results


def _raises(fn) -> bool:
    try:
        fn()
        return False
    except Exception:
        return True


def legends_tests() -> list[bool]:
    """Legends = the cards' Légendes bullets word for word (real KB files, no Groq, no index)."""
    from app.kb.loader import KB_DIR
    results = []
    cards = TestClient(create_app(FakeWorkflow(), serve_frontend=False)).get("/cards").json()
    with_legends = [c for c in cards if c["legends"]]
    results.append(check("/cards: 13 cards with legends, 18 legends in all",
                         len(with_legends) == 13 and sum(len(c["legends"]) for c in cards) == 18,
                         (len(with_legends), sum(len(c["legends"]) for c in cards))))
    verbatim = all(lg["text"] in (KB_DIR / c["city"] / f"{c['id']}.md").read_text(encoding="utf-8")
                   and "[S" not in lg["text"] and lg["sources"]
                   and all(s["url"].startswith(("https://", "http://")) for s in lg["sources"])
                   for c in cards for lg in c["legends"])
    results.append(check("every legend is in its card file word for word, no tag, >= 1 http(s) source", verbatim))
    by_id = {c["id"]: c for c in cards}
    results.append(check("placeholder card (cafe-hafa) -> no legend", by_id["cafe-hafa"]["legends"] == []))

    body = TestClient(create_app(StoryWorkflow(), serve_frontend=False)).post("/chat", json={"question": "x"}).json()
    results.append(check("/chat after an answered Raconter story -> the main card's legends",
                         body["legends"] == by_id["chellah"]["legends"] and len(body["legends"]) == 2,
                         len(body["legends"])))
    for label, wf in [("refused story", StoryWorkflow(answered=False)),
                      ("Vérifier answer", StoryWorkflow(agent="verifier")),
                      ("card without legend", StoryWorkflow(card_id="cafe-hafa")),
                      ("unknown card id", StoryWorkflow(card_id="nope")),
                      ("no card id", StoryWorkflow(card_id=None))]:
        body = TestClient(create_app(wf, serve_frontend=False)).post("/chat", json={"question": "x"}).json()
        results.append(check(f"/chat {label} -> legends []", body["legends"] == [], body["legends"]))
    ui = TestClient(create_app(FakeWorkflow()))
    app_js, map_js = ui.get("/app.js").text, ui.get("/map.js").text
    results.append(check("chat: collapsible legend section (4 languages), label, quoted with textContent",
                         "addLegends" in app_js and app_js.count("legendTitle:") == 4
                         and app_js.count("legendLabel:") == 4 and 'createElement("details")' in app_js
                         and "innerHTML =" not in app_js))
    results.append(check("map: legend popup section, badge, layer (4 languages), no innerHTML",
                         "legendSection(card)" in map_js and "legendBadge()" in map_js
                         and map_js.count("legendLayer:") == 4 and "innerHTML" not in map_js))
    page, leg_js = ui.get("/legends.html"), ui.get("/legends.js").text
    results.append(check("legends page served, data from /cards only, prefill link, 4 languages, no innerHTML",
                         page.status_code == 200 and 'src="legends.js"' in page.text
                         and "fetch(`${API_URL}/cards`)" in leg_js and "/chat" not in leg_js
                         and leg_js.count("tell:") == 4 and "innerHTML" not in leg_js
                         and "isSafeUrl(source.url)" in leg_js))
    nav_js = ui.get("/nav.js").text
    results.append(check("tab bar on the 3 pages (nav.js, 4 languages, active tab, Back on map/legends), route-of-legends layer",
                         all('id="tabbar"' in ui.get(p).text and 'src="nav.js"' in ui.get(p).text
                             for p in ("/", "/map.html", "/legends.html"))
                         and nav_js.count("legends:") == 4 and nav_js.count("back:") == 4
                         and 'aria-current", "page"' in nav_js and "history.back()" in nav_js
                         and "innerHTML" not in nav_js and 'GenNav.render("chat"' in app_js
                         and 'GenNav.render("map"' in map_js and 'GenNav.render("legends"' in ui.get("/legends.js").text
                         and map_js.count("legendRoute:") == 4))
    css = ui.get("/style.css").text
    pages = [ui.get(p).text for p in ("/", "/map.html", "/legends.html")]
    results.append(check("redesign: route chips (6 cities) on the 3 pages, no font/CSS CDN, no new script",
                         all(p.count('data-city="') == 6 and 'id="route-chips"' in p for p in pages)
                         and "fonts.googleapis" not in css + "".join(pages) and "@import" not in css
                         and "@font-face" not in css
                         and sum(p.count("<script") for p in pages) == 8))   # nav.js x3, conversations.js + app.js, leaflet + map.js, legends.js
    results.append(check("redesign: welcome panel with 6 prefill examples, agent badge, quotes, reduced motion",
                         'id="welcome"' in pages[0] and app_js.count("const EXAMPLES = [") == 1
                         and "renderAnswer(bubble, data)" in app_js and "agent-badge" in app_js
                         and 'createElement("blockquote")' in app_js and "innerHTML =" not in app_js
                         and "prefers-reduced-motion: reduce" in css and ":focus-visible" in css))
    nav_js = ui.get("/nav.js").text
    results.append(check("session 8 design: inline SVG emblem (DOM calls), 6 welcome city cards from /cards, "
                         "arch tops + fade-in in CSS only (off with reduced motion), no image/font file",
                         "createElementNS" in nav_js and "innerHTML" not in nav_js and "GenNav.emblem(40)" in app_js
                         and 'id="city-cards"' in pages[0] and "loadCityPreviews" in app_js
                         and app_js.count("citiesTitle:") == 4 and "clip-path" in css and ".fade-in { animation: none; }" in css
                         and "url(" not in css))
    return results


def feedback_tests() -> list[bool]:
    results = []
    db = TMP / "fb.db"
    client = TestClient(create_app(FakeWorkflow(), serve_frontend=False, db_name="fb.db"))
    q1 = client.post("/chat", json={"question": "Raconte-moi le Chellah"}).json()["question_id"]
    q2 = client.post("/chat", json={"question": "Et la Tour Hassan ?"}).json()["question_id"]
    results.append(check("question_id = 32 hex, unique per answer",
                         len(q1) == 32 and all(c in "0123456789abcdef" for c in q1) and q1 != q2, (q1, q2)))

    r = client.post("/feedback", json={"question_id": q1, "rating": 5, "comment": "Très beau récit"})
    results.append(check("POST /feedback 200", r.status_code == 200 and r.json() == {"status": "ok"}, r.text))
    r = client.post("/feedback", json={"question_id": q2, "rating": 2})
    results.append(check("comment optional", r.status_code == 200, r.text))
    r = client.post("/feedback", json={"question_id": q1, "rating": 4, "comment": "   "})
    results.append(check("second rating of q1 accepted (replaces)", r.status_code == 200, r.text))

    r = client.post("/feedback", json={"question_id": "0" * 32, "rating": 3})
    results.append(check("404 unknown question_id", r.status_code == 404, r.status_code))
    for label, payload in [("rating 0", {"question_id": q1, "rating": 0}),
                           ("rating 6", {"question_id": q1, "rating": 6}),
                           ("rating 4.5", {"question_id": q1, "rating": 4.5}),
                           ("missing rating", {"question_id": q1}),
                           ("bad id format", {"question_id": "'; DROP TABLE feedback; --", "rating": 3}),
                           ("comment too long", {"question_id": q1, "rating": 3, "comment": "x" * 1001})]:
        r = client.post("/feedback", json=payload)
        results.append(check(f"422 {label}", r.status_code == 422, r.status_code))

    with sqlite3.connect(db) as conn:
        rows = conn.execute("SELECT question_id, rating, comment FROM feedback ORDER BY rating").fetchall()
        answer_cols = [c[1] for c in conn.execute("PRAGMA table_info(answers)")]
        answers = conn.execute("SELECT question_id, agent, city FROM answers").fetchall()
    results.append(check("feedback rows: q2=2, q1 replaced by 4 with blank comment -> NULL",
                         rows == [(q2, 2, None), (q1, 4, None)], rows))
    results.append(check("answers table: no question text, no IP",
                         answer_cols == ["question_id", "timestamp", "agent", "city"], answer_cols))
    results.append(check("answers recorded with agent + city",
                         sorted(answers) == sorted([(q1, "raconter", "rabat-sale"),
                                                    (q2, "raconter", "rabat-sale")])))
    results.append(check("no question text anywhere in the db", b"Chellah" not in db.read_bytes()))

    r = client.post("/feedback", json={"question_id": q1, "rating": 1, "comment": "'); DROP TABLE feedback; --"})
    with sqlite3.connect(db) as conn:
        stored = conn.execute("SELECT comment FROM feedback WHERE question_id = :q", {"q": q1}).fetchone()
    results.append(check("SQL-looking comment stored as text", r.status_code == 200 and
                         stored == ("'); DROP TABLE feedback; --",), stored))
    return results


if __name__ == "__main__":
    main()
