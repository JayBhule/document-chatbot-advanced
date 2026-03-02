import faiss
import numpy as np
import os
import json

BASE_STORAGE_PATH = "storage"

def get_document_path(document_name):
    return os.path.join(BASE_STORAGE_PATH, document_name)

def get_index_path(document_name):
    return os.path.join(get_document_path(document_name), "faiss_index.bin")

def get_docs_path(document_name):
    return os.path.join(get_document_path(document_name), "documents.json")


def initialize_storage(document_name, dimension):
    os.makedirs(get_document_path(document_name), exist_ok=True)
    index = faiss.IndexFlatL2(dimension)
    return index


def load_index(document_name):
    index_path = get_index_path(document_name)
    if os.path.exists(index_path):
        return faiss.read_index(index_path)
    return None


def save_index(index, document_name):
    faiss.write_index(index, get_index_path(document_name))


def load_documents(document_name):
    docs_path = get_docs_path(document_name)
    if os.path.exists(docs_path):
        with open(docs_path, "r") as f:
            return json.load(f)
    return []


def save_documents(documents, document_name):
    with open(get_docs_path(document_name), "w") as f:
        json.dump(documents, f)


def add_document(document_name, embedding, text):
    index = load_index(document_name)

    if index is None:
        index = initialize_storage(document_name, len(embedding))
        documents = []
    else:
        documents = load_documents(document_name)

    vector = np.array([embedding]).astype("float32")
    index.add(vector)
    documents.append(text)

    save_index(index, document_name)
    save_documents(documents, document_name)


def search(document_name, query_embedding, top_k=3):
    index = load_index(document_name)
    documents = load_documents(document_name)

    if index is None:
        return []

    query_vector = np.array([query_embedding]).astype("float32")
    distances, indices = index.search(query_vector, top_k)

    results = [documents[i] for i in indices[0] if i < len(documents)]
    return results