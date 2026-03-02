from datetime import datetime
from pydantic import BaseModel


class DocumentUploadResponse(BaseModel):
    document_id: int
    name: str
    status: str = "indexed"
    num_chunks: int


class DocumentListItem(BaseModel):
    id: int
    name: str
    filename: str
    num_chunks: int
    file_size: int
    created_at: datetime
    last_queried: datetime | None

    model_config = {"from_attributes": True}


class DocumentDetail(BaseModel):
    id: int
    name: str
    filename: str
    num_chunks: int
    file_size: int
    created_at: datetime
    last_queried: datetime | None
    preview: str | None = None  # First 500 chars of extracted text

    model_config = {"from_attributes": True}
