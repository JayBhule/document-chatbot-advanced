import json
from typing import Annotated
from datetime import datetime, UTC
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.document import Document
from app.models.chat import ChatSession, ChatMessage
from app.schemas.chat import AskRequest, AskResponse, ChatMessageResponse
from app.utils.security import get_current_user
from app.services.rag import retrieve_and_generate, stream_generate
from app.config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api/v1", tags=["chat"])

DbDep = Annotated[Session, Depends(get_db)]
UserDep = Annotated[object, Depends(get_current_user)]


def _get_or_create_session(user_id: int, document_id: int, db: Session) -> ChatSession:
    """Get existing or create a new chat session for (user, document)."""
    session = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == user_id, ChatSession.document_id == document_id)
        .first()
    )
    if not session:
        session = ChatSession(user_id=user_id, document_id=document_id)
        db.add(session)
        db.commit()
        db.refresh(session)
    return session


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, current_user: UserDep, db: DbDep) -> AskResponse:
    """
    Ask a question against a document.
    Returns a full answer with sources.
    For streaming, set stream=true and use GET /api/v1/ask/stream.
    """
    doc = db.get(Document, body.document_id)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    result = retrieve_and_generate(
        question=body.question,
        document_id=body.document_id,
        top_k=None,  # Always use internal settings.top_k_retrieval for consistency
    )

    # Persist conversation
    session = _get_or_create_session(current_user.id, body.document_id, db)
    db.add(ChatMessage(session_id=session.id, role="user", content=body.question))
    db.add(ChatMessage(
        session_id=session.id,
        role="assistant",
        content=result["answer"],
        sources_json=json.dumps(result.get("sources", [])),
    ))

    # Update last_queried
    doc.last_queried = datetime.now(UTC)
    db.commit()

    return AskResponse(
        answer=result["answer"],
        sources=result.get("sources", []),
        tokens_used_estimate=result.get("tokens_used_estimate"),
    )


@router.get("/ask/stream")
def ask_stream(
    question: Annotated[str, Query()],
    document_id: Annotated[int, Query()],
    current_user: UserDep,
    db: DbDep,
    top_k: Annotated[int, Query()] = 5,
):
    """
    SSE streaming endpoint — yields partial model tokens as Server-Sent Events.
    Client usage: EventSource('/api/v1/ask/stream?question=...&document_id=...')
    """
    doc = db.get(Document, document_id)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    def event_generator():
        collected = []
        try:
            for token in stream_generate(question=question, document_id=document_id, top_k=None):
                collected.append(token)
                # SSE format: "data: <payload>\n\n"
                yield f"data: {json.dumps({'token': token})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
        finally:
            # Persist after streaming completes
            full_answer = "".join(collected)
            session = _get_or_create_session(current_user.id, document_id, db)
            db.add(ChatMessage(session_id=session.id, role="user", content=question))
            db.add(ChatMessage(session_id=session.id, role="assistant", content=full_answer))
            doc.last_queried = datetime.now(UTC)
            db.commit()
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/chat/{document_id}/history", response_model=list[ChatMessageResponse])
def chat_history(document_id: int, current_user: UserDep, db: DbDep) -> list[ChatMessageResponse]:
    """Get the conversation history for a document."""
    doc = db.get(Document, document_id)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    session = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id, ChatSession.document_id == document_id)
        .first()
    )
    if not session:
        return []

    messages = session.messages
    result = []
    for msg in messages:
        sources = []
        if msg.sources_json:
            try:
                sources = json.loads(msg.sources_json)
            except Exception:
                pass
        result.append(ChatMessageResponse(
            id=msg.id,
            role=msg.role,
            content=msg.content,
            sources=sources,
            created_at=msg.created_at,
        ))
    return result
