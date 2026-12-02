import re
import time
from dataclasses import dataclass
from pathlib import Path

import yaml

from app.kb.loader import load_cards
from app.llm.client import MODEL_STORYTELLER, chat
from app.rag.chunker import SOURCE_TAGS, Chunk, chunk_card
from app.rag.retriever import Hit, Retriever

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "raconter.yaml"
LANGUAGES = {"fr": "French", "en": "English", "es": "Spanish", "ar": "Arabic"}

TEMPERATURE = 0.5              # some style, but low enough to stay close to the facts
MAX_COMPLETION_TOKENS = 2048   # ~250 words + reasoning; lesson from the 10-token test
REASONING_EFFORT = "low"
NO_ANSWER = "NO_ANSWER"
SPACED_TAG = re.compile(r"\[\s*(S\d+(?:\s*,\s*S\d+)*)\s*\]")         # "[ S1 ,S2 ]" -> "[S1, S2]"
STRAY_TAG = re.compile(r"\s*\[(?!S\d+(?:\s*,\s*S\d+)*\])[^\]]*\]")   # any [...] that is not [S1] / [S1, S3]


@dataclass
class Story:
    text: str
    answered: bool        # False = refusal: no card covers the question
    sources: list[dict]   # cited sources only, answer-local ids: [{"id": "S1", "title": ..., "url": ...}]
    card_id: str | None   # main card (card of the #1 hit), the one the story and bridge come from; None on a refusal
    chunk_ids: list[str]  # what the model saw (all chunks of the main card), in card order
    hit_ids: list[str]    # what the retriever returned, i.e. what decided the vote
    usage: dict
    context: str          # the exact CONTEXT the model saw ("" on an empty-hits refusal)
    bridge: str | None    # the NEXT STOP text the model saw
    raw_text: str         # the model's answer before any cleanup ("" when no API call was made)
    inherited_card: bool = False   # memory: the main card is the previous turn's card (pick_main_card)


def pick_main_card(hits: list[Hit], preferred: str | None = None) -> tuple[str, bool]:
    """Conversation memory (docs/memory_design.md, point 3): the previous turn's card is the main card
    ONLY if it is among the retrieval hits (the top-5); otherwise the normal V1 rule. -> (card_id, inherited)"""
    if preferred and preferred in {h.card_id for h in hits}:
        return preferred, True
    return Raconter._main_card(hits), False


