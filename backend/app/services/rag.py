import hashlib
import json
import re
from typing import Generator
from google import genai
from app.config import get_settings
from app.services.embeddings import get_embedding
from app.services.vector_db import search_vectors
from app.utils.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)

SYSTEM_INSTRUCTION = (
    "You are a helpful document assistant. "
    "Answer the user's question based on the provided context excerpts from their document. "
    "Use ALL the provided context to form a complete, accurate, and well-structured answer. "
    "You may synthesize information from multiple parts of the context. "
    "Be concise and direct. Write in natural prose. "
    "IMPORTANT: Do NOT mention chunk numbers, indices, or references like 'Chunk 0' in your answer. "
    "If the context genuinely does not contain information to answer the question, "
    "respond with 'I don't know — the document doesn't contain that information.'"
)

_genai_client: genai.Client | None = None


def _get_genai_client() -> genai.Client:
    global _genai_client
    if _genai_client is None:
        _genai_client = genai.Client(api_key=settings.google_api_key)
    return _genai_client


# ──────────────────────────────────────────────────────────────
# Optional Redis caching
# ──────────────────────────────────────────────────────────────

def _get_cache_key(question: str, document_id: str | int) -> str:
    raw = f"{question}::{document_id}"
    return "rag:" + hashlib.sha256(raw.encode()).hexdigest()


def _try_get_cache(key: str) -> str | None:
    if not settings.enable_cache:
        return None
    try:
        import redis as redis_lib
        r = redis_lib.from_url(settings.redis_url, decode_responses=True)
        return r.get(key)
    except Exception:
        return None


def _try_set_cache(key: str, value: str) -> None:
    if not settings.enable_cache:
        return
    try:
        import redis as redis_lib
        r = redis_lib.from_url(settings.redis_url, decode_responses=True)
        r.setex(key, settings.cache_ttl_seconds, value)
    except Exception:
        pass


# ──────────────────────────────────────────────────────────────
# Verification helper
# ──────────────────────────────────────────────────────────────

def _verify_numeric_claims(answer: str, context: str) -> str:
    """
    Scan for numeric claims in the answer. Annotate ones not found in context.
    """
    numbers = re.findall(r"\b\d[\d,\.]*\b", answer)
    unverified = []
    for num in numbers:
        bare = num.replace(",", "")
        if bare not in context and num not in context:
            unverified.append(num)
    if unverified:
        annotation = f" _(verification: numeric values {', '.join(set(unverified))} not confirmed in context)_"
        answer += annotation
    return answer


# ──────────────────────────────────────────────────────────────
# RAG Core
# ──────────────────────────────────────────────────────────────

def _build_prompt(question: str, context_chunks: list[dict]) -> str:
    # Join chunks without [Chunk N] labels — prevents LLM from citing chunk numbers
    context_text = "\n\n---\n\n".join(
        c['text_excerpt'] for c in context_chunks
    )
    return (
        f"{SYSTEM_INSTRUCTION}\n\n"
        f"Context:\n{context_text}\n\n"
        f"Question: {question}\n\n"
        f"Answer:"
    )


def _trim_chunks_to_token_limit(chunks: list[dict], max_chars: int) -> list[dict]:
    """Trim list of chunks so total text stays within max_chars."""
    selected: list[dict] = []
    total = 0
    for chunk in chunks:
        text = chunk.get("text_excerpt", "")
        if total + len(text) > max_chars:
            break
        selected.append(chunk)
        total += len(text)
    return selected or chunks[:1]  # always include at least one


def retrieve_and_generate(
    question: str,
    document_id: int,
    top_k: int | None = None,
) -> dict:
    """
    Full RAG pipeline — non-streaming.

    Returns:
        dict with keys: answer, sources (list), tokens_used_estimate.
    """
    cache_key = _get_cache_key(question, document_id)
    cached = _try_get_cache(cache_key)
    if cached:
        logger.debug("Cache hit for question")
        return json.loads(cached)

    tk = top_k or settings.top_k_retrieval

    # 1. Embed the question
    query_vector = get_embedding(question)

    # 2. Retrieve from Qdrant (top_k_retrieval)
    hits = search_vectors(
        collection_name=settings.qdrant_collection,
        query_vector=query_vector,
        top_k=tk,
        document_id=str(document_id),
    )

    # 3. Rerank: keep top top_k_rerank by score (already sorted, just slice)
    reranked = hits[: settings.top_k_rerank]

    # 4. Trim to max context token budget
    trimmed = _trim_chunks_to_token_limit(reranked, max_chars=settings.max_context_tokens * 4)

    if not trimmed:
        return {
            "answer": "I don't know — no relevant context was found for this document.",
            "sources": [],
            "tokens_used_estimate": None,
        }

    # 5. Build prompt
    prompt = _build_prompt(question, trimmed)

    # 6. Generate answer
    client = _get_genai_client()
    response = client.models.generate_content(
        model=settings.generation_model,
        contents=prompt,
    )
    answer = response.text or ""

    # 7. Optional verification
    context_text = " ".join(c["text_excerpt"] for c in trimmed)
    answer = _verify_numeric_claims(answer, context_text)

    sources = [
        {"chunk_index": c["chunk_index"], "excerpt": c["text_excerpt"][:200], "score": c["score"]}
        for c in trimmed
    ]

    result = {
        "answer": answer,
        "sources": sources,
        "tokens_used_estimate": len(prompt.split()),
    }

    _try_set_cache(cache_key, json.dumps(result))
    return result


def stream_generate(
    question: str,
    document_id: int,
    top_k: int | None = None,
) -> Generator[str, None, None]:
    """
    RAG pipeline with streaming generation.
    Yields text token chunks as they're produced by the model.
    """
    tk = top_k or settings.top_k_retrieval
    query_vector = get_embedding(question)
    hits = search_vectors(
        collection_name=settings.qdrant_collection,
        query_vector=query_vector,
        top_k=tk,
        document_id=str(document_id),
    )
    reranked = hits[: settings.top_k_rerank]
    trimmed = _trim_chunks_to_token_limit(reranked, max_chars=settings.max_context_tokens * 4)

    if not trimmed:
        yield "I don't know — no relevant context was found for this document."
        return

    prompt = _build_prompt(question, trimmed)
    client = _get_genai_client()

    for chunk in client.models.generate_content_stream(
        model=settings.generation_model,
        contents=prompt,
    ):
        if chunk.text:
            yield chunk.text
