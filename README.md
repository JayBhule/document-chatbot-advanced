# AI Knowledge Assistant

A production-like, locally-runnable full-stack RAG (Retrieval-Augmented Generation) application.

- **Backend**: FastAPI (Python 3.12) with JWT auth, SQLite metadata, and Qdrant for vector search
- **LLM**: Google Gemini (`gemini-2.0-flash` for generation, `gemini-embedding-001` for embeddings)
- **Vector DB**: Qdrant (local via Docker)
- **Frontend**: Next.js 14 (App Router) + TypeScript + Tailwind CSS

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    FRONTEND (Next.js)                    │
│  Landing │ Login │ Register │ Dashboard │ Doc+Chat View  │
│              http://localhost:3000                        │
└──────────────────────┬──────────────────────────────────┘
                       │ HTTP / SSE
┌──────────────────────▼──────────────────────────────────┐
│                   BACKEND (FastAPI)                      │
│  /api/v1/auth  /api/v1/documents  /api/v1/ask           │
│  /api/v1/health  /api/v1/ask/stream                     │
│              http://localhost:8000                        │
│                                                          │
│  ┌────────────┐  ┌──────────────┐  ┌─────────────────┐  │
│  │  SQLite DB │  │ Google Gemini│  │  Qdrant (Docker)│  │
│  │ (metadata) │  │ (embed+gen)  │  │ (vectors)       │  │
│  └────────────┘  └──────────────┘  └─────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

---

## Prerequisites

