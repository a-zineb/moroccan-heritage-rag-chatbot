"""Filtrer agent: a short list of places in ONE city that match the question's criteria.

Step 1 (code): candidates = every card of routing.city (the only hard filter).
Step 2 (one gpt-oss-20b call, strict json_schema): the model picks among the candidates,
using their activities, profiles, preview and "Infos pratiques" bullets.
The text of the answer is built by code from the model's picks, not written by the model.
"""
import time
from dataclasses import dataclass
from pathlib import Path
from typing import get_args

import yaml
from pydantic import BaseModel, ValidationError

from app.agents.raconter import LANGUAGES
from app.kb.loader import load_cards
from app.kb.schema import Card, City
from app.llm.client import MODEL_COORDINATOR, LLMError, chat
from app.rag.chunker import chunk_card

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "filtrer.yaml"
MODEL = MODEL_COORDINATOR      # gpt-oss-20b: selection, not storytelling; spares the 120b's token budget
TEMPERATURE = 0.0
MAX_COMPLETION_TOKENS = 2048   # up to 7 short reasons + low reasoning
REASONING_EFFORT = "low"
PRACTICAL = "Infos pratiques"
FALLBACK_LANGUAGE = "fr"
ROUTE = list(get_args(City))   # the Literal is already in route order: tangier ... marrakech


class _Pick(BaseModel):        # what the model must return (checked by Pydantic, like the coordinator)
    card_id: str
    reason: str
    sources: list[str]


class _Selection(BaseModel):
    items: list[_Pick]


@dataclass
class FilterItem:
    card_id: str
    name: str
    city: str
    reason: str
    sources: list[str]         # answer-local ids after renumbering, e.g. ["S1", "S2"]


@dataclass
class FilterResult:
    text: str
    answered: bool             # False = refusal
    refusal: str | None        # "R1" no city, "R2" no cards for the city, "R3" nothing matches, None
    items: list[FilterItem]
    card_ids: list[str]        # selected cards, in the model's order
    sources: list[dict]        # cited sources only: [{"id": "S1", "title": ..., "url": ...}]
    candidate_ids: list[str]   # what the model could choose from
    usage: dict
    finish_reason: str | None  # None when no call was made
    context: str               # exactly what the model saw ("" when no call was made)
    raw_text: str              # the model's JSON before any check ("" when no call was made)


