import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from typing import Generator
from app.config import get_settings

settings = get_settings()

# Resolve the database URL to an absolute path if it's a relative SQLite path
_db_url = settings.sqlalchemy_database_url
if _db_url.startswith("sqlite:///./") or _db_url.startswith("sqlite:///storage/"):
    # Resolve relative to the project root (two levels up from backend/app/)
    _project_root = Path(__file__).resolve().parent.parent.parent
    _rel_path = _db_url.replace("sqlite:///./", "").replace("sqlite:///", "")
    _abs_path = _project_root / _rel_path
    _abs_path.parent.mkdir(parents=True, exist_ok=True)
    _db_url = f"sqlite:///{_abs_path}"

# SQLite requires connect_args for async-safe threading
connect_args = {}
if _db_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    _db_url,
    connect_args=connect_args,
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that provides a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables() -> None:
    """Create all tables defined in ORM models. Called at app startup."""
    # Import all models so SQLAlchemy registers them before creating tables
    from app.models import user, document, chat  # noqa: F401
    Base.metadata.create_all(bind=engine)
