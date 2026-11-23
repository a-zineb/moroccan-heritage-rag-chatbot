from pathlib import Path

import yaml
from pydantic import ValidationError

from app.kb.schema import Card, CardMeta

# genaitext/data/knowledge_base, found from this file's own location
KB_DIR = Path(__file__).resolve().parents[3] / "data" / "knowledge_base"
REQUIRED_SECTIONS = {"Faits", "Infos pratiques"}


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