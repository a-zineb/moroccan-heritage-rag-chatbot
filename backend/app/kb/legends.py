"""The legends of a card, read from its "## Légendes" section: CARD TEXT ONLY, never model text.

card_legends(card) -> [{"text": ..., "sources": [{"id", "title", "url"}]}, ...]
- one item per "- " bullet of the Légendes section, in file order;
- the placeholder "(aucune légende vérifiée pour ce lieu)" (and any bullet starting with "(", the chunker's
  rule) is skipped, so a card without a verified legend gives [];
- "text" = the bullet word for word, minus its source tags ("[S1, S2]"): the tags are card-local numbers,
  shown instead as source objects, so they cannot be confused with the renumbered S1..Sn of a chat answer;
- "sources" = the card's sources cited by the bullet, in tag order, without duplicates.

Used by the API (/cards "legends", /chat "legends" after a Raconter story), the map and the legends page.

Offline self-test (no API, no index), from genaitext\\backend:
    python -m app.kb.legends
"""
from app.kb.loader import NO_LEGEND
from app.kb.schema import Card
from app.rag.chunker import SOURCE_TAGS

SECTION = "Légendes"


def card_legends(card: Card) -> list[dict]:
    known = {s.id: s for s in card.meta.sources}
    out = []
    for line in card.sections.get(SECTION, "").splitlines():
        if not line.startswith("- "):
            continue
        bullet = line[2:].strip()
        if bullet == NO_LEGEND or bullet.startswith("("):      # placeholder: no verified legend
            continue
        tags = [t.strip() for group in SOURCE_TAGS.findall(bullet) for t in group.split(",")]
        text = SOURCE_TAGS.sub("", bullet).strip()
        sources = [{"id": t, "title": known[t].title, "url": str(known[t].url)}
                   for t in dict.fromkeys(tags) if t in known]  # unknown tags: the loader warns about them
        out.append({"text": text, "sources": sources})
    return out


def _self_test() -> int:
    from app.kb.loader import KB_DIR, load_cards
    cards, errors = load_cards()
    fails = 0

    def check(label, ok, detail=""):
        nonlocal fails
        fails += not ok
        print(f"{'OK  ' if ok else 'FAIL'} {label} {detail}")

    by_city: dict[str, int] = {}
    for c in cards:
        legends = card_legends(c)
        by_city[c.meta.city] = by_city.get(c.meta.city, 0) + len(legends)
        raw = (KB_DIR / c.meta.city / f"{c.meta.id}.md").read_text(encoding="utf-8")
        for lg in legends:
            if "[S" in lg["text"] or lg["text"] not in raw or not lg["sources"]:
                check(f"{c.meta.id}: legend word for word, no tag, >= 1 source", False, lg["text"][:60])
    check("0 loader errors", not errors, len(errors))
    check("legends per city (after the 2026-12-02 batch)",
          by_city == {"tangier": 5, "chefchaouen": 1, "fes": 2, "rabat-sale": 3, "el-jadida": 2, "marrakech": 5},
          by_city)
    by_id = {c.meta.id: c for c in cards}
    check("placeholder card -> []", card_legends(by_id["cafe-hafa"]) == [])
    mt = card_legends(by_id["medina-tanger"])
    check("medina-tanger: 2 legends, sources S12 + S13",
          len(mt) == 2 and [s["id"] for s in mt[0]["sources"]] == ["S12", "S13"], [len(mt)])
    check("text ends without its tag", mt[1]["text"].endswith("Tingis."), mt[1]["text"][-20:])
    print(f"\nlegends offline: {'all OK' if not fails else f'{fails} FAIL'}")
    return fails


if __name__ == "__main__":
    raise SystemExit(1 if _self_test() else 0)
