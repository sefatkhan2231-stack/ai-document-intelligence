
from sentence_transformers import SentenceTransformer


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384

# Load the model once when this module is imported.
model = SentenceTransformer(MODEL_NAME)

if model.get_embedding_dimension() != EMBEDDING_DIMENSION:
    raise RuntimeError(
        "Embedding model dimension does not match "
        "the configured database vector dimension."
    )


def generate_embeddings(
    texts: list[str]
) -> list[list[float]]:

    if not texts:
        return []

    embeddings = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False
    )

    return embeddings.tolist()


def generate_query_embedding(
    query: str
) -> list[float]:

    if not query or not query.strip():
        raise ValueError("Query cannot be empty")

    embedding = model.encode(
        query.strip(),
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False
    )

    return embedding.tolist()
