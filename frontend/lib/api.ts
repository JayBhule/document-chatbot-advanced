import axios from 'axios'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

const api = axios.create({
    baseURL: API_URL,
    headers: { 'Content-Type': 'application/json' },
})

// Attach JWT token from localStorage to every request
api.interceptors.request.use((config) => {
    if (typeof window !== 'undefined') {
        const token = localStorage.getItem('access_token')
        if (token) {
            config.headers.Authorization = `Bearer ${token}`
        }
    }
    return config
})

// Auto-redirect to login on 401
api.interceptors.response.use(
    (res) => res,
    (err) => {
        if (err.response?.status === 401 && typeof window !== 'undefined') {
            localStorage.removeItem('access_token')
            window.location.href = '/login'
        }
        return Promise.reject(err)
    },
)

export default api

// ── Auth ──────────────────────────────────────────────────────

export async function register(email: string, password: string, name: string) {
    const res = await api.post('/api/v1/auth/register', { email, password, name })
    return res.data as { access_token: string }
}

export async function login(email: string, password: string) {
    const res = await api.post('/api/v1/auth/login', { email, password })
    return res.data as { access_token: string }
}

export async function getMe() {
    const res = await api.get('/api/v1/auth/me')
    return res.data as { id: number; email: string; name: string }
}

// ── Documents ─────────────────────────────────────────────────

export interface DocumentListItem {
    id: number
    name: string
    filename: string
    num_chunks: number
    file_size: number
    created_at: string
    last_queried: string | null
}

export interface DocumentDetail extends DocumentListItem {
    preview: string | null
}

export async function listDocuments(): Promise<DocumentListItem[]> {
    const res = await api.get('/api/v1/documents')
    return res.data
}

export async function getDocument(id: number): Promise<DocumentDetail> {
    const res = await api.get(`/api/v1/documents/${id}`)
    return res.data
}

export async function uploadDocument(file: File, documentName?: string) {
    const form = new FormData()
    form.append('file', file)
    if (documentName) form.append('document_name', documentName)
    const res = await api.post('/api/v1/documents/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
    })
    return res.data as { document_id: number; name: string; status: string; num_chunks: number }
}

export async function deleteDocument(id: number) {
    await api.delete(`/api/v1/documents/${id}`)
}

// ── Chat ─────────────────────────────────────────────────────

export interface SourceExcerpt {
    chunk_index: number
    excerpt: string
    score: number | null
}

export interface AskResponse {
    answer: string
    sources: SourceExcerpt[]
    tokens_used_estimate: number | null
}

export interface ChatMessage {
    id: number
    role: 'user' | 'assistant'
    content: string
    sources: SourceExcerpt[]
    created_at: string
}

export async function ask(question: string, documentId: number, topK = 5): Promise<AskResponse> {
    const res = await api.post('/api/v1/ask', { question, document_id: documentId, top_k: topK })
    return res.data
}

export function streamAsk(
    question: string,
    documentId: number,
    topK = 5,
    token: string,
): EventSource {
    const params = new URLSearchParams({
        question,
        document_id: String(documentId),
        top_k: String(topK),
    })
    // EventSource doesn't support custom headers, pass token via URL (acceptable for local dev)
    const url = `${API_URL}/api/v1/ask/stream?${params.toString()}`
    return new EventSource(url)
}

export async function getChatHistory(documentId: number): Promise<ChatMessage[]> {
    const res = await api.get(`/api/v1/chat/${documentId}/history`)
    return res.data
}

// ── Health ────────────────────────────────────────────────────

export async function getHealth() {
    const res = await api.get('/api/v1/health')
    return res.data as { status: string; qdrant: boolean }
}
