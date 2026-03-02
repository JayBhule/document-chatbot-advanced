from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.utils.logging import setup_logging, get_logger
from app.database import create_tables
from app.routes import health, auth, documents, chat
from app.config import get_settings

settings = get_settings()
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup / shutdown lifecycle."""
    logger.info("Starting AI Knowledge Assistant API...")
    create_tables()
    logger.info("Database tables ready")
    yield
    logger.info("Shutting down AI Knowledge Assistant API")


app = FastAPI(
    title="AI Knowledge Assistant",
    description=(
        "A production-like RAG (Retrieval-Augmented Generation) API. "
        "Upload documents, ask questions, and get AI-powered answers with citations. "
        "Powered by Google Gemini + Qdrant."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(chat.router)


@app.get("/", tags=["root"])
def root() -> dict:
    return {
        "message": "AI Knowledge Assistant API 🚀",
        "docs": "/docs",
        "health": "/api/v1/health",
    }
