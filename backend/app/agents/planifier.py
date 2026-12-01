"""Planifier agent: an ordered visit plan for ONE city, split into days.

Step 1 (one gpt-oss-20b call, strict json_schema, NO free text): duration, profile, multi_city and,
        when the city is known, stops (an enum of the city's card ids). With no city, a smaller call
        reads only duration / profile / multi_city (decision 7: the multi-city message needs it).
Step 2 (code): multi_city -> fixed message (decision 4); profile = HARD filter (decision 6); at most
        MAX_STOPS[duration] stops (a design rule, not a KB fact); order = the city's leads_to chain;
        the days are split in code.
Step 3 (code): the text is the guide's own French text (decision 8): preview, bridge (only between
        true leads_to neighbours) and the practical bullets of decision 5, quoted word for word.
"""
import argparse
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import get_args

import yaml
from pydantic import BaseModel, ValidationError

from app.agents.filtrer import PROMPT_PATH as FILTRER_PROMPT
from app.agents.filtrer import ROUTE
from app.kb.loader import load_cards
from app.kb.schema import Card, Profile
from app.llm.client import MODEL_COORDINATOR, LLMError, chat
from app.rag.chunker import Chunk, chunk_card

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "planifier.yaml"
MODEL = MODEL_COORDINATOR      # gpt-oss-20b: selection only, no text
TEMPERATURE = 0.0
MAX_COMPLETION_TOKENS = 2048
REASONING_EFFORT = "low"
FALLBACK_LANGUAGE = "fr"
PRACTICAL = "Infos pratiques"
DURATIONS = ["half_day", "one_day", "two_days", "three_days_or_more", "unknown"]
PROFILES = list(get_args(Profile)) + ["none"]
# DESIGN RULE (decision 2), not a knowledge-base fact: how many stops a plan may hold.
MAX_STOPS = {"half_day": 3, "one_day": 5, "unknown": 5, "two_days": 7, "three_days_or_more": 7}
DAYS = {"half_day": 1, "one_day": 1, "unknown": 1, "two_days": 2, "three_days_or_more": 3}
QUOTED_LABELS = ("Horaires", "Durée", "Accès", "Meilleur", "Tarif")   # decision 5 ("Meilleur" = moment / période)


class _Plan(BaseModel):
    duration: str
    profile: str
    multi_city: bool
    stops: list[str] = []      # absent from the no-city schema


@dataclass
class PlanResult:
    text: str
    answered: bool
    refusal: str | None        # "P1" no city, "P2" no cards, "P3" no valid stop, "no_profile", "multi_city", None
    duration: str | None       # the model's duration (None when no call was made)
    duration_defaulted: bool   # unknown -> one day, said in the answer (decision 3)
    profile: str | None
    multi_city: bool
    stops: list[str]           # final stops, in leads_to order
    days: list[list[str]]
    model_stops: list[str]     # what the model chose, before the code rules
    flags: list[str]           # profile_filtered, too_many_stops
    sources: list[dict]
    usage: dict
    finish_reason: str | None
    context: str
    raw_text: str


def leads_to_chain(cards: list[Card]) -> list[str]:
    """Card ids of ONE city in leads_to order, from the card no other card of the city points to."""
    ids = {c.meta.id for c in cards}
    nxt = {c.meta.id: c.meta.leads_to for c in cards}
    starts = sorted(ids - {t for t in nxt.values() if t in ids})
    order, cur = [], starts[0] if starts else sorted(ids)[0]
    while cur in ids and cur not in order:
        order.append(cur)
        cur = nxt[cur]
    missing = sorted(ids - set(order))
    if missing:
        print(f"[planifier] WARNING cards off the leads_to chain, put last: {missing}")
    return order + missing


def plural_form(n: int, language: str) -> str:
    """Which plural form of a fixed sentence to use (CLDR categories, integers only).
    fr / en / es: "one" for 1, else "other".
    ar: "zero" (0), "one" (1), "two" (2), "few" (n % 100 in 3-10, plural noun),
        "many" (n % 100 in 11-99, singular accusative noun), "other" (100, 101, 102, 200...)."""
    if language == "ar":
        if n in (0, 1, 2):
            return {0: "zero", 1: "one", 2: "two"}[n]
        if 3 <= n % 100 <= 10:
            return "few"
        return "many" if 11 <= n % 100 <= 99 else "other"
    return "one" if n == 1 else "other"


def split_days(stops: list[str], n_days: int) -> list[list[str]]:
    """Consecutive slices whose sizes differ by at most 1, earlier days first: 7 over 3 days -> 3 + 2 + 2."""
    if not stops:
        return []
    n = min(n_days, len(stops))
    base, extra = divmod(len(stops), n)
    out, i = [], 0
    for d in range(n):
        size = base + (1 if d < extra else 0)
        out.append(stops[i:i + size])
        i += size
    return out


