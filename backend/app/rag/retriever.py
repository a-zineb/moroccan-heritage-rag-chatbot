from dataclasses import dataclass

from fastembed import SparseTextEmbedding
from qdrant_client import QdrantClient, models

from app.rag.embedder import CACHE_DIR, Embedder
from app.rag.indexer import COLLECTION, SPARSE_MODEL, get_client

NON_FR_BM25_WEIGHT = 0.5   # variant (e): BM25 counts half for non-French questions (cards are French)


def bm25_weight_for(language: str | None) -> float:
    """BM25 weight for a question language; None (language unknown) keeps plain RRF."""
    return 1.0 if language in (None, "fr") else NON_FR_BM25_WEIGHT


@dataclass
class Hit:
    chunk_id: str
    text: str
    card_id: str
    city: str
    section: str
    sources: list[str]
    score: float

class Retriever:
    def __init__(self, embedder: Embedder | None = None, client: QdrantClient | None = None):
        # load the models once; every search() reuses them
        self.embedder = embedder or Embedder()
        self.bm25 = SparseTextEmbedding(SPARSE_MODEL, cache_dir=str(CACHE_DIR))
        self.client = client or get_client()

    def search(self, question: str, k: int = 5, city: str | None = None,
               bm25_weight: float = 1.0) -> list[Hit]:
        """bm25_weight: 1.0 = plain RRF (default), 0 = dense only,
        other values = weighted RRF with weights [dense 1.0, bm25 bm25_weight]."""
        if bm25_weight < 0:
            raise ValueError(f"bm25_weight must be >= 0, got {bm25_weight}")
        dense = self.embedder.embed_query(question)

        city_filter = None
        if city:
            city_filter = models.Filter(
                must=[models.FieldCondition(key="city", match=models.MatchValue(value=city))]
            )

        if bm25_weight == 0:   # dense only: same ranking as the dense prefetch, cut at k
            result = self.client.query_points(
                COLLECTION, query=dense, using="dense", query_filter=city_filter,
                limit=k, with_payload=True,
            )
        else:
            s = next(iter(self.bm25.query_embed(question)))
            sparse = models.SparseVector(indices=s.indices.tolist(), values=s.values.tolist())
            if bm25_weight == 1.0:
                fusion = models.FusionQuery(fusion=models.Fusion.RRF)       # unchanged
            else:
                fusion = models.RrfQuery(rrf=models.Rrf(weights=[1.0, bm25_weight]))
            result = self.client.query_points(
                COLLECTION,
                prefetch=[
                    models.Prefetch(query=dense, using="dense", limit=20, filter=city_filter),
                    models.Prefetch(query=sparse, using="bm25", limit=20, filter=city_filter),
                ],
                query=fusion,
                limit=k,
                with_payload=True,
            )
        return [
            Hit(
                chunk_id=p.payload["id"],
                text=p.payload["text"],
                card_id=p.payload["card_id"],
                city=p.payload["city"],
                section=p.payload["section"],
                sources=p.payload["sources"],
                score=p.score,
            )
            for p in result.points
        ]


if __name__ == "__main__":
    retriever = Retriever()
    tests = [
        ("¿Dónde vivían los corsarios?", None),             # yesterday's miss
        ("Qui est Oum al-Izz ?", None),                     # rare name: BM25's job
        ("How much is the ticket for the Chellah?", None),  # practical info
        ("What can I see at the Musée de la Parure?", None),
        ("Where are the sultans buried?", "fes"),          # filter: no Fez cards yet
    ]
    for question, city in tests:
        print(f"\n{question}  (city={city})")
        hits = retriever.search(question, k=3, city=city)
        if not hits:
            print("   (no results)")
        for h in hits:
            print(f"   {h.score:.3f}  {h.card_id}:{h.section}  {h.text[:80]}...")
    retriever.client.close()