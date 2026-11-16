import re
from dataclasses import dataclass, field

from app.kb.schema import Card

SOURCE_TAGS = re.compile(r"\s*\[(S\d+(?:,\s*S\d+)*)\]")


@dataclass
class Chunk:
    id: str                  # e.g. "kasbah-oudayas:Faits:3"
    text: str                # what gets embedded
    card_id: str
    city: str
    section: str
    activities: list[str]
    sources: list[str] = field(default_factory=list)   # e.g. ["S4", "S5"]


def chunk_card(card: Card) -> list[Chunk]:
    m = card.meta
    chunks = []
    for section, body in card.sections.items():
        bullets = [line[2:].strip() for line in body.splitlines() if line.startswith("- ")]
        for i, bullet in enumerate(bullets):
            if bullet.startswith("("):          # placeholder like "(aucune légende ...)"
                continue
            # pull out [S1, S2] tags: keep them as metadata, drop them from the text
            sources = [s.strip() for tag in SOURCE_TAGS.findall(bullet) for s in tag.split(",")]
            clean = SOURCE_TAGS.sub("", bullet).strip()
            chunks.append(Chunk(
                id=f"{m.id}:{section}:{i}",
                text=f"{m.name} ({m.city}) — {section} : {clean}",
                card_id=m.id,
                city=m.city,
                section=section,
                activities=list(m.activities),
                sources=sources,
            ))
    return chunks


def chunk_cards(cards: list[Card]) -> list[Chunk]:
    return [c for card in cards for c in chunk_card(card)]


if __name__ == "__main__":
    from app.kb.loader import load_cards

    cards, _ = load_cards()
    chunks = chunk_cards(cards)
    print(f"{len(cards)} cards -> {len(chunks)} chunks\n")
    for c in chunks:
        if "corsaire" in c.text or c.section == "Infos pratiques" and c.card_id == "chellah":
            print(c.id, c.sources)
            print("  ", c.text, "\n")