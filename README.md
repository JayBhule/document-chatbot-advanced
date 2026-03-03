# 🤖 AI Knowledge Assistant

A production-grade, locally-runnable **RAG (Retrieval-Augmented Generation)** document chatbot. Upload any document, ask questions in natural language, and get AI-powered streaming answers grounded in your document's content.

---

## ✨ Features

- 📄 **Universal Document Support** — PDF (regular + scanned/OCR), DOCX, XLSX, PPTX, CSV, TXT, HTML, RTF, EPUB, and images (PNG, JPG, TIFF…)
- 🔍 **RAG Pipeline** — Gemini embeddings → Qdrant vector search → reranking → Gemini generation
- 🌊 **Mandatory Streaming** — All chat responses stream token-by-token via SSE
- 🔐 **JWT Authentication** — Register, login, per-user document isolation
- 🛡️ **Smart Login Protection** — 3-strike wrong-password lockout with 60-second cooldown
- 💬 **Chat History** — Full per-document conversation history
- 🗑️ **Clean Deletion** — Deleting a document removes it from Qdrant, SQLite, and file storage
- 📤 **Export PDF** — Download any chat conversation as a PDF

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                    FRONTEND (Next.js 14)                      │
│  Landing │ Login │ Register │ Dashboard │ Doc + Chat View     │
│                   http://localhost:3000                        │
└─────────────────────────┬────────────────────────────────────┘
                          │ HTTP / SSE
┌─────────────────────────▼────────────────────────────────────┐
│                    BACKEND (FastAPI)                           │
│  /api/v1/auth   /api/v1/documents   /api/v1/ask/stream        │
│                   http://localhost:8000                        │
│                                                               │
│  ┌────────────┐   ┌───────────────┐   ┌────────────────────┐  │
│  │  SQLite DB │   │ Google Gemini │   │  Qdrant (Docker)   │  │
│  │ (metadata) │   │ embed + gen   │   │  (vector search)   │  │
│  └────────────┘   └───────────────┘   └────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

---

## ⚙️ Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.12+ |
| Node.js | 18+ |
| Docker | any recent |
| Google API Key | [Get one here](https://aistudio.google.com/app/apikey) |

---

## 🚀 Quick Start

### 1. Clone & configure environment

```bash
git clone <repo-url>
cd document-chatbot_advanced

cp .env.example .env
# Edit .env — set GOOGLE_API_KEY and a strong JWT_SECRET
```

Generate a JWT secret:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

### 2. Start Qdrant (vector database)

```bash
docker-compose up -d qdrant
# Verify:
curl http://localhost:6333/health
```

### 3. Start the backend

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r backend/requirements.txt

# Must run from inside backend/ (app uses relative imports)
cd backend
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### 4. Start the frontend

```bash
cd frontend
cp .env.example .env.local        # sets NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev
```

App: http://localhost:3000

---

## 🐳 Docker Compose (Full Stack)

```bash
# Start Qdrant + Redis + Backend
docker-compose up -d

# Frontend (always run locally)
cd frontend && npm run dev

# View backend logs
docker-compose logs -f backend
```

---

## 📁 Project Structure

```
document-chatbot_advanced/
│
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI app, CORS, router registration
│   │   ├── config.py             # Pydantic settings (env vars)
│   │   ├── database.py           # SQLAlchemy + SQLite setup
│   │   ├── models/               # ORM models: User, Document, ChatMessage
│   │   ├── schemas/              # Pydantic request/response models
│   │   ├── routes/               # auth, documents, chat, health
│   │   ├── services/
│   │   │   ├── storage.py        # Universal doc extractor (PDF/DOCX/XLSX/…)
│   │   │   ├── embeddings.py     # Gemini embeddings (batched)
│   │   │   ├── vector_db.py      # Qdrant upsert/search/delete
│   │   │   └── rag.py            # RAG pipeline + SSE streaming
│   │   └── utils/                # JWT security, text chunking, logging
│   ├── tests/                    # pytest with mocked Qdrant/Gemini
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│   ├── app/
│   │   ├── page.tsx              # Landing page
│   │   ├── login/page.tsx        # Login (3-strike lockout)
│   │   ├── register/page.tsx
│   │   ├── dashboard/page.tsx    # Document grid + upload
│   │   └── doc/[id]/page.tsx     # Split view: preview + chat
│   ├── components/Chat.tsx       # SSE streaming chat (mandatory)
│   ├── lib/api.ts                # Axios + JWT Bearer interceptor
│   └── Dockerfile
│
├── scripts/
│   ├── run-local-backend.sh
│   └── create-qdrant-collection.py
│
├── storage/                      # Auto-created: original files + SQLite DB
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 🌐 API Reference

### Auth
```bash
# Register
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"Pass123!","name":"Alice"}'

# Login
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"Pass123!"}'
```

### Documents
```bash
TOKEN="your_jwt_token"

# Upload any document (PDF, DOCX, XLSX, image, etc.)
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@report.pdf"

# List documents
curl http://localhost:8000/api/v1/documents \
  -H "Authorization: Bearer $TOKEN"

# Delete (also removes Qdrant vectors)
curl -X DELETE http://localhost:8000/api/v1/documents/1 \
  -H "Authorization: Bearer $TOKEN"
```

### Chat (RAG)
```bash
# Non-streaming ask
curl -X POST http://localhost:8000/api/v1/ask \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the total revenue?","document_id":1}'

# Streaming ask (SSE)
curl -N "http://localhost:8000/api/v1/ask/stream?question=Summarize&document_id=1" \
  -H "Authorization: Bearer $TOKEN"
```

### Health
```bash
curl http://localhost:8000/api/v1/health
# → {"status":"ok","qdrant":true,"redis":false}
```

---

## 🧪 Running Tests

No API key or Docker needed for tests:

```bash
source venv/bin/activate
cd backend
python -m pytest tests/ -v
```

---

## 🔑 Key Environment Variables

| Variable | Description |
|---|---|
| `GOOGLE_API_KEY` | Your Google Gemini API key |
| `JWT_SECRET` | Random secret for JWT signing |
| `QDRANT_URL` | `http://localhost:6333` (local) |
| `EMBEDDING_MODEL` | `gemini-embedding-001` |
| `GENERATION_MODEL` | `gemini-2.0-flash` |
| `TOP_K_RETRIEVAL` | Chunks retrieved from Qdrant (default: 10) |
| `TOP_K_RERANK` | Chunks passed to LLM after reranking (default: 6) |

---

## 📋 Verification Checklist

After setup, confirm these work:

- [ ] `curl http://localhost:8000/api/v1/health` → `{"status":"ok","qdrant":true}`
- [ ] Register at `http://localhost:3000/register`
- [ ] Upload a PDF or DOCX from the dashboard
- [ ] Ask a question — see streaming response
- [ ] Delete document — verify Qdrant count drops
- [ ] Wrong password 3 times → 60-second lockout appears
