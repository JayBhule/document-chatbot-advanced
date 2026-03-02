from fastapi import FastAPI, UploadFile, File, HTTPException
from app.models import QuestionRequest
from app.embeddings import get_embedding
from app.vector_store import add_document, search
from google import genai
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Persistent Document QA Chatbot")

client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))


@app.get("/")
def home():
    return {"message": "Persistent RAG Chatbot Running 🚀"}


# Upload document
@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    content = await file.read()
    text = content.decode("utf-8")

    document_name = file.filename.split(".")[0]

    chunks = [text[i:i+500] for i in range(0, len(text), 500)]

    for chunk in chunks:
        embedding = get_embedding(chunk)
        add_document(document_name, embedding, chunk)

    return {"message": f"{document_name} indexed successfully"}


# Ask question
@app.post("/ask")
async def ask_question(req: QuestionRequest):

    query_embedding = get_embedding(req.question)

    relevant_chunks = search(req.document_name, query_embedding)

    if not relevant_chunks:
        raise HTTPException(status_code=404, detail="Document not found")

    context = "\n".join(relevant_chunks)

    prompt = f"""
    Answer the question using only the context below.

    Context:
    {context}

    Question:
    {req.question}
    """

    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt
    )

    return {"answer": response.text}