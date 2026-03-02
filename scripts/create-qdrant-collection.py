#!/usr/bin/env python3
"""
scripts/create-qdrant-collection.py
-----------------------------------
Helper script to create the Qdrant 'documents' collection.
Detects embedding dimension automatically using the Gemini API.

Usage:
    python scripts/create-qdrant-collection.py

Requires: GOOGLE_API_KEY and QDRANT_URL in .env (or environment).

WARNING: This will NOT delete existing data if the collection already exists.
"""
import os
import sys

# Ensure repo root is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from dotenv import load_dotenv
load_dotenv()

from google import genai
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
COLLECTION = os.getenv("QDRANT_COLLECTION", "documents")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")

if not GOOGLE_API_KEY:
    print("ERROR: GOOGLE_API_KEY not set. Add it to .env")
    sys.exit(1)

print(f"Connecting to Qdrant at {QDRANT_URL}...")
client = QdrantClient(url=QDRANT_URL)

print(f"Detecting embedding dimension using model '{EMBEDDING_MODEL}'...")
genai_client = genai.Client(api_key=GOOGLE_API_KEY)
response = genai_client.models.embed_content(model=EMBEDDING_MODEL, contents="test")
dim = len(response.embeddings[0].values)
print(f"Detected embedding dimension: {dim}")

existing = {c.name for c in client.get_collections().collections}
if COLLECTION in existing:
    print(f"Collection '{COLLECTION}' already exists — skipping creation.")
else:
    client.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
    )
    print(f"Created collection '{COLLECTION}' with cosine distance, dim={dim}.")

print("Done ✓")