class Raconter:
    def __init__(self, retriever: Retriever | None = None, temperature: float = TEMPERATURE):
        self.retriever = retriever or Retriever()
        self.temperature = temperature
        cards, _ = load_cards()
        self.cards = {c.meta.id: c for c in cards}
        self.card_chunks = {c.meta.id: chunk_card(c) for c in cards}
        self.prompt = yaml.safe_load(PROMPT_PATH.read_text(encoding="utf-8"))

    @staticmethod
    def _main_card(hits: list[Hit]) -> str:
        """Card of the top-ranked hit (rule V1, adopted 2026-11-24 after the pre-registered
        Chefchaouen re-test; was a majority vote over the top k). See CLAUDE.md §3.4."""
        return hits[0].card_id

    def _build_context(self, chunks: list[Chunk]) -> tuple[str, list[dict]]:
        """Renumber per-card source ids (chellah:S1, tour-hassan:S1...) into
        answer-local ids S1..Sn, so every tag in the story is unambiguous."""
        numbers: dict[tuple[str, str], str] = {}
        sources, lines = [], []
        for c in chunks:
            card_sources = {s.id: s for s in self.cards[c.card_id].meta.sources}
            tags = []
            for s in c.sources:
                src = card_sources.get(s)
                if src is None:
                    print(f"[raconter] WARNING {c.id} cites {s}, "
                          f"which is not in the sources of '{c.card_id}'")
                    continue
                key = (c.card_id, s)
                if key not in numbers:
                    numbers[key] = f"S{len(numbers) + 1}"
                    sources.append({"id": numbers[key], "title": src.title, "url": str(src.url)})
                tags.append(numbers[key])
            lines.append(f"- {c.text} [{', '.join(tags)}]" if tags else f"- {c.text}")
        return "\n".join(lines), sources

    def _refusal(self, language: str, chunk_ids: list[str], hit_ids: list[str],
                 usage: dict, context: str, bridge: str | None, raw_text: str) -> Story:
        return Story(text=self.prompt["refusal"][language], answered=False, sources=[],
                     card_id=None, chunk_ids=chunk_ids, hit_ids=hit_ids, usage=usage,
                     context=context, bridge=bridge, raw_text=raw_text)

    def run(self, question: str, language: str = "fr",
            city: str | None = None, k: int = 5, bm25_weight: float = 1.0,
            preferred_card: str | None = None) -> Story:
        hits = self.retriever.search(question, k=k, city=city, bm25_weight=bm25_weight)
        if not hits:
            return self._refusal(language, chunk_ids=[], hit_ids=[], usage={},
                                 context="", bridge=None, raw_text="")

        main_id, inherited = pick_main_card(hits, preferred_card)
        main = self.cards[main_id].meta
        chunks = self.card_chunks[main.id]
        context, sources = self._build_context(chunks)
        bridge = main.bridge
        messages = [
            {"role": "system",
             "content": self.prompt["system"].format(language=LANGUAGES[language])},
            {"role": "user",
             "content": self.prompt["user"].format(
                 question=question, context=context, bridge=bridge or "(none)")},
        ]
        r = chat(messages, model=MODEL_STORYTELLER, temperature=self.temperature,
                 max_completion_tokens=MAX_COMPLETION_TOKENS,
                 reasoning_effort=REASONING_EFFORT)

        text = r.text.replace("【", "[").replace("】", "]")
        text = SPACED_TAG.sub(
            lambda m: "[" + ", ".join(t.strip() for t in m.group(1).split(",")) + "]", text)
        if NO_ANSWER in text:
            refusal = self._refusal(language, chunk_ids=[c.id for c in chunks],
                                    hit_ids=[h.chunk_id for h in hits], usage=r.usage,
                                    context=context, bridge=bridge, raw_text=r.text)
            refusal.inherited_card = inherited
            return refusal

        stray = STRAY_TAG.findall(text)
        if stray:
            print(f"[raconter] removed stray tags: {[t.strip() for t in stray]}")
            text = STRAY_TAG.sub("", text)

        cited = {t.strip() for tags in SOURCE_TAGS.findall(text) for t in tags.split(",")}
        unknown = cited - {s["id"] for s in sources}
        if unknown:
            print(f"[raconter] WARNING story cites unknown tags: {sorted(unknown)}")

        return Story(text=text, answered=True, sources=[s for s in sources if s["id"] in cited],
                     card_id=main.id, chunk_ids=[c.id for c in chunks],
                     hit_ids=[h.chunk_id for h in hits], usage=r.usage,
                     context=context, bridge=bridge, raw_text=r.text, inherited_card=inherited)


if __name__ == "__main__":
    agent = Raconter()
    tests = [
        ("Raconte-moi l'histoire du Chellah.", "fr"),
        ("Tell me about the Hassan Tower.", "en"),
        ("¿Qué puedo ver en la Kasbah de los Oudayas?", "es"),
        ("Pourquoi les femmes nourrissent-elles les anguilles ?", "fr"),  # legend framing
        ("Faut-il payer pour entrer dans la kasbah ?", "fr"),             # main-card vote
    ]
    for i, (question, lang) in enumerate(tests):
        if i:
            time.sleep(20)   # stay under Groq's tokens-per-minute limit for the 120b
        s = agent.run(question, language=lang, city="rabat-sale")
        print(f"\n=== {question} ({lang}) -> main card: {s.card_id}")
        print("hits:", s.hit_ids)
        print("chunks sent:", len(s.chunk_ids))
        print(s.text)
        print(len(s.text.split()), "words")
        print("\nsources:")
        for src in s.sources:
            print(f"  [{src['id']}] {src['title']}")
        print("usage:", s.usage)
    agent.retriever.client.close()
