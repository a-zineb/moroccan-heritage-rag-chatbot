from fastembed import TextEmbedding
from qdrant_client import QdrantClient, models

# 1. Load a small multilingual model (quick download, just for the test)
model = TextEmbedding("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

texts = [
    "La Tour Hassan est un minaret inachevé à Rabat.",
    "Chefchaouen est célèbre pour ses ruelles bleues.",
    "Les grottes d'Hercule se trouvent près de Tanger.",
]
vectors = list(model.embed(texts))
print("Vector size:", len(vectors[0]))

# 2. Store them in Qdrant (in memory, no server)
client = QdrantClient(":memory:")
client.create_collection(
    "test",
    vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE),
)
client.upsert(
    "test",
    points=[
        models.PointStruct(id=i, vector=v.tolist(), payload={"text": t})
        for i, (v, t) in enumerate(zip(vectors, texts))
    ],
)

# 3. Search in English for a French text
query = list(model.embed(["Which city has blue streets?"]))[0]
results = client.query_points("test", query=query.tolist(), limit=1).points
print("Best match:", results[0].payload["text"], "| score:", round(results[0].score, 3))