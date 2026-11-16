import json
from collections import defaultdict
from pathlib import Path

from app.kb.loader import load_cards
from app.rag.chunker import chunk_cards
from app.rag.retriever import Retriever

QUESTIONS = Path(__file__).resolve().parents[2] / "data" / "eval" / "retrieval_questions.json"
K = 5

questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))

# 1. every expected id must be a real chunk
known = {c.id for c in chunk_cards(load_cards()[0])}
bad = [(q["question"], e) for q in questions for e in q["expected"] if e not in known]
if bad:
    print("Unknown chunk ids in the questions file:")
    for question, e in bad:
        print(f"   {e!r}  in  {question}")
    raise SystemExit(1)

# 2. ask every question, find the rank of the first expected chunk
retriever = Retriever()
ranks, by_lang = [], defaultdict(list)
for q in questions:
    ids = [h.chunk_id for h in retriever.search(q["question"], k=K)]
    rank = next((i for i, cid in enumerate(ids, start=1) if cid in q["expected"]), None)
    ranks.append(rank)
    by_lang[q["lang"]].append(rank)
    mark = "OK" if rank == 1 else (f"#{rank}" if rank else "MISS")
    print(f"{mark:5} {q['question']}")
    if rank != 1:
        print(f"      got first: {ids[0] if ids else '-'}   expected: {q['expected']}")
retriever.client.close()


# 3. scores
def summary(rs: list) -> str:
    n = len(rs)
    hit1 = sum(r == 1 for r in rs) / n
    hit5 = sum(r is not None for r in rs) / n
    mrr = sum(1 / r for r in rs if r) / n
    return f"hit@1 {hit1:.0%}   hit@5 {hit5:.0%}   MRR {mrr:.2f}   (n={n})"


print("\nALL  ", summary(ranks))
for lang, rs in sorted(by_lang.items()):
    print(f"{lang:5}", summary(rs))