"""Card name -> city, in code (routing fix, CLAUDE.md §3.4).

Problem: the coordinator sometimes gives the wrong city when the question names a monument but not
its city (v1_a: v02 "Bab Boujloud" -> chefchaouen instead of fes; v13 "Café Hafa" -> chefchaouen
instead of tangier; Filtrer f14: city null). Asking the prompt to map monuments to cities would be a
second task in the same call (query_fr showed that degrades routing), so the mapping is done in code.

How it works:
- Every card gives a few ALIASES, built only from data that already exists: its name, the part of the
  name before "(", the part inside "( )", and its id with "-" turned into spaces.
  "Bab Boujloud (la Porte bleue)" -> "bab boujloud (la porte bleue)", "bab boujloud", "la porte bleue".
- Text is normalized: lowercase, no accents, punctuation -> spaces ("Café Hafa" == "cafe hafa").
- An alias must have >= 2 words (a single word like "chellah" or "kasbah" is too generic), and an
  alias shared by cards of two cities is dropped.
- find(question): the aliases found in the question as whole words. If ALL matched cards are in ONE
  city, that city is returned; several cities (a comparison) or none -> None (keep the coordinator's).
The workflow then overrides the coordinator's city with it (except for hors_sujet), and logs it.
- EXCLUDED_ALIASES are removed on purpose (reviewer decision 2026-12-01): "moulay abdallah" is also a
  person (prince Moulay Abdallah in the tour-hassan and mausolee-mohammed-v cards), so it could move a
  Rabat question to El Jadida.
- Offline check (python -m app.agents.city_lookup): no alias may appear in the text (preview, bridge,
  bullets) of a card of ANOTHER city; such an alias could move a question about that other card.
  ACCEPTED_COLLISIONS (reviewer 2026-12-01) are printed as ACCEPTED; any other collision is a FAIL.
"""
import re
import unicodedata
from collections import defaultdict

from app.kb.loader import load_cards
from app.kb.schema import Card
from app.rag.chunker import chunk_card

# alias -> why it is removed (reviewer decision 2026-12-01)
EXCLUDED_ALIASES = {
    "moulay abdallah": "also a person: prince Moulay Abdallah in the tour-hassan and mausolee-mohammed-v cards",
}

# alias -> other-city cards where it may appear: same place mentioned, kept (reviewer decision 2026-12-01)
ACCEPTED_COLLISIONS = {
    "jemaa el fna": {"grande-mosquee-chefchaouen"},   # "la comparent déjà à Jemaa el-Fna de Marrakech"
    "tour hassan": {"koutoubia"},                     # "a inspiré … la Tour Hassan de Rabat"
}


def normalize(text: str) -> str:
    """Lowercase, accents removed, every non-letter/digit -> one space."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def aliases_of(card: Card) -> set[str]:
    name = card.meta.name
    raw = {name, name.split("(")[0], card.meta.id.replace("-", " ")}
    raw |= set(re.findall(r"\(([^)]*)\)", name))
    return {a for a in map(normalize, raw) if len(a.split()) >= 2 and a not in EXCLUDED_ALIASES}


def card_text(card: Card) -> str:
    """Everything a card says (preview, bridge, every bullet), normalized: used by the collision check."""
    parts = [card.meta.preview or "", card.meta.bridge or ""] + [ch.text for ch in chunk_card(card)]
    return normalize(" ".join(parts))


def alias_collisions(lookup: "CityLookup", cards: list[Card]) -> list[tuple[str, str, list[str]]]:
    """(alias, its city, ids of OTHER-city cards whose text contains it). Must be empty."""
    texts = {c.meta.id: (c.meta.city, f" {card_text(c)} ") for c in cards}
    out = []
    for alias, owners in sorted(lookup.aliases.items()):
        city = next(iter(owners))[1]
        found = [cid for cid, (c, t) in texts.items() if c != city and f" {alias} " in t]
        if found:
            out.append((alias, city, found))
    return out


class CityLookup:
    def __init__(self, cards: list[Card] | None = None):
        if cards is None:
            cards, _ = load_cards()
        owners: dict[str, set[tuple[str, str]]] = defaultdict(set)   # alias -> {(card_id, city)}
        for card in cards:
            for alias in aliases_of(card):
                owners[alias].add((card.meta.id, card.meta.city))
        # drop an alias that points to two cities
        self.aliases = {a: o for a, o in owners.items() if len({city for _, city in o}) == 1}

    def find(self, question: str) -> tuple[str | None, list[str]]:
        """(city, matched card ids): city only when every matched card is in one city."""
        q = f" {normalize(question)} "
        matched = {owner for alias, owners in self.aliases.items() if f" {alias} " in q for owner in owners}
        cities = {city for _, city in matched}
        card_ids = sorted(card_id for card_id, _ in matched)
        return (cities.pop() if len(cities) == 1 else None), card_ids


if __name__ == "__main__":
    all_cards, _ = load_cards()
    lookup = CityLookup(all_cards)
    print(f"{len(lookup.aliases)} aliases")
    print(f"{'OK  ' if not any(a in lookup.aliases for a in EXCLUDED_ALIASES) else 'FAIL'} "
          f"excluded aliases absent: {sorted(EXCLUDED_ALIASES)}")
    collisions = alias_collisions(lookup, all_cards)
    for alias, city, found in collisions:
        accepted = set(found) <= ACCEPTED_COLLISIONS.get(alias, set())
        print(f"{'ACCEPTED' if accepted else 'FAIL'} alias {alias!r} ({city}) appears in other-city cards: "
              f"{found}{' (reviewer 2026-12-01)' if accepted else ''}")
    if all(set(f) <= ACCEPTED_COLLISIONS.get(a, set()) for a, _, f in collisions):
        print("OK   no alias appears in another city's card text, except the accepted ones")
    print(f"{'OK  ' if lookup.find('Le prince Moulay Abdallah repose-t-il au mausolée ?')[0] is None else 'FAIL'} "
          f"'moulay abdallah' no longer moves a question to el-jadida")
    cases = [   # (question, expected city)
        ("Is it true that Bab Boujloud dates from the Middle Ages?", "fes"),            # v02 (v1_a miss)
        ("Is it true that Jimi Hendrix used to sit at Café Hafa?", "tangier"),          # v13 (v1_a miss)
        ("¿Ras el-Maa o la mezquita española para ver el atardecer?", "chefchaouen"),   # f14 style, both Chefchaouen
        ("Est-il vrai que la Tour Hassan n'a jamais été terminée ?", "rabat-sale"),
        ("Jardin Majorelle ou Café Hafa ?", None),                                      # two cities: keep coordinator
        ("Raconte-moi l'histoire du Chellah.", None),                                   # single word: no alias
        ("What's the weather like in London?", None),
        ("La porte bleue de Fès est-elle ancienne ?", "fes"),
    ]
    for question, want in cases:
        city, ids = lookup.find(question)
        print(f"{'OK  ' if city == want else 'FAIL'} {city!s:12} {ids}  <- {question}")
