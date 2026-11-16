from app.kb.loader import load_cards
from app.rag.chunker import chunk_cards
from app.rag.embedder import Embedder
from app.rag.indexer import COLLECTION, build_index, get_client

cards, errors = load_cards()
if errors:
    print("Fix these cards first:")
    for e in errors:
        print("  ", e)
    raise SystemExit(1)

chunks = chunk_cards(cards)
client = get_client()
n = build_index(chunks, Embedder(), client)
print(f"{len(cards)} cards -> {n} chunks indexed in '{COLLECTION}'")
print("Points in collection:", client.count(COLLECTION).count)
client.close()