class Filtrer:
    def __init__(self):
        cards, errors = load_cards()
        for path, e in errors:   # a broken card must not silently vanish from a list
            print(f"[filtrer] WARNING card not loaded, missing from every list: "
                  f"{path.parent.name}/{path.name}: {e}")
        self.cards = {c.meta.id: c for c in cards}
        self.prompt = yaml.safe_load(PROMPT_PATH.read_text(encoding="utf-8"))

    def _lang(self, language: str) -> str:
        """Messages and city names exist for fr/en/es/ar; anything else falls back to fr."""
        return language if language in self.prompt["intro"] else FALLBACK_LANGUAGE

    def _city_name(self, city: str, language: str) -> str:
        return self.prompt["city_names"][city][language]

    def _refusal(self, kind: str, language: str, city: str | None, candidate_ids=(),
                 usage=None, finish_reason=None, context="", raw_text="") -> FilterResult:
        key = {"R1": "no_city", "R2": "no_cards", "R3": "no_match"}[kind]
        covered = [c for c in ROUTE if any(card.meta.city == c for card in self.cards.values())]
        text = self.prompt[key][language].format(
            city=self._city_name(city, language) if city else "",
            cities=", ".join(self._city_name(c, language) for c in covered))
        return FilterResult(text=text, answered=False, refusal=kind, items=[], card_ids=[],
                            sources=[], candidate_ids=list(candidate_ids), usage=usage or {},
                            finish_reason=finish_reason, context=context, raw_text=raw_text)

    def _build_context(self, candidates: list[Card]) -> tuple[str, list[dict], dict[str, str]]:
        """One block per candidate. Source tags are renumbered across the whole context
        (kasbah-oudayas:S9 -> S5) so every tag is unambiguous; owner[tag] = card id."""
        numbers: dict[tuple[str, str], str] = {}
        sources, owner, blocks = [], {}, []
        for card in candidates:
            m = card.meta
            card_sources = {s.id: s for s in m.sources}
            lines = [f"CARD {m.id} — {m.name}",
                     f"activities: {', '.join(m.activities)}",
                     f"profiles: {', '.join(m.profiles)}",
                     f"preview: {m.preview}",
                     "practical:"]
            prefix = f"{m.name} ({m.city}) — {PRACTICAL} : "   # the chunker's header, not needed here
            for ch in chunk_card(card):
                if ch.section != PRACTICAL:
                    continue
                tags = []
                for s in ch.sources:
                    if s not in card_sources:
                        print(f"[filtrer] WARNING {ch.id} cites {s}, which is not in the sources of '{m.id}'")
                        continue
                    if (m.id, s) not in numbers:
                        tag = f"S{len(numbers) + 1}"
                        numbers[(m.id, s)] = tag
                        owner[tag] = m.id
                        src = card_sources[s]
                        sources.append({"id": tag, "title": src.title, "url": str(src.url)})
                    tags.append(numbers[(m.id, s)])
                text = ch.text.removeprefix(prefix)
                lines.append(f"- {text} [{', '.join(tags)}]" if tags else f"- {text}")
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks), sources, owner

    @staticmethod
    def _response_format(candidate_ids: list[str]) -> dict:
        """Strict schema; card_id is an enum of THIS request's candidates, so the model
        cannot name a place that is not in the context."""
        item = {"type": "object",
                "properties": {"card_id": {"type": "string", "enum": candidate_ids},
                               "reason": {"type": "string"},
                               "sources": {"type": "array", "items": {"type": "string"}}},
                "required": ["card_id", "reason", "sources"],
                "additionalProperties": False}
        return {"type": "json_schema",
                "json_schema": {"name": "selection", "strict": True,
                                "schema": {"type": "object",
                                           "properties": {"items": {"type": "array", "items": item}},
                                           "required": ["items"],
                                           "additionalProperties": False}}}

    def run(self, question: str, language: str = "fr", city: str | None = None,
            activity: str | None = None) -> FilterResult:
        language = self._lang(language)
        if city is None:
            return self._refusal("R1", language, None)                       # no LLM call
        candidates = [c for c in self.cards.values() if c.meta.city == city]
        if not candidates:
            return self._refusal("R2", language, city)                       # no LLM call
        candidate_ids = [c.meta.id for c in candidates]

        context, sources, owner = self._build_context(candidates)
        messages = [
            {"role": "system", "content": self.prompt["system"].format(language=LANGUAGES[language])},
            {"role": "user", "content": self.prompt["user"].format(
                question=question, activity=activity or "none", candidates=context)},
        ]
        r = chat(messages, model=MODEL, temperature=TEMPERATURE,
                 max_completion_tokens=MAX_COMPLETION_TOKENS, reasoning_effort=REASONING_EFFORT,
                 response_format=self._response_format(candidate_ids))
        try:
            selection = _Selection.model_validate_json(r.text)
        except ValidationError as e:
            raise LLMError(f"Filtrer returned an invalid selection: {e}") from e

        # checks in code: known card of this city, no duplicate, each tag owned by that card
        picks, seen = [], set()
        for p in selection.items:
            if p.card_id not in candidate_ids or p.card_id in seen:
                continue
            seen.add(p.card_id)
            good = [s for s in p.sources if owner.get(s) == p.card_id]
            if len(good) < len(p.sources):
                print(f"[filtrer] dropped tags {sorted(set(p.sources) - set(good))} on {p.card_id}")
            picks.append((p, good))
        if not picks:
            return self._refusal("R3", language, city, candidate_ids, r.usage,
                                 r.finish_reason, context, r.text)

        # renumber the cited tags S1..Sn in order of appearance (the context numbering has gaps)
        new_id: dict[str, str] = {}
        for _, good in picks:
            for s in good:
                new_id.setdefault(s, f"S{len(new_id) + 1}")
        by_id = {s["id"]: s for s in sources}
        cited = [{**by_id[old], "id": new} for old, new in new_id.items()]

        items, lines = [], [self.prompt["intro"][language].format(city=self._city_name(city, language))]
        for p, good in picks:
            m = self.cards[p.card_id].meta
            tags = [new_id[s] for s in good]
            items.append(FilterItem(m.id, m.name, m.city, p.reason.strip(), tags))
            lines.append(f"- **{m.name}** — {p.reason.strip()}" + (f" [{', '.join(tags)}]" if tags else ""))

        return FilterResult(text="\n".join(lines), answered=True, refusal=None, items=items,
                            card_ids=[i.card_id for i in items], sources=cited,
                            candidate_ids=candidate_ids, usage=r.usage,
                            finish_reason=r.finish_reason, context=context, raw_text=r.text)


if __name__ == "__main__":
    agent = Filtrer()
    tests = [   # (question, language, city, activity): R1 and R2 make no API call, f01 makes one
        ("¿Qué monumentos gratuitos hay en Marruecos?", "es", None, None),
        ("Free monuments in Morocco?", "xx", None, None),          # unknown language -> French, no API call
        ("What are the best things to see in Fez?", "en", "fes", "histoire_monuments"),
        ("Quels monuments sont gratuits à Rabat ?", "fr", "rabat-sale", "histoire_monuments"),
    ]
    for question, lang, city, activity in tests:
        start = time.perf_counter()
        f = agent.run(question, language=lang, city=city, activity=activity)
        print(f"\n=== {question}  -> refusal={f.refusal}  cards={f.card_ids}  "
              f"{time.perf_counter() - start:.2f}s")
        if f.finish_reason is not None:   # an API call was made
            print(f"finish_reason={f.finish_reason}  usage={f.usage}")
            print("\n--- CONTEXT the model saw ---")
            print(f.context)
            print("--- raw model JSON ---")
            print(f.raw_text)
            print("--- answer ---")
        print(f.text)
        for s in f.sources:
            print(f"  [{s['id']}] {s['title']}")
