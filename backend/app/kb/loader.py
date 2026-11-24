from pathlib import Path

import yaml
from pydantic import ValidationError

from app.kb.schema import Card, CardMeta
from app.rag.chunker import SOURCE_TAGS

# genaitext/data/knowledge_base, found from this file's own location
KB_DIR = Path(__file__).resolve().parents[3] / "data" / "knowledge_base"
REQUIRED_SECTIONS = {"Faits", "Infos pratiques"}
NO_LEGEND = "(aucune légende vérifiée pour ce lieu)"   # placeholder bullet: has no source by design


def parse_card(path: Path) -> Card:
    """Read one .md file and return a validated Card, or raise an error."""
    text = path.read_text(encoding="utf-8")

    # "---" metadata "---" body  ->  ["", metadata, body]
    parts = text.split("---", 2)
    if len(parts) < 3:
        raise ValueError("missing the --- metadata block")

    meta = CardMeta(**yaml.safe_load(parts[1]))

    # Cut the body into sections, keyed by their ## title.
    sections, current = {}, None
    for line in parts[2].splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = ""
        elif current:
            sections[current] += line + "\n"
    sections = {title: body.strip() for title, body in sections.items()}

    missing = REQUIRED_SECTIONS - sections.keys()
    if missing:
        raise ValueError(f"missing sections: {missing}")
    if meta.id != path.stem:
        raise ValueError(f"id '{meta.id}' must match the file name '{path.stem}'")
    if meta.city != path.parent.name:
        raise ValueError(f"city '{meta.city}' must match the folder '{path.parent.name}'")
    if meta.leads_to == meta.id:
        raise ValueError(f"leads_to '{meta.leads_to}' points to the card itself")

    return Card(meta=meta, sections=sections)


def load_cards(kb_dir: Path = KB_DIR) -> tuple[list[Card], list[tuple[Path, Exception]]]:
    """Load every card. Returns (good cards, errors) instead of crashing."""
    cards, errors = [], []
    for path in sorted(kb_dir.glob("*/*.md")):
        try:
            cards.append(parse_card(path))
        except (ValidationError, ValueError, yaml.YAMLError) as e:
            errors.append((path, e))
    return cards, errors


def _bullets(card: Card) -> list[tuple[str, str]]:
    """(section, bullet text) for every "- " line, read the same way as the chunker."""
    return [(section, line[2:].strip())
            for section, body in card.sections.items()
            for line in body.splitlines() if line.startswith("- ")]


def untagged_bullets(card: Card) -> list[tuple[str, str]]:
    """(section, bullet) for every bullet with no [S…] tag (the placeholder legend line excepted)."""
    return [(s, b) for s, b in _bullets(card) if b != NO_LEGEND and not SOURCE_TAGS.search(b)]


def invalid_tags(card: Card) -> list[tuple[str, str, list[str]]]:
    """(section, bullet, bad tags) for every bullet citing a tag that is not in the card's sources."""
    known = {s.id for s in card.meta.sources}
    out = []
    for s, b in _bullets(card):
        tags = [t.strip() for group in SOURCE_TAGS.findall(b) for t in group.split(",")]
        bad = [t for t in tags if t not in known]
        if bad:
            out.append((s, b, bad))
    return out


if __name__ == "__main__":
    cards, errors = load_cards()
    print(f"{len(cards)} cards loaded, {len(errors)} errors")

    for path, e in errors:
        print(f"\nERROR in {path.parent.name}/{path.name}:\n{e}")

    # leads_to must point to a card that exists (warning only: the next city may not be written yet)
    ids = {c.meta.id for c in cards}
    for c in cards:
        if c.meta.leads_to and c.meta.leads_to not in ids:
            print(f"\nWARNING {c.meta.id}: leads_to '{c.meta.leads_to}' is not a card yet")

    # every bullet should cite a source (warning only: the card still loads and is indexed)
    untagged = [(c.meta.id, s, b) for c in cards for s, b in untagged_bullets(c)]
    for card_id, section, bullet in untagged:
        print(f"\nWARNING {card_id} [{section}]: bullet without a source tag: {bullet}")
    print(f"\n{len(untagged)} bullet(s) without a source tag")

    # every tag must be one of the card's sources (warning only)
    invalid = [(c.meta.id, s, b, bad) for c in cards for s, b, bad in invalid_tags(c)]
    for card_id, section, bullet, bad in invalid:
        print(f"\nWARNING {card_id} [{section}]: tag(s) {bad} not in the card's sources: {bullet}")
    print(f"\n{len(invalid)} bullet(s) with a tag not in the card's sources")