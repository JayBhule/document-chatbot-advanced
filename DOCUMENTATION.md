# AI Knowledge Assistant — Project Documentation

## Overview

AI Knowledge Assistant is a full-stack RAG (Retrieval-Augmented Generation) chatbot that lets users upload any document and chat with it using natural language. The system extracts text from the document, converts it into vector embeddings, stores them in a vector database, and uses semantic search + Google Gemini to generate grounded, accurate answers in real time.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS |
| Backend | Python 3.12, FastAPI, Uvicorn |
| Auth | JWT (python-jose), bcrypt password hashing |
| Database | SQLite via SQLAlchemy (metadata) |
| Vector DB | Qdrant (Docker) |
| AI / Embeddings | Google Gemini (`gemini-embedding-001`) |
| AI / Generation | Google Gemini (`gemini-2.0-flash`) |
| Streaming | Server-Sent Events (SSE) |
| Cache (optional) | Redis |
| Infrastructure | Docker, Docker Compose |

---

## How It Works

### 1. Document Upload & Indexing

When a user uploads a document:

1. **File saved** to `storage/{document_name}/original.ext`
2. **Text extracted** by the universal extraction engine in `backend/app/services/storage.py`:
   - **PDF (digital)** → PyMuPDF extracts text directly
   - **PDF (scanned/handwritten)** → PyMuPDF detects sparse text → Gemini Vision OCR per page
   - **DOCX** → python-docx (paragraphs + tables)
   - **XLSX/XLS** → openpyxl (all sheets)
   - **PPTX** → python-pptx (all slides)
   - **HTML** → BeautifulSoup (clean text)
   - **Images** → Gemini Vision API (OCR)
   - **Plain text** → direct read
3. **Chunked** into overlapping segments (default: 500 chars, 50 overlap)
4. **Embedded** via Gemini embedding API (batched, 16 per request)
5. **Stored in Qdrant** with payload `{document_id, chunk_index, text_excerpt, user_id}`
6. **Metadata saved** to SQLite (name, filename, chunk count, file size)

### 2. RAG Question Answering

When a user asks a question:

1. **Embed the question** using the same Gemini embedding model
2. **Vector search** in Qdrant filtered by `document_id` (returns top 10 chunks by cosine similarity)
3. **Reranking** — top 6 chunks selected by score
4. **Prompt assembled** — system instruction + context chunks + question
5. **Gemini generates** the answer, streaming tokens via SSE to the frontend
6. **`[DONE]` sentinel** closes the stream; frontend finalises the message

### 3. Streaming Chat

- All responses stream via Server-Sent Events (`/api/v1/ask/stream`)
- Frontend uses `EventSource`-compatible `fetch` with `ReadableStream`
- Each `data: <token>` event is appended to the in-progress message bubble
- `data: [DONE]` resolves the promise, re-enables input

### 4. Authentication

- **Register**: email + password → bcrypt hash stored in SQLite → JWT returned
- **Login**: lookup email → verify bcrypt → JWT returned
  - Wrong email: HTTP 404 "No account found"
  - Wrong password: HTTP 401 "Incorrect password"
- **Frontend protection**: 3 wrong-password attempts → 60-second lockout with countdown UI
- All document and chat routes require `Authorization: Bearer <token>`

### 5. Vector Deletion

When a document is deleted:
1. Qdrant `delete()` with `FieldCondition(document_id == str(id))` — uses a `KEYWORD` payload index for reliable filter-based deletion
2. File storage folder removed
3. SQLite record deleted

---

## Backend Module Reference

```
backend/app/
├── main.py           — FastAPI app factory, CORS, router mounts
├── config.py         — Pydantic Settings (reads .env)
├── database.py       — SQLAlchemy engine, session factory, Base
│
├── models/
│   ├── user.py       — User ORM model
│   └── document.py   — Document, ChatSession, ChatMessage ORM models
│
├── schemas/
│   ├── auth.py       — RegisterRequest, LoginRequest, TokenResponse
│   ├── documents.py  — DocumentUploadResponse, DocumentDetail, DocumentList
│   ├── chat.py       — AskRequest, AskResponse, SourceChunk
│   └── health.py     — HealthResponse
│
├── routes/
│   ├── auth.py       — POST /register, POST /login, GET /me
│   ├── documents.py  — POST /upload, GET /, GET /{id}, DELETE /{id}
│   ├── chat.py       — POST /ask, GET /ask/stream, GET /chat/{id}/history
│   └── health.py     — GET /health
│
├── services/
│   ├── storage.py    — Universal text extractor (25+ formats)
│   ├── embeddings.py — Gemini embedding client (batched)
│   ├── vector_db.py  — Qdrant client (ensure_collection, upsert, search, delete)
│   └── rag.py        — RAG pipeline: retrieve → rerank → generate (sync + stream)
│
└── utils/
    ├── security.py   — JWT create/verify, bcrypt, CurrentUser dependency
    ├── chunking.py   — Sliding-window text chunker
    └── logging.py    — Structured JSON logger
```

---

## Frontend Page Reference

| Route | File | Purpose |
|---|---|---|
| `/` | `app/page.tsx` | Landing page |
| `/login` | `app/login/page.tsx` | Login with 3-strike lockout UI |
| `/register` | `app/register/page.tsx` | Account creation |
| `/dashboard` | `app/dashboard/page.tsx` | Document grid, upload, delete |
| `/doc/[id]` | `app/doc/[id]/page.tsx` | Split view: collapsible preview + chat |

**Key components:**
- `components/Chat.tsx` — Streaming chat with SSE, stable message IDs, fixed input bar
- `lib/api.ts` — Axios instance with JWT Bearer interceptor

---

## Supported Document Formats

| Category | Extensions |
|---|---|
| PDF | `.pdf` (digital + scanned/handwritten via Gemini Vision) |
| Word | `.docx`, `.doc` |
| Excel | `.xlsx`, `.xls` |
| PowerPoint | `.pptx`, `.ppt` |
| Data | `.csv` |
| Text / Markup | `.txt`, `.md`, `.html`, `.htm`, `.xml`, `.rtf`, `.log` |
| E-book | `.epub` |
| Images (OCR) | `.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.webp`, `.tiff`, `.tif` |

---

## RAG Configuration

All tunable via `.env`:

| Variable | Default | Effect |
|---|---|---|
| `CHUNK_SIZE` | 500 | Characters per chunk |
| `CHUNK_OVERLAP` | 50 | Overlap between chunks |
| `TOP_K_RETRIEVAL` | 10 | Chunks fetched from Qdrant |
| `TOP_K_RERANK` | 6 | Chunks passed to LLM |
| `MAX_CONTEXT_TOKENS` | 3000 | Max token budget for context |
| `EMBEDDING_BATCH_SIZE` | 16 | Gemini embedding batch size |

---

## Security Notes

- Passwords hashed with **bcrypt** (never stored plain)
- JWTs signed with **HS256** using a secret from `.env`
- All document/chat endpoints verify the token and check `user_id` ownership
- `.env` is **gitignored** — never commit secrets
- Qdrant vectors are filtered per `document_id` — users cannot access each other's data
