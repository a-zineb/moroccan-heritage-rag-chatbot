"""Vérifier agent: is a claim true, false, a legend, debated, or not in my sources?

Step 1 (code): retrieval on the question (city filter; BM25 weight passed by the workflow, variant e).
        The main card is the card of the #1 hit: the SAME function as Raconter (rule V1), so a GUARD
        revert to the majority vote applies to both agents.
Step 2 (one gpt-oss-20b call, strict json_schema): a verdict + the ids of the bullets of THAT card
        that support it. evidence is an enum of the card's chunk ids: the model can't cite a bullet
        that doesn't exist.
Step 3 (code): a verdict must be backed by bullets of the right section (check_verdict), otherwise
        it is downgraded to not_in_sources and flagged inconsistent_verdict.
Step 4 (code, v2): the WHOLE answer is built by code (build_answer): a fixed verdict sentence
        (messages.yaml) + the evidence bullets quoted word for word in French. No model text reaches
        the answer (v1_a: the free explanation changed the card's words, v08 / v11).
"""
import argparse
from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError

from app.agents.raconter import LANGUAGES, Raconter, pick_main_card
from app.kb.loader import load_cards
from app.llm.client import MODEL_COORDINATOR, LLMError, chat
from app.rag.chunker import Chunk, chunk_card
from app.rag.retriever import Retriever

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "verifier.yaml"
MESSAGES_PATH = PROMPT_PATH.with_name("messages.yaml")   # not imported from workflow: circular import
MODEL = MODEL_COORDINATOR      # gpt-oss-20b first (decision 5); documented alternative: the 120b storyteller
TEMPERATURE = 0.0
MAX_COMPLETION_TOKENS = 2048   # short JSON + low reasoning
REASONING_EFFORT = "low"
FALLBACK_LANGUAGE = "fr"
VERDICTS = ["true", "false", "legend", "debated", "not_in_sources"]
LEGEND = "Légendes"
FACT_SECTIONS = {"Faits", "Infos pratiques"}


class _Answer(BaseModel):        # what the model must return
    verdict: str
    evidence: list[str]


@dataclass
class VerifyResult:
    text: str
    answered: bool               # False when the final verdict is not_in_sources
    verdict: str                 # final verdict, after the code check
    model_verdict: str | None    # what the model said (None when no call was made)
    model_evidence: list[str]    # the bullet ids the model gave
    evidence: list[str]          # chunk ids quoted in the answer ([] for not_in_sources)
    flags: list[str]             # ["inconsistent_verdict"] when the code downgraded the verdict
    downgrade_reason: str | None
    card_id: str | None          # main card that was checked (None when retrieval found nothing)
    sources: list[dict]          # cited sources only, renumbered S1..Sn
    hit_ids: list[str]
    usage: dict
    finish_reason: str | None
    context: str                 # exactly what the model saw
    raw_text: str
    inherited_card: bool = False   # memory: the checked card is the previous turn's card (pick_main_card)


def build_answer(verdict: str, language: str, quoted: list[str], messages: dict) -> str:
    """The whole answer text, from fixed sentences and card bullets only (v2).
    not_in_sources: its fixed message, no bullets."""
    if verdict == "not_in_sources":
        return messages["verdicts"]["not_in_sources"][language]
    return "\n".join([messages["verdicts"][verdict][language], "",
                      messages["guide_text"][language], *quoted])


def check_verdict(verdict: str, evidence: list[str],
                  section_of: dict[str, str]) -> tuple[str, list[str], str | None]:
    """Code rule (decision 3, point 1): returns (final verdict, bullets to quote, why it was
    downgraded or None). section_of maps every chunk id of the main card to its section.
    - legend needs >= 1 Légendes bullet; its non-legend bullets are not quoted;
    - true / false / debated must cite NO Légendes bullet and >= 1 Faits / Infos pratiques bullet;
    - anything else -> not_in_sources (the caller flags inconsistent_verdict)."""
    if verdict == "not_in_sources":
        return verdict, [], None
    if not evidence:
        return "not_in_sources", [], f"{verdict} without evidence"
    legend = [e for e in evidence if section_of[e] == LEGEND]
    if verdict == "legend":
        if not legend:
            return "not_in_sources", [], "legend cites no Légendes bullet"
        return verdict, legend, None
    if legend:
        return "not_in_sources", [], f"{verdict} cites Légendes bullets {legend}"
    if not any(section_of[e] in FACT_SECTIONS for e in evidence):
        return "not_in_sources", [], f"{verdict} cites no Faits / Infos pratiques bullet"
    return verdict, evidence, None


