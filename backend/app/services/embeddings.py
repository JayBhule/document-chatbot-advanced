from google import genai
from app.config import get_settings
from app.utils.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)

_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=settings.google_api_key)
    return _client


def get_embedding(text: str) -> list[float]:
    """Embed a single text string using Gemini embedding model."""
    client = _get_client()
    response = client.models.embed_content(
        model=settings.embedding_model,
        contents=text,
    )
    return list(response.embeddings[0].values)


def get_embeddings_batch(texts: list[str], batch_size: int | None = None) -> list[list[float]]:
    """
    Embed a list of texts in batches.

    Args:
        texts: Text strings to embed.
        batch_size: Batch size; defaults to config value.

    Returns:
        List of embedding vectors (one per input text, in order).
    """
    if not texts:
        return []

    bs = batch_size or settings.embedding_batch_size
    all_embeddings: list[list[float]] = []

    for i in range(0, len(texts), bs):
        batch = texts[i : i + bs]
        logger.debug(f"Embedding batch {i//bs + 1}: {len(batch)} texts")
        # Gemini embed_content supports a list of contents
        client = _get_client()
        response = client.models.embed_content(
            model=settings.embedding_model,
            contents=batch,
        )
        for emb in response.embeddings:
            all_embeddings.append(list(emb.values))

    return all_embeddings
