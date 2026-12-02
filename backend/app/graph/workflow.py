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
from app.memory.session_store import SessionStore, session_hash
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
    session_id: str | None      # memory: chat session (never logged; the log keeps session_hash)
    named_cards: list[str]      # memory: cards city_lookup found in the question (a named card never inherits)
    inherited_city: bool        # memory: the city came from the session's previous answered turn
    inherited_card: bool        # memory: raconter/verifier main card = the previous turn's card (in the top-5)
    preferred_card: str | None  # memory: the previous turn's card, offered to raconter/verifier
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
                 comparer: Comparer | None = None, memory: SessionStore | None = None):
        self.coordinator = coordinator or Coordinator()
        self.raconter = raconter or Raconter()
        self.filtrer = filtrer or Filtrer()
        # Qdrant local allows one client per index: the verifier searches with Raconter's retriever
        self.verifier = verifier or Verifier(retriever=self.raconter.retriever)
        self.planifier = planifier or Planifier()   # reads the cards only: no retriever, no index
        self.comparer = comparer or Comparer()      # reads the cards only: no retriever, no index
        self.logger = logger or RoutingLogger()
        # "is not None": an EMPTY store is falsy (__len__ == 0), so "memory or ..." would replace it
        self.memory = memory if memory is not None else SessionStore()   # memory v1: process memory only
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
                    "errors": state["errors"] + [str(e)], "named_cards": []}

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
                "city_override": override, "named_cards": cards}

    def _inherit(self, state: State) -> dict:
        """Conversation memory v1 (docs/memory_design.md, point 3), decided by CODE after the coordinator.
        FOLLOW-UP = coordinator city null AND no card named (city_lookup) AND a previous answered turn in this
        session AND phase not hors_sujet. A follow-up takes the previous city; raconter / verifier are also
        offered the previous card (used only if it is in their top-5 hits). A coordinator error never
        inherits (no phase to check)."""
        none = {"inherited_city": False, "inherited_card": False, "preferred_card": None}
        routing = state.get("routing")
        prev = self.memory.get(state.get("session_id"))
        if (routing is None or prev is None or routing.city is not None or state.get("named_cards")
                or routing.phase == "hors_sujet"):
            return none
        out = dict(none)
        if prev.city is not None:
            out["routing"] = routing.model_copy(update={"city": prev.city})
            out["inherited_city"] = True
        if state["agent"] in ("raconter", "verifier") and prev.card_id:
            out["preferred_card"] = prev.card_id
        return out

    def _remember(self, state: State) -> None:
        """Store the LAST ANSWERED turn only: city, card, agent, language (no question, no answer text).
        The city is the main card's own city when there is a card (the place decides, even if the routed city
        was inherited or wrong), else the routed city (filtrer, planifier, comparer)."""
        if not state.get("answered") or not state.get("session_id"):
            return
        routing = state.get("routing")
        card_id = state.get("card_id")   # raconter main card / verifier checked card (answered only)
        if card_id in self.cards:
            city = self.cards[card_id].meta.city
        else:
            city = routing.city if routing else None
        self.memory.put(state["session_id"], city=city, card_id=card_id, agent=state["agent"],
                        language=self._language(state))

    def _raconter(self, state: State) -> dict:
        routing = state.get("routing")
        language = self._language(state)
        # weight from the DETECTED language only; coordinator error -> None -> plain RRF
        bm25_weight = bm25_weight_for(routing.language if routing else None)
        try:
            story = self.raconter.run(state["question"], language=language,
                                      city=routing.city if routing else None,
                                      bm25_weight=bm25_weight,
                                      preferred_card=state.get("preferred_card"))
        except LLMError as e:
            return {"text": self.messages["unavailable"][language], "answered": False,
                    "sources": [], "card_id": None, "card_ids": [],
                    "bm25_weight": bm25_weight,
                    "fallbacks": state["fallbacks"] + ["agent_error"],
                    "errors": state["errors"] + [str(e)]}
        return {"text": story.text, "answered": story.answered,
                "sources": story.sources, "card_id": story.card_id,
                "card_ids": [story.card_id] if story.card_id else [],
                "bm25_weight": bm25_weight,
                "inherited_card": bool(getattr(story, "inherited_card", False))}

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
                                  city=routing.city, bm25_weight=bm25_weight,
                                  preferred_card=state.get("preferred_card"))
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
                "bm25_weight": bm25_weight,
                "inherited_card": bool(getattr(v, "inherited_card", False))}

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

    def run(self, question: str, default_language: str = DEFAULT_LANGUAGE,
            session_id: str | None = None) -> dict:
        start = time.perf_counter()
        result: State = {"question": question, "default_language": default_language,
                         "fallbacks": [], "errors": [], "session_id": session_id}
        result.update(self._coordinate(result))              # coordinator node
        result.update(self._inherit(result))                 # memory: code only, coordinator prompt unchanged
        result.update(self.nodes[result["agent"]](result))   # conditional edge -> agent node
        result.update(self._journey(result))                 # added AFTER the agent: Raconter.run unchanged
        self._remember(result)                               # memory: last answered turn of this session
        result["session_hash"] = session_hash(session_id)    # the log keeps the hash, never the id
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