class Planifier:
    def __init__(self):
        cards, errors = load_cards()
        for path, e in errors:
            print(f"[planifier] WARNING card not loaded: {path.parent.name}/{path.name}: {e}")
        self.cards = {c.meta.id: c for c in cards}
        self.card_chunks = {cid: chunk_card(c) for cid, c in self.cards.items()}
        self.prompt = yaml.safe_load(PROMPT_PATH.read_text(encoding="utf-8"))
        self.city_names = yaml.safe_load(FILTRER_PROMPT.read_text(encoding="utf-8"))["city_names"]  # one copy

    def _lang(self, language: str) -> str:
        return language if language in self.prompt["intro"] else FALLBACK_LANGUAGE

    def _city(self, city: str, language: str) -> str:
        return self.city_names[city][language]

    def _bullet(self, ch: Chunk) -> str:
        m = self.cards[ch.card_id].meta
        return ch.text.removeprefix(f"{m.name} ({m.city}) — {ch.section} : ")

    def _practical(self, card_id: str) -> list[Chunk]:
        """The practical bullets of decision 5, in card order."""
        return [ch for ch in self.card_chunks[card_id]
                if ch.section == PRACTICAL and self._bullet(ch).startswith(QUOTED_LABELS)]

    def _build_context(self, card_ids: list[str]) -> str:
        blocks = []
        for cid in card_ids:
            m = self.cards[cid].meta
            lines = [f"CARD {m.id} — {m.name}", f"profiles: {', '.join(m.profiles)}",
                     f"activities: {', '.join(m.activities)}", f"preview: {m.preview}", "practical:"]
            lines += [f"- {self._bullet(ch)}" for ch in self._practical(cid)]
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks)

    @staticmethod
    def _response_format(card_ids: list[str] | None) -> dict:
        props = {"duration": {"type": "string", "enum": DURATIONS},
                 "profile": {"type": "string", "enum": PROFILES},
                 "multi_city": {"type": "boolean"}}
        if card_ids:
            props["stops"] = {"type": "array", "items": {"type": "string", "enum": card_ids}}
        return {"type": "json_schema", "json_schema": {"name": "plan", "strict": True, "schema": {
            "type": "object", "properties": props, "required": list(props),
            "additionalProperties": False}}}

    def _call(self, question: str, city: str | None, card_ids: list[str] | None):
        context = self._build_context(card_ids) if card_ids else "(no city: no candidates)"
        messages = [{"role": "system", "content": self.prompt["system"]},
                    {"role": "user", "content": self.prompt["user"].format(
                        question=question, city=city or "none", candidates=context)}]
        r = chat(messages, model=MODEL, temperature=TEMPERATURE,
                 max_completion_tokens=MAX_COMPLETION_TOKENS, reasoning_effort=REASONING_EFFORT,
                 response_format=self._response_format(card_ids))
        try:
            plan = _Plan.model_validate_json(r.text)
        except ValidationError as e:
            raise LLMError(f"Planifier returned an invalid plan: {e}") from e
        if plan.duration not in DURATIONS or plan.profile not in PROFILES:
            raise LLMError(f"Planifier returned an unknown value: {plan.duration!r} / {plan.profile!r}")
        return plan, r, context

    def _refusal(self, kind: str, language: str, city: str | None = None, plan: _Plan | None = None,
                 r=None, context: str = "") -> PlanResult:
        key = {"P1": "no_city", "P2": "no_cards", "P3": "no_match",
               "no_profile": "no_profile", "multi_city": "multi_city"}[kind]
        covered = [c for c in ROUTE if any(card.meta.city == c for card in self.cards.values())]
        sep = " → " if kind == "multi_city" else ", "
        text = self.prompt[key][language].format(
            city=self._city(city, language) if city else "",
            cities=sep.join(self._city(c, language) for c in covered))
        return PlanResult(text=text, answered=False, refusal=kind,
                          duration=plan.duration if plan else None, duration_defaulted=False,
                          profile=plan.profile if plan else None,
                          multi_city=plan.multi_city if plan else False, stops=[], days=[],
                          model_stops=list(plan.stops) if plan else [], flags=[], sources=[],
                          usage=r.usage if r else {}, finish_reason=r.finish_reason if r else None,
                          context=context, raw_text=r.text if r else "")

    def run(self, question: str, language: str = "fr", city: str | None = None) -> PlanResult:
        language = self._lang(language)
        if city is None:                       # small call: is it multi-city? (decision 7)
            plan, r, context = self._call(question, None, None)
            return self._refusal("multi_city" if plan.multi_city else "P1", language,
                                 plan=plan, r=r, context=context)
        candidates = [c for c in self.cards.values() if c.meta.city == city]
        if not candidates:
            return self._refusal("P2", language, city)                   # no LLM call
        chain = leads_to_chain(candidates)
        plan, r, context = self._call(question, city, chain)
        return self.finish(language, city, chain, plan, r, context)

    def finish(self, language: str, city: str, chain: list[str], plan: _Plan, r, context: str) -> PlanResult:
        """Every code rule after the call (public so the offline test can feed it a fake plan)."""
        if plan.multi_city:
            return self._refusal("multi_city", language, city, plan, r, context)
        allowed = [c for c in chain if plan.profile == "none" or plan.profile in self.cards[c].meta.profiles]
        if not allowed:
            return self._refusal("no_profile", language, city, plan, r, context)
        model_stops = list(dict.fromkeys(s for s in plan.stops if s in chain))
        picks, flags = [s for s in model_stops if s in allowed], []
        if len(picks) < len(model_stops):
            flags.append("profile_filtered")
        limit = MAX_STOPS[plan.duration]
        if len(picks) > limit:
            picks, flags = picks[:limit], flags + ["too_many_stops"]   # the model's first choices
        if not picks:
            return self._refusal("P3", language, city, plan, r, context)
        stops = [c for c in chain if c in picks]                        # order: leads_to, not the model
        days = split_days(stops, DAYS[plan.duration])
        if flags:
            print(f"[planifier] {flags}: model {model_stops} -> {stops}")
        text, sources = self._render(language, city, plan, stops, days, len(allowed))
        return PlanResult(text=text, answered=True, refusal=None, duration=plan.duration,
                          duration_defaulted=plan.duration == "unknown", profile=plan.profile,
                          multi_city=False, stops=stops, days=days, model_stops=model_stops, flags=flags,
                          sources=sources, usage=r.usage, finish_reason=r.finish_reason,
                          context=context, raw_text=r.text)

    def _plural(self, key: str, n: int, language: str) -> str:
        """The fixed sentence `key` in the right plural form for n (see plural_form). A sentence without
        that form uses "other" (ar "zero" is never needed: stops, places and days are always >= 1)."""
        forms = self.prompt[key][language]
        return forms.get(plural_form(n, language), forms["other"])

    def _render(self, language, city, plan, stops, days, n_allowed) -> tuple[str, list[dict]]:
        T, name = self.prompt, self._city(city, language)
        dur = "one_day" if plan.duration == "unknown" else plan.duration
        lines = [T["intro"][language].format(duration=T["duration_labels"][dur][language], city=name)]
        if plan.duration == "unknown":
            lines.append(T["default_duration"][language])
        if plan.profile != "none" and n_allowed < MAX_STOPS[plan.duration]:
            lines.append(self._plural("only_n", n_allowed, language).format(n=n_allowed, city=name))
        if plan.duration == "three_days_or_more":
            # counts the stops SHOWN (fix after p1_b p07: it used to count the city's cards)
            days_phrase = self._plural("days_count", len(days), language).format(n=len(days))
            lines.append(self._plural("all_places", len(stops), language).format(
                n=len(stops), city=name, days=days_phrase))
        lines += ["", T["guide_text"][language]]

        tags: dict[tuple[str, str], str] = {}
        sources, step = [], 0
        for d, day in enumerate(days, 1):
            if len(days) > 1:
                lines += ["", f"**{T['day'][language].format(n=d)}**"]
            for cid in day:
                step += 1
                m = self.cards[cid].meta
                card_sources = {s.id: s for s in m.sources}
                lines.append(f"{step}. **{m.name}** — {m.preview}")
                for ch in self._practical(cid):
                    t = []
                    for s in ch.sources:
                        if s in card_sources and (cid, s) not in tags:
                            tags[(cid, s)] = f"S{len(tags) + 1}"
                            sources.append({"id": tags[(cid, s)], "title": card_sources[s].title,
                                            "url": str(card_sources[s].url)})
                        if s in card_sources:
                            t.append(tags[(cid, s)])
                    lines.append(f"   > {self._bullet(ch)}" + (f" [{', '.join(t)}]" if t else ""))
                i = stops.index(cid)
                if i + 1 < len(stops) and m.leads_to == stops[i + 1] and m.bridge:
                    lines.append(f"   → {m.bridge}")                 # only between true neighbours
        no_hours = [self.cards[c].meta.name for c in stops
                    if not any(self._bullet(ch).startswith("Horaires") for ch in self._practical(c))]
        if no_hours:
            lines += ["", T["no_hours"][language].format(places=", ".join(no_hours))]
        return "\n".join(lines), sources


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="no API call: code rules on fake plans")
    args = parser.parse_args()
    agent = Planifier()
    for c in ROUTE:
        print(f"{c}: {leads_to_chain([k for k in agent.cards.values() if k.meta.city == c])}")
    print("split 7/3:", split_days(list("abcdefg"), 3), " 5/2:", split_days(list("abcde"), 2),
          " 2/3:", split_days(list("ab"), 3))
    fake_r = SimpleNamespace(usage={}, finish_reason=None, text="")
    cases = [   # (city, language, fake model plan): no API call, only the code rules
        ("fes", "fr", _Plan(duration="one_day", profile="none", multi_city=False,
                            stops=["tombeaux-merinides", "quaraouiyine", "medina-fes", "bab-boujloud",
                                   "musee-nejjarine", "tanneries-chouara", "medersa-bou-inania"])),
        ("fes", "en", _Plan(duration="one_day", profile="famille", multi_city=False,
                            stops=["quaraouiyine", "tanneries-chouara", "bab-boujloud", "musee-nejjarine"])),
        ("chefchaouen", "en", _Plan(duration="half_day", profile="famille", multi_city=False,
                                    stops=["akchour", "ras-el-maa"])),
        ("tangier", "en", _Plan(duration="unknown", profile="none", multi_city=False,
                                stops=["medina-tanger", "kasbah-tanger"])),
        ("tangier", "fr", _Plan(duration="three_days_or_more", profile="none", multi_city=False,
                                stops=list(leads_to_chain([k for k in agent.cards.values()
                                                           if k.meta.city == "tangier"])))),
        ("tangier", "fr", _Plan(duration="one_day", profile="none", multi_city=True, stops=[])),
    ]
    for city, lang, plan in cases:
        chain = leads_to_chain([k for k in agent.cards.values() if k.meta.city == city])
        p = agent.finish(lang, city, chain, plan, fake_r, "")
        print(f"\n=== {city} {plan.duration}/{plan.profile} multi={plan.multi_city} model={plan.stops}")
        print(f"refusal={p.refusal} stops={p.stops} days={p.days} flags={p.flags}")
        print(p.text)
    # fixes made AFTER the p1 runs (2026-12-01): real plurals, and the multi-day sentence counts the stops shown
    print()
    checks = []
    want = {("fr", 1): "one", ("fr", 2): "other", ("en", 7): "other", ("es", 1): "one",
            ("ar", 0): "zero", ("ar", 1): "one", ("ar", 2): "two", ("ar", 3): "few", ("ar", 10): "few",
            ("ar", 11): "many", ("ar", 99): "many", ("ar", 100): "other", ("ar", 102): "other",
            ("ar", 103): "few", ("ar", 111): "many"}
    checks.append(("plural_form table", all(plural_form(n, l) == f for (l, n), f in want.items())))
    for lang in ("fr", "en", "es", "ar"):
        for n in (1, 2, 3, 6, 11, 100):
            texts = [agent._plural("only_n", n, lang).format(n=n, city="X"),
                     agent._plural("days_count", n, lang).format(n=n),
                     agent._plural("all_places", n, lang).format(n=n, city="X", days="D")]
            bad = [t for t in texts if any(s in t for s in ("(s)", "(x)", "(es)", "{", "}"))]
            checks.append((f"plurals {lang} n={n}", not bad))
    tangier = leads_to_chain([k for k in agent.cards.values() if k.meta.city == "tangier"])
    six = [c for c in tangier if c != "legation-americaine"]          # the p1_b p07 case: 6 of 7 cards
    for lang, want_txt, not_txt in [("fr", "Je vous propose 6 lieux", "7"), ("en", "I suggest 6 places", "7"),
                                    ("es", "Te propongo 6 lugares", "7"), ("ar", "6 أماكن", "7")]:
        p = agent.finish(lang, "tangier", tangier,
                         _Plan(duration="three_days_or_more", profile="none", multi_city=False, stops=six),
                         fake_r, "")
        line = next(l for l in p.text.splitlines() if want_txt in l or not_txt in l.split("،")[0])
        checks.append((f"multi-day sentence counts stops shown ({lang}): {line}",
                       len(p.stops) == 6 and want_txt in line and not_txt not in line))
    for label, ok in checks:
        print(f"{'OK  ' if ok else 'FAIL'} {label}")
    print(f"{sum(ok for _, ok in checks)}/{len(checks)} OK")

    if not args.offline:
        for q, lang, city in [("Organise-moi une demi-journée à Rabat.", "fr", "rabat-sale")]:   # dev question
            p = agent.run(q, lang, city)
            print(f"\n=== API: {q}\nraw={p.raw_text}\n{p.text}")
