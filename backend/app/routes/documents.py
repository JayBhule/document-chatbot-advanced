import json
from typing import Annotated
from datetime import datetime, UTC
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.document import Document
from app.schemas.documents import DocumentUploadResponse, DocumentListItem, DocumentDetail
from app.utils.security import CurrentUser, get_current_user
from app.services import storage as storage_svc
from app.services.embeddings import get_embeddings_batch
from app.services.vector_db import ensure_collection, upsert_vectors, delete_by_document_id
from app.utils.chunking import chunk_text
from app.config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api/v1/documents", tags=["documents"])

DbDep = Annotated[Session, Depends(get_db)]
UserDep = Annotated[object, Depends(get_current_user)]


ALLOWED_EXTENSIONS = {
    # Documents
    ".pdf", ".docx", ".doc", ".rtf", ".epub",
    # Spreadsheets & data
    ".xlsx", ".xls", ".csv",
    # Presentations
    ".pptx", ".ppt",
    # Text / Markup
    ".txt", ".md", ".text", ".log", ".html", ".htm", ".xml",
    # Images (OCR via Gemini Vision)
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tiff", ".tif",
}


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    current_user: UserDep,
    db: DbDep,
    file: Annotated[UploadFile, File()],
    document_name: Annotated[str | None, Form()] = None,
) -> DocumentUploadResponse:
    """
    Upload, chunk, embed, and index a document.
    Supports .txt, .md, .pdf, .docx, .csv files.
    """
    import os
    from pathlib import Path

    filename = file.filename or "upload.txt"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"File type '{ext}' not supported. Allowed: {ALLOWED_EXTENSIONS}")

    doc_name = document_name or Path(filename).stem

    # 1. Save file
    content = file.file.read()
    file_size = len(content)
    file_path = storage_svc.save_uploaded_file(content, filename, doc_name)

    # 2. Extract text
    text = storage_svc.extract_text(file_path)

    # 3. Chunk
    chunks = chunk_text(text, chunk_size=settings.chunk_size, overlap=settings.chunk_overlap)
    if not chunks:
        raise HTTPException(status_code=422, detail="Document appears empty or could not be parsed")

    # 4. Persist Document metadata to DB first (need ID for vector payload)
    doc = Document(
        user_id=current_user.id,
        name=doc_name,
        filename=filename,
        file_path=str(file_path),
        num_chunks=len(chunks),
        file_size=file_size,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # 5. Generate embeddings in batches
    # NOTE: use a different var name to avoid shadowing the imported chunk_text function
    chunk_bodies = [body for (_, body) in chunks]
    embeddings = get_embeddings_batch(chunk_bodies)

    if not embeddings:
        raise HTTPException(status_code=500, detail="Failed to generate embeddings")

    # 6. Ensure Qdrant collection exists
    vector_size = len(embeddings[0])
    ensure_collection(settings.qdrant_collection, vector_size)

    # 7. Build payloads and upsert
    payloads = [
        {
            "document_id": str(doc.id),
            "chunk_index": idx,
            "source": filename,
            "text_excerpt": body,
        }
        for (idx, body), _ in zip(chunks, embeddings)
    ]
    upsert_vectors(settings.qdrant_collection, embeddings, payloads)

    return DocumentUploadResponse(
        document_id=doc.id,
        name=doc_name,
        status="indexed",
        num_chunks=len(chunks),
    )


@router.get("", response_model=list[DocumentListItem])
def list_documents(current_user: UserDep, db: DbDep) -> list[DocumentListItem]:
    """List all documents belonging to the current user."""
    docs = db.query(Document).filter(Document.user_id == current_user.id).all()
    return docs


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, current_user: UserDep, db: DbDep) -> DocumentDetail:
    """Get metadata and a text preview for a single document."""
    doc = db.get(Document, document_id)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    preview = None
    try:
        text = storage_svc.extract_text(doc.file_path)
        # Clean up the preview: strip leading binary-looking lines
        lines = [l for l in text.splitlines() if l.strip() and not l.strip().startswith('%')]
        clean = "\n".join(lines)
        preview = clean[:2000]
    except Exception as e:
        preview = f"(Preview unavailable: {type(e).__name__})"

    return DocumentDetail(
        id=doc.id,
        name=doc.name,
        filename=doc.filename,
        num_chunks=doc.num_chunks,
        file_size=doc.file_size,
        created_at=doc.created_at,
        last_queried=doc.last_queried,
        preview=preview,
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, current_user: UserDep, db: DbDep) -> None:
    """Delete a document: removes vectors from Qdrant and deletes storage folder."""
    doc = db.get(Document, document_id)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    # Remove vectors from Qdrant
    delete_by_document_id(settings.qdrant_collection, str(document_id))

    # Remove storage folder
    storage_svc.delete_document_storage(doc.name)

    # Remove DB record
    db.delete(doc)
    db.commit()
