import os
import shutil
from pathlib import Path
from fastapi import UploadFile
from app.config import get_settings
from app.utils.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)

# Resolve storage path relative to project root (backend/app/services -> project root is 3 levels up)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
BASE_STORAGE = _PROJECT_ROOT / "storage"
BASE_STORAGE.mkdir(parents=True, exist_ok=True)


def _doc_dir(document_name: str) -> Path:
    return BASE_STORAGE / document_name


def save_uploaded_file(file_content: bytes, filename: str, document_name: str) -> Path:
    """
    Save uploaded file bytes to storage/{document_name}/original.ext.

    Returns:
        Absolute path to the saved file.
    """
    doc_dir = _doc_dir(document_name)
    doc_dir.mkdir(parents=True, exist_ok=True)

    ext = Path(filename).suffix or ".txt"
    dest = doc_dir / f"original{ext}"

    dest.write_bytes(file_content)
    logger.info(f"Saved file to {dest}")
    return dest.resolve()


def extract_text(file_path: str | Path) -> str:
    """
    Extract plain text from a file path.
    Supported: .txt, .md, .pdf (via PyMuPDF if available), .docx (via python-docx if available).
    Falls back to raw bytes decode for unknown types.
    """
    path = Path(file_path)
    ext = path.suffix.lower()

    if ext in (".txt", ".md", ".csv"):
        return path.read_text(encoding="utf-8", errors="replace")

    if ext == ".pdf":
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(str(path))
            return "\n".join(page.get_text() for page in doc)
        except ImportError:
            logger.warning("PyMuPDF not installed; falling back to raw text decode for PDF")
            return path.read_text(encoding="utf-8", errors="replace")

    if ext == ".docx":
        try:
            import docx
            doc = docx.Document(str(path))
            return "\n".join(p.text for p in doc.paragraphs)
        except ImportError:
            logger.warning("python-docx not installed; falling back to raw text decode for DOCX")
            return path.read_text(encoding="utf-8", errors="replace")

    # generic fallback
    return path.read_bytes().decode("utf-8", errors="replace")


def delete_document_storage(document_name: str) -> bool:
    """Remove the storage directory for a document. Returns True if deleted."""
    doc_dir = _doc_dir(document_name)
    if doc_dir.exists():
        shutil.rmtree(doc_dir)
        logger.info(f"Deleted storage for document: {document_name}")
        return True
    return False
