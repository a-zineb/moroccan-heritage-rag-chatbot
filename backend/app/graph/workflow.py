import hashlib
import time
from dataclasses import asdict
from pathlib import Path
from typing import TypedDict

import yaml

from app.agents.city_lookup import CityLookup
from app.agents.comparer import PROMPT_PATH as COMPARER_PROMPT
from app.agents.comparer import Comparer
from app.agents.coordinator import PROMPT_PATH as COORDINATOR_PROMPT
from app.agents.coordinator import CONFIDENCE_THRESHOLD, Coordinator, Routing, choose_agent
from app.agents.filtrer import PROMPT_PATH as FILTRER_PROMPT
from app.agents.filtrer import Filtrer
from app.agents.planifier import PROMPT_PATH as PLANIFIER_PROMPT
from app.agents.planifier import Planifier
from app.agents.raconter import PROMPT_PATH as RACONTER_PROMPT
from app.agents.raconter import Raconter
from app.agents.verifier import PROMPT_PATH as VERIFIER_PROMPT
from app.agents.verifier import Verifier
from app.db.routing_log import RoutingLogger
from app.kb.loader import load_cards
from app.llm.client import LLMError
from app.rag.retriever import bm25_weight_for

MESSAGES_PATH = Path(__file__).resolve().parents[1] / "prompts" / "messages.yaml"
BUILT_AGENTS = {"raconter", "filtrer", "verifier", "planifier", "comparer"}   # any other falls back to raconter
DEFAULT_LANGUAGE = "fr"       # only used when the coordinator fails; the API will pass the UI language

# The flow, for the report (was drawn by LangGraph's draw_mermaid before it was blocked).
MERMAID = """graph TD;
    __start__ --> coordinator;
    coordinator -.-> raconter;
    coordinator -.-> filtrer;
    coordinator -.-> verifier;
    coordinator -.-> planifier;
    coordinator -.-> comparer;
    coordinator -.-> hors_sujet;
    raconter --> __end__;
    filtrer --> __end__;
    verifier --> __end__;
    planifier --> __end__;
    comparer --> __end__;
    hors_sujet --> __end__;"""


class State(TypedDict, total=False):
    question: str
    default_language: str
    routing: Routing | None   # None when the coordinator failed (city already corrected by city_lookup)
    city_override: dict | None  # {"from", "to", "cards"} when a card name in the question changed the city
    chosen_agent: str         # what choose_agent() asked for (C2PCT phase + MVP redirects)
    agent: str                # what actually ran
    fallbacks: list[str]      # low_confidence, agent_not_built, coordinator_error, agent_error
    errors: list[str]
    text: str
    answered: bool
    sources: list[dict]
    card_id: str | None
    card_ids: list[str]       # every card in the answer: [main card] for raconter, the list for filtrer
    items: list[dict]         # filtrer only: [{card_id, name, city, reason, sources}]
    filter_refusal: str | None  # filtrer only: "R1" | "R2" | "R3" | None
    verdict: str | None         # verifier only: final verdict, after the code check
    model_verdict: str | None   # verifier only: the model's verdict before the check
    evidence: list[str]         # verifier only: bullet ids quoted in the answer
    model_evidence: list[str]   # verifier only: bullet ids the model gave
    verifier_flags: list[str]   # verifier only: ["inconsistent_verdict"] when code downgraded
    checked_card_id: str | None # verifier only: the main card checked (kept on not_in_sources too)
    plan_refusal: str | None    # planifier only: "P1" | "P2" | "P3" | "no_profile" | "multi_city" | None
    duration: str | None        # planifier only: the model's duration
    profile: str | None         # planifier and comparer: the model's profile
    stops: list[str]            # planifier only: final stops, in leads_to order
    days: list[list[str]]       # planifier only: stops split into days
    planifier_flags: list[str]  # planifier only: profile_filtered, too_many_stops
    compare_refusal: str | None     # comparer only: "C1" | "C2" | "C3" | None
    aspect: str | None              # comparer only: the model's aspect
    compare_model_cards: list[str]  # comparer only: the cards the model chose (card_ids = the cards QUOTED)
    aspect_missing: list[str]       # comparer only: cards that got the fixed "no <aspect>" sentence
    comparer_flags: list[str]       # comparer only: unknown_card, duplicate_card, profile_none
    bm25_weight: float        # retrieval weight used by raconter (1.0 = plain RRF)
    bridge: str | None        # "continue the journey": the main card's bridge, word for word (raconter answered)
    next: dict | None         # {"id", "name"} of the main card's leads_to card (None: last card, or not raconter)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


