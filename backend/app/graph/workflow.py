import hashlib
import time
from dataclasses import asdict
from pathlib import Path
from typing import TypedDict

import yaml

from app.agents.coordinator import PROMPT_PATH as COORDINATOR_PROMPT
from app.agents.coordinator import CONFIDENCE_THRESHOLD, Coordinator, Routing, choose_agent
from app.agents.filtrer import PROMPT_PATH as FILTRER_PROMPT
from app.agents.filtrer import Filtrer
from app.agents.raconter import PROMPT_PATH as RACONTER_PROMPT
from app.agents.raconter import Raconter
from app.db.routing_log import RoutingLogger
from app.llm.client import LLMError
from app.rag.retriever import bm25_weight_for

MESSAGES_PATH = Path(__file__).resolve().parents[1] / "prompts" / "messages.yaml"
BUILT_AGENTS = {"raconter", "filtrer"}   # agents that exist today; any other agent falls back to raconter
DEFAULT_LANGUAGE = "fr"       # only used when the coordinator fails; the API will pass the UI language

# The flow, for the report (was drawn by LangGraph's draw_mermaid before it was blocked).
MERMAID = """graph TD;
    __start__ --> coordinator;
    coordinator -.-> raconter;
    coordinator -.-> filtrer;
    coordinator -.-> hors_sujet;
    raconter --> __end__;
    filtrer --> __end__;
    hors_sujet --> __end__;"""


class State(TypedDict, total=False):
    question: str
    default_language: str
    routing: Routing | None   # None when the coordinator failed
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
    bm25_weight: float        # retrieval weight used by raconter (1.0 = plain RRF)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


class Workflow:
    def __init__(self, coordinator: Coordinator | None = None, raconter: Raconter | None = None,
                 logger: RoutingLogger | None = None, filtrer: Filtrer | None = None):
        self.coordinator = coordinator or Coordinator()
        self.raconter = raconter or Raconter()
        self.filtrer = filtrer or Filtrer()
        self.logger = logger or RoutingLogger()
        # read right after the agents loaded their prompts, so they describe what is running
        self.prompt_shas = {"coordinator_prompt_sha": _sha(COORDINATOR_PROMPT),
                            "raconter_prompt_sha": _sha(RACONTER_PROMPT),
                            "filtrer_prompt_sha": _sha(FILTRER_PROMPT)}
        self.messages = yaml.safe_load(MESSAGES_PATH.read_text(encoding="utf-8"))
        # agent name -> node; the coordinator node always runs first
        self.nodes = {"raconter": self._raconter, "filtrer": self._filtrer,
                      "hors_sujet": self._off_topic}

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

        fallbacks = list(state["fallbacks"])
        if routing.confidence < CONFIDENCE_THRESHOLD:
            fallbacks.append("low_confidence")
        chosen = choose_agent(routing)
        agent = chosen
        if chosen != "hors_sujet" and chosen not in BUILT_AGENTS:
            agent = "raconter"
            fallbacks.append("agent_not_built")
        return {"routing": routing, "chosen_agent": chosen, "agent": agent, "fallbacks": fallbacks}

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

    def _off_topic(self, state: State) -> dict:
        return {"text": self.messages["off_topic"][self._language(state)], "answered": False,
                "sources": [], "card_id": None, "card_ids": []}

    def run(self, question: str, default_language: str = DEFAULT_LANGUAGE) -> dict:
        start = time.perf_counter()
        result: State = {"question": question, "default_language": default_language,
                         "fallbacks": [], "errors": []}
        result.update(self._coordinate(result))              # coordinator node
        result.update(self.nodes[result["agent"]](result))   # conditional edge -> agent node
        result["latency_s"] = round(time.perf_counter() - start, 2)
        result.update(self.prompt_shas)
        try:
            self.logger.log(result)   # a logging failure must never cost the user the answer
        except Exception as e:
            print(f"[workflow] WARNING routing log failed: {type(e).__name__}: {e}")
        return result


if __name__ == "__main__":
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
        (workflow, "Is it true that feeding the Chellah eels helps women have children?"),  # verifier -> agent_not_built
        (workflow, "What are the best things to see in Fez?"),             # filtrer, city fes -> R2 refusal, in English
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
              f"bm25_weight={r.get('bm25_weight', '-')}  {r['latency_s']}s")
        print(f"routing={routing}")
        if r["errors"]:
            print(f"errors={r['errors']}")
        print(r["text"][:300])
    workflow.raconter.retriever.client.close()
