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
Known risk: an alias that is also a person's name (e.g. "moulay abdallah", a prince named in the
Tour Hassan card) would move a question to El Jadida.
"""
import re
import unicodedata
from collections import defaultdict

from app.kb.loader import load_cards
from app.kb.schema import Card


def normalize(text: str) -> str:
    """Lowercase, accents removed, every non-letter/digit -> one space."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def aliases_of(card: Card) -> set[str]:
    name = card.meta.name
    raw = {name, name.split("(")[0], card.meta.id.replace("-", " ")}
    raw |= set(re.findall(r"\(([^)]*)\)", name))
    return {a for a in map(normalize, raw) if len(a.split()) >= 2}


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
    lookup = CityLookup()
    print(f"{len(lookup.aliases)} aliases")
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
