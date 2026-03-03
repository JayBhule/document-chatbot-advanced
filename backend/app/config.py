from pathlib import Path
from pydantic_settings import BaseSettings
from functools import lru_cache

# Resolve .env path from project root — works regardless of which directory uvicorn is launched from
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent  # backend/app/config.py -> project root
_ENV_FILE = _PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    # ── Google Gemini ──────────────────────────────────────────
    google_api_key: str = ""
    embedding_model: str = "gemini-embedding-001"
    generation_model: str = "gemini-2.0-flash"

    # ── Auth ───────────────────────────────────────────────────
    jwt_secret: str = "changeme-use-a-real-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # ── Qdrant ─────────────────────────────────────────────────
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "documents"

    # ── Database ───────────────────────────────────────────────
    sqlalchemy_database_url: str = "sqlite:///./storage/app.db"

    # ── RAG Pipeline ───────────────────────────────────────────
    chunk_size: int = 500
    chunk_overlap: int = 50
    embedding_batch_size: int = 16
    top_k_retrieval: int = 10
    top_k_rerank: int = 6
    max_context_tokens: int = 3000

    # ── Redis (optional cache) ─────────────────────────────────
    redis_url: str = "redis://localhost:6379"
    cache_ttl_seconds: int = 3600
    enable_cache: bool = False

    class Config:
        env_file = str(_ENV_FILE)
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