def offline_memory_test() -> int:
    """Conversation memory with NO API call: fake coordinator, fake raconter / verifier / filtrer that apply
    the REAL pick_main_card to fake hits; real city_lookup, real SessionStore (fake clock). -> number of FAILs."""
    import json
    import tempfile
    from types import SimpleNamespace

    from app.agents.raconter import pick_main_card

    fails = 0

    def check(ok: bool, what: str) -> None:
        nonlocal fails
        fails += not ok
        print(f"{'OK  ' if ok else 'FAIL'} memory: {what}")

    def routing(phase, city=None, language="fr"):
        return Routing(phase=phase, city=city, activity=None, language=language, confidence=0.9)

    fake = {"routing": None, "hits": [], "answered": True, "seen": {}}

    class FakeCoordinator:
        def classify(self, question):
            if fake["routing"] is None:
                raise LLMError("simulated coordinator failure")
            return fake["routing"]

    def card_agent(kind):
        def run(question, language="fr", city=None, bm25_weight=1.0, preferred_card=None, **kw):
            fake["seen"] = {"city": city, "preferred_card": preferred_card}
            hits = [SimpleNamespace(card_id=c) for c in fake["hits"]]
            card, inherited = pick_main_card(hits, preferred_card)
            common = dict(text=kind, answered=fake["answered"], sources=[], card_id=card, inherited_card=inherited)
            if kind == "verifier":
                return SimpleNamespace(**common, verdict="true", model_verdict="true", evidence=[],
                                       model_evidence=[], flags=[])
            return SimpleNamespace(**common)
        return run

    def filtrer_run(question, language="fr", city=None, activity=None):
        fake["seen"] = {"city": city, "preferred_card": None}
        return SimpleNamespace(text="list", answered=True, sources=[], card_ids=[], items=[], refusal=None)

    now = [0.0]
    memory = SessionStore(clock=lambda: now[0])
    wf = Workflow(coordinator=FakeCoordinator(),
                  raconter=SimpleNamespace(run=card_agent("raconter"), retriever=None),
                  verifier=SimpleNamespace(run=card_agent("verifier")),
                  filtrer=SimpleNamespace(run=filtrer_run),
                  logger=RoutingLogger(Path(tempfile.mkdtemp(prefix="memory_offline_"))), memory=memory)
    A, B = "a" * 32, "b" * 32

    def turn(question, rt, hits=(), session=A, answered=True):
        fake.update(routing=rt, hits=list(hits), answered=answered)
        return wf.run(question, session_id=session)

    # 1. follow-up: city AND card inherited (raconter)
    turn("Raconte-moi l'histoire du Chellah.", routing("raconter", "rabat-sale"), ["chellah"])
    r = turn("Et combien coûte l'entrée ?", routing("raconter"), ["tour-hassan", "chellah"])
    check(r["routing"].city == "rabat-sale" and r["inherited_city"] and r["inherited_card"]
          and r["card_id"] == "chellah" and fake["seen"]["city"] == "rabat-sale",
          f"follow-up inherits city + card (chellah in top-5, not #1): city={r['routing'].city} card={r['card_id']}")
    # 2. previous card NOT in the hits -> normal V1 card, city still inherited
    r = turn("Et combien coûte l'entrée ?", routing("raconter"), ["tour-hassan", "mausolee-mohammed-v"])
    check(r["inherited_city"] and not r["inherited_card"] and r["card_id"] == "tour-hassan",
          f"previous card not in top-5 -> V1 card: card={r['card_id']}")
    # memory now holds tour-hassan (last answered turn)
    # 3. a NAMED card never inherits (m08): city_lookup finds the kasbah des Oudayas
    r = turn("Et la kasbah des Oudayas ?", routing("raconter"), ["tour-hassan", "kasbah-oudayas"])
    check(not r["inherited_city"] and not r["inherited_card"] and fake["seen"]["preferred_card"] is None
          and r["routing"].city == "rabat-sale" and r["card_id"] == "tour-hassan",
          "named card (kasbah des Oudayas): nothing inherited, city from city_lookup, preferred card not offered")
    # 4. a named CITY never inherits (coordinator city set)
    turn("Raconte-moi la Tour Hassan.", routing("raconter", "rabat-sale"), ["tour-hassan"])
    r = turn("Et à Fès, que voir ?", routing("raconter", "fes"), ["medina-fes"])
    check(not r["inherited_city"] and not r["inherited_card"] and r["routing"].city == "fes",
          "named city (fes): nothing inherited")
    # 5. hors_sujet never inherits
    r = turn("Quel temps fera-t-il demain à Paris ?", routing("hors_sujet"))
    check(r["agent"] == "hors_sujet" and not r["inherited_city"] and r["routing"].city is None,
          "hors_sujet: nothing inherited")
    # 6. coordinator error never inherits
    r = turn("Et l'entrée ?", None, ["medina-fes"])
    check("coordinator_error" in r["fallbacks"] and not r["inherited_city"] and not r["inherited_card"],
          "coordinator error: nothing inherited")
    # 7. session isolation (m12): another session sees nothing
    turn("Tell me about the Chellah.", routing("raconter", "rabat-sale", "en"), ["chellah"], session=A)
    r = turn("How much is the entrance?", routing("raconter", None, "en"), ["chellah"], session=B)
    check(not r["inherited_city"] and not r["inherited_card"] and r["routing"].city is None,
          "new session id: nothing inherited (no leak)")
    # 8. no session id at all: nothing stored, nothing inherited
    before = len(memory)
    turn("Raconte-moi le Chellah.", routing("raconter", "rabat-sale"), ["chellah"], session=None)
    r = turn("Et l'entrée ?", routing("raconter"), ["chellah"], session=None)
    check(len(memory) == before and not r["inherited_city"], "no session id: nothing stored or inherited")
    # 9. filtrer -> planifier-like follow-up: only the CITY (m06 / m07 shape)
    turn("Que peut-on visiter à Chefchaouen ?", routing("filtrer", "chefchaouen"), session=B)
    r = turn("Lesquels sont gratuits ?", routing("filtrer"), session=B)
    check(r["inherited_city"] and not r["inherited_card"] and fake["seen"]["city"] == "chefchaouen",
          "filtrer follow-up: city only")
    # 10. raconter -> verifier: card offered to the verifier (m04 shape)
    turn("Raconte-moi la légende des grottes d'Hercule.", routing("raconter", "tangier"), ["grottes-hercule"], session=B)
    r = turn("Est-il vrai qu'il y aurait séjourné ?", routing("verifier"), ["cap-spartel", "grottes-hercule"], session=B)
    check(r["agent"] == "verifier" and r["inherited_card"] and r["checked_card_id"] == "grottes-hercule",
          f"raconter -> verifier: checked card inherited ({r['checked_card_id']})")
    # 11. an UNANSWERED turn is not stored: memory keeps the last answered one
    turn("Raconte-moi Bab Boujloud.", routing("raconter", "fes"), ["bab-boujloud"], session=B, answered=False)
    r = turn("Et l'entrée ?", routing("raconter"), ["grottes-hercule"], session=B)
    check(r["routing"].city == "tangier" and r["card_id"] == "grottes-hercule",
          "unanswered turn not remembered (still tangier / grottes-hercule)")
    # 12. coordinator gave no city but the card is known: the card's city is remembered (fresh session C)
    C = "c" * 32
    turn("Tell me about the Koutoubia.", routing("raconter", None, "en"), ["koutoubia"], session=C)
    r = turn("Is that legend true?", routing("verifier", None, "en"), ["koutoubia"], session=C)
    check(r["routing"].city == "marrakech" and r["inherited_card"], "turn 1 without city: card's city remembered")
    # 13. expiry: 30 min + 1 s later nothing is inherited
    now[0] += 30 * 60 + 1
    r = turn("Et l'entrée ?", routing("raconter"), ["koutoubia"], session=C)
    check(not r["inherited_city"] and not r["inherited_card"], "expired after 30 min: nothing inherited")
    # 13b. stored city = the card's city, even when the routed city was inherited (stale-city case)
    turn("Raconte-moi la légende des grottes d'Hercule.", routing("raconter", "tangier"), ["grottes-hercule"], session=C)
    turn("Tell me about the Koutoubia.", routing("raconter", None, "en"), ["koutoubia"], session=C)
    check(memory.get(C).city == "marrakech", f"stored city follows the card: {memory.get(C).city}")
    # 14. log: session hash, flags, never the id
    lines = wf.logger.jsonl_path.read_text(encoding="utf-8").splitlines()
    rec = json.loads(lines[1])
    check(rec["session_hash"] == session_hash(A) and rec["inherited_city"] is True and rec["inherited_card"] is True
          and all(A not in line and B not in line for line in lines),
          "JSONL: session_hash + flags logged, the session id never")
    print(f"\nworkflow memory offline: {'all OK' if not fails else f'{fails} FAIL'}")
    return fails


if __name__ == "__main__":
    import sys
    if "--offline" in sys.argv:
        offline_router_test()
        print()
        sys.exit(1 if offline_memory_test() else 0)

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