class Workflow:
    def __init__(self, coordinator: Coordinator | None = None, raconter: Raconter | None = None,
                 logger: RoutingLogger | None = None, filtrer: Filtrer | None = None,
                 verifier: Verifier | None = None, planifier: Planifier | None = None,
                 comparer: Comparer | None = None):
        self.coordinator = coordinator or Coordinator()
        self.raconter = raconter or Raconter()
        self.filtrer = filtrer or Filtrer()
        # Qdrant local allows one client per index: the verifier searches with Raconter's retriever
        self.verifier = verifier or Verifier(retriever=self.raconter.retriever)
        self.planifier = planifier or Planifier()   # reads the cards only: no retriever, no index
        self.comparer = comparer or Comparer()      # reads the cards only: no retriever, no index
        self.logger = logger or RoutingLogger()
        self.city_lookup = CityLookup()   # card name -> city (routing fix, added after the v1_a / v2 runs)
        self.cards = {c.meta.id: c for c in load_cards()[0]}   # front matter for "continue the journey"
        # read right after the agents loaded their prompts, so they describe what is running
        self.prompt_shas = {"coordinator_prompt_sha": _sha(COORDINATOR_PROMPT),
                            "raconter_prompt_sha": _sha(RACONTER_PROMPT),
                            "filtrer_prompt_sha": _sha(FILTRER_PROMPT),
                            "verifier_prompt_sha": _sha(VERIFIER_PROMPT),
                            "planifier_prompt_sha": _sha(PLANIFIER_PROMPT),
                            "comparer_prompt_sha": _sha(COMPARER_PROMPT)}
        self.messages = yaml.safe_load(MESSAGES_PATH.read_text(encoding="utf-8"))
        # agent name -> node; the coordinator node always runs first
        self.nodes = {"raconter": self._raconter, "filtrer": self._filtrer,
                      "verifier": self._verifier, "planifier": self._planifier,
                      "comparer": self._comparer, "hors_sujet": self._off_topic}

    def _language(self, state: State) -> str:
        routing = state.get("routing")
        return routing.language if routing else state["default_language"]

    def _coordinate(self, state: State) -> dict:
        try:
            routing = self.coordinator.classify(state["question"])
        except LLMError as e:
            return {"routing": None, "chosen_agent": "raconter", "agent": "raconter",
                    "fallbacks": state["fallbacks"] + ["coordinator_error"],
                    "errors": state["errors"] + [str(e)]}

        # a card named in the question decides the city (all named cards in one city), not the model
        override = None
        found, cards = self.city_lookup.find(state["question"])
        if found and found != routing.city and routing.phase != "hors_sujet":
            override = {"from": routing.city, "to": found, "cards": cards}
            routing = routing.model_copy(update={"city": found})

        fallbacks = list(state["fallbacks"])
        if routing.confidence < CONFIDENCE_THRESHOLD:
            fallbacks.append("low_confidence")
        chosen = choose_agent(routing)
        agent = chosen
        if chosen != "hors_sujet" and chosen not in BUILT_AGENTS:
            agent = "raconter"
            fallbacks.append("agent_not_built")
        return {"routing": routing, "chosen_agent": chosen, "agent": agent, "fallbacks": fallbacks,
                "city_override": override}

    def _raconter(self, state: State) -> dict:
        routing = state.get("routing")
        language = self._language(state)
        # weight from the DETECTED language only; coordinator error -> None -> plain RRF
        bm25_weight = bm25_weight_for(routing.language if routing else None)
        try:
            story = self.raconter.run(state["question"], language=language,
                                      city=routing.city if routing else None,
                                      bm25_weight=bm25_weight)
        except LLMError as e:
            return {"text": self.messages["unavailable"][language], "answered": False,
                    "sources": [], "card_id": None, "card_ids": [],
                    "bm25_weight": bm25_weight,
                    "fallbacks": state["fallbacks"] + ["agent_error"],
                    "errors": state["errors"] + [str(e)]}
        return {"text": story.text, "answered": story.answered,
                "sources": story.sources, "card_id": story.card_id,
                "card_ids": [story.card_id] if story.card_id else [],
                "bm25_weight": bm25_weight}

    def _filtrer(self, state: State) -> dict:
        routing = state["routing"]   # never None here: a coordinator error always goes to raconter
        language = self._language(state)
        try:
            f = self.filtrer.run(state["question"], language=language,
                                 city=routing.city, activity=routing.activity)
        except LLMError as e:
            return {"text": self.messages["unavailable"][language], "answered": False,
                    "sources": [], "card_id": None, "card_ids": [], "items": [],
                    "filter_refusal": None,
                    "fallbacks": state["fallbacks"] + ["agent_error"],
                    "errors": state["errors"] + [str(e)]}
        return {"text": f.text, "answered": f.answered, "sources": f.sources,
                "card_id": None, "card_ids": f.card_ids,
                "items": [asdict(i) for i in f.items], "filter_refusal": f.refusal}

    def _verifier(self, state: State) -> dict:
        routing = state["routing"]   # never None here: a coordinator error always goes to raconter
        language = self._language(state)
        bm25_weight = bm25_weight_for(routing.language)   # variant e, same as raconter
        try:
            v = self.verifier.run(state["question"], language=language,
                                  city=routing.city, bm25_weight=bm25_weight)
        except LLMError as e:
            return {"text": self.messages["unavailable"][language], "answered": False,
                    "sources": [], "card_id": None, "card_ids": [],
                    "verdict": None, "model_verdict": None, "evidence": [], "model_evidence": [],
                    "verifier_flags": [], "checked_card_id": None, "bm25_weight": bm25_weight,
                    "fallbacks": state["fallbacks"] + ["agent_error"],
                    "errors": state["errors"] + [str(e)]}
        card = v.card_id if v.answered else None   # a not_in_sources answer quotes no card
        return {"text": v.text, "answered": v.answered, "sources": v.sources,
                "card_id": card, "card_ids": [card] if card else [],
                "verdict": v.verdict, "model_verdict": v.model_verdict,
                "evidence": v.evidence, "model_evidence": v.model_evidence,
                "verifier_flags": v.flags, "checked_card_id": v.card_id,
                "bm25_weight": bm25_weight}

    def _planifier(self, state: State) -> dict:
        routing = state["routing"]   # never None here: a coordinator error always goes to raconter
        language = self._language(state)
        try:
            p = self.planifier.run(state["question"], language=language, city=routing.city)
        except LLMError as e:
            return {"text": self.messages["unavailable"][language], "answered": False,
                    "sources": [], "card_id": None, "card_ids": [],
                    "plan_refusal": None, "duration": None, "profile": None, "stops": [], "days": [],
                    "planifier_flags": [],
                    "fallbacks": state["fallbacks"] + ["agent_error"],
                    "errors": state["errors"] + [str(e)]}
        return {"text": p.text, "answered": p.answered, "sources": p.sources,
                "card_id": None, "card_ids": p.stops,
                "plan_refusal": p.refusal, "duration": p.duration, "profile": p.profile,
                "stops": p.stops, "days": p.days, "planifier_flags": p.flags}

    def _comparer(self, state: State) -> dict:
        # the routed city is NOT passed: Comparer chooses among all cards (design, c09)
        language = self._language(state)
        try:
            c = self.comparer.run(state["question"], language=language)
        except LLMError as e:
            return {"text": self.messages["unavailable"][language], "answered": False,
                    "sources": [], "card_id": None, "card_ids": [],
                    "compare_refusal": None, "aspect": None, "profile": None, "compare_model_cards": [],
                    "aspect_missing": [], "comparer_flags": [],
                    "fallbacks": state["fallbacks"] + ["agent_error"],
                    "errors": state["errors"] + [str(e)]}
        return {"text": c.text, "answered": c.answered, "sources": c.sources,
                "card_id": None, "card_ids": c.cards,
                "compare_refusal": c.refusal, "aspect": c.aspect, "profile": c.profile,
                "compare_model_cards": c.model_cards, "aspect_missing": c.missing,
                "comparer_flags": c.flags}

    def _off_topic(self, state: State) -> dict:
        return {"text": self.messages["off_topic"][self._language(state)], "answered": False,
                "sources": [], "card_id": None, "card_ids": []}

    def _journey(self, state: State) -> dict:
        """"Continue the journey": after an ANSWERED Raconter story, the main card's bridge (the guide's own
        sentence, word for word) and the next card on the route (its leads_to). Not inside Raconter.run, so
        the story text and the faithfulness eval are unchanged. Nothing for the last card (jardin-majorelle)."""
        card = self.cards.get(state.get("card_id") or "")
        if state["agent"] != "raconter" or not state.get("answered") or card is None:
            return {"bridge": None, "next": None}
        nxt = self.cards.get(card.meta.leads_to or "")
        if nxt is None:
            return {"bridge": None, "next": None}
        return {"bridge": card.meta.bridge, "next": {"id": nxt.meta.id, "name": nxt.meta.name}}

    def run(self, question: str, default_language: str = DEFAULT_LANGUAGE) -> dict:
        start = time.perf_counter()
        result: State = {"question": question, "default_language": default_language,
                         "fallbacks": [], "errors": []}
        result.update(self._coordinate(result))              # coordinator node
        result.update(self.nodes[result["agent"]](result))   # conditional edge -> agent node
        result.update(self._journey(result))                 # added AFTER the agent: Raconter.run unchanged
        result["latency_s"] = round(time.perf_counter() - start, 2)
        result.update(self.prompt_shas)
        try:
            self.logger.log(result)   # a logging failure must never cost the user the answer
        except Exception as e:
            print(f"[workflow] WARNING routing log failed: {type(e).__name__}: {e}")
        return result


