import uuid
from dataclasses import asdict
from pathlib import Path

from fastembed import SparseTextEmbedding
from qdrant_client import QdrantClient, models

from app.rag.chunker import Chunk
from app.rag.embedder import CACHE_DIR, Embedder

INDEX_DIR = Path(__file__).resolve().parents[3] / "data" / "index"
COLLECTION = "heritage"
SPARSE_MODEL = "Qdrant/bm25"


def get_client() -> QdrantClient:
    """Qdrant in local mode: a folder on disk, no server to run."""
    return QdrantClient(path=str(INDEX_DIR))


def point_id(chunk_id: str) -> str:
    """Qdrant needs a UUID; uuid5 always gives the same UUID for the same chunk id."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, chunk_id))


def build_index(chunks: list[Chunk], embedder: Embedder, client: QdrantClient) -> int:
    texts = [c.text for c in chunks]
    dense = embedder.embed_passages(texts)
    bm25 = SparseTextEmbedding(SPARSE_MODEL, cache_dir=str(CACHE_DIR))
    sparse = list(bm25.embed(texts))

    # recreate the collection (on Windows this alone keeps old points: scripts/build_index.py deletes data/index/ first)
    if client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)
    client.create_collection(
        COLLECTION,
        vectors_config={"dense": models.VectorParams(size=len(dense[0]), distance=models.Distance.COSINE)},
        sparse_vectors_config={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)},
    )

    points = [
        models.PointStruct(
            id=point_id(c.id),
            vector={
                "dense": d,
                "bm25": models.SparseVector(indices=s.indices.tolist(), values=s.values.tolist()),
            },
            payload=asdict(c),
        )
        for c, d, s in zip(chunks, dense, sparse)
    ]
    client.upsert(COLLECTION, points=points)
    return len(points)