- Python 3.12
- Node.js 18+ (Next.js 14)
- Docker (for Qdrant)
- A [Google AI Studio](https://aistudio.google.com/app/apikey) API key

---

## Quick Start

### 1. Clone & Set Up Environment

```bash
git clone <repo-url>
cd document-chatbot_advanced
git checkout feature/fullstack-rag

# Copy and fill in your environment variables
cp .env.example .env
# Edit .env — add your GOOGLE_API_KEY and a JWT_SECRET
```

### 2. Start Qdrant (and Redis) with Docker Compose

```bash
docker-compose up -d qdrant redis
# Verify Qdrant is healthy:
curl http://localhost:6333/health
```

Alternatively, start Qdrant standalone:
```bash
docker run -d --name qdrant_db -p 6333:6333 -v qdrant_storage:/qdrant/storage qdrant/qdrant
```

### 3. Run Backend Locally

```bash
# Activate your venv (or create one)
source venv/bin/activate

# Install backend dependencies
pip install -r backend/requirements.txt

# Run the backend (from repo root)
uvicorn backend.app.main:app --reload --port 8000

# Or use the convenience script:
chmod +x scripts/run-local-backend.sh
./scripts/run-local-backend.sh
```

Backend will be live at: http://localhost:8000  
Interactive API docs: http://localhost:8000/docs

### 4. Run Frontend Locally

```bash
cd frontend
cp .env.example .env.local   # NEXT_PUBLIC_API_URL=http://localhost:8000

npm install
npm run dev
```

Frontend will be live at: http://localhost:3000

---

## Running with Docker Compose (Full Stack)

```bash
# Start everything (Qdrant + Redis + Backend)
docker-compose up -d

# View logs
docker-compose logs -f backend
```

> **Note:** Frontend is not included in docker-compose by default; run it locally with `npm run dev`.

---

## Environment Variables

See `.env.example` for all variables. Key ones:

| Variable | Description | Example |
|---|---|---|
| `GOOGLE_API_KEY` | Your Google Gemini API key | `AIza...` |
| `JWT_SECRET` | Random secret for signing JWTs | `python -c "import secrets; print(secrets.token_hex(32))"` |
| `QDRANT_URL` | Qdrant instance URL | `http://localhost:6333` |
| `EMBEDDING_MODEL` | Gemini embedding model | `gemini-embedding-001` |
| `GENERATION_MODEL` | Gemini generation model | `gemini-2.0-flash` |
| `SQLALCHEMY_DATABASE_URL` | SQLite path | `sqlite:///./storage/app.db` |

---

## API Reference

### Auth
```bash
# Register
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"secret123","name":"Alice"}'

# Login
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"secret123"}'
```

### Upload a Document
```bash
TOKEN="your_access_token_here"

curl -X POST http://localhost:8000/api/v1/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@data/finance_report.txt"
```

### Ask a Question
```bash
curl -X POST http://localhost:8000/api/v1/ask \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question":"What was the revenue in 2024?","document_id":1,"top_k":5}'
```

### Health Check
```bash
curl http://localhost:8000/api/v1/health
# Expected: {"status":"ok","qdrant":true,"redis":false}
```

---

## Running Tests

Tests use an in-memory SQLite database and mocked Qdrant/Gemini clients.  
**No API keys or running Docker containers are needed to run tests.**

```bash
# Activate venv from repo root
source venv/bin/activate

# Install backend requirements (if not already done)
pip install -r backend/requirements.txt

# Run tests
cd backend
python -m pytest tests/ -v

# Run specific test file
python -m pytest tests/test_health.py -v
python -m pytest tests/test_documents.py -v
python -m pytest tests/test_ask.py -v
```

---

## Helper Scripts

```bash
# Run backend locally (activates venv, installs deps, starts uvicorn)
./scripts/run-local-backend.sh

# Create Qdrant collection manually (auto-detects embedding dim)
python scripts/create-qdrant-collection.py
```

---

## Project Structure

```
document-chatbot_advanced/
│
├── app/                          # ← Original minimal app (preserved, untouched)
│   ├── main.py
│   ├── embeddings.py
│   ├── vector_store.py
│   └── models.py
│
├── backend/                      # ← New production FastAPI backend
│   ├── app/
│   │   ├── main.py               # FastAPI entry, CORS, routers
│   │   ├── config.py             # Pydantic settings
│   │   ├── database.py           # SQLAlchemy + SQLite
│   │   ├── models/               # ORM: User, Document, ChatSession, ChatMessage
│   │   ├── schemas/              # Pydantic: auth, documents, chat, health
│   │   ├── routes/               # auth, documents, chat, health
│   │   ├── services/             # embeddings, vector_db, rag, storage
│   │   └── utils/                # security, chunking, logging
│   ├── tests/                    # pytest tests (mocked)
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/                     # ← Next.js 14 + TypeScript + Tailwind
│   ├── app/
│   │   ├── page.tsx              # Landing
│   │   ├── login/page.tsx
│   │   ├── register/page.tsx
│   │   ├── dashboard/page.tsx
│   │   └── doc/[id]/page.tsx     # Document viewer + chat
│   ├── components/Chat.tsx       # Chat UI with SSE streaming
│   ├── lib/api.ts                # Axios + JWT interceptor
│   └── Dockerfile
│
├── scripts/
│   ├── run-local-backend.sh
│   └── create-qdrant-collection.py
│
├── storage/                      # Auto-created document storage
├── docker-compose.yml
├── .env.example
├── pyproject.toml
└── README.md
```

---

## Acceptance Checklist

After setup, verify these manually:

- [ ] **1. Health check**: `curl http://localhost:8000/api/v1/health` returns `{"status":"ok","qdrant":true}`
- [ ] **2. Register**: POST `/api/v1/auth/register` creates a user and returns a JWT token
- [ ] **3. Upload**: POST `/api/v1/documents/upload` with `data/finance_report.txt` returns `{"document_id":1,"status":"indexed"}`
- [ ] **4. Ask**: POST `/api/v1/ask` with the document_id returns a correct answer with at least one source excerpt
- [ ] **5. Streaming**: GET `/api/v1/ask/stream?question=...&document_id=1` yields SSE events
- [ ] **6. Frontend login**: Navigate to `http://localhost:3000/login`, sign in, land on dashboard
- [ ] **7. Frontend upload**: Dashboard — upload a `.txt` file, see it appear in the document grid
- [ ] **8. Frontend chat**: Open document, ask a question, see streaming response with source citations
- [ ] **9. Tests pass**: `cd backend && python -m pytest tests/ -v` — all tests green (no API keys needed)
- [ ] **10. No secrets committed**: `git diff HEAD --name-only` shows `.env` is not tracked

---

## Manual Steps Required

1. **Copy `.env.example` to `.env`** and add your real `GOOGLE_API_KEY` and a strong `JWT_SECRET`
2. **Copy `frontend/.env.example` to `frontend/.env.local`** (already has correct defaults for local dev)
3. **Start Qdrant** via `docker-compose up -d qdrant` before running the backend
4. **Install frontend dependencies**: `cd frontend && npm install`