def offline_router_test() -> None:
    """Every routing path with NO API call: fake coordinator + fake raconter/filtrer/verifier; the REAL
    Planifier code with a fake chat (so its wiring is tested end to end). Log in a temp folder."""
    import json
    import tempfile
    from types import SimpleNamespace

    import app.agents.comparer as comparer_module
    import app.agents.planifier as planifier_module

    def plan_chat(messages, **kw):   # fake model: one day, no profile, every candidate card
        props = kw["response_format"]["json_schema"]["schema"]["properties"]
        plan = {"duration": "one_day", "profile": "none", "multi_city": False}
        if "stops" in props:
            plan["stops"] = props["stops"]["items"]["enum"]
        return SimpleNamespace(text=json.dumps(plan), usage={}, finish_reason="stop")

    def broken_chat(messages, **kw):
        raise LLMError("simulated planifier failure")

    def compare_chat(messages, **kw):   # fake model: Chellah vs Oudayas, price
        body = {"cards": ["chellah", "kasbah-oudayas"], "aspect": "price", "profile": "none", "cities_only": False}
        return SimpleNamespace(text=json.dumps(body), usage={}, finish_reason="stop")

    def broken_compare(messages, **kw):
        raise LLMError("simulated comparer failure")

    def routing(phase, city=None, confidence=0.9):
        return Routing(phase=phase, city=city, activity=None, language="fr", confidence=confidence)

    class FakeCoordinator:
        def __init__(self):
            self.next = None
        def classify(self, question):
            if self.next is None:
                raise LLMError("simulated coordinator failure")
            return self.next

    story = SimpleNamespace(text="story", answered=True, sources=[], card_id="chellah")
    flist = SimpleNamespace(text="list", answered=True, sources=[], card_ids=["chellah"], items=[], refusal=None)
    verdict = SimpleNamespace(text="verdict", answered=True, sources=[], card_id="chellah", verdict="legend",
                              model_verdict="legend", evidence=["chellah:Légendes:0"],
                              model_evidence=["chellah:Légendes:0"], flags=[])
    coord = FakeCoordinator()
    wf = Workflow(coordinator=coord,
                  raconter=SimpleNamespace(run=lambda *a, **k: story, retriever=None),
                  filtrer=SimpleNamespace(run=lambda *a, **k: flist),
                  verifier=SimpleNamespace(run=lambda *a, **k: verdict),
                  logger=RoutingLogger(Path(tempfile.mkdtemp(prefix="workflow_offline_"))))

    cases = [   # (label, routing or None = coordinator error, chat for planifier, expected agent, check)
                # (comparer cases set the comparer's fake chat below, from the label)
        ("raconter", routing("raconter", "rabat-sale"), plan_chat, "raconter", lambda r: r["text"] == "story"),
        ("filtrer", routing("filtrer", "rabat-sale"), plan_chat, "filtrer", lambda r: r["card_ids"] == ["chellah"]),
        ("comparer (built, MVP redirect removed)", routing("comparer", "fes"), plan_chat, "comparer",
         lambda r: r["chosen_agent"] == "comparer" and r["compare_refusal"] is None
         and r["card_ids"] == ["chellah", "kasbah-oudayas"] and "agent_not_built" not in r["fallbacks"]),
        ("comparer, no city: all cards", routing("comparer", None), plan_chat, "comparer",
         lambda r: r["card_ids"] == ["chellah", "kasbah-oudayas"]),
        ("comparer LLMError -> unavailable", routing("comparer", "rabat-sale"), plan_chat, "comparer",
         lambda r: "agent_error" in r["fallbacks"] and r["text"] == wf.messages["unavailable"]["fr"]
         and r["compare_refusal"] is None and r["card_ids"] == []),
        ("verifier", routing("verifier", "rabat-sale"), plan_chat, "verifier", lambda r: r["verdict"] == "legend"),
        ("planifier, city fes", routing("planifier", "fes"), plan_chat, "planifier",
         lambda r: r["plan_refusal"] is None and 0 < len(r["stops"]) <= 5 and r["card_ids"] == r["stops"]),
        ("decomposer -> planifier (MVP), no city", routing("decomposer"), plan_chat, "planifier",
         lambda r: r["plan_refusal"] == "P1" and r["stops"] == [] and "agent_not_built" not in r["fallbacks"]),
        ("hors_sujet", routing("hors_sujet"), plan_chat, "hors_sujet", lambda r: r["text"] == wf.messages["off_topic"]["fr"]),
        ("low confidence -> raconter", routing("planifier", "fes", 0.5), plan_chat, "raconter",
         lambda r: "low_confidence" in r["fallbacks"]),
        ("coordinator error -> raconter", None, plan_chat, "raconter", lambda r: "coordinator_error" in r["fallbacks"]),
        ("planifier LLMError -> unavailable", routing("planifier", "fes"), broken_chat, "planifier",
         lambda r: "agent_error" in r["fallbacks"] and r["text"] == wf.messages["unavailable"]["fr"]),
    ]
    for label, rt, chat_fn, want_agent, check in cases:
        coord.next = rt
        planifier_module.chat = chat_fn
        comparer_module.chat = broken_compare if "LLMError" in label and "comparer" in label else compare_chat
        r = wf.run("question de test")
        ok = r["agent"] == want_agent and check(r)
        print(f"{'OK  ' if ok else 'FAIL'} {label}: agent={r['agent']} fallbacks={r['fallbacks']} "
              f"refusal={r.get('plan_refusal', '-')} stops={r.get('stops', '-')}")
    # "continue the journey" (added by the workflow after Raconter)
    coord.next = routing("raconter", "rabat-sale")
    r = wf.run("question de test")
    chellah = wf.cards["chellah"].meta
    ok = (r["next"] == {"id": chellah.leads_to, "name": wf.cards[chellah.leads_to].meta.name}
          and r["bridge"] == chellah.bridge and r["text"] == "story")
    print(f"{'OK  ' if ok else 'FAIL'} journey after raconter: next={r['next']} (text unchanged)")
    for label, card, answered, rt, want_none in [
            ("last card jardin-majorelle -> no next", "jardin-majorelle", True, routing("raconter", "marrakech"), True),
            ("raconter not answered -> no next", "chellah", False, routing("raconter", "rabat-sale"), True),
            ("filtrer -> no next", "chellah", True, routing("filtrer", "rabat-sale"), True),
            ("coordinator error -> raconter: next given", "chellah", True, None, False)]:
        story.card_id, story.answered, coord.next = card, answered, rt
        r = wf.run("question de test")
        ok = (r["next"] is None and r["bridge"] is None) if want_none else r["next"] is not None
        print(f"{'OK  ' if ok else 'FAIL'} journey {label}: next={r['next']}")
    story.card_id, story.answered = "chellah", True
    print("prompt SHAs logged:", sorted(wf.prompt_shas))
    rec = json.loads(wf.logger.jsonl_path.read_text(encoding="utf-8").splitlines()[2])   # case 3: comparer
    ok = (rec["agent"] == "comparer" and rec["compare_refusal"] is None and rec["aspect"] == "price"
          and rec["card_ids"] == ["chellah", "kasbah-oudayas"] and rec["comparer_prompt_sha"])
    print(f"{'OK  ' if ok else 'FAIL'} comparer fields in the JSONL log")

    # routing fix: a card named in the question overrides the coordinator's city (fake coordinator outputs)
    v02 = "Is it true that Bab Boujloud dates from the Middle Ages?"   # v1_a: coordinator said chefchaouen
    v13 = "Is it true that Jimi Hendrix used to sit at Café Hafa?"    # v1_a: coordinator said chefchaouen
    override_cases = [   # (label, question, fake routing, expected final city, override expected)
        ("v02 chefchaouen -> fes", v02, routing("verifier", "chefchaouen"), "fes", True),
        ("v13 chefchaouen -> tangier", v13, routing("verifier", "chefchaouen"), "tangier", True),
        ("coordinator already right: no override", v02, routing("verifier", "fes"), "fes", False),
        ("coordinator city null -> tangier", v13, routing("verifier", None), "tangier", True),
        ("two cities named: coordinator kept", "Jardin Majorelle ou Café Hafa ?",
         routing("comparer", "marrakech"), "marrakech", False),
        ("hors_sujet: never overridden", v13, routing("hors_sujet", None), None, False),
    ]
    planifier_module.chat = plan_chat
    for label, question, rt, want_city, want_override in override_cases:
        coord.next = rt
        r = wf.run(question)
        ok = r["routing"].city == want_city and bool(r["city_override"]) == want_override
        print(f"{'OK  ' if ok else 'FAIL'} override {label}: city={r['routing'].city} "
              f"override={r['city_override']} agent={r['agent']}")


