from pathlib import Path

from fastembed import TextEmbedding

MODEL_NAME = "intfloat/multilingual-e5-large"
CACHE_DIR = Path(__file__).resolve().parents[3] / "data" / "models"


class Embedder:
    """Turns text into vectors. The only file that knows which model is used."""

    def __init__(self, model_name: str = MODEL_NAME):
        self.model = TextEmbedding(model_name, cache_dir=str(CACHE_DIR))

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        """For card content, when building the index."""
        return [v.tolist() for v in self.model.embed([f"passage: {t}" for t in texts])]

    def embed_query(self, text: str) -> list[float]:
        """For a user's question, at search time."""
        return next(iter(self.model.embed([f"query: {text}"]))).tolist()


if __name__ == "__main__":
    import numpy as np

    from app.kb.loader import load_cards

    cards, _ = load_cards()
    embedder = Embedder()

    # One vector per card: its name + its facts
    texts = [c.meta.name + ". " + c.sections["Faits"] for c in cards]
    passages = np.array(embedder.embed_passages(texts))
    print("Vector size:", passages.shape[1])

    # Questions in 3 languages, none using the cards' exact words
    questions = [
        "Où sont enterrés les sultans mérinides ?",
        "Which minaret was never finished?",
        "¿Dónde vivían los corsarios?",
    ]
    for q in questions:
        v = np.array(embedder.embed_query(q))
        # cosine similarity: 1 = same meaning, 0 = unrelated
        scores = passages @ v / (np.linalg.norm(passages, axis=1) * np.linalg.norm(v))
        best = scores.argmax()
        print(f"{q}  ->  {cards[best].meta.name}  ({scores[best]:.3f})")