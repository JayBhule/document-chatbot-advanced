# Quick-Start Commands

Copy-paste commands for anyone cloning this repository.

---

## 1. Clone & Configure

```bash
git clone <repo-url>
cd document-chatbot_advanced

# Set up environment
cp .env.example .env
# Open .env and fill in:
#   GOOGLE_API_KEY=<your-google-gemini-api-key>
#   JWT_SECRET=<run the command below to generate one>

python -c "import secrets; print(secrets.token_hex(32))"
```

---

## 2. Start Qdrant (Required)

```bash
# Using Docker Compose (recommended)
docker-compose up -d qdrant

# OR standalone Docker
docker run -d --name qdrant_db \
  -p 6333:6333 \
  -v qdrant_storage:/qdrant/storage \
  qdrant/qdrant

# Verify Qdrant is healthy
curl http://localhost:6333/health
```

---

## 3. Backend Setup & Run

```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate          # Mac/Linux
# venv\Scripts\activate           # Windows

# Install dependencies
pip install -r backend/requirements.txt

# ⚠️  Must cd into backend/ first — app uses relative imports
cd backend
uvicorn app.main:app --reload --port 8000
```

Backend: http://localhost:8000  
API docs: http://localhost:8000/docs

---

## 4. Frontend Setup & Run

```bash
cd frontend

# Copy environment file
cp .env.example .env.local

# Install dependencies
npm install

# Start dev server
npm run dev
```

Frontend: http://localhost:3000

---

## 5. Full Stack with Docker Compose

```bash
# Start Qdrant + Redis + Backend
docker-compose up -d

# Run frontend separately
cd frontend && npm install && npm run dev

# View logs
docker-compose logs -f backend

# Stop everything
docker-compose down
```

---

## 6. Run Tests

```bash
# No API key or Docker needed
source venv/bin/activate
cd backend
python -m pytest tests/ -v
```

---

## 7. Health Check

```bash
curl http://localhost:8000/api/v1/health
# Expected: {"status":"ok","qdrant":true,"redis":false}
```

---

## 8. Common API Commands

```bash
# Register a user
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"YourPass123!","name":"Your Name"}'

# Login and save token
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"YourPass123!"}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# Upload a document
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/your/document.pdf"

# Ask a question (non-streaming)
curl -X POST http://localhost:8000/api/v1/ask \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question":"Summarize this document","document_id":1}'

# Streaming answer (SSE)
curl -N "http://localhost:8000/api/v1/ask/stream?question=Summarize&document_id=1" \
  -H "Authorization: Bearer $TOKEN"

# List documents
curl http://localhost:8000/api/v1/documents \
  -H "Authorization: Bearer $TOKEN"

# Delete a document (also removes Qdrant vectors)
curl -X DELETE http://localhost:8000/api/v1/documents/1 \
  -H "Authorization: Bearer $TOKEN"
```

---

## 9. Reset Everything

```bash
# Stop services
docker-compose down

# Clear all stored documents and database
rm -rf storage/

# Restart fresh
docker-compose up -d qdrant
source venv/bin/activate
cd backend
uvicorn app.main:app --reload --port 8000
```