if __name__ == "__main__":
    import sys
    if "--offline" in sys.argv:
        offline_router_test()
        sys.exit()

    class _BrokenCoordinator:
        def classify(self, question: str) -> Routing:
            raise LLMError("simulated coordinator failure")

    workflow = Workflow()
    print(MERMAID)   # diagram for the report

    broken = Workflow(coordinator=_BrokenCoordinator(), raconter=workflow.raconter,
                      logger=workflow.logger)  # reuse: one Qdrant client, one log
    tests = [   # (workflow, question): one per path
        (workflow, "Raconte-moi l'histoire du Chellah."),                   # raconter, city from coordinator
        (workflow, "Tell me about the Hassan Tower."),                      # language from coordinator
        (workflow, "Quels monuments sont gratuits à Rabat ?"),              # filtrer (built): a list
        (workflow, "Is it true that feeding the Chellah eels helps women have children?"),  # verifier (built): legend expected
        (workflow, "What are the best things to see in Fez?"),             # filtrer, city fes (has cards since the Fès batch)
        (workflow, "What's the weather like in London?"),                   # hors_sujet, fixed message
        (workflow, "¿Cuál es la capital de Australia?"),                    # hors_sujet, in Spanish
        (broken, "Raconte-moi l'histoire de la Kasbah des Oudayas."),       # coordinator_error -> raconter, default fr
    ]
    for i, (wf, question) in enumerate(tests):
        if i:
            time.sleep(20)   # stay under Groq's tokens-per-minute limit for the 120b
        r = wf.run(question)
        routing = r["routing"].model_dump() if r["routing"] else None
        print(f"\n=== {question}")
        print(f"agent={r['agent']}  chosen={r['chosen_agent']}  fallbacks={r['fallbacks']}  "
              f"answered={r['answered']}  cards={r.get('card_ids')}  "
              f"verdict={r.get('verdict', '-')}  bm25_weight={r.get('bm25_weight', '-')}  {r['latency_s']}s")
        print(f"routing={routing}")
        if r["errors"]:
            print(f"errors={r['errors']}")
        print(r["text"][:300])
    workflow.raconter.retriever.client.close()
