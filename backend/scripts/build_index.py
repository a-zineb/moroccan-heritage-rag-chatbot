import shutil

from app.kb.loader import load_cards
from app.rag.chunker import chunk_cards
from app.rag.embedder import Embedder
from app.rag.indexer import COLLECTION, INDEX_DIR, build_index, get_client

cards, errors = load_cards()
if errors:
    print("Fix these cards first:")
    for e in errors:
        print("  ", e)
    raise SystemExit(1)

chunks = chunk_cards(cards)

# True rebuild: delete the index folder BEFORE any client opens it. In local mode,
# delete_collection() uses rmtree(ignore_errors=True) while its SQLite file is still open, so on
# Windows the old points survived (a deleted bullet stayed in the index).
if INDEX_DIR.parts[-2:] != ("data", "index"):
    raise SystemExit(f"refusing to delete {INDEX_DIR}")
if INDEX_DIR.exists():
    try:
        shutil.rmtree(INDEX_DIR)            # no ignore_errors: fail loudly
    except OSError as e:
        raise SystemExit(f"Cannot delete {INDEX_DIR} ({e}).\n"
                         "Another Python process probably has the index open: close it and retry.")

client = get_client()
n = build_index(chunks, Embedder(), client)
points = client.count(COLLECTION, exact=True).count
print(f"{len(cards)} cards -> {n} chunks indexed in '{COLLECTION}'")
print("Points in collection:", points)
client.close()
if points != len(chunks):
    raise SystemExit(f"index mismatch: {points} points for {len(chunks)} chunks")
