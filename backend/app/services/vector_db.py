import uuid
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
    PayloadSchemaType,
)
from app.config import get_settings
from app.utils.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)

_client: QdrantClient | None = None


def get_qdrant_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(url=settings.qdrant_url)
    return _client


def is_healthy() -> bool:
    """Check if Qdrant is reachable."""
    try:
        get_qdrant_client().get_collections()
        return True
    except Exception:
        return False


def _ensure_payload_index(client: QdrantClient, collection_name: str) -> None:
    """
    Create a keyword payload index on 'document_id' if it doesn't already exist.
    This is REQUIRED for filter-based deletion to reliably work in Qdrant.
    Without an index, delete() with FieldCondition may silently miss points.
    """
    try:
        client.create_payload_index(
            collection_name=collection_name,
            field_name="document_id",
            field_schema=PayloadSchemaType.KEYWORD,
        )
        logger.info(f"Payload index on 'document_id' ensured for '{collection_name}'")
    except Exception as e:
        # Index already exists — that's fine
        logger.debug(f"Payload index already exists or not needed: {e}")


def ensure_collection(collection_name: str, vector_size: int) -> None:
    """
    Create the Qdrant collection if it does not exist, and ensure the
    'document_id' payload index exists (required for reliable filter deletion).
    """
    client = get_qdrant_client()
    existing = {c.name for c in client.get_collections().collections}
    if collection_name not in existing:
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )
        logger.info(f"Created Qdrant collection '{collection_name}' (dim={vector_size})")
    else:
        logger.debug(f"Qdrant collection '{collection_name}' already exists")

    # Always ensure the payload index exists (idempotent)
    _ensure_payload_index(client, collection_name)


def upsert_vectors(
    collection_name: str,
    vectors: list[list[float]],
    payloads: list[dict],
) -> None:
    """
    Upsert a batch of vectors with their payloads.

    Each payload should contain at minimum:
        { "document_id": str, "chunk_index": int, "source": str, "text_excerpt": str }
    """
    client = get_qdrant_client()
    points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=vec,
            payload=payload,
        )
        for vec, payload in zip(vectors, payloads)
    ]
    client.upsert(collection_name=collection_name, points=points)
    logger.debug(f"Upserted {len(points)} vectors into '{collection_name}'")


def search_vectors(
    collection_name: str,
    query_vector: list[float],
    top_k: int = 8,
    document_id: str | None = None,
) -> list[dict]:
    """
    Search Qdrant for the nearest vectors.

    Args:
        collection_name: Collection to search in.
        query_vector: The embedding of the query.
        top_k: Number of results to retrieve.
        document_id: If provided, filter results to this document.

    Returns:
        List of dicts with keys: score, chunk_index, source, text_excerpt, document_id.
    """
    client = get_qdrant_client()

    query_filter = None
    if document_id is not None:
        query_filter = Filter(
            must=[FieldCondition(key="document_id", match=MatchValue(value=str(document_id)))]
        )

    results = client.query_points(
        collection_name=collection_name,
        query=query_vector,
        limit=top_k,
        query_filter=query_filter,
        with_payload=True,
    )

    hits = []
    for point in results.points:
        payload = point.payload or {}
        hits.append(
            {
                "score": point.score,
                "chunk_index": payload.get("chunk_index", 0),
                "source": payload.get("source", ""),
                "text_excerpt": payload.get("text_excerpt", ""),
                "document_id": payload.get("document_id", ""),
            }
        )
    return hits


def delete_by_document_id(collection_name: str, document_id: str) -> None:
    """Delete all vectors in the collection that belong to a given document_id."""
    client = get_qdrant_client()
    client.delete(
        collection_name=collection_name,
        points_selector=Filter(
            must=[FieldCondition(key="document_id", match=MatchValue(value=str(document_id)))]
        ),
    )
    logger.info(f"Deleted vectors for document_id={document_id} from '{collection_name}'")
