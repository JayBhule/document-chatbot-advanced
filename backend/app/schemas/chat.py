from datetime import datetime
from pydantic import BaseModel


class SourceExcerpt(BaseModel):
    chunk_index: int
    excerpt: str
    score: float | None = None


class AskRequest(BaseModel):
    question: str
    document_id: int
    top_k: int = 5
    stream: bool = False


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceExcerpt]
    tokens_used_estimate: int | None = None


class ChatMessageResponse(BaseModel):
    id: int
    role: str
    content: str
    sources: list[SourceExcerpt] = []
    created_at: datetime

    model_config = {"from_attributes": True}