class Verifier:
    def __init__(self, retriever: Retriever | None = None):
        cards, errors = load_cards()
        for path, e in errors:
            print(f"[verifier] WARNING card not loaded: {path.parent.name}/{path.name}: {e}")
        self.cards = {c.meta.id: c for c in cards}
        self.card_chunks = {cid: chunk_card(c) for cid, c in self.cards.items()}
        # Qdrant local allows ONE client per index: the workflow will pass Raconter's retriever
        self.retriever = retriever or Retriever()
        self.prompt = yaml.safe_load(PROMPT_PATH.read_text(encoding="utf-8"))
        self.messages = yaml.safe_load(MESSAGES_PATH.read_text(encoding="utf-8"))

    def _lang(self, language: str) -> str:
        return language if language in self.messages["verdicts"]["true"] else FALLBACK_LANGUAGE

    def _bullet(self, ch: Chunk) -> str:
        m = self.cards[ch.card_id].meta
        return ch.text.removeprefix(f"{m.name} ({m.city}) — {ch.section} : ")

    def _build_context(self, card_id: str) -> str:
        """Card name + every bullet with its id and section. No source tags and no preview:
        the model cites bullet ids, and the preview has no source."""
        m = self.cards[card_id].meta
        lines = [f"CARD {m.id} — {m.name} ({m.city})"]
        lines += [f"[{ch.id}] ({ch.section}) {self._bullet(ch)}" for ch in self.card_chunks[card_id]]
        return "\n".join(lines)

    @staticmethod
    def _response_format(chunk_ids: list[str]) -> dict:
        return {"type": "json_schema",
                "json_schema": {"name": "verdict", "strict": True, "schema": {
                    "type": "object",
                    "properties": {
                        "verdict": {"type": "string", "enum": VERDICTS},
                        "evidence": {"type": "array", "items": {"type": "string", "enum": chunk_ids}},
                    },
                    "required": ["verdict", "evidence"],
                    "additionalProperties": False}}}

    def _not_in_sources(self, language: str, **kw) -> VerifyResult:
        return VerifyResult(text=build_answer("not_in_sources", language, [], self.messages), answered=False,
                            verdict="not_in_sources", evidence=[], sources=[], **kw)

    def run(self, question: str, language: str = "fr", city: str | None = None,
            k: int = 5, bm25_weight: float = 1.0, preferred_card: str | None = None) -> VerifyResult:
        language = self._lang(language)
        hits = self.retriever.search(question, k=k, city=city, bm25_weight=bm25_weight)
        if not hits:                                                     # no LLM call
            return self._not_in_sources(language, model_verdict=None, model_evidence=[], flags=[],
                                        downgrade_reason=None, card_id=None, hit_ids=[], usage={},
                                        finish_reason=None, context="", raw_text="")
        card_id, inherited = pick_main_card(hits, preferred_card)   # V1 unless memory's card is in the hits
        chunks = self.card_chunks[card_id]
        section_of = {ch.id: ch.section for ch in chunks}
        context = self._build_context(card_id)
        messages = [
            {"role": "system", "content": self.prompt["system"].format(language=LANGUAGES[language])},
            {"role": "user", "content": self.prompt["user"].format(question=question, card=context)},
        ]
        r = chat(messages, model=MODEL, temperature=TEMPERATURE,
                 max_completion_tokens=MAX_COMPLETION_TOKENS, reasoning_effort=REASONING_EFFORT,
                 response_format=self._response_format(list(section_of)))
        try:
            a = _Answer.model_validate_json(r.text)
        except ValidationError as e:
            raise LLMError(f"Verifier returned an invalid answer: {e}") from e
        if a.verdict not in VERDICTS:
            raise LLMError(f"Verifier returned an unknown verdict: {a.verdict!r}")

        model_evidence = list(dict.fromkeys(e for e in a.evidence if e in section_of))  # known, no duplicates
        final, evidence, why = check_verdict(a.verdict, model_evidence, section_of)
        common = dict(model_verdict=a.verdict, model_evidence=model_evidence,
                      flags=["inconsistent_verdict"] if why else [], downgrade_reason=why,
                      card_id=card_id, hit_ids=[h.chunk_id for h in hits], usage=r.usage,
                      finish_reason=r.finish_reason, context=context, raw_text=r.text,
                      inherited_card=inherited)
        if why:
            print(f"[verifier] inconsistent_verdict on {card_id}: {why}")
        if final == "not_in_sources":
            # fixed text only: the explanation of a not_in_sources answer is where own knowledge
            # would slip in ("in fact, Hendrix came in 1969..."), and there is no bullet to quote
            # (v2: no explanation at all)
            return self._not_in_sources(language, **common)

        # quote the evidence bullets word for word; renumber their source tags S1..Sn
        card_sources = {s.id: s for s in self.cards[card_id].meta.sources}
        by_id = {ch.id: ch for ch in chunks}
        new_id: dict[str, str] = {}
        quoted = []
        for cid in evidence:
            ch = by_id[cid]
            tags = [new_id.setdefault(s, f"S{len(new_id) + 1}") for s in ch.sources if s in card_sources]
            quoted.append(f"> {self._bullet(ch)}" + (f" [{', '.join(tags)}]" if tags else ""))
        sources = [{"id": new, "title": card_sources[old].title, "url": str(card_sources[old].url)}
                   for old, new in new_id.items()]
        text = build_answer(final, language, quoted, self.messages)   # no model text (v2)
        return VerifyResult(text=text, answered=True, verdict=final, evidence=evidence,
                            sources=sources, **common)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true",
                        help="no API call: check_verdict cases + retrieval and context only")
    args = parser.parse_args()

    F, L, P = "x:Faits:0", "x:Légendes:0", "x:Infos pratiques:0"
    sections = {F: "Faits", L: LEGEND, P: "Infos pratiques"}
    cases = [   # (verdict, evidence, expected final verdict, expected quoted bullets)
        ("true", [F], "true", [F]),
        ("true", [], "not_in_sources", []),
        ("true", [L], "not_in_sources", []),
        ("true", [L, F], "not_in_sources", []),           # a fact verdict citing a legend: downgraded
        ("legend", [L], "legend", [L]),
        ("legend", [L, F], "legend", [L]),                # kept, the Faits bullet is not quoted
        ("legend", [F], "not_in_sources", []),
        ("debated", [P], "debated", [P]),
        ("not_in_sources", [F], "not_in_sources", []),
    ]
    for verdict, ev, want, want_q in cases:
        got, quoted, why = check_verdict(verdict, ev, sections)
        ok = "OK  " if (got, quoted) == (want, want_q) else "FAIL"
        print(f"{ok} check_verdict({verdict}, {ev}) -> {got} quote={quoted} why={why}")

    # v2: build_answer, 5 verdicts x 3 languages, fixed text + card bullets only
    msgs = yaml.safe_load(MESSAGES_PATH.read_text(encoding="utf-8"))
    q = ["> bullet A [S1]"]
    for verdict in VERDICTS:
        for lang in ("fr", "en", "es"):
            text = build_answer(verdict, lang, q, msgs)
            ok = text.startswith(msgs["verdicts"][verdict][lang]) and (
                text == msgs["verdicts"][verdict][lang] if verdict == "not_in_sources"
                else text.endswith(q[0]) and msgs["guide_text"][lang] in text)
            print(f"{'OK  ' if ok else 'FAIL'} build_answer({verdict}, {lang})")

    agent = Verifier()
    tests = [   # dev questions, none from verifier_questions.json
        ("Est-il vrai que la Tour Hassan n'a jamais été terminée ?", "fr", "rabat-sale"),
        ("Is it true that the Caves of Hercules have an opening shaped like Africa?", "en", "tangier"),
    ]
    for question, lang, city in tests:
        hits = agent.retriever.search(question, k=5, city=city)
        card_id = Raconter._main_card(hits)
        print(f"\n=== {question}\nhits={[h.chunk_id for h in hits]}\nmain card={card_id}")
        if args.offline:
            print(agent._build_context(card_id))
            continue
        v = agent.run(question, language=lang, city=city)
        print(f"verdict={v.verdict} (model {v.model_verdict}) evidence={v.evidence} flags={v.flags} "
              f"finish_reason={v.finish_reason} usage={v.usage}\n--- raw ---\n{v.raw_text}\n"
              f"--- answer ---\n{v.text}")

    if args.offline:
        # v2: no model string reaches the answer. Fake chat (no API call) puts a canary in an extra
        # "explanation" field AND in evidence; the answer must not contain it.
        import json
        from types import SimpleNamespace
        CANARY = "CANARY-model-text-7f3a"
        question, _, city = tests[0]
        for verdict in VERDICTS:
            def fake_chat(messages, verdict=verdict, **kw):
                ids = kw["response_format"]["json_schema"]["schema"]["properties"]["evidence"]["items"]["enum"]
                want = LEGEND if verdict == "legend" else "Faits"
                ev = [] if verdict == "not_in_sources" else [i for i in ids if f":{want}:" in i][:1]
                body = json.dumps({"verdict": verdict, "evidence": ev + [CANARY], "explanation": CANARY})
                return SimpleNamespace(text=body, usage={}, finish_reason="stop")
            chat = fake_chat          # module level in __main__: run() uses this one
            for lang in ("fr", "en", "es"):
                v = agent.run(question, language=lang, city=city)
                ok = (CANARY not in v.text and v.verdict == verdict
                      and v.text.startswith(msgs["verdicts"][verdict][lang]))
                print(f"{'OK  ' if ok else 'FAIL'} no model text: {verdict}/{lang} -> verdict={v.verdict} "
                      f"evidence={v.evidence} canary_in_answer={CANARY in v.text}")
    agent.retriever.client.close